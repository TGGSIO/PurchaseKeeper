//! Règles de calcul : garanties et valeur de revente. Ce sont des rappels indicatifs, pas des conseils juridiques.

use crate::outils::{arrondi, date_fr, pluriel};
use crate::tr;
use chrono::{Datelike, NaiveDate};

pub const SEUIL_GARANTIE_ORANGE: i64 = 90;

/// Ajoute des mois en restant dans le mois d'arrivée (31 janvier + 1 mois = 28 ou 29 février). Une durée absurde (faute
/// de frappe) s'arrête à la dernière date possible.
pub fn ajouter_mois(d: NaiveDate, mois: i64) -> NaiveDate {
    let total = d.month0() as i64 + mois;
    let (annee, m) = (d.year() as i64 + total.div_euclid(12), total.rem_euclid(12) as u32 + 1);
    if annee > 9999 {
        return NaiveDate::from_ymd_opt(9999, 12, 31).unwrap();
    }
    if annee < 1 {
        return NaiveDate::from_ymd_opt(1, 1, 1).unwrap();
    }
    (28..=d.day()).rev().chain([d.day()]).find_map(|j| NaiveDate::from_ymd_opt(annee as i32, m, j)).unwrap()
}

/// « 1 an 3 mois », « 2 mois 5 jours », « 12 jours ».
pub fn duree_humaine(debut: NaiveDate, fin: NaiveDate) -> String {
    let (debut, fin) = if fin < debut { (fin, debut) } else { (debut, fin) };
    let mut total = (fin.year() - debut.year()) as i64 * 12 + fin.month() as i64 - debut.month() as i64;
    if fin.day() < debut.day() {
        total -= 1;
    }
    let jours = (fin - ajouter_mois(debut, total)).num_days();
    let (ans, mois) = (total / 12, total % 12);
    let mut m = vec![];
    if ans != 0 {
        m.push(pluriel(ans, "an"));
    }
    if mois != 0 {
        m.push(tr!("{0} mois", mois));
    }
    if ans == 0 && (jours != 0 || mois == 0) {
        m.push(pluriel(jours, "jour"));
    }
    m.join(" ")
}

#[derive(Debug, Clone)]
pub struct Garantie {
    pub debut: Option<NaiveDate>,
    pub fin_legale: Option<NaiveDate>,
    pub fin_commerciale: Option<NaiveDate>,
    /// La plus tardive des deux.
    pub fin: Option<NaiveDate>,
    pub jours_restants: Option<i64>,
    /// inconnue, ok, orange, rouge
    pub niveau: &'static str,
    pub texte: String,
}
impl Garantie {
    pub fn active(&self) -> bool {
        self.jours_restants.is_some_and(|j| j >= 0)
    }
}

/// Garantie légale de conformité : 2 ans (neuf) ou 1 an (occasion) à partir de la réception, ou de l'achat si elle est
/// inconnue. La garantie commerciale éventuelle s'ajoute à part ; la date retenue est la plus tardive des deux.
pub fn garantie(achat: Option<NaiveDate>, reception: Option<NaiveDate>, occasion: bool, mois_commerciale: Option<i64>, aujourd_hui: NaiveDate) -> Garantie {
    let Some(debut) = reception.or(achat) else {
        return Garantie { debut: None, fin_legale: None, fin_commerciale: None, fin: None, jours_restants: None, niveau: "inconnue", texte: tr!("Date d'achat inconnue") };
    };
    let legale = ajouter_mois(debut, if occasion { 12 } else { 24 });
    let commerciale = mois_commerciale.filter(|m| *m != 0).map(|m| ajouter_mois(debut, m));
    let fin = commerciale.map_or(legale, |c| c.max(legale));
    let jours = (fin - aujourd_hui).num_days();
    let (niveau, texte) = if jours < 0 {
        ("rouge", tr!("Garantie expirée depuis le {0}", date_fr(Some(fin))))
    } else {
        let reste = if jours == 0 { tr!("dernier jour") } else { tr!("il reste {0}", duree_humaine(aujourd_hui, fin)) };
        (if jours < SEUIL_GARANTIE_ORANGE { "orange" } else { "ok" }, tr!("Garantie jusqu'au {0} ({1})", date_fr(Some(fin)), reste))
    };
    Garantie { debut: Some(debut), fin_legale: Some(legale), fin_commerciale: commerciale, fin: Some(fin), jours_restants: Some(jours), niveau, texte }
}

/// Droit de rétractation d'un achat à distance : 14 jours à partir de la réception. Renvoie (niveau, texte).
pub fn info_retour(en_ligne: bool, reception: Option<NaiveDate>, aujourd_hui: NaiveDate) -> (&'static str, String) {
    if !en_ligne {
        return ("aucun", tr!("Achat en magasin : pas de droit de rétractation légal"));
    }
    let Some(r) = reception else { return ("attente", tr!("Pas encore reçu : le délai de 14 jours n'a pas commencé")) };
    match (r - aujourd_hui).num_days() + 14 {
        ..=-1 => ("depasse", tr!("Délai dépassé")),
        0 => ("rouge", tr!("Dernier jour pour le retour !")),
        j @ 1..=3 => ("rouge", tr!("Plus que {0} !", pluriel(j, "jour"))),
        j @ 4..=7 => ("orange", tr!("Plus que {0} jours !", j)),
        j => ("ok", tr!("Retour possible encore {0} jours", j)),
    }
}

fn age(depuis: Option<NaiveDate>, aujourd_hui: NaiveDate) -> f64 {
    depuis.map_or(0.0, |d| (aujourd_hui - d).num_days().max(0) as f64 / 365.25)
}
/// Valeur de revente estimée : −10 % dès l'ouverture d'un objet neuf, puis `taux` % par an, jamais sous 5 % du prix.
pub fn valeur_revente(prix: Option<f64>, achat: Option<NaiveDate>, taux: f64, occasion: bool, aujourd_hui: NaiveDate) -> f64 {
    let Some(prix) = prix.filter(|p| *p > 0.0 && taux < 100.0) else { return 0.0 };
    let mut v = prix * (1.0 - taux.max(0.0) / 100.0).powf(age(achat, aujourd_hui));
    if !occasion {
        v *= 1.0 - 10.0 / 100.0;
    }
    arrondi(v.max(prix * 5.0 / 100.0), 2)
}
/// Une estimation en ligne ancienne continue de baisser au rythme de sa catégorie.
pub fn vieillir_estimation(valeur: f64, quand: Option<NaiveDate>, taux: f64, aujourd_hui: NaiveDate) -> f64 {
    if taux >= 100.0 {
        return arrondi(valeur, 2);
    }
    arrondi(valeur * (1.0 - taux.max(0.0) / 100.0).powf(age(quand, aujourd_hui)), 2)
}
pub fn resultat_vente(prix_achat: Option<f64>, prix_vente: Option<f64>, frais: Option<f64>) -> f64 {
    arrondi(prix_vente.unwrap_or(0.0) - frais.unwrap_or(0.0) - prix_achat.unwrap_or(0.0), 2)
}
