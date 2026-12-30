//! Contrôles automatiques, faits par du code ordinaire (SANS IA), de ce que le modèle propose. Un petit modèle peut inventer
//! un chiffre, une date ou un numéro : chaque valeur doit figurer dans le texte source, être plausible et cohérente. Les
//! messages servent à l'utilisateur ET au modèle, pour qu'il se corrige.

use crate::json::Value;
use crate::outils::*;
use crate::{colis, re, ref_, tr};
use chrono::{Datelike, Duration, NaiveDate};

const TOLERANCE_TOTAL: f64 = 0.05; // quelques centimes d'arrondi
const TOLERANCE_LIGNE: f64 = 0.02;

/// Tous les nombres écrits dans un texte, avec les lectures possibles d'une écriture ambiguë : « 2 249,95 » donne 2249,95
/// mais aussi 2 et 249,95 (quantité puis prix) ; « 1.234 » donne 1234 et 1,234.
pub fn nombres(texte: &str) -> Vec<f64> {
    let mut v = vec![];
    for m in ref_!(r"(?<![\w\p{No}.,])-?(?:\d{1,3}(?:[ .'’]\d{3})+(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,3})?)(?![\d])").find_iter(&texte.replace('\u{a0}', " ")).flatten() {
        let brut = m.as_str();
        v.extend(lire_montant(brut));
        let separes: Vec<&str> = brut.split([' ', '\'', '’']).collect();
        if separes.len() > 1 {
            v.extend(separes.iter().filter_map(|s| lire_montant(s)));
        }
        if re!(r"^-?\d+[.,]\d{3}$").is_match(brut) {
            v.extend(chiffres_latins(brut).replace(',', ".").parse::<f64>().ok());
        }
    }
    v
}
pub fn nombre_present(valeur: f64, texte: &str) -> bool {
    nombres(texte).iter().any(|n| (n.abs() - valeur.abs()).abs() <= 0.005)
}
/// Nombre proposé par le modèle : 12.5, « 12,50 », « 12,50 € »…
pub fn lire_nombre(v: &Value) -> Option<f64> {
    match v {
        Value::Number(n) => n.as_f64(),
        Value::String(s) => lire_montant(s.trim()),
        _ => None,
    }
}
/// Le texte d'une réponse, quelle que soit sa forme (un modèle écrit parfois un numéro sans guillemets).
pub fn en_texte(v: &Value) -> String {
    match v {
        Value::Null | Value::Bool(false) => String::new(),
        Value::String(s) => s.trim().into(),
        Value::Number(n) if n.as_f64() == Some(0.0) => String::new(),
        autre => autre.to_string(),
    }
}
/// La valeur telle que le modèle l'a écrite, pour la lui montrer dans un message.
pub fn afficher(v: &Value) -> String {
    match v {
        Value::Null => "None".into(),
        Value::Bool(b) => if *b { "True" } else { "False" }.into(),
        Value::String(s) => s.clone(),
        autre => autre.to_string(),
    }
}
pub fn lire_date_ia(v: &Value) -> Option<NaiveDate> {
    lire_date(&afficher(v))
}
pub fn dates_du_texte(texte: &str) -> Vec<NaiveDate> {
    trouver_dates(texte).into_iter().map(|d| d.1).collect()
}
/// Erreurs d'une date proposée. Sans texte source, seule la plausibilité compte.
pub fn controler_date(v: &Value, texte: Option<&str>, aujourd_hui: NaiveDate, futur_jours: i64) -> Vec<String> {
    if v.is_null() || v == "" {
        return vec![];
    }
    let Some(d) = lire_date_ia(v) else { return vec![tr!("la date « {0} » n'existe pas ou est illisible (format attendu JJ/MM/AAAA)", afficher(v))] };
    let fr = |d| date_fr(Some(d));
    let mut e = vec![];
    if d.year() < 2000 {
        e.push(tr!("la date {0} est antérieure à {1}, ce n'est pas plausible", fr(d), 2000));
    }
    if d > aujourd_hui + Duration::days(futur_jours) {
        e.push(tr!("la date {0} est dans le futur", fr(d)));
    }
    if let Some(t) = texte {
        let presentes = dates_du_texte(t);
        if !presentes.contains(&d) {
            let inversee = NaiveDate::from_ymd_opt(d.year(), d.day(), d.month()).filter(|_| d.day() <= 12 && d.day() != d.month());
            e.push(match inversee.filter(|i| presentes.contains(i)) {
                Some(i) => tr!("jour et mois inversés : le texte porte le {0}, pas le {1}", fr(i), fr(d)),
                None => tr!("la date {0} n'apparaît pas dans le texte", fr(d)),
            });
        }
    }
    e
}

