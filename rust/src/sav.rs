//! Dossiers SAV et fiche « Si ça tombe en panne ».

use crate::base::{maintenant, Base};
use crate::erreur::{Erreur, R};
use crate::i18n::donnee;
use crate::json::*;
use crate::outils::*;
use crate::regles::Garantie;
use crate::{achats, chemins, p, tr};
use chrono::NaiveDate;
use std::path::Path;

pub const STATUTS: [&str; 6] = ["ouvert", "envoyé", "en réparation", "remplacé", "remboursé", "clos"];

fn noter(db: &Base, dossier: i64, texte: &str) -> R<()> {
    db.inserer("sav_historique", &json!({"dossier_id": dossier, "date": maintenant(), "texte": texte})).map(|_| ())
}
pub fn creer(db: &Base, achat: i64, date_panne: Option<&str>, description: &str) -> R<i64> {
    db.ensemble(|| {
        let x = db.inserer("sav_dossiers", &json!({"achat_id": achat, "date_panne": date_panne, "description": description.trim(), "statut": "ouvert", "cree_le": maintenant()}))?;
        noter(db, x, &tr!("Dossier ouvert"))?;
        Ok(x)
    })
}
/// Met à jour le dossier ; un changement de statut est noté dans l'historique.
pub fn modifier(db: &Base, dossier: i64, donnees: &Value) -> R<()> {
    db.ensemble(|| {
        let Some(avant) = db.lire("sav_dossiers", dossier)? else { return Ok(()) };
        let permis: Map<String, Value> = ["date_panne", "description", "date_envoi", "numero_dossier", "statut"].iter().filter_map(|c| Some((c.to_string(), donnees.get(c)?.clone()))).collect();
        let statut = permis.get("statut").and_then(Value::as_str).unwrap_or("").to_string();
        db.modifier("sav_dossiers", dossier, &Value::Object(permis))?;
        if !statut.is_empty() && statut != s(&avant, "statut") {
            noter(db, dossier, &tr!("Statut : {0} → {1}", donnee(s(&avant, "statut")), donnee(&statut)))?;
            let etat = match statut.as_str() { "ouvert" => "en panne", "envoyé" | "en réparation" => "en réparation", "remplacé" => "en service", _ => "" };
            if !etat.is_empty() {
                db.modifier("achats", i(&avant, "achat_id"), &json!({"etat": etat, "modifie_le": maintenant()}))?;
            }
        }
        Ok(())
    })
}
pub fn ajouter_note(db: &Base, dossier: i64, texte: &str) -> R<()> {
    if texte.trim().is_empty() { Ok(()) } else { noter(db, dossier, texte.trim()) }
}
pub fn ajouter_piece(db: &Base, dossier: i64, source: &Path) -> R<i64> {
    db.ensemble(|| {
        let (relatif, nom) = (achats::copier_fichier(source, "pieces", &format!("sav{dossier}"))?, chemins::nom(source));
        noter(db, dossier, &tr!("Pièce jointe ajoutée : {0}", nom))?;
        db.inserer("sav_pieces", &json!({"dossier_id": dossier, "fichier": relatif, "nom_original": nom}))
    })
}
pub fn supprimer_piece(db: &Base, piece: i64) -> R<()> {
    db.ensemble(|| {
        let Some(x) = db.lire("sav_pieces", piece)? else { return Ok(()) };
        achats::effacer(s(&x, "fichier"));
        let nom = if s(&x, "nom_original").is_empty() { s(&x, "fichier") } else { s(&x, "nom_original") };
        noter(db, i(&x, "dossier_id"), &tr!("Pièce jointe retirée : {0}", nom))?;
        db.supprimer("sav_pieces", piece)
    })
}
pub fn supprimer(db: &Base, dossier: i64) -> R<()> {
    db.ensemble(|| {
        pieces(db, dossier)?.iter().for_each(|x| achats::effacer(s(x, "fichier")));
        db.supprimer("sav_dossiers", dossier)
    })
}
/// `termines` : les dossiers clos (vrai), les dossiers en cours (faux), ou tous.
pub fn lister(db: &Base, termines: Option<bool>) -> R<Vec<Value>> {
    let filtre = match termines { None => "", Some(true) => "WHERE d.statut IN ('remplacé', 'remboursé', 'clos') ", Some(false) => "WHERE d.statut NOT IN ('remplacé', 'remboursé', 'clos') " };
    db.tous(&format!("SELECT d.*, a.nom AS objet, m.nom AS magasin FROM sav_dossiers d JOIN achats a ON a.id = d.achat_id LEFT JOIN magasins m ON m.id = a.magasin_id {filtre}ORDER BY d.id DESC"), &[])
}
pub fn historique(db: &Base, dossier: i64) -> R<Vec<Value>> {
    db.tous("SELECT * FROM sav_historique WHERE dossier_id = ? ORDER BY id", p![dossier])
}
pub fn pieces(db: &Base, dossier: i64) -> R<Vec<Value>> {
    db.tous("SELECT * FROM sav_pieces WHERE dossier_id = ? ORDER BY id", p![dossier])
}

