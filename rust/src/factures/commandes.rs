//! Commandes : plusieurs factures (et avoirs) et leurs articles, regroupés sous un même numéro de commande.
//!
//! Le port et la remise sont répartis sur les articles au prorata de leur prix (`part_frais`) : la somme des achats est
//! toujours égale à ce qui a été payé. Une ré-analyse réutilise les anciens achats (photos, documents, SAV restent
//! attachés) et peut tout remettre comme avant.

use super::decoupage::{correspondance, repartir, signature, Article, Document};
use super::enregistrement::{self, lier, ranger};
use crate::base::{maintenant, Base};
use crate::erreur::{Erreur, R};
use crate::json::*;
use crate::outils::*;
use crate::{achats, colis, p, tr};
use std::collections::HashMap;
use std::path::{Path, PathBuf};

/// Champs d'un achat qui viennent de la facture : les seuls réécrits quand on ré-analyse un ancien achat.
const CHAMPS_FACTURE: [&str; 13] = ["nom", "titre_facture", "quantite", "prix_unitaire", "prix_ttc", "part_frais", "tva", "date_achat", "date_reception",
    "reception_a_confirmer", "commande_id", "numero_commande", "magasin_id"];
const CHAMPS_RETOUR: [&str; 4] = ["retour_statut", "retour_montant", "retour_date_remboursement", "notes"];

/// Ce qui est commun à tous les documents du fichier (vérifié sur l'écran de découpage).
#[derive(Clone, Debug, serde::Serialize, serde::Deserialize)]
#[serde(default)]
pub struct Commun {
    pub magasin: String,
    pub adresse: String,
    pub telephone: String,
    pub email: String,
    pub site: String,
    pub moyen_paiement: String,
    pub en_ligne: bool,
    pub occasion: bool,
    pub numero_suivi: String,
    pub suivre_colis: bool,
}
impl Default for Commun {
    fn default() -> Self {
        let v = String::new;
        Self { magasin: v(), adresse: v(), telephone: v(), email: v(), site: v(), moyen_paiement: v(), en_ligne: false, occasion: false, numero_suivi: v(), suivre_colis: true }
    }
}

#[derive(Clone, Debug, Default)]
pub struct Resultat {
    pub facture_ids: Vec<i64>,
    /// achats créés
    pub achat_ids: Vec<i64>,
    /// anciens achats réécrits (ré-analyse)
    pub achats_reutilises: Vec<i64>,
    pub commandes_creees: Vec<i64>,
    pub commande_ids: Vec<i64>,
    /// achat -> valeurs d'avant l'avoir
    pub retours: Map<String, Value>,
    pub avoirs_non_rattaches: Vec<String>,
    pub magasin_id: Option<i64>,
    pub colis_id: Option<i64>,
    /// faux : ce colis était déjà suivi avant (il survit à une annulation)
    pub colis_cree: bool,
}
impl Resultat {
    pub fn tous_les_achats(&self) -> Vec<i64> {
        [&self.achats_reutilises[..], &self.achat_ids[..]].concat()
    }
}

// ── Doublons ──

