//! « Je glisse une facture et l'appli fait tout toute seule. »
//!
//! Après lecture, des contrôles simples (sans IA) décident : tout est vert, l'appli crée elle-même l'achat, le magasin, les
//! articles et le colis (création notée, donc annulable) ; sinon rien n'est enregistré et la facture va dans la file « À
//! vérifier ».

use super::commandes::{self, nombres, Commun, Options};
use super::decoupage::Document;
use super::extraction::{annee_plausible, Extraction};
use super::lecture::Lecture;
use super::resume_commande::note_possibles;
use crate::base::{maintenant, Base};
use crate::erreur::R;
use crate::ia::controles::nombre_present;
use crate::json::*;
use crate::outils::*;
use crate::{achats, chemins, p, suggestions, tr};
use chrono::NaiveDate;
use std::path::{Path, PathBuf};

/// (clé, réussi ?, explication)
pub type Controle = (&'static str, bool, String);
#[derive(Clone, Debug, Default)]
pub struct Evaluation(pub Vec<Controle>);
impl Evaluation {
    pub fn vert(&self) -> bool {
        !self.0.is_empty() && self.0.iter().all(|c| c.1)
    }
    pub fn raisons(&self) -> Vec<(String, String)> {
        self.0.iter().filter(|c| !c.1).map(|c| (c.0.into(), c.2.clone())).collect()
    }
    pub fn raison(&self, cle: &str) -> Option<&str> {
        self.0.iter().find(|c| c.0 == cle && !c.1).map(|c| c.2.as_str())
    }
}
fn controle(cle: &'static str, bon: bool, sinon: impl FnOnce() -> String) -> Controle {
    (cle, bon, if bon { String::new() } else { sinon() })
}

/// Contrôles d'UN document d'un fichier. Total : articles + port − remise = total du document. Sans effet sur la base.
/// `sauf` : facture en cours de ré-analyse.
pub fn evaluer_document(db: &Base, lu: &Lecture, d: &mut Document, empreinte: &str, aujourd_hui: NaiveDate, sauf: Option<i64>) -> R<Evaluation> {
    let mut v = vec![];
    let e = &d.extraction;
    v.push(controle("lecture", lu.methode != "aucune" && d.texte.chars().filter(|c| c.is_alphanumeric()).count() >= 40,
        || if lu.avertissement.is_empty() { tr!("aucun texte lisible") } else { lu.avertissement.clone() }));
    let coordonnees = [&e.adresse, &e.telephone, &e.email, &e.site].iter().any(|x| !x.is_empty());
    v.push(controle("magasin", !e.magasin.trim().is_empty() && (e.magasin_connu || coordonnees),
        || if e.magasin.trim().is_empty() { tr!("magasin introuvable") } else { tr!("magasin « {0} » incertain", e.magasin) }));
    v.push(controle("date", e.date.is_some_and(|x| annee_plausible(x, aujourd_hui)),
        || e.date.map_or_else(|| tr!("date introuvable"), |x| tr!("date {0} peu plausible", x.format("%d/%m/%Y").to_string()))));
    if d.justificatif() {
        // Sans numéro de commande, impossible de regrouper les captures ni d'éviter un doublon.
        v.push(controle("commande", !e.numero_commande.is_empty(), || tr!("numéro de commande introuvable : glissez aussi la capture qui le montre")));
    }
    v.push(controle("articles", !d.articles.is_empty() && d.articles.iter().all(|a| a.prix.is_some()), || tr!("articles introuvables ou sans prix")));
    v.push(controle("nom", !d.articles.iter().any(|a| a.illisible && a.nom.trim().is_empty()), || tr!("nom d'article illisible sur la capture : à saisir (champ en orange)")));
    v.push(controle("total", d.coherent(), || if d.possibles.is_empty() { d.explication_total() } else { note_possibles(&d.possibles) }));
    // Une correction de montant UNIQUE n'empêche pas la création : l'achat garde le marqueur « à confirmer ».
    let absents = chiffres_absents(d);
    v.push(controle("chiffres", absents.is_empty(), || tr!("non retrouvés dans le texte, même relu en plus grand : ") + &absents.iter().map(|x| euro(*x)).collect::<Vec<_>>().join(", ")));
    let deja = !empreinte.is_empty() && sauf.is_none() && !db.valeur("SELECT id FROM factures WHERE empreinte = ?", p![empreinte])?.is_null();
    let raison = if deja { tr!("ce fichier a déjà été importé") } else { commandes::doublon(db, d, sauf)? };
    v.push(controle("doublon", raison.is_empty(), || raison));
    Ok(Evaluation(v))
}
/// Raisons quand rien n'a pu être découpé dans le fichier.
pub fn raisons_sans_document(lu: &Lecture) -> Vec<(String, String)> {
    let lecture = if lu.avertissement.is_empty() { tr!("aucun texte lisible") } else { lu.avertissement.clone() };
    [("lecture", lecture), ("magasin", tr!("magasin introuvable")), ("date", tr!("date introuvable")), ("articles", tr!("articles introuvables ou sans prix")),
        ("total", tr!("total introuvable"))].into_iter().map(|(a, b)| (a.into(), b)).collect()
}
/// Montants introuvables sur le document lu. Chaque montant retrouvé note dans `confirmations` comment il l'a été : lu tel
/// quel, quantité × prix unitaire, relecture agrandie.
pub fn chiffres_absents(d: &mut Document) -> Vec<f64> {
    let lignes: Vec<_> = d.articles.iter().filter(|a| a.prix.is_some_and(|p| p != 0.0)).cloned().collect();
    let montants = [d.total(), d.port, d.remise].into_iter().flatten().filter(|x| *x != 0.0).chain(lignes.iter().filter_map(|a| a.prix));
    let mut absents = vec![];
    for x in montants.collect::<Vec<_>>() {
        let comment = if d.corrections.iter().any(|c| arrondi(c.retenu, 2) == arrondi(x, 2)) {
            tr!("corrigé automatiquement, à confirmer")
        } else if nombre_present(x, &d.texte) {
            tr!("lu sur le document")
        } else if lignes.iter().any(|a| a.prix == Some(x) && a.quantite > 1 && nombre_present(a.prix_unitaire().unwrap_or(0.0), &d.texte)) {
            let a = lignes.iter().find(|a| a.prix == Some(x)).unwrap();
            tr!("{0} × {1} lus sur le document", a.quantite, euro(a.prix_unitaire()))
        } else if d.relectures.iter().any(|t| nombre_present(x, t)) {
            tr!("confirmé par la relecture agrandie")
        } else {
            absents.push(x);
            continue;
        };
        let cle = euro(x);
        d.confirmations.retain(|c| c.0 != cle);
        d.confirmations.push((cle, comment));
    }
    absents
}

/// Crée tout à partir des documents verts d'un fichier et note la création dans l'historique, pour pouvoir l'annuler.
pub fn creer_documents(db: &Base, chemin: &Path, documents: &mut [Document], nom_fichier: &str, ignores: usize, pieces: &[PathBuf]) -> R<Value> {
    db.ensemble(|| {
        let e: Extraction = documents[0].extraction.clone();
        let magasin_existait = !e.magasin.trim().is_empty() && db.id_magasin(&e.magasin, false)?.is_some();
        for a in documents.iter_mut().flat_map(|d| &mut d.articles) {
            if a.categorie_id.is_none_or(|c| c == 0) {
                a.categorie_id = db.id_categorie(suggestions::categorie_probable(&a.nom), false)?;
            }
        }
        let commun = Commun { magasin: e.magasin.clone(), adresse: e.adresse, telephone: e.telephone, email: e.email, site: e.site, moyen_paiement: e.moyen_paiement, en_ligne: e.en_ligne,
            numero_suivi: documents.iter().map(|d| d.extraction.numero_suivi.clone()).find(|x| !x.is_empty()).unwrap_or_default(), ..Default::default() };
        let nom = if nom_fichier.is_empty() { chemins::nom(chemin) } else { nom_fichier.to_string() };
        let r = commandes::enregistrer_documents(db, Some(chemin), documents, &commun, &Options { nom_original: &nom, pieces, ..Default::default() })?;
        let avoirs = documents.iter().filter(|d| d.avoir()).count();
        let total: f64 = documents.iter().map(|d| d.total().unwrap_or(0.0) * if d.avoir() { -1.0 } else { 1.0 }).sum();
        let mut resume = format!("{}, {}", e.magasin, euro(total));
        if documents.iter().any(Document::justificatif) {
            resume += &tr!(" (justificatif d'achat)");
        }
        if documents.len() > 1 {
            resume += &format!(" ({}{}, {})", pluriel((documents.len() - avoirs) as i64, "facture"), if avoirs > 0 { format!(", {}", pluriel(avoirs as i64, "avoir")) } else { String::new() },
                pluriel(r.achat_ids.len() as i64, "article"));
        }
        if ignores > 0 {
            resume += &format!(" — {}", pluriel_m(ignores as i64, "doublon ignoré", "doublons ignorés"));
        }
        let ident = db.inserer("creations_auto", &json!({"date": maintenant(), "fichier": nom, "facture_id": r.facture_ids.first(), "achats": json!(r.achat_ids).to_string(),
            "colis_id": r.colis_id.filter(|_| r.colis_cree), "magasin_id": r.magasin_id, "magasin_cree": i64::from(!magasin_existait), "resume": resume, "statut": "créé",
            "factures": json!(r.facture_ids).to_string(), "commandes": json!(r.commandes_creees).to_string(), "retours": Value::Object(r.retours).to_string()}))?;
        Ok(json!({"id": ident, "resume": resume, "achat_ids": r.achat_ids, "facture_id": r.facture_ids.first(), "facture_ids": r.facture_ids, "colis_id": r.colis_id,
            "commande_ids": r.commande_ids, "avoirs_non_rattaches": r.avoirs_non_rattaches}))
    })
}
fn lire_json(v: &Value, k: &str) -> Value {
    serde_json::from_str(s(v, k)).unwrap_or(Value::Null)
}
/// Création automatique encore active qui a produit cet achat (pour « Annuler » depuis sa fiche).
pub fn creation_de_l_achat(db: &Base, achat: i64) -> R<Option<Value>> {
    Ok(db.tous("SELECT * FROM creations_auto WHERE statut = 'créé' ORDER BY id DESC", &[])?.into_iter().find(|c| nombres(&lire_json(c, "achats")).contains(&achat)))
}
/// Défait une création automatique : achats, facture (et son fichier), colis, magasin s'il avait été créé pour l'occasion
/// et ne sert plus. La ligne d'historique est gardée, marquée « annulé ».
pub fn annuler(db: &Base, creation: i64) -> R<bool> {
    db.ensemble(|| {
        let Some(c) = db.lire("creations_auto", creation)?.filter(|c| s(c, "statut") == "créé") else { return Ok(false) };
        if b(&c, "colis_id") {
            db.supprimer("colis", i(&c, "colis_id"))?;
        }
        let mut factures = nombres(&lire_json(&c, "factures"));
        if factures.is_empty() {
            factures.extend(io(&c, "facture_id"));
        }
        commandes::annuler_resultat(db, &factures, &nombres(&lire_json(&c, "achats")), &nombres(&lire_json(&c, "commandes")), lire_json(&c, "retours").as_object().unwrap_or(&Map::new()))?;
        if let Some(m) = io(&c, "magasin_id").filter(|_| b(&c, "magasin_cree")) {
            if db.nombre("SELECT (SELECT COUNT(*) FROM achats WHERE magasin_id = ?) + (SELECT COUNT(*) FROM factures WHERE magasin_id = ?)", p![m, m])? == 0 {
                db.supprimer("magasins", m)?;
            }
        }
        db.modifier("creations_auto", creation, &json!({"statut": "annulé", "annule_le": maintenant()}))?;
        Ok(true)
    })
}

// ── File « À vérifier » ──

/// Garde une copie du fichier et ce qui a été lu, pour vérifier plus tard (même après redémarrage).
pub fn mettre_en_attente(db: &Base, chemin: &Path, lu: &Lecture, empreinte: &str, raisons: &[(String, String)], nom_original: &str, joints: &[PathBuf]) -> R<i64> {
    db.ensemble(|| {
        let raisons = json!(raisons).to_string();
        if let Some(x) = db.valeur("SELECT id FROM factures_attente WHERE empreinte = ?", p![empreinte])?.as_i64() {
            db.modifier("factures_attente", x, &json!({"raisons": raisons}))?;
            return Ok(x);
        }
        let copier = |c: &Path| achats::copier_fichier(c, chemins::ATTENTE, "attente");
        let relatif = copier(chemin)?;
        let copies = joints.iter().map(|j| copier(j)).collect::<R<Vec<_>>>()?;
        db.inserer("factures_attente", &json!({"fichiers_joints": if copies.is_empty() { Value::Null } else { json!(copies).to_string().into() }, "fichier": relatif,
            "nom_original": if nom_original.is_empty() { chemins::nom(chemin) } else { nom_original.into() }, "empreinte": empreinte, "texte": lu.texte, "methode": lu.methode, "pages": lu.pages,
            "avertissement": lu.avertissement, "raisons": raisons, "ajoute_le": maintenant()}))
    })
}
pub fn en_attente(db: &Base) -> R<Vec<Value>> {
    db.tous("SELECT * FROM factures_attente ORDER BY id", &[])
}
pub fn nombre_en_attente(db: &Base) -> R<i64> {
    db.nombre("SELECT COUNT(*) FROM factures_attente", &[])
}
/// Ce qui avait été lu d'une facture en attente, sans refaire la lecture de la photo.
pub fn relire_attente(a: &Value) -> Lecture {
    Lecture { texte: s(a, "texte").into(), methode: if s(a, "methode").is_empty() { "aucune".into() } else { s(a, "methode").into() }, pages: i(a, "pages").max(1) as usize, avertissement: s(a, "avertissement").into() }
}
pub fn raisons_attente(a: &Value) -> Vec<(String, String)> {
    serde_json::from_str(s(a, "raisons")).unwrap_or_default()
}
/// Autres captures d'une même commande gardées avec une facture en attente.
pub fn joints_attente(a: &Value) -> Vec<PathBuf> {
    serde_json::from_str::<Vec<String>>(s(a, "fichiers_joints")).unwrap_or_default().iter().filter_map(|r| chemins::absolu(r)).collect()
}
pub fn retirer_attente(db: &Base, ident: i64) -> R<()> {
    db.ensemble(|| {
        let Some(a) = db.lire("factures_attente", ident)? else { return Ok(()) };
        achats::effacer(s(&a, "fichier"));
        serde_json::from_str::<Vec<String>>(s(&a, "fichiers_joints")).unwrap_or_default().iter().for_each(|r| achats::effacer(r));
        db.supprimer("factures_attente", ident)
    })
}
/// Réglage « Mode automatique » des Paramètres (activé par défaut).
pub fn mode_automatique(db: &Base) -> bool {
    db.param_oui("factures_auto", true)
}
