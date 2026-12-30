//! Langue de l'appli. Les textes sont écrits en français dans le code ; chaque autre langue a son fichier dans `langues/`.
//!
//! - `tr!("Achats")` : le texte dans la langue choisie ; `tr!("{0} sur {1}", a, b)` : avec des valeurs ;
//! - `donnee("en panne")` : affiche un mot enregistré dans la base (toujours en français), sans changer la base ;
//! - `origine("Bank card")` : l'inverse, avant d'enregistrer.

use crate::chemins;
use parking_lot::RwLock;
use serde_json::Value;
use std::collections::HashMap;
use std::sync::{Arc, LazyLock, OnceLock};
use unicode_bidi::{bidi_class, BidiClass};

pub const LANGUES: [(&str, &str); 25] = [
    ("fr", "Français"), ("en", "English"), ("es", "Español"), ("de", "Deutsch"), ("it", "Italiano"), ("pt", "Português"),
    ("nl", "Nederlands"), ("pl", "Polski"), ("tr", "Türkçe"), ("ru", "Русский"), ("uk", "Українська"), ("ar", "العربية"),
    ("fa", "فارسی"), ("ur", "اردو"), ("hi", "हिन्दी"), ("bn", "বাংলা"), ("ta", "தமிழ்"), ("zh", "简体中文"), ("ja", "日本語"),
    ("ko", "한국어"), ("vi", "Tiếng Việt"), ("th", "ไทย"), ("id", "Bahasa Indonesia"), ("tl", "Filipino"), ("sw", "Kiswahili"),
];
/// Numéros de langue de Windows.
const WINDOWS: [(u16, &str); 25] = [
    (0x0C, "fr"), (0x09, "en"), (0x0A, "es"), (0x07, "de"), (0x10, "it"), (0x16, "pt"), (0x13, "nl"), (0x15, "pl"), (0x1F, "tr"),
    (0x19, "ru"), (0x22, "uk"), (0x01, "ar"), (0x29, "fa"), (0x20, "ur"), (0x39, "hi"), (0x45, "bn"), (0x49, "ta"), (0x04, "zh"),
    (0x11, "ja"), (0x12, "ko"), (0x2A, "vi"), (0x1E, "th"), (0x21, "id"), (0x64, "tl"), (0x41, "sw"),
];
pub const VAR_LANGUE: &str = "INVENTAIRE_LANGUE"; // pour les essais

macro_rules! fichiers { ($($c:literal),*) => { &[$(($c, include_str!(concat!("../langues/", $c, ".json")))),*] } }
static FICHIERS: &[(&str, &str)] = fichiers!("en", "es", "de", "it", "pt", "nl", "pl", "tr", "ru", "uk", "ar", "fa", "ur", "hi", "bn",
    "ta", "zh", "ja", "ko", "vi", "th", "id", "tl", "sw");

pub struct Langue {
    pub code: &'static str,
    textes: HashMap<String, String>,
    donnees: HashMap<String, String>,
    origines: HashMap<String, String>,
    mots: HashMap<String, Vec<String>>,
    pub mois: Vec<String>,
    pub mois_courts: Vec<String>,
    pub jours: Vec<String>,
    pub date_longue: String,
    pub region: String,
    pub defaire: String,
    pub revenir: String,
}

fn table(v: &Value) -> HashMap<String, String> {
    v.as_object().map(|o| o.iter().map(|(k, x)| (k.clone(), x.as_str().unwrap_or("").to_string())).collect()).unwrap_or_default()
}
fn liste(v: &Value) -> Vec<String> {
    v.as_array().map(|a| a.iter().map(|x| x.as_str().unwrap_or("").to_string()).collect()).unwrap_or_default()
}

