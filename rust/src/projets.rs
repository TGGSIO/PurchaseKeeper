//! Projets (« Mon PC », « Ma Clio »…) : il n'y a plus de page pour eux, mais ceux d'une ancienne base restent rangés, se
//! retrouvent par « projet:Clio » dans la recherche, et un achat évident y est encore rattaché.

use crate::base::Base;
use crate::erreur::R;
use crate::json::*;
use crate::outils::sans_accents;
use crate::p;
use std::collections::BTreeSet;

/// « écran projet:Clio » -> (« écran », « Clio »).
pub fn extraire_filtre(recherche: &str) -> (String, Option<String>) {
    match re!(r#"(?i)\bprojet:("[^"]+"|\S+)"#).captures(recherche) {
        None => (recherche.into(), None),
        Some(m) => {
            let tout = m.get(0).unwrap();
            (format!("{}{}", &recherche[..tout.start()], &recherche[tout.end()..]).trim().into(), Some(m[1].trim_matches('"').into()))
        }
    }
}
/// Achats d'un projet dont le nom contient ce texte (« sans » : achats sans projet).
pub fn achats_correspondants(db: &Base, nom: &str) -> R<BTreeSet<i64>> {
    let cle = sans_accents(nom).trim().to_string();
    let ids = |l: Vec<Value>| l.iter().map(|x| i(x, "id")).collect();
    if ["sans", "aucun", "sans projet", "sans-projet"].contains(&cle.as_str()) {
        return db.tous("SELECT id FROM achats WHERE id NOT IN (SELECT achat_id FROM achat_projets)", &[]).map(ids);
    }
    let liens = db.tous("SELECT ap.achat_id AS id, p.nom FROM achat_projets ap JOIN projets p ON p.id = ap.projet_id", &[])?;
    Ok(ids(liens.into_iter().filter(|l| !cle.is_empty() && sans_accents(s(l, "nom")).contains(&cle)).collect()))
}
pub fn tous(db: &Base) -> R<Vec<Value>> {
    db.tous("SELECT * FROM projets WHERE archive = 0 ORDER BY nom COLLATE NOCASE", &[])
}
pub fn a_un_projet(db: &Base, achat: i64) -> R<bool> {
    Ok(db.nombre("SELECT COUNT(*) FROM achat_projets WHERE achat_id = ?", p![achat])? > 0)
}
fn mots(texte: &str) -> BTreeSet<String> {
    re!(r"[a-z0-9]{3,}").find_iter(&sans_accents(texte)).map(|m| m.as_str().to_string()).collect()
}
/// (projet, raison) si un SEUL projet en cours a un mot distinctif écrit dans la désignation de l'achat.
pub fn evident(projets: &[Value], titre: &str) -> Option<(i64, String)> {
    const VIDES: [&str; 18] = ["mon", "ma", "mes", "le", "la", "les", "de", "du", "des", "et", "pour", "projet", "maison", "noel", "cadeau", "cadeaux", "", ""];
    let titre = mots(titre);
    let mut candidats = projets.iter().filter_map(|p| {
        let cles = mots(&format!("{} {}", s(p, "nom"), s(p, "description")));
        let commun = cles.intersection(&titre).find(|m| !VIDES.contains(&m.as_str()))?.clone();
        Some((i(p, "id"), format!("« {commun} » est écrit dans la désignation")))
    });
    candidats.next().filter(|_| candidats.next().is_none())
}
pub fn rattacher(db: &Base, achat: i64, projet: i64) -> R<()> {
    db.ensemble(|| {
        if db.nombre("SELECT COUNT(*) FROM achat_projets WHERE achat_id = ? AND projet_id = ?", p![achat, projet])? > 0 {
            return Ok(());
        }
        db.inserer("achat_projets", &json!({"achat_id": achat, "projet_id": projet, "automatique": 1}))?;
        db.executer("DELETE FROM propositions_projet WHERE achat_id = ? AND projet_id = ?", p![achat, projet]).map(|_| ())
    })
}
pub fn detacher(db: &Base, achat: i64, projet: i64) -> R<()> {
    db.executer("DELETE FROM achat_projets WHERE achat_id = ? AND projet_id = ?", p![achat, projet]).map(|_| ())
}
pub fn proposer(db: &Base, achat: i64, projet: i64, raison: &str, origine: &str) -> R<()> {
    db.executer("INSERT OR REPLACE INTO propositions_projet (achat_id, projet_id, raison, origine) VALUES (?, ?, ?, ?)", p![achat, projet, raison, origine]).map(|_| ())
}
