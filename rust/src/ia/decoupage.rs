//! Correction par l'IA locale d'une facture dont les lignes ne font pas le total. Sa proposition n'est retenue que si tout est
//! vert ET que le total tombe juste ; sinon rien n'est changé et la facture reste « À VÉRIFIER ».

use super::client::Client;
use super::controles::afficher;
use super::factures::relire_texte;
use crate::erreur::R;
use crate::factures::decoupage::{Article, Document};
use crate::outils::*;
use crate::tr;
use chrono::NaiveDate;

/// (document corrigé ou rien, explication)
pub fn corriger(client: &Client, d: &Document, aujourd_hui: NaiveDate) -> R<(Option<Document>, String)> {
    let r = relire_texte(client, &d.texte, aujourd_hui, &[tr!("articles (la somme des lignes ne fait pas le total)")])?;
    let lignes: Vec<_> = r.lignes.iter().filter(|l| !l.montant.valeur.is_null()).collect();
    if lignes.is_empty() {
        return Ok((None, tr!("l'IA n'a trouvé aucun article sûr")));
    }
    let douteuses: Vec<String> = lignes.iter().filter(|l| l.nom.statut != "vert" || l.montant.statut != "vert").map(|l| debut(&afficher(&l.nom.valeur), 40).to_string()).collect();
    if !douteuses.is_empty() {
        return Ok((None, tr!("l'IA hésite encore sur : {0}", douteuses.join(", "))));
    }
    let montant = |cle: &str, defaut: Option<f64>| r.champ(cle).filter(|p| p.utilisable()).and_then(|p| p.valeur.as_f64()).or(defaut);
    let modele = d.articles.first().cloned().unwrap_or_default();
    let mut n = d.clone();
    n.origine = "IA".into();
    n.articles = lignes.iter().map(|l| Article { date_achat: modele.date_achat.clone(), date_reception: modele.date_reception.clone(), reception_a_confirmer: modele.reception_a_confirmer,
        ..Article::new(afficher(&l.nom.valeur), l.quantite.valeur.as_i64().unwrap_or(1), l.montant.valeur.as_f64().map(|x| arrondi(x, 2))) }).collect();
    n.port = montant("frais_port", d.port);
    n.remise = montant("remise", d.remise).map(f64::abs).filter(|x| *x != 0.0);
    match (d.total(), montant("total", None)) {
        (None, Some(t)) => n.extraction.total = Some(t),
        (Some(a), Some(t)) if (t - a).abs() > 0.005 => return Ok((None, tr!("l'IA lit un total de {0} au lieu de {1} : à vérifier", euro(t), euro(a)))),
        _ => {}
    }
    if !n.coherent() {
        return Ok((None, tr!("même après correction par l'IA, ") + &n.explication_total()));
    }
    Ok((Some(n), tr!("corrigé par l'IA locale ({0})", r.message.trim_end_matches('.'))))
}