fn francais() -> Langue {
    let mots = |t: &str| t.split(' ').map(str::to_string).collect::<Vec<_>>();
    Langue {
        code: "fr", textes: HashMap::new(), donnees: HashMap::new(), origines: HashMap::new(), mots: HashMap::new(),
        mois: mots("janvier février mars avril mai juin juillet août septembre octobre novembre décembre"),
        mois_courts: mots("janv. févr. mars avr. mai juin juil. août sept. oct. nov. déc."),
        jours: mots("lundi mardi mercredi jeudi vendredi samedi dimanche"),
        date_longue: "{0} {1} {2} {3}".into(), region: "fr_FR".into(), defaire: "Annuler".into(), revenir: "Retour".into(),
    }
}

fn charger(code: &str) -> Langue {
    let Some((code, texte)) = FICHIERS.iter().find(|(c, _)| *c == code) else { return francais() };
    let v: Value = serde_json::from_str(texte).expect("fichier de langue");
    let t = |k: &str| v[k].as_str().unwrap_or("").to_string();
    let mut textes = table(&v["TEXTES"]);
    if a_l_envers(code) {
        // « Windows … » : une marque invisible dit à l'affichage de partir de la droite
        for x in textes.values_mut() {
            if sens(x) == "L" && x.chars().any(droite_a_gauche) {
                x.insert(0, '\u{200f}');
            }
        }
    }
    let donnees = table(&v["DONNEES"]);
    Langue {
        code, origines: donnees.iter().map(|(k, x)| (x.to_lowercase(), k.clone())).collect(), donnees, textes,
        mots: v["MOTS"].as_object().map(|o| o.iter().map(|(k, x)| (k.clone(), liste(x))).collect()).unwrap_or_default(),
        mois: liste(&v["MOIS"]), mois_courts: liste(&v["MOIS_COURTS"]), jours: liste(&v["JOURS"]), date_longue: t("DATE_LONGUE"),
        region: t("REGION"), defaire: t("DEFAIRE"), revenir: t("REVENIR"),
    }
}

static ACTUELLE: LazyLock<RwLock<Arc<Langue>>> = LazyLock::new(|| RwLock::new(Arc::new(francais())));

pub fn actuelle() -> Arc<Langue> {
    ACTUELLE.read().clone()
}
pub fn langue() -> &'static str {
    ACTUELLE.read().code
}
pub fn choisir(code: &str) {
    let l = Arc::new(charger(code));
    *ACTUELLE.write() = l;
}
pub fn connue(code: &str) -> bool {
    LANGUES.iter().any(|(c, _)| *c == code)
}

/// La langue de Windows si l'appli la connaît, sinon l'anglais.
pub fn langue_de_windows() -> &'static str {
    let numero = unsafe { windows::Win32::Globalization::GetUserDefaultUILanguage() } & 0x3FF;
    WINDOWS.iter().find(|(n, _)| *n == numero).map_or("en", |(_, c)| c)
}

/// Choix fait dans les Réglages, sinon langue de Windows.
pub fn demarrer() {
    let choix = std::env::var(VAR_LANGUE).ok().filter(|x| !x.is_empty())
        .or_else(|| chemins::lire_config().get("langue").and_then(Value::as_str).map(str::to_string)).unwrap_or_default();
    choisir(if connue(&choix) { &choix } else { langue_de_windows() });
}

fn a_l_envers(code: &str) -> bool {
    matches!(code, "ar" | "fa" | "ur")
}
pub fn de_droite_a_gauche() -> bool {
    a_l_envers(langue())
}
fn droite_a_gauche(c: char) -> bool {
    matches!(bidi_class(c), BidiClass::R | BidiClass::AL)
}

/// « R » si le texte commence dans une écriture de droite à gauche, « L » dans l'autre sens, « » sans lettre.
pub fn sens(texte: &str) -> &'static str {
    for c in texte.chars() {
        match bidi_class(c) {
            BidiClass::L => return "L",
            BidiClass::R | BidiClass::AL => return "R",
            _ => {}
        }
    }
    ""
}

/// Un nom latin, ou un numéro comme « 2026-1234 » (il se lirait « 1234-2026 »).
fn latin(texte: &str) -> bool {
    match sens(texte) {
        "L" => true,
        "R" => false,
        _ => {
            let c: Vec<char> = texte.chars().collect();
            c.windows(3).any(|w| w[0].is_numeric() && matches!(w[1], '-' | ' ') && w[2].is_numeric())
        }
    }
}