/// Explication si ce document est déjà dans la base (même numéro, ou mêmes articles et total), sinon rien.
/// `sauf` : la facture qu'on est en train de ré-analyser.
pub fn doublon(db: &Base, d: &Document, sauf: Option<i64>) -> R<String> {
    let chercher = |condition: &str, params: &[Value]| {
        let mut v = params.to_vec();
        v.push(sauf.unwrap_or(-1).into());
        db.un(&format!("SELECT f.id, f.numero_facture, f.cree_le FROM factures f WHERE {condition} AND f.id != ?"), &v)
    };
    let quand = |l: &Value| date_fr_t(debut(s(l, "cree_le"), 10));
    let nom = if d.avoir() { tr!("L'avoir") } else { tr!("La facture") };
    if d.justificatif() {
        // Résumé de commande (sans numéro de facture) : anti-doublon par le numéro de commande.
        let numero = &d.extraction.numero_commande;
        let l = if numero.is_empty() { None } else { chercher("f.numero_commande = ? COLLATE NOCASE", p![numero])? };
        return Ok(l.map_or(String::new(), |l| tr!("La commande {0} est déjà importée (le {1})", numero, quand(&l))));
    }
    if !d.numero().is_empty() {
        if let Some(l) = chercher("f.numero_facture = ? COLLATE NOCASE AND COALESCE(f.nature, 'facture') = ?", p![d.numero(), d.nature])? {
            return Ok(tr!("{0} {1} est déjà importée (le {2})", nom, d.numero(), quand(&l)));
        }
    }
    Ok(match chercher("f.signature = ?", p![signature(d)])? {
        // deux numéros différents : deux factures différentes
        Some(l) if d.numero().is_empty() || s(&l, "numero_facture").is_empty() || d.numero().to_uppercase() == s(&l, "numero_facture").to_uppercase() =>
            tr!("{0} {1} a les mêmes articles et le même total qu'une facture déjà importée le {2}", nom, d.numero(), quand(&l)).replace("  ", " "),
        _ => String::new(),
    })
}

// ── Commandes ──

/// (identifiant, créée ?) : la commande existante de ce magasin et de ce numéro, sinon une nouvelle.
pub fn commande_pour(db: &Base, magasin: Option<i64>, numero: &str, date: Option<&str>) -> R<(i64, bool)> {
    let numero = numero.trim();
    if !numero.is_empty() {
        let existante = db.un("SELECT id, date_commande FROM commandes WHERE numero = ? COLLATE NOCASE AND (magasin_id IS ? OR magasin_id IS NULL OR ? IS NULL) ORDER BY id LIMIT 1",
            p![numero, magasin, magasin])?;
        if let Some(c) = existante {
            if let Some(d) = date.filter(|d| !d.is_empty() && s(&c, "date_commande").is_empty()) {
                db.modifier("commandes", i(&c, "id"), &json!({"date_commande": d}))?;
            }
            return Ok((i(&c, "id"), false));
        }
    }
    Ok((db.inserer("commandes", &json!({"magasin_id": magasin, "numero": numero, "date_commande": date, "cree_le": maintenant()}))?, true))
}
fn supprimer_si_vide(db: &Base, commande: i64) -> R<()> {
    if db.nombre("SELECT (SELECT COUNT(*) FROM achats WHERE commande_id = ?) + (SELECT COUNT(*) FROM factures WHERE commande_id = ?)", p![commande, commande])? == 0 {
        db.supprimer("commandes", commande)?;
    }
    Ok(())
}

// ── Enregistrement ──

/// Ce qui ne sert qu'à certains enregistrements (ré-analyse, captures en plus).
#[derive(Default)]
pub struct Options<'a> {
    pub nom_original: &'a str,
    /// ré-analyse : le fichier déjà rangé est gardé, l'ancienne facture devient la première
    pub reanalyse: Option<(i64, Value)>,
    /// (document, article) -> ancien achat à réécrire plutôt que d'en créer un nouveau
    pub paires: HashMap<(usize, usize), i64>,
    /// autres captures d'une même commande, gardées et liées aux achats créés
    pub pieces: &'a [PathBuf],
}

fn donnees_achat(d: &Document, a: &Article, part: f64, tva: Option<f64>, commande: Option<i64>, magasin: Option<i64>) -> Value {
    json!({
        "nom": if a.quantite > 1 { format!("{} × {}", a.quantite, a.nom) } else { a.nom.clone() }, "titre_facture": a.nom, "quantite": a.quantite,
        "prix_unitaire": a.prix_unitaire(), "prix_ttc": a.prix.map(|p| arrondi(p + part, 2)), "part_frais": Some(part).filter(|p| *p != 0.0), "tva": tva,
        "date_achat": a.date_achat, "date_reception": a.date_reception, "reception_a_confirmer": i64::from(a.reception_a_confirmer), "commande_id": commande,
        "numero_commande": d.extraction.numero_commande.trim(), "magasin_id": magasin, "categorie_id": a.categorie_id,
        // Montant corrigé automatiquement (capture mal lue) : marqué « à confirmer » sur la fiche.
        "montants_a_confirmer": ou_nul(&d.note_corrections())})
}
fn plus(mut a: Value, b: Value) -> Value {
    if let (Some(a), Value::Object(b)) = (a.as_object_mut(), b) {
        a.extend(b);
    }
    a
}

