//! Enregistrement d'une facture vérifiée : copie du fichier, magasin, achats, colis. Rien n'est écrit avant que
//! l'utilisateur ait validé l'écran de vérification.

use super::commandes::commande_pour;
use super::decoupage::{signature, Article, Document};
use super::extraction::Extraction;
use crate::base::{maintenant, Base};
use crate::erreur::R;
use crate::json::*;
use crate::outils::*;
use crate::{achats, colis, p, securite, tr};
use std::path::{Path, PathBuf};

/// Empreinte du contenu : deux fichiers identiques ont la même (déchiffré s'il est rangé chiffré).
pub fn empreinte(chemin: &Path) -> R<String> {
    achats::fichier_lisible(chemin, securite::lire_octets(chemin)).map(|o| securite::sha256(&o))
}
/// Messages d'avertissement si la facture semble déjà enregistrée.
pub fn chercher_doublons(db: &Base, numero: &str, total: Option<f64>, date: Option<&str>, empreinte: &str) -> R<Vec<String>> {
    let (mut messages, mut vues) = (vec![], vec![]);
    let mut ajouter = |condition: &str, params: &[Value], raison: String| -> R<()> {
        for l in db.tous(&format!("SELECT f.id, f.date_facture, f.total_ttc, m.nom AS magasin FROM factures f LEFT JOIN magasins m ON m.id = f.magasin_id WHERE {condition}"), params)? {
            if vues.contains(&i(&l, "id")) {
                continue;
            }
            vues.push(i(&l, "id"));
            let magasin = if s(&l, "magasin").is_empty() { tr!("magasin inconnu") } else { s(&l, "magasin").into() };
            let mut d = vec![magasin, date_fr_t(s(&l, "date_facture"))];
            d.extend(f(&l, "total_ttc").map(|t| euro(t)));
            messages.push(format!("{raison} : {}", d.join(" · ")));
        }
        Ok(())
    };
    if !empreinte.is_empty() {
        ajouter("f.empreinte = ?", p![empreinte], tr!("Ce fichier a déjà été enregistré"))?;
    }
    let numero = numero.trim();
    if !numero.is_empty() {
        ajouter("f.numero_facture = ? COLLATE NOCASE", p![numero], tr!("Une facture porte déjà le numéro {0}", numero))?;
    }
    if let (Some(t), Some(d)) = (total, date.filter(|d| !d.is_empty())) {
        ajouter("f.date_facture = ? AND ABS(f.total_ttc - ?) < 0.005", p![d, t], tr!("Une facture du même montant et de la même date existe déjà"))?;
    }
    Ok(messages)
}

#[derive(Clone, Debug, Default, serde::Deserialize)]
#[serde(default)]
pub struct LigneSaisie {
    pub nom: String,
    pub quantite: i64,
    pub prix: Option<f64>,
    pub categorie_id: Option<i64>,
}
/// Ce que l'utilisateur a validé sur l'écran de vérification.
#[derive(Clone, Debug, Default, serde::Deserialize)]
#[serde(default)]
pub struct Saisie {
    pub fichier: Option<PathBuf>,
    pub magasin: String,
    pub adresse: String,
    pub telephone: String,
    pub email: String,
    pub site: String,
    pub date: Option<String>,
    pub numero_facture: String,
    pub numero_commande: String,
    pub total: Option<f64>,
    pub tva: Option<f64>,
    pub moyen_paiement: String,
    pub numero_suivi: String,
    pub en_ligne: bool,
    pub occasion: bool,
    pub categorie_id: Option<i64>,
    pub lignes: Vec<LigneSaisie>,
    pub un_achat_par_ligne: bool,
    /// nom de l'achat unique
    pub nom_achat: String,
    pub suivre_colis: bool,
    pub texte: String,
}
pub struct Resultat {
    pub facture_id: i64,
    pub achat_ids: Vec<i64>,
    pub colis_id: Option<i64>,
    pub colis_cree: bool,
}