/// Pour écrire un montant : séparateur des milliers, des décimales, place de l'euro et du signe %.
pub fn formats() -> (&'static str, &'static str, &'static str, &'static str) {
    const APRES: &str = "{}\u{a0}€";
    const POURCENT: &str = "{}\u{a0}%";
    match langue() {
        "fr" => ("\u{a0}", ",", APRES, POURCENT),
        "it" => (".", ",", APRES, "{}%"),
        "es" | "de" => (".", ",", APRES, POURCENT),
        "pt" | "nl" => (".", ",", "€\u{a0}{}", "{}%"),
        "id" => (".", ",", "€{}", "{}%"),
        "tr" => (".", ",", "€{}", "%{}"),
        "vi" => (".", ",", APRES, "{}%"),
        "pl" | "uk" => ("\u{a0}", ",", APRES, "{}%"),
        "ru" => ("\u{a0}", ",", APRES, POURCENT),
        "ar" | "fa" => (",", ".", APRES, "{}%"),
        _ => (",", ".", "€{}", "{}%"),
    }
}
pub fn milliers() -> &'static str {
    formats().0
}

/// Quelle forme d'un mot va avec ce nombre : 0 pour un seul, 1 pour plusieurs ; trois formes en russe, ukrainien et
/// polonais, quatre en arabe.
fn forme(nombre: i64) -> usize {
    let (n, l) = (nombre.unsigned_abs(), langue());
    if matches!(l, "ru" | "uk" | "pl") {
        if n == 1 || (l != "pl" && n % 10 == 1 && n % 100 != 11) {
            return 0;
        }
        return if matches!(n % 10, 2..=4) && !matches!(n % 100, 12..=14) { 1 } else { 2 };
    }
    if l == "ar" {
        return match n { 1 | 2 => n as usize - 1, _ if (3..=10).contains(&(n % 100)) => 2, _ => 3 };
    }
    usize::from(!(n == 1 || (n == 0 && matches!(l, "hi" | "bn" | "fa"))))
}

/// En minuscules. En turc, « I » et « İ » sont deux lettres : « ı » et « i ».
fn bas(texte: &str) -> String {
    if langue() == "tr" { texte.replace('İ', "i").replace('I', "ı").to_lowercase() } else { texte.to_lowercase() }
}
/// Au milieu d'une phrase. En allemand, les noms gardent leur majuscule.
pub fn minuscules(texte: &str) -> String {
    if langue() == "de" { texte.into() } else { bas(texte) }
}
/// Première lettre en minuscule, après une virgule (sauf en allemand).
pub fn suite(texte: &str) -> String {
    let n = texte.chars().next().map_or(0, char::len_utf8);
    if langue() == "de" { texte.into() } else { bas(&texte[..n]) + &texte[n..] }
}
/// Première lettre en majuscule, le reste inchangé.
pub fn majuscule(texte: &str) -> String {
    let n = texte.chars().next().map_or(0, char::len_utf8);
    let tete = if langue() == "tr" && texte.starts_with('i') { "İ".into() } else { texte[..n].to_uppercase() };
    tete + &texte[n..]
}

/// Remplace {0}, {1}… ; une valeur qui contient elle-même « {1} » n'est pas touchée.
pub fn remplir(modele: &str, valeurs: &[String]) -> String {
    let (mut sortie, mut reste) = (String::with_capacity(modele.len() + 16), modele);
    while let Some(i) = reste.find('{') {
        sortie.push_str(&reste[..i]);
        let fin = reste[i..].find('}').map(|f| i + f);
        match fin.and_then(|f| reste[i + 1..f].parse::<usize>().ok().map(|n| (f, n))) {
            Some((f, n)) => {
                sortie.push_str(valeurs.get(n).map_or("", String::as_str));
                reste = &reste[f + 1..];
            }
            None => {
                sortie.push('{');
                reste = &reste[i + 1..];
            }
        }
    }
    sortie + reste
}