/// Enregistre les documents VALIDÉS d'un fichier (les doublons sont déjà écartés).
pub fn enregistrer_documents(db: &Base, chemin: Option<&Path>, documents: &[Document], commun: &Commun, o: &Options) -> R<Resultat> {
    db.ensemble(|| {
        let mut r = Resultat::default();
        if !commun.magasin.trim().is_empty() {
            r.magasin_id = db.completer_magasin(&commun.magasin, &[("adresse", &commun.adresse), ("telephone", &commun.telephone), ("email", &commun.email), ("site", &commun.site)])?;
        }
        let empreinte = chemin.map(enregistrement::empreinte).transpose()?;
        let mut commandes: HashMap<String, i64> = HashMap::new();
        let mut crees_ici: Vec<(i64, String)> = vec![]; // (achat, désignation) : pour rattacher les avoirs du fichier
        let ordre = documents.iter().enumerate().filter(|d| !d.1.avoir()).chain(documents.iter().enumerate().filter(|d| d.1.avoir()));
        for (rang, d) in ordre {
            let e = &d.extraction;
            let numero = e.numero_commande.trim();
            let mut commande = None;
            if !numero.is_empty() || d.articles.len() > 1 || documents.len() > 1 {
                let cle = if numero.is_empty() { format!("#{rang}") } else { numero.to_uppercase() };
                if !commandes.contains_key(&cle) {
                    let (ident, cree) = commande_pour(db, r.magasin_id, numero, d.date_commande.or(e.date).map(iso).as_deref())?;
                    commandes.insert(cle.clone(), ident);
                    if cree {
                        r.commandes_creees.push(ident);
                    }
                    r.commande_ids.push(ident);
                }
                commande = Some(commandes[&cle]);
            }
            let pages = if d.pages.len() == 1 { d.pages[0].to_string() } else { format!("{}-{}", d.pages.first().unwrap_or(&1), d.pages.last().unwrap_or(&1)) };
            let nom = if o.nom_original.is_empty() { chemin.map(achats::nom_d_origine) } else { Some(o.nom_original.to_string()) };
            let valeurs = json!({"nom_original": nom, "magasin_id": r.magasin_id, "date_facture": e.date.map(iso), "numero_facture": e.numero_facture.trim(), "numero_commande": numero,
                "total_ttc": e.total, "tva": e.tva, "moyen_paiement": commun.moyen_paiement, "numero_suivi": colis::nettoyer_numero(&commun.numero_suivi), "texte": d.texte,
                "commande_id": commande, "nature": d.nature, "frais_port": d.port, "remise": d.remise, "pages": pages, "signature": signature(d)});
            let facture = match &o.reanalyse {
                Some((existante, _)) if r.facture_ids.is_empty() => {
                    db.modifier("factures", *existante, &valeurs)?;
                    *existante
                }
                autre => db.inserer("factures", &plus(valeurs, json!({"empreinte": empreinte, "cree_le": maintenant(), "fichier": autre.as_ref().map(|x| x.1.clone())})))?,
            };
            r.facture_ids.push(facture);
            if d.avoir() {
                appliquer_avoir(db, d, facture, commande, &crees_ici, &mut r)?;
                continue;
            }
            // facture ou justificatif d'achat : un achat par article
            let somme: f64 = d.articles.iter().map(|a| a.prix.unwrap_or(0.0)).sum();
            for (j, (a, part)) in d.articles.iter().zip(repartir(&d.articles, d.port, d.remise)).enumerate() {
                let tva = e.tva.filter(|t| *t != 0.0 && somme > 0.0).map(|t| arrondi(t * a.prix.unwrap_or(0.0) / somme, 2));
                let donnees = donnees_achat(d, a, part, tva, commande, r.magasin_id);
                let achat = if let Some(ancien) = o.paires.get(&(rang, j)) {
                    let garde: Map<String, Value> = CHAMPS_FACTURE.iter().map(|c| (c.to_string(), donnees[c].clone())).collect();
                    achats::enregistrer(db, &Value::Object(garde), Some(*ancien))?;
                    r.achats_reutilises.push(*ancien);
                    *ancien
                } else {
                    let ident = achats::enregistrer(db, &plus(donnees, json!({"moyen_paiement": commun.moyen_paiement, "en_ligne": commun.en_ligne, "occasion": commun.occasion, "etat": "en service"})), None)?;
                    r.achat_ids.push(ident);
                    ident
                };
                crees_ici.push((achat, a.nom.clone()));
                lier(db, achat, facture)?;
            }
        }
        let Some(premier) = documents.first() else { return Ok(r) };
        if let Some(c) = chemin.filter(|_| !r.facture_ids.is_empty()) {
            ranger(db, c, premier.extraction.date.map(iso).as_deref(), r.facture_ids[0], &r.facture_ids)?; // un seul fichier, partagé par ses factures
        }
        for piece in o.pieces {
            joindre(db, piece, premier, &mut r)?;
        }
        if commun.suivre_colis && !colis::nettoyer_numero(&commun.numero_suivi).is_empty() {
            if let Some(achat) = r.tous_les_achats().first() {
                let a = db.lire("achats", *achat)?.unwrap_or_default();
                (r.colis_id, r.colis_cree) = colis::suivre(db, &commun.numero_suivi, debut(s(&a, "nom"), 60), *achat)?;
            }
        }
        Ok(r)
    })
}
/// Une capture de plus d'une commande déjà enregistrée : copiée et liée à tous les achats de la commande, comme un
/// justificatif sans montant (il ne compte pas dans le total).
fn joindre(db: &Base, piece: &Path, d: &Document, r: &mut Resultat) -> R<()> {
    let date = d.extraction.date.map(iso);
    let ident = db.inserer("factures", &json!({"nom_original": achats::nom_d_origine(piece), "empreinte": enregistrement::empreinte(piece)?, "magasin_id": r.magasin_id, "date_facture": date,
        "numero_commande": d.extraction.numero_commande, "commande_id": r.commande_ids.first(), "nature": "justificatif", "cree_le": maintenant()}))?;
    ranger(db, piece, date.as_deref(), ident, &[ident])?;
    r.tous_les_achats().iter().try_for_each(|a| lier(db, *a, ident))?;
    r.facture_ids.push(ident);
    Ok(())
}
/// Capture glissée plus tard pour une commande déjà importée : gardée comme pièce jointe, elle complète ce qui manquait
/// (paiement, date de livraison). Rien si la commande n'existe pas encore.
pub fn completer_commande(db: &Base, d: &Document, piece: &Path) -> R<Option<String>> {
    db.ensemble(|| {
        let numero = &d.extraction.numero_commande;
        let commande = if numero.is_empty() { None } else { db.un("SELECT * FROM commandes WHERE numero = ? COLLATE NOCASE ORDER BY id LIMIT 1", p![numero])? };
        let Some(c) = commande else { return Ok(None) };
        let lignes = db.tous("SELECT * FROM achats WHERE commande_id = ?", p![i(&c, "id")])?;
        let mut r = Resultat { magasin_id: io(&c, "magasin_id"), commande_ids: vec![i(&c, "id")], achats_reutilises: lignes.iter().map(|a| i(a, "id")).collect(), ..Default::default() };
        joindre(db, piece, d, &mut r)?;
        let mut faits = std::collections::BTreeSet::new();
        for a in &lignes {
            let mut maj = Map::new();
            if s(a, "moyen_paiement").trim().is_empty() && !d.extraction.moyen_paiement.is_empty() {
                maj.insert("moyen_paiement".into(), d.extraction.moyen_paiement.clone().into());
                faits.insert(tr!("moyen de paiement"));
            }
            if let Some(l) = d.date_livraison.filter(|_| b(a, "reception_a_confirmer")) {
                maj.insert("date_reception".into(), iso(l).into());
                maj.insert("reception_a_confirmer".into(), 0.into());
                faits.insert(tr!("date de livraison"));
            }
            if !maj.is_empty() {
                maj.insert("modifie_le".into(), maintenant().into());
                db.modifier("achats", i(a, "id"), &Value::Object(maj))?;
            }
        }
        let mut texte = tr!("capture ajoutée à la commande {0}", numero);
        if !faits.is_empty() {
            texte += &tr!(" ({0} complété{1})", faits.iter().cloned().collect::<Vec<_>>().join(", "), if faits.len() > 1 { "s" } else { "" });
        }
        Ok(Some(texte))
    })
}
fn designation(a: &Value) -> String {
    [s(a, "titre_facture"), s(a, "nom")].into_iter().find(|t| !t.is_empty()).unwrap_or("").into()
}
/// Un avoir rembourse des articles : on les retrouve (même commande, ou ce fichier) et on note le retour.
fn appliquer_avoir(db: &Base, d: &Document, facture: i64, commande: Option<i64>, crees_ici: &[(i64, String)], r: &mut Resultat) -> R<()> {
    let mut candidats = crees_ici.to_vec();
    if let Some(c) = commande {
        for a in db.tous("SELECT id, nom, titre_facture FROM achats WHERE commande_id = ?", p![c])? {
            if !crees_ici.iter().any(|x| x.0 == i(&a, "id")) {
                candidats.push((i(&a, "id"), designation(&a)));
            }
        }
    }
    for article in &d.articles {
        let Some(cible) = correspondance(&article.nom, &candidats) else {
            r.avoirs_non_rattaches.push(article.nom.clone());
            continue;
        };
        let achat = db.lire("achats", cible)?.unwrap_or_default();
        r.retours.entry(cible.to_string()).or_insert_with(|| Value::Object(CHAMPS_RETOUR.iter().map(|c| (c.to_string(), achat[c].clone())).collect()));
        let mut maj = json!({"retour_montant": arrondi(n(&achat, "retour_montant") + article.prix.unwrap_or(0.0), 2), "retour_date_remboursement": d.extraction.date.map(iso), "modifie_le": maintenant()});
        if article.quantite >= i(&achat, "quantite").max(1) {
            maj["retour_statut"] = "rembourse".into();
        } else {
            maj["notes"] = format!("{}{}", s(&achat, "notes"), tr!("\nRemboursement partiel : {0} sur {1} ({2}, avoir {3}).", article.quantite, i(&achat, "quantite"), euro(article.prix), d.numero())).trim().into();
        }
        db.modifier("achats", cible, &maj)?; // champs du retour : hors formulaire
        lier(db, cible, facture)?;
    }
    Ok(())
}
/// Défait un enregistrement : achats créés, avoirs appliqués, factures, commandes créées pour l'occasion.
pub fn annuler_resultat(db: &Base, factures: &[i64], achats_crees: &[i64], commandes: &[i64], retours: &Map<String, Value>) -> R<()> {
    for a in achats_crees {
        if db.lire("achats", *a)?.is_some() {
            achats::supprimer(db, *a)?;
        }
    }
    for (a, valeurs) in retours {
        db.modifier("achats", a.parse().unwrap_or(-1), valeurs)?;
    }
    factures.iter().try_for_each(|f| enregistrement::supprimer_facture(db, *f))?;
    commandes.iter().try_for_each(|c| supprimer_si_vide(db, *c))
}

