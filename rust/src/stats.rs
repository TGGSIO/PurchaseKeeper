//! Statistiques de dépenses. Une dépense = le prix TTC d'un achat, comptée à sa date d'achat, diminué du montant remboursé.

use crate::base::Base;
use crate::erreur::R;
use crate::json::*;
use crate::outils::arrondi;
use crate::p;

const NET: &str = "(COALESCE(a.prix_ttc, 0) - CASE WHEN a.retour_statut = 'rembourse' THEN COALESCE(a.retour_montant, a.prix_ttc, 0) ELSE 0 END)";

pub fn bornes(annee: i64) -> [Value; 2] {
    [format!("{annee}-01-01").into(), format!("{}-01-01", annee + 1).into()]
}
/// Les 12 totaux mensuels d'une année.
pub fn par_mois(db: &Base, annee: i64) -> R<[f64; 12]> {
    let mut totaux = [0.0; 12];
    for l in db.tous(&format!("SELECT substr(a.date_achat, 6, 2) AS mois, SUM({NET}) AS total FROM achats a WHERE a.date_achat >= ? AND a.date_achat < ? GROUP BY mois"), &bornes(annee))? {
        if let Some(t) = s(&l, "mois").parse::<usize>().ok().and_then(|m| totaux.get_mut(m.wrapping_sub(1))) {
            *t = arrondi(n(&l, "total"), 2);
        }
    }
    Ok(totaux)
}
pub fn total_annee(db: &Base, annee: i64) -> R<f64> {
    Ok(arrondi(db.valeur(&format!("SELECT SUM({NET}) FROM achats a WHERE a.date_achat >= ? AND a.date_achat < ?"), &bornes(annee))?.as_f64().unwrap_or(0.0), 2))
}
/// (catégorie, total) d'une année, la plus grosse d'abord.
pub fn par_categorie(db: &Base, annee: i64) -> R<Vec<(String, f64)>> {
    Ok(db.tous(&format!("SELECT COALESCE(c.nom, 'Sans catégorie') AS groupe, SUM({NET}) AS total FROM achats a LEFT JOIN categories c ON c.id = a.categorie_id \
        WHERE a.date_achat >= ? AND a.date_achat < ? GROUP BY groupe HAVING total != 0 ORDER BY total DESC, groupe"), &bornes(annee))?.iter()
        .map(|l| (s(l, "groupe").into(), arrondi(n(l, "total"), 2))).collect())
}
pub fn par_magasin(db: &Base, annee: i64) -> R<Vec<(String, f64)>> {
    Ok(db.tous(&format!("SELECT COALESCE(m.nom, 'Magasin inconnu') AS groupe, SUM({NET}) AS total FROM achats a LEFT JOIN magasins m ON m.id = a.magasin_id \
        WHERE a.date_achat >= ? AND a.date_achat < ? GROUP BY groupe HAVING total != 0 ORDER BY total DESC, groupe"), &bornes(annee))?.iter()
        .map(|l| (s(l, "groupe").into(), arrondi(n(l, "total"), 2))).collect())
}
/// (année, total, nombre d'achats), de la plus récente à la plus ancienne.
pub fn par_annee(db: &Base) -> R<Vec<(i64, f64, i64)>> {
    Ok(db.tous(&format!("SELECT substr(a.date_achat, 1, 4) AS an, SUM({NET}) AS total, COUNT(*) AS nb FROM achats a WHERE a.date_achat IS NOT NULL AND a.date_achat != '' \
        GROUP BY an ORDER BY an DESC"), p![])?.iter().filter_map(|l| Some((s(l, "an").parse().ok()?, arrondi(n(l, "total"), 2), i(l, "nb")))).collect())
}
/// Écart en % par rapport à la période précédente ; rien si la comparaison n'a pas de sens.
pub fn evolution(actuel: f64, precedent: f64) -> Option<f64> {
    (precedent != 0.0).then(|| arrondi((actuel - precedent) / precedent.abs() * 100.0, 1))
}