pub fn traduire(texte: &str, valeurs: &[String]) -> String {
    let l = actuelle();
    let modele = l.textes.get(texte).map_or(texte, String::as_str);
    if valeurs.is_empty() {
        return modele.to_string();
    }
    if a_l_envers(l.code) {
        // un nom latin garde son sens, avec ses parenthèses et ses chiffres
        let v: Vec<String> = valeurs.iter().map(|x| if latin(x) { format!("\u{2066}{x}\u{2069}") } else { x.clone() }).collect();
        return remplir(modele, &v);
    }
    remplir(modele, valeurs)
}

#[macro_export]
macro_rules! tr {
    ($t:expr) => { $crate::i18n::traduire($t, &[]) };
    ($t:expr, $($v:expr),+ $(,)?) => { $crate::i18n::traduire($t, &[$($v.to_string()),+]) };
}

pub fn donnee(texte: &str) -> String {
    actuelle().donnees.get(texte).cloned().unwrap_or_else(|| texte.to_string())
}
pub fn origine(texte: &str) -> String {
    actuelle().origines.get(&texte.to_lowercase()).cloned().unwrap_or_else(|| texte.to_string())
}
/// Comme origine(), dans toutes les langues : pour relire un export fait avant un changement de langue.
pub fn origine_partout(texte: &str) -> String {
    static TOUTES: OnceLock<HashMap<String, String>> = OnceLock::new();
    let trouve = origine(texte);
    if trouve != texte {
        return trouve;
    }
    let toutes = TOUTES.get_or_init(|| {
        let mut m = HashMap::new();
        for (c, _) in FICHIERS {
            let v: Value = serde_json::from_str(FICHIERS.iter().find(|x| x.0 == *c).unwrap().1).unwrap();
            for (francais, traduit) in v["DONNEES"].as_object().unwrap() {
                m.entry(traduit.as_str().unwrap_or("").to_lowercase()).or_insert_with(|| francais.clone());
            }
        }
        m
    });
    toutes.get(&texte.to_lowercase()).cloned().unwrap_or_else(|| texte.to_string())
}

/// Traductions d'un texte dans toutes les langues (en-têtes d'un export fait dans une autre langue).
pub fn partout(texte: &str) -> Vec<String> {
    static TOUS: OnceLock<Vec<HashMap<String, String>>> = OnceLock::new();
    let tous = TOUS.get_or_init(|| FICHIERS.iter().map(|(_, t)| table(&serde_json::from_str::<Value>(t).unwrap()["TEXTES"])).collect());
    std::iter::once(texte.to_string()).chain(tous.iter().filter_map(|m| m.get(texte).cloned())).collect()
}

/// « 3 purchases » : le nombre et le mot dans la langue choisie. « {0} » : place du nombre, s'il n'est pas devant.
pub fn compter(nombre: i64, singulier: &str) -> Option<String> {
    let l = actuelle();
    let formes = l.mots.get(singulier).filter(|f| !f.is_empty())?;
    let mot = &formes[forme(nombre).min(formes.len() - 1)];
    if mot.contains("{0}") || (l.code == "ar" && matches!(nombre, 1 | 2)) {
        return Some(remplir(mot, &[nombre.to_string()]));
    }
    Some(format!("{nombre} {mot}"))
}

/// Tous les textes de la langue choisie, pour la page (elle traduit elle-même ses libellés).
pub fn pour_la_page() -> Value {
    let l = actuelle();
    serde_json::json!({"code": l.code, "textes": l.textes, "donnees": l.donnees, "mots": l.mots, "mois": l.mois, "mois_courts": l.mois_courts,
        "jours": l.jours, "date_longue": l.date_longue, "region": l.region, "defaire": l.defaire, "revenir": l.revenir,
        "envers": a_l_envers(l.code), "formats": formats(), "langues": LANGUES})
}