// ── Ré-analyse d'une facture déjà importée ──

/// Remplace le découpage d'une facture déjà importée. Renvoie l'identifiant de la ré-analyse (pour annuler).
///
/// Les anciens achats de cette facture sont réutilisés en priorité (même nom, sinon dans l'ordre des prix). Un ancien achat
/// en trop est supprimé s'il n'a rien d'attaché, sinon il est gardé tel quel.
pub fn reanalyser(db: &Base, facture: i64, achat: Option<i64>, documents: &[Document], commun: &Commun) -> R<i64> {
    db.ensemble(|| {
        let Some(f) = db.lire("factures", facture)? else { return Err(Erreur::autre("facture introuvable")) };
        let anciens = db.tous("SELECT a.* FROM achats a JOIN achat_factures af ON af.achat_id = a.id WHERE af.facture_id = ? ORDER BY a.prix_ttc DESC, a.id", p![facture])?;
        let liens: Vec<Value> = db.tous("SELECT achat_id, facture_id FROM achat_factures WHERE facture_id = ?", p![facture])?.iter().map(|l| json!([l["achat_id"], l["facture_id"]])).collect();
        let avant = json!({"facture": f, "achats": anciens.iter().map(|a| (i(a, "id").to_string(), a.clone())).collect::<Map<_, _>>(), "liens": liens});

        // D'abord par le nom ; ce qui reste est apparié dans l'ordre des prix (le plus cher avec le plus cher).
        let mut restants: Vec<(i64, String)> = anciens.iter().map(|a| (i(a, "id"), designation(a))).collect();
        let articles: Vec<((usize, usize), &Article)> = documents.iter().enumerate().filter(|d| !d.1.avoir()).flat_map(|(i, d)| d.articles.iter().enumerate().map(move |(j, a)| ((i, j), a))).collect();
        let mut paires = HashMap::new();
        for (cle, a) in &articles {
            if let Some(ident) = correspondance(&a.nom, &restants) {
                restants.retain(|x| x.0 != ident);
                paires.insert(*cle, ident);
            }
        }
        let mut seuls: Vec<_> = articles.iter().filter(|a| !paires.contains_key(&a.0)).collect();
        seuls.sort_by(|a, b| b.1.prix.unwrap_or(0.0).total_cmp(&a.1.prix.unwrap_or(0.0)));
        let nombre = seuls.len().min(restants.len());
        for (x, (ident, _)) in seuls.into_iter().zip(restants.drain(..nombre)) {
            paires.insert(x.0, ident);
        }
        let reutilises: Vec<i64> = articles.iter().filter_map(|a| paires.get(&a.0).copied()).collect();

        db.executer("DELETE FROM achat_factures WHERE facture_id = ?", p![facture])?;
        let r = enregistrer_documents(db, None, documents, commun, &Options { nom_original: s(&f, "nom_original"), reanalyse: Some((facture, f["fichier"].clone())), paires, pieces: &[] })?;
        let (mut supprimes, mut gardes) = (vec![], vec![]);
        for (ident, _) in restants {
            let attaches = db.nombre("SELECT (SELECT COUNT(*) FROM photos WHERE achat_id = ?) + (SELECT COUNT(*) FROM documents WHERE achat_id = ?) + \
                (SELECT COUNT(*) FROM sav_dossiers WHERE achat_id = ?) + (SELECT COUNT(*) FROM colis WHERE achat_id = ?)", p![ident, ident, ident, ident])?;
            if attaches > 0 {
                gardes.push(ident);
                lier(db, ident, facture)?;
            } else {
                achats::supprimer(db, ident)?;
                supprimes.push(ident);
            }
        }
        let apres = json!({"factures_creees": r.facture_ids.iter().filter(|f| **f != facture).collect::<Vec<_>>(), "achats_crees": r.achat_ids, "achats_reutilises": reutilises,
            "achats_supprimes": supprimes, "achats_gardes": gardes, "commandes_creees": r.commandes_creees, "retours": r.retours});
        db.inserer("reanalyses", &json!({"date": maintenant(), "facture_id": facture, "achat_id": achat, "avant": avant.to_string(), "apres": apres.to_string(), "statut": "fait"}))
    })
}
fn lire_json(t: &str) -> Value {
    serde_json::from_str(t).unwrap_or(Value::Null)
}
pub fn nombres(v: &Value) -> Vec<i64> {
    v.as_array().map_or(vec![], |l| l.iter().filter_map(Value::as_i64).collect())
}
/// Dernière ré-analyse encore annulable qui concerne cet achat (lancée depuis lui, ou qui l'a créé).
pub fn reanalyse_active(db: &Base, achat: i64) -> R<Option<i64>> {
    Ok(db.tous("SELECT id, achat_id, apres FROM reanalyses WHERE statut = 'fait' ORDER BY id DESC", &[])?.iter().find(|r| {
        let apres = lire_json(s(r, "apres"));
        io(r, "achat_id") == Some(achat) || nombres(&apres["achats_crees"]).contains(&achat) || nombres(&apres["achats_reutilises"]).contains(&achat)
    }).map(|r| i(r, "id")))
}
/// Remet la facture et ses achats exactement comme avant la ré-analyse.
pub fn annuler_reanalyse(db: &Base, ident: i64) -> R<bool> {
    db.ensemble(|| {
        let Some(r) = db.lire("reanalyses", ident)?.filter(|r| s(r, "statut") == "fait") else { return Ok(false) };
        let (avant, apres, facture) = (lire_json(s(&r, "avant")), lire_json(s(&r, "apres")), i(&r, "facture_id"));
        annuler_resultat(db, &nombres(&apres["factures_creees"]), &nombres(&apres["achats_crees"]), &[], apres["retours"].as_object().unwrap_or(&Map::new()))?;
        let colonnes: Vec<String> = db.tous("PRAGMA table_info(achats)", &[])?.iter().map(|c| s(c, "name").to_string()).collect();
        for (a, ligne) in avant["achats"].as_object().unwrap_or(&Map::new()) {
            let a: i64 = a.parse().unwrap_or(-1);
            let mut valeurs: Map<String, Value> = ligne.as_object().unwrap_or(&Map::new()).iter().filter(|(c, _)| colonnes.contains(c) && *c != "id").map(|(c, v)| (c.clone(), v.clone())).collect();
            if db.lire("achats", a)?.is_some() {
                db.modifier("achats", a, &Value::Object(valeurs))?;
            } else {
                valeurs.insert("id".into(), a.into());
                db.inserer("achats", &Value::Object(valeurs))?;
            }
        }
        let mut f = avant["facture"].clone();
        f.as_object_mut().map(|f| f.shift_remove("id"));
        db.modifier("factures", facture, &f)?;
        db.executer("DELETE FROM achat_factures WHERE facture_id = ?", p![facture])?;
        for l in liste(&avant, "liens") {
            lier(db, l[0].as_i64().unwrap_or(-1), l[1].as_i64().unwrap_or(-1))?;
        }
        nombres(&apres["commandes_creees"]).iter().try_for_each(|c| supprimer_si_vide(db, *c))?;
        db.modifier("reanalyses", ident, &json!({"statut": "annulé", "annule_le": maintenant()}))?;
        Ok(true)
    })
}

