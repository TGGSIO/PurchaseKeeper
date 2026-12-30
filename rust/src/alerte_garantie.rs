//! Alerte avant la fin d'une garantie : une notification Windows à l'ouverture de session, même appli fermée.
//!
//! À ce moment-là, la base est fermée par le mot de passe. L'appli laisse donc dans config.json les dates de fin des
//! garanties, et RIEN d'autre (ni nom, ni prix). Windows lance « PurchaseKeeper.exe --alerte ». Éteint par défaut.

use crate::chemins;
use crate::erreur::R;
use crate::json::*;
use crate::outils::*;
use crate::tr;
use chrono::NaiveDate;

const CHOIX: [i64; 4] = [0, 7, 30, 90]; // jours avant la fin ; 0 = jamais
const RAPPEL: i64 = 7; // et une seconde fois une semaine avant
pub const OPTION: &str = "--alerte";
const NOM_VALEUR: &str = "PurchaseKeeper Rust"; // autre nom que l'appli habituelle
const MEMOIRES: [&str; 2] = ["alertes_faites", "alertes_vues"]; // dit par Windows ; dit dans l'appli, avec le nom de l'objet

fn memoire(config: &Map<String, Value>, nom: &str) -> Map<String, Value> {
    config.get(nom).and_then(Value::as_object).cloned().unwrap_or_default()
}
pub fn delai() -> i64 {
    chemins::lire_config().get("alerte_garantie").and_then(Value::as_i64).filter(|v| CHOIX.contains(v)).unwrap_or(0)
}
fn textes(fins: &[NaiveDate]) -> Vec<String> {
    let mut t: Vec<String> = fins.iter().map(|f| iso(*f)).collect();
    t.sort();
    t
}
pub fn definir_delai(jours: i64, fins: &[NaiveDate]) -> R<()> {
    let mut c = chemins::lire_config();
    c.retain(|k, _| k != "alerte_garantie" && k != "garanties_fins" && !MEMOIRES.contains(&k.as_str()));
    if jours > 0 {
        c.insert("alerte_garantie".into(), jours.into());
        c.insert("garanties_fins".into(), json!(textes(fins)));
    }
    chemins::ecrire_config(&c)?;
    lancer_avec_windows(jours > 0);
    Ok(())
}
/// Dates à jour après chaque modification des achats (rien n'est écrit si elles n'ont pas changé).
pub fn noter_fins(fins: &[NaiveDate]) -> R<()> {
    let (mut c, t) = (chemins::lire_config(), textes(fins));
    if delai() == 0 || c.get("garanties_fins") == Some(&json!(t)) {
        return Ok(());
    }
    for nom in MEMOIRES {
        let mut m = memoire(&c, nom);
        m.retain(|f, _| t.contains(f));
        c.insert(nom.into(), m.into());
    }
    c.insert("garanties_fins".into(), json!(t));
    chemins::ecrire_config(&c)
}
fn palier(reste: i64, seuil: i64) -> i64 {
    if reste <= RAPPEL { RAPPEL } else { seuil }
}
/// Dates de fin proches dont on n'a pas encore parlé (une fois au délai choisi, une fois une semaine avant). L'appli redit
/// ce que Windows a déjà annoncé : elle seule peut donner le nom, et la notification a pu être ratée.
pub fn a_prevenir(jour: NaiveDate, dans_appli: bool) -> Vec<NaiveDate> {
    let (c, seuil) = (chemins::lire_config(), delai());
    let faites = memoire(&c, MEMOIRES[dans_appli as usize]);
    let mut proches: Vec<NaiveDate> = c.get("garanties_fins").and_then(Value::as_array).into_iter().flatten().filter_map(|t| {
        let t = t.as_str()?;
        let fin = NaiveDate::parse_from_str(t, "%Y-%m-%d").ok()?;
        let reste = (fin - jour).num_days();
        ((0..=seuil).contains(&reste) && faites.get(t).and_then(Value::as_i64).is_none_or(|d| d > palier(reste, seuil))).then_some(fin)
    }).collect();
    proches.sort();
    proches
}
pub fn noter_faites(fins: &[NaiveDate], jour: NaiveDate, dans_appli: bool) -> R<()> {
    let (mut c, seuil) = (chemins::lire_config(), delai());
    for nom in &MEMOIRES[..1 + dans_appli as usize] {
        let mut m = memoire(&c, nom);
        m.extend(fins.iter().map(|f| (iso(*f), palier((*f - jour).num_days(), seuil).into())));
        c.insert(nom.to_string(), m.into());
    }
    chemins::ecrire_config(&c)
}
pub fn quand(fin: NaiveDate, jour: NaiveDate) -> String {
    match (fin - jour).num_days() {
        ..=0 => tr!("aujourd'hui"),
        1 => tr!("demain"),
        n => tr!("dans {0}", pluriel(n, "jour")),
    }
}
pub fn texte(fins: &[NaiveDate], jour: NaiveDate) -> (String, String) {
    if let [fin] = fins {
        return (tr!("Une garantie se termine {0}", quand(*fin, jour)), tr!("Le {0}. Ouvrez PurchaseKeeper pour voir laquelle.", date_fr(Some(*fin))));
    }
    (tr!("{0} garanties se terminent bientôt", fins.len()), tr!("La première se termine {0}. Ouvrez PurchaseKeeper pour les voir.", quand(fins[0], jour)))
}

/// Visible et désactivable dans Paramètres de Windows > Applications > Démarrage. Jamais touché par les essais.
fn lancer_avec_windows(actif: bool) {
    use windows::core::{w, HSTRING};
    use windows::Win32::System::Registry::*;
    if std::env::var_os(chemins::VAR_DOSSIER_TEST).is_some_and(|v| !v.is_empty()) {
        return;
    }
    let (cle, nom) = (w!(r"Software\Microsoft\Windows\CurrentVersion\Run"), HSTRING::from(NOM_VALEUR));
    let Ok(exe) = std::env::current_exe() else { return };
    unsafe {
        let _ = if actif {
            let v: Vec<u16> = format!("\"{}\" {OPTION}\0", exe.display()).encode_utf16().collect();
            RegSetKeyValueW(HKEY_CURRENT_USER, cle, &nom, REG_SZ.0, Some(v.as_ptr().cast()), (v.len() * 2) as u32)
        } else {
            RegDeleteKeyValueW(HKEY_CURRENT_USER, cle, &nom)
        };
    }
}