/// Le nom (magasin, article…) figure-t-il dans le texte ? Tolère quelques fautes de lecture.
pub fn texte_present(valeur: &str, texte: &str, seuil: f64) -> bool {
    let valeur = mots_simples(valeur);
    let mots: Vec<&str> = valeur.split(' ').filter(|m| m.len() >= 2).collect();
    if mots.is_empty() {
        return false;
    }
    let normal = mots_simples(texte);
    if normal.contains(&mots.join(" ")) {
        return true;
    }
    let presents: std::collections::HashSet<&str> = normal.split(' ').collect();
    let trouves = mots.iter().filter(|m| presents.contains(*m) || (m.len() >= 3 && presents.iter().any(|p| ressemblance(p, m) >= 0.8))).count();
    trouves as f64 / mots.len() as f64 >= seuil
}
pub fn compact(texte: &str) -> String {
    sans_accents(texte).to_uppercase().chars().filter(char::is_ascii_alphanumeric).collect()
}
/// Un numéro (facture, commande, suivi, série) figure dans le texte, espaces et tirets ignorés.
pub fn identifiant_present(valeur: &str, texte: &str) -> bool {
    let cle = compact(valeur);
    cle.len() >= 3 && compact(texte).contains(&cle)
}
/// Message d'erreur si le numéro n'a pas une forme plausible.
pub fn controler_format(sorte: &str, valeur: &str) -> Option<String> {
    let v = valeur.trim();
    if v.is_empty() {
        return None;
    }
    let nom = match sorte { "facture" => tr!("numéro de facture"), "commande" => tr!("numéro de commande"), "suivi" => tr!("numéro de suivi"), "serie" => tr!("numéro de série"), _ => tr!("numéro") };
    if re!(r"^\d+[.,]\d{2}\s*€?$").is_match(v) {
        return Some(tr!("le {0} « {1} » ressemble à un montant, pas à un numéro", nom, v));
    }
    if !re!(r"^[A-Za-z0-9][A-Za-z0-9\-_/. #]{1,39}$").is_match(v) || !re!(r"\d").is_match(v) {
        return Some(tr!("le {0} « {1} » n'a pas la forme d'un numéro (lettres, chiffres, tirets, au moins un chiffre)", nom, v));
    }
    if re!(r"^[\d/.\-]+$").is_match(v) && !trouver_dates(v).is_empty() {
        return Some(tr!("le {0} « {1} » est une date, pas un numéro", nom, v));
    }
    if sorte == "suivi" && !colis::numero_plausible(&compact(v)) {
        return Some(tr!("le numéro de suivi « {0} » ne correspond à aucun format de transporteur connu", v));
    }
    if sorte == "serie" && !(4..=30).contains(&compact(v).len()) {
        return Some(tr!("le numéro de série « {0} » est trop court ou trop long", v));
    }
    None
}

