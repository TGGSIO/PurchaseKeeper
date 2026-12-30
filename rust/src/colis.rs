//! Numéros de suivi : reconnaître un transporteur à la forme de son numéro, et noter le colis avec l'achat.

use crate::base::{maintenant, Base};
use crate::erreur::R;
use crate::json::*;
use crate::{p, re, ref_};

/// Chiffre de contrôle des numéros postaux internationaux (norme UPU S10).
fn controle_s10(numero: &str) -> bool {
    let c: Vec<i64> = numero[2..11].bytes().map(|x| (x - b'0') as i64).collect();
    let somme: i64 = c[..8].iter().zip([8, 6, 4, 2, 3, 5, 9, 7]).map(|(a, b)| a * b).sum();
    let cle = match 11 - somme % 11 { 10 => 0, 11 => 5, k => k };
    cle == c[8]
}
pub fn nettoyer_numero(texte: &str) -> String {
    re!(r"[\s.\-]").replace_all(texte, "").to_uppercase()
}
/// (transporteur probable, format sûr). Un format « sûr » est assez particulier pour être repéré n'importe où.
fn format(n: &str) -> Option<(&'static str, bool)> {
    let formats = [
        ("UPS", re!(r"^1Z[0-9A-Z]{16}$"), true), ("La Poste / international", re!(r"^[A-Z]{2}[0-9]{9}[A-Z]{2}$"), true),
        ("Colissimo", re!(r"^[0-9][A-Z][0-9]{11}$"), true), ("Amazon Logistics", re!(r"^TBA[0-9]{12}$"), true),
        ("DHL eCommerce", re!(r"^(JJD|JVGL)[0-9]{12,22}$"), true), ("DHL eCommerce", re!(r"^GM[0-9]{16,22}$"), true),
        ("Cainiao / AliExpress", re!(r"^(LP|CAINIAO|AEFR|CNFR)[0-9]{10,18}$"), true), ("Chronopost", re!(r"^[A-Z]{2}[0-9]{9}[A-Z]{2}$"), false),
        ("Chronopost / Colis Privé / DPD", re!(r"^[0-9]{14,16}$"), false), ("FedEx", re!(r"^[0-9]{12}$"), false), ("GLS", re!(r"^[0-9]{11}$"), false),
        ("DHL Express", re!(r"^[0-9]{10}$"), false), ("Mondial Relay", re!(r"^[0-9]{8}$"), false),
    ];
    formats.into_iter().find(|(t, r, _)| r.is_match(n) && (!t.starts_with("La Poste") || controle_s10(n))).map(|(t, _, sur)| (t, sur))
}
pub fn transporteur_probable(numero: &str) -> &'static str {
    format(&nettoyer_numero(numero)).map_or("", |f| f.0)
}
pub fn numero_plausible(numero: &str) -> bool {
    let n = nettoyer_numero(numero);
    (8..=40).contains(&n.chars().count()) && n.chars().all(char::is_alphanumeric) && n.chars().any(char::is_numeric)
}
/// Dates, téléphones et chiffres répétés : pas des numéros de suivi.
fn bruit(n: &str) -> bool {
    if !n.bytes().all(|c| c.is_ascii_digit()) {
        return false;
    }
    let differents = n.bytes().collect::<std::collections::HashSet<_>>().len();
    let nb = |a: usize, b: usize| n[a..b].parse::<u32>().unwrap_or(0);
    differents <= 2 || (n.len() == 8 && matches!(&n[..2], "19" | "20") && (1..=12).contains(&nb(4, 6)) && (1..=31).contains(&nb(6, 8)))
        || (n.starts_with('0') && n.len() == 10)
}
/// Numéro de suivi lu sur une facture, ou rien. Les formats sûrs sont cherchés partout ; les simples suites de chiffres
/// ne sont retenues que sur une ligne qui parle de suivi ou de colis.
pub fn detecter_dans_texte(texte: &str) -> String {
    let jetons = |t: &str| -> Vec<String> { ref_!(r"(?<![A-Za-z0-9])[A-Za-z0-9]{8,34}(?![A-Za-z0-9])").find_iter(t).flatten().map(|m| m.as_str().to_uppercase()).collect() };
    let lignes = crate::outils::lignes(texte);
    for l in &lignes {
        let Some(mot) = re!(r"(?i)suivi|tracking|\bcolis\b|exp[ée]dition\s+n|lettre suivie|n[°o]\s*d'envoi|transporteur|chronopost|colissimo|mondial relay|relais colis|\bups\b|\bdhl\b|\bdpd\b|\bgls\b|fedex").find(l) else { continue };
        if let Some(n) = jetons(&l[mot.start()..]).into_iter().find(|n| !bruit(n) && format(n).is_some()) {
            return n;
        }
    }
    lignes.iter().flat_map(|l| jetons(l)).find(|n| format(n).is_some_and(|f| f.1)).unwrap_or_default()
}

/// Colis du premier achat d'une facture : (identifiant, créé ?). Rien si le numéro n'est pas valable ; un colis déjà
/// suivi est gardé, et rattaché à l'achat s'il ne l'était pas.
pub fn suivre(db: &Base, numero: &str, nom: &str, achat: i64) -> R<(Option<i64>, bool)> {
    let numero = nettoyer_numero(numero);
    if !numero_plausible(&numero) {
        return Ok((None, false));
    }
    if let Some(c) = db.un("SELECT id, achat_id FROM colis WHERE numero_suivi = ?", p![numero])? {
        let ident = i(&c, "id");
        if !b(&c, "achat_id") {
            db.modifier("colis", ident, &json!({"achat_id": achat}))?;
        }
        return Ok((Some(ident), false));
    }
    let ident = db.inserer("colis", &json!({"numero_suivi": numero, "nom": nom.trim(), "transporteur": transporteur_probable(&numero), "achat_id": achat, "cree_le": maintenant()}))?;
    Ok((Some(ident), true))
}