/// La commande d'un achat, avec ses factures, avoirs et articles, et le total payé (factures − avoirs).
pub fn de_l_achat(db: &Base, achat: i64) -> R<Option<Value>> {
    let Some(ident) = db.lire("achats", achat)?.and_then(|a| io(&a, "commande_id")) else { return Ok(None) };
    let Some(c) = db.un("SELECT c.*, m.nom AS magasin FROM commandes c LEFT JOIN magasins m ON m.id = c.magasin_id WHERE c.id = ?", p![ident])? else { return Ok(None) };
    let factures = db.tous("SELECT * FROM factures WHERE commande_id = ? ORDER BY COALESCE(date_facture, ''), id", p![ident])?;
    let articles = db.tous("SELECT * FROM achats WHERE commande_id = ? ORDER BY COALESCE(date_reception, ''), id", p![ident])?;
    let somme = |champ: &str| arrondi(factures.iter().filter(|f| s(f, "nature") != "avoir").map(|f| n(f, champ)).sum(), 2);
    let total = arrondi(factures.iter().map(|f| n(f, "total_ttc") * if s(f, "nature") == "avoir" { -1.0 } else { 1.0 }).sum(), 2);
    Ok(Some(json!({"commande": c, "total": total, "port": somme("frais_port"), "remise": somme("remise"), "factures": factures, "articles": articles})))
}