pub fn enregistrer(db: &Base, v: &Saisie) -> R<Resultat> {
    db.ensemble(|| {
        let magasin = db.completer_magasin(&v.magasin, &[("adresse", &v.adresse), ("telephone", &v.telephone), ("email", &v.email), ("site", &v.site)])?;
        let lignes: Vec<&LigneSaisie> = v.lignes.iter().filter(|l| !l.nom.trim().is_empty()).collect();
        // Les articles d'une même commande restent liés (une commande existante du même numéro est reprise).
        let commande = v.numero_commande.trim();
        let commande_id = if !commande.is_empty() || (v.un_achat_par_ligne && lignes.len() > 1) { Some(commande_pour(db, magasin, commande, v.date.as_deref())?.0) } else { None };
        let mut contenu = Document::new("facture", vec![1], &v.texte, Extraction { magasin: v.magasin.clone(), total: v.total, date: v.date.as_deref().and_then(en_date), ..Default::default() });
        contenu.articles = lignes.iter().map(|l| Article::new(l.nom.trim(), l.quantite.max(1), l.prix)).collect();
        let facture_id = db.inserer("factures", &json!({
            "nom_original": v.fichier.as_deref().map(achats::nom_d_origine), "empreinte": v.fichier.as_deref().map(empreinte).transpose()?, "magasin_id": magasin,
            "date_facture": v.date, "numero_facture": v.numero_facture.trim(), "numero_commande": commande, "total_ttc": v.total, "tva": v.tva, "moyen_paiement": v.moyen_paiement,
            "numero_suivi": colis::nettoyer_numero(&v.numero_suivi), "texte": v.texte, "cree_le": maintenant(), "commande_id": commande_id, "nature": "facture", "signature": signature(&contenu)}))?;
        if let Some(fichier) = &v.fichier {
            ranger(db, fichier, v.date.as_deref(), facture_id, &[facture_id])?;
        }
        // La réception sert à la garantie. Inconnue sur une facture : on prend sa date ; pour un achat à distance c'est une
        // estimation « à confirmer ».
        let commun = json!({"date_achat": v.date, "magasin_id": magasin, "numero_commande": commande, "moyen_paiement": v.moyen_paiement, "en_ligne": v.en_ligne, "occasion": v.occasion,
            "etat": "en service", "date_reception": v.date, "reception_a_confirmer": i64::from(v.en_ligne && v.date.is_some()), "commande_id": commande_id});
        let creer = |plus: Value| { let mut d = commun.clone(); d.as_object_mut().unwrap().extend(plus.as_object().unwrap().clone()); achats::enregistrer(db, &d, None) };
        let mut ids = vec![];
        if v.un_achat_par_ligne && !lignes.is_empty() {
            let somme: f64 = lignes.iter().map(|l| l.prix.unwrap_or(0.0)).sum();
            for l in &lignes {
                let nom = l.nom.trim();
                ids.push(creer(json!({"nom": if l.quantite > 1 { format!("{} × {nom}", l.quantite) } else { nom.into() }, "prix_ttc": l.prix,
                    "tva": v.tva.filter(|t| *t != 0.0 && somme > 0.0).map(|t| arrondi(t * l.prix.unwrap_or(0.0) / somme, 2)), "quantite": l.quantite.max(1),
                    "prix_unitaire": l.prix.map(|p| arrondi(p / l.quantite.max(1) as f64, 2)), "titre_facture": nom, "categorie_id": l.categorie_id.filter(|c| *c != 0).or(v.categorie_id)}))?);
            }
        } else {
            let nom = [v.nom_achat.trim(), lignes.first().map_or("", |l| l.nom.trim())].into_iter().find(|n| !n.is_empty()).map_or_else(|| tr!("Achat {0}", v.magasin).trim().to_string(), str::to_string);
            let prix = v.total.or_else(|| Some(lignes.iter().map(|l| l.prix.unwrap_or(0.0)).sum::<f64>()).filter(|x| *x != 0.0));
            let detail = |l: &&LigneSaisie| format!("- {} × {}{}", l.quantite, l.nom.trim(), l.prix.map_or(String::new(), |p| format!(" : {}", euro(p))));
            let notes = if lignes.len() > 1 { tr!("Articles de la facture :\n") + &lignes.iter().map(detail).collect::<Vec<_>>().join("\n") } else { String::new() };
            let categorie = v.categorie_id.filter(|c| *c != 0).or_else(|| lignes.iter().find_map(|l| l.categorie_id.filter(|c| *c != 0)));
            ids.push(creer(json!({"nom": nom, "prix_ttc": prix, "tva": v.tva, "categorie_id": categorie, "notes": notes}))?);
        }
        for a in &ids {
            lier(db, *a, facture_id)?;
        }
        let (mut colis_id, mut colis_cree) = (None, false);
        if v.suivre_colis && !colis::nettoyer_numero(&v.numero_suivi).is_empty() {
            let premier = db.lire("achats", ids[0])?.unwrap_or_default();
            (colis_id, colis_cree) = colis::suivre(db, &v.numero_suivi, debut(s(&premier, "nom"), 60), ids[0])?;
        }
        Ok(Resultat { facture_id, achat_ids: ids, colis_id, colis_cree })
    })
}
pub fn lier(db: &Base, achat: i64, facture: i64) -> R<()> {
    db.executer("INSERT OR IGNORE INTO achat_factures (achat_id, facture_id) VALUES (?, ?)", p![achat, facture]).map(|_| ())
}
/// Range le fichier d'une facture dans le dossier de son année ; il peut servir à plusieurs factures.
pub fn ranger(db: &Base, fichier: &Path, date: Option<&str>, numero: i64, factures: &[i64]) -> R<()> {
    let quand = date.filter(|d| !d.is_empty()).map_or_else(maintenant, str::to_string);
    let relatif = achats::copier_fichier(fichier, &format!("factures/{}", debut(&quand, 4)), &format!("{numero:05}"))?;
    factures.iter().try_for_each(|f| db.modifier("factures", *f, &json!({"fichier": relatif})))
}