/// Dans le message au magasin : la facture est disponible, ou jointe quand il part avec le dossier PDF.
pub fn phrase_facture(jointe: bool) -> String {
    if jointe { tr!("La facture est jointe. Merci de m'indiquer la marche à suivre.") } else { tr!("Je tiens la facture à votre disposition. Merci de m'indiquer la marche à suivre.") }
}
pub fn avant_la_panne() -> String {
    tr!("Il présente le défaut suivant :")
}
/// Dans le message au magasin : la ligne à remplacer par la panne.
pub fn panne_a_decrire() -> String {
    tr!("[décrivez ici la panne et depuis quand elle est apparue]")
}
pub struct Fiche {
    pub achat: Value,
    pub garantie: Garantie,
    pub magasin: Value,
    pub factures: Vec<Value>,
    pub message: String,
}
/// Tout ce qu'il faut sous la main quand un objet tombe en panne, avec un message SAV prêt à copier.
pub fn fiche_panne(db: &Base, achat: i64, aujourd_hui: NaiveDate) -> R<Fiche> {
    let Some(a) = achats::lire(db, achat)? else { return Err(Erreur::autre("achat introuvable")) };
    let garantie = achats::garantie(&a, aujourd_hui);
    let magasin = if b(&a, "magasin_id") { db.lire("magasins", i(&a, "magasin_id"))?.unwrap_or(Value::Null) } else { Value::Null };
    let factures = achats::factures_liees(db, achat)?;
    let nom = s(&a, "nom");
    let precision = [s(&a, "marque"), s(&a, "modele")].into_iter().filter(|x| !x.is_empty()).collect::<Vec<_>>().join(" ");
    let designation = if !precision.is_empty() && !nom.to_lowercase().contains(&precision.to_lowercase()) { format!("{nom} ({precision})") } else { nom.into() };
    let commande = s(&a, "numero_commande");
    let mut l = vec![String::new(), tr!("Bonjour,"), String::new(), tr!("J'ai acheté chez vous l'article suivant :"), tr!("- Article : {0}", designation)];
    let facture = factures.iter().map(|f| s(f, "numero_facture")).find(|x| !x.is_empty()).unwrap_or("");
    for (valeur, ligne) in [(s(&a, "numero_serie"), tr!("- Numéro de série : {0}", s(&a, "numero_serie"))), (commande, tr!("- Numéro de commande : {0}", commande)), (facture, tr!("- Numéro de facture : {0}", facture)),
        (s(&a, "date_achat"), tr!("- Date d'achat : {0}", date_fr_t(s(&a, "date_achat")))), (s(&a, "date_reception"), tr!("- Date de réception : {0}", date_fr_t(s(&a, "date_reception"))))] {
        if !valeur.is_empty() {
            l.push(ligne);
        }
    }
    let reference = if commande.is_empty() { String::new() } else { tr!(" (commande n° {0})", commande) };
    let (objet, demande) = if garantie.active() {
        (tr!("Demande de prise en charge sous garantie - {0}{1}", nom, reference), tr!("Cet article est couvert par la garantie jusqu'au {0}. Au titre de la garantie légale de \
conformité (articles L. 217-3 et suivants du Code de la consommation), je vous demande sa réparation ou son remplacement.", date_fr(garantie.fin)))
    } else {
        (tr!("Demande de réparation - {0}{1}", nom, reference), tr!("La garantie étant terminée, pouvez-vous m'indiquer les possibilités de réparation et m'adresser un devis ?"))
    };
    l.insert(0, tr!("Objet : {0}", objet));
    l.extend([String::new(), avant_la_panne(), panne_a_decrire(), String::new(), demande, String::new(), phrase_facture(false), String::new(), tr!("Cordialement,")]);
    Ok(Fiche { achat: a, garantie, magasin, factures, message: l.join("\n") })
}