/// Place (début, fin, en caractères) d'une phrase citée dans le texte d'origine. Tolère les différences de ponctuation,
/// d'accents et d'espaces ; si elle n'est pas exacte, la plus longue suite de mots qui s'y trouve (au moins 60 %).
pub fn localiser(fragment: &str, texte: &str) -> Option<(usize, usize)> {
    let (mut normal, mut places, mut espace) = (vec![], vec![], true);
    for (i, c) in texte.chars().enumerate() {
        let n = sans_accents(&c.to_string());
        if n.is_empty() {
            continue;
        }
        if !n.chars().all(char::is_alphanumeric) {
            if !espace {
                normal.push(' ');
                places.push(i);
                espace = true;
            }
            continue;
        }
        for x in n.chars() {
            normal.push(x);
            places.push(i);
        }
        espace = false;
    }
    let normal: String = normal.into_iter().collect();
    let chercher = |m: &str| normal.find(m).map(|o| { let d = rang(&normal, o); (places[d], places[d + longueur(m) - 1] + 1) });
    let cible = mots_simples(fragment);
    if cible.is_empty() {
        return None;
    }
    let mots: Vec<&str> = cible.split(' ').collect();
    let minimum = ((mots.len() as f64 * 0.6 + 0.999) as usize).max(2);
    chercher(&cible).or_else(|| (minimum..mots.len()).rev().find_map(|n| mots.windows(n).find_map(|m| chercher(&m.join(" ")))))
}
/// La valeur se trouve-t-elle bien dans la phrase citée comme source ?
pub fn phrase_contient(phrase: &str, v: &Value, sorte: &str) -> bool {
    !phrase.is_empty() && match sorte {
        "nombre" => lire_nombre(v).is_some_and(|n| nombre_present(n, phrase)),
        "date" => lire_date_ia(v).is_some_and(|d| dates_du_texte(phrase).contains(&d)),
        "identifiant" => identifiant_present(&afficher(v), phrase),
        _ => texte_present(&afficher(v), phrase, 0.8),
    }
}

/// Prix unitaire × quantité = montant de la ligne (à 2 centimes près, ou à la TVA près).
pub fn controler_ligne(numero: usize, quantite: Option<f64>, unitaire: Option<f64>, montant: Option<f64>) -> Vec<String> {
    let (Some(q), Some(u), Some(m)) = (quantite.filter(|q| *q > 0.0), unitaire, montant) else { return vec![] };
    let attendu = arrondi(q * u, 2);
    if (attendu - m).abs() <= TOLERANCE_LIGNE || [1.2, 1.1, 1.055, 1.021].iter().any(|t| (attendu * t - m).abs() <= TOLERANCE_LIGNE.max(m * 0.004)) {
        return vec![];
    }
    vec![tr!("ligne {0} : {1} × {2} = {3}, mais le montant indiqué est {4}", numero, format_g(q), euro(u), euro(attendu), euro(m))]
}
/// Total = somme des lignes (+ port − remise), éventuellement + TVA, à quelques centimes près.
pub fn controler_total(montants: &[f64], total: Option<f64>, tva: Option<f64>, port: Option<f64>, remise: Option<f64>) -> Vec<String> {
    let Some(t) = total.filter(|_| !montants.is_empty()) else { return vec![] };
    let somme = arrondi(montants.iter().sum(), 2);
    let (frais, reduction, taxe) = (port.unwrap_or(0.0), remise.unwrap_or(0.0).abs(), tva.unwrap_or(0.0));
    if [somme, somme + frais, somme - reduction, somme + frais - reduction].iter().any(|c| (c - t).abs() <= TOLERANCE_TOTAL || (c + taxe - t).abs() <= TOLERANCE_TOTAL) {
        return vec![];
    }
    let mut detail = tr!("la somme des lignes fait {0}", euro(somme));
    if frais != 0.0 {
        detail += &tr!(" (+ {0} de port)", euro(frais));
    }
    if reduction != 0.0 {
        detail += &tr!(" (− {0} de remise)", euro(reduction));
    }
    vec![tr!("le total ({0}) ne correspond pas à la somme des lignes : {1}", euro(t), detail)]
}