/// Facture ajoutée depuis la fiche d'un achat, sans lecture automatique. Un fichier déjà enregistré n'est pas copié une
/// seconde fois : la facture existante est liée.
pub fn joindre_fichier(db: &Base, achat: i64, fichier: &Path) -> R<i64> {
    db.ensemble(|| {
        let e = empreinte(fichier)?;
        let ident = match db.valeur("SELECT id FROM factures WHERE empreinte = ?", p![e])?.as_i64() {
            Some(x) => x,
            None => {
                let a = db.lire("achats", achat)?.unwrap_or_default();
                let x = db.inserer("factures", &json!({"nom_original": chemins_nom(fichier), "empreinte": e, "magasin_id": a["magasin_id"], "date_facture": a["date_achat"],
                    "numero_commande": a["numero_commande"], "total_ttc": a["prix_ttc"], "cree_le": maintenant()}))?;
                ranger(db, fichier, Some(s(&a, "date_achat")), x, &[x])?;
                x
            }
        };
        lier(db, achat, ident)?;
        Ok(ident)
    })
}
fn chemins_nom(f: &Path) -> String {
    crate::chemins::nom(f)
}
/// Supprime la facture et son fichier ; les achats liés sont conservés. Un fichier qui contient aussi d'autres factures est
/// gardé tant qu'une d'elles existe.
pub fn supprimer_facture(db: &Base, facture: i64) -> R<()> {
    db.ensemble(|| {
        let Some(l) = db.lire("factures", facture)? else { return Ok(()) };
        let fichier = s(&l, "fichier");
        if !fichier.is_empty() && db.nombre("SELECT COUNT(*) FROM factures WHERE fichier = ? AND id != ?", p![fichier, facture])? == 0 {
            achats::effacer(fichier);
        }
        db.supprimer("factures", facture)
    })
}
pub fn lister(db: &Base) -> R<Vec<Value>> {
    db.tous("SELECT f.*, m.nom AS magasin, (SELECT GROUP_CONCAT(a.nom, ' · ') FROM achats a JOIN achat_factures af ON af.achat_id = a.id WHERE af.facture_id = f.id) AS achats, \
             (SELECT COUNT(*) FROM achat_factures af WHERE af.facture_id = f.id) AS nb_achats FROM factures f LEFT JOIN magasins m ON m.id = f.magasin_id \
             ORDER BY COALESCE(f.date_facture, '') DESC, f.id DESC", &[])
}
