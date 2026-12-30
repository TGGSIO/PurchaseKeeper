//! Petites fonctions communes : dates, montants, texte.

use crate::i18n;
use chrono::{Datelike, NaiveDate};
use fancy_regex::Regex as RegexF;
use regex::Regex;
use std::sync::LazyLock;
use unicode_normalization::{char::is_combining_mark, UnicodeNormalization};

/// Expression régulière écrite une fois et gardée (`re!("…")`), et sa variante qui regarde autour (`ref_!("(?<!…)…")`).
#[macro_export]
macro_rules! re { ($m:expr) => {{ static X: std::sync::LazyLock<regex::Regex> = std::sync::LazyLock::new(|| regex::Regex::new($m).unwrap()); &*X }} }
#[macro_export]
macro_rules! ref_ { ($m:expr) => {{ static X: std::sync::LazyLock<fancy_regex::Regex> = std::sync::LazyLock::new(|| fancy_regex::Regex::new($m).unwrap()); &*X }} }

/// Ce qu'a trouvé une expression régulière qui regarde autour.
pub type Capt<'t> = fancy_regex::Captures<'t, str>;

pub const MOINS: &str = "−";
pub const MONTANT_MAXIMUM: f64 = 1e12; // au-delà, ce n'est pas un prix (code-barres, touche restée enfoncée)

fn numero_mois(nom: &str) -> Option<u32> {
    Some(match nom {
        "janvier" | "janv" | "jan" | "january" => 1,
        "fevrier" | "fevr" | "fev" | "february" | "feb" => 2,
        "mars" | "march" | "mar" => 3,
        "avril" | "avr" | "april" | "apr" => 4,
        "mai" | "may" => 5,
        "juin" | "june" | "jun" => 6,
        "juillet" | "juil" | "juill" | "july" | "jul" => 7,
        "aout" | "aou" | "august" | "aug" => 8,
        "septembre" | "sept" | "sep" | "september" => 9,
        "octobre" | "oct" | "october" => 10,
        "novembre" | "nov" | "november" => 11,
        "decembre" | "dec" | "december" => 12,
        _ => return None,
    })
}

/// Minuscules sans accents, pour comparer et chercher.
pub fn sans_accents(texte: &str) -> String {
    if texte.is_ascii() {
        return texte.to_ascii_lowercase();
    }
    let t: String = texte.chars().map(|c| match c { 'ł' => 'l', 'Ł' => 'L', 'đ' => 'd', 'Đ' => 'D', 'ı' => 'i', _ => c })
        .nfkd().filter(|c| !is_combining_mark(*c) || unicode_normalization::char::canonical_combining_class(*c) == 0).collect();
    t.to_lowercase()
}

/// « 1,234.50 » écrit comme dans la langue choisie.
fn chiffres(texte: &str) -> String {
    let (milliers, virgule, ..) = i18n::formats();
    texte.replace(',', "\0").replace('.', virgule).replace('\0', milliers)
}

/// Comme round(x, n) de Python : au plus proche, l'exact milieu vers le chiffre pair.
pub fn arrondi(x: f64, decimales: usize) -> f64 {
    format!("{x:.decimales$}").parse().unwrap_or(x)
}

/// « 1234567.5 » -> « 1,234,567.50 ».
fn groupe(x: f64, decimales: usize) -> String {
    let t = format!("{:.decimales$}", x.abs());
    let (entier, reste) = t.split_once('.').map_or((t.as_str(), String::new()), |(a, b)| (a, format!(".{b}")));
    let mut s = String::new();
    for (i, c) in entier.chars().enumerate() {
        if i > 0 && (entier.len() - i) % 3 == 0 {
            s.push(',');
        }
        s.push(c);
    }
    s + &reste
}

/// 1234.5 -> « 1 234,50 € », « €1,234.50 » en anglais.
pub fn euro_d(montant: Option<f64>, decimales: bool) -> String {
    let Some(m) = montant else { return "—".into() };
    let d = if decimales { 2 } else { 0 };
    let m = arrondi(m, d) + 0.0;
    let texte = i18n::formats().2.replace("{}", &chiffres(&groupe(m, d)));
    if m >= 0.0 {
        texte
    } else if texte.starts_with('€') {
        MOINS.to_string() + &texte
    } else {
        format!("-{texte}")
    }
}
pub fn euro(montant: impl Into<Option<f64>>) -> String {
    euro_d(montant.into(), true)
}

pub fn pourcent(valeur: Option<f64>) -> String {
    let Some(v) = valeur else { return "—".into() };
    let r = arrondi(v, 0) + 0.0;
    (if r < 0.0 { MOINS } else { "+" }).to_string() + &i18n::formats().3.replace("{}", &format!("{:.0}", r.abs()))
}

/// Nombre tel qu'il s'écrit dans un champ : « 12,50 », ou « 12.50 » en anglais.
pub fn decimal(valeur: Option<f64>) -> String {
    valeur.map_or(String::new(), |v| chiffres(&format!("{v:.2}")))
}
/// Nombre sans zéros inutiles (format « g » de Python) : « 12,5 », « 20 ».
pub fn decimal_g(valeur: Option<f64>) -> String {
    valeur.map_or(String::new(), |v| chiffres(&format_g(v)))
}
pub fn format_g(v: f64) -> String {
    if v == 0.0 {
        return "0".into();
    }
    let exposant = v.abs().log10().floor() as i32;
    let t = format!("{:.*}", (5 - exposant).max(0) as usize, v);
    if t.contains('.') { t.trim_end_matches('0').trim_end_matches('.').to_string() } else { t }
}

pub fn aujourd_hui() -> NaiveDate {
    chrono::Local::now().date_naive()
}

/// Accepte un texte ISO ou un texte libre (12/03/2024, 12 mars 2024…).
pub fn en_date(texte: &str) -> Option<NaiveDate> {
    if texte.is_empty() {
        return None;
    }
    let o = texte.as_bytes();
    if texte.chars().count() == 10 && o.get(4) == Some(&b'-') {
        if let Ok(d) = NaiveDate::parse_from_str(texte, "%Y-%m-%d") {
            return Some(d);
        }
    }
    lire_date(texte)
}
pub fn iso(d: NaiveDate) -> String {
    format!("{:04}-{:02}-{:02}", d.year(), d.month(), d.day())
}
pub fn date_fr(d: Option<NaiveDate>) -> String {
    d.map_or("—".into(), |d| format!("{:02}/{:02}/{:04}", d.day(), d.month(), d.year()))
}
/// La même chose à partir d'un texte de la base.
pub fn date_fr_t(texte: &str) -> String {
    date_fr(en_date(texte))
}
/// Pour un champ à remplir ou une ligne facultative : rien plutôt que « — ».
pub fn date_ou_vide(texte: &str) -> String {
    en_date(texte).map_or(String::new(), |d| date_fr(Some(d)))
}
pub fn date_longue(d: Option<NaiveDate>) -> String {
    let Some(d) = d else { return "—".into() };
    let l = i18n::actuelle();
    i18n::remplir(&l.date_longue, &[l.jours[d.weekday().num_days_from_monday() as usize].clone(), d.day().to_string(),
        l.mois[d.month0() as usize].clone(), d.year().to_string()])
}

fn date_valide(annee: i32, mois: u32, jour: u32) -> Option<NaiveDate> {
    let annee = if annee < 100 { if annee < 70 { 2000 + annee } else { 1900 + annee } } else { annee };
    NaiveDate::from_ymd_opt(annee, mois, jour).filter(|d| (1990..=2100).contains(&d.year()))
}

/// Toutes les dates d'un texte, avec leur position (en octets), dans l'ordre d'apparition.
pub fn trouver_dates(texte: &str) -> Vec<(usize, NaiveDate)> {
    let mut trouvees: Vec<(usize, NaiveDate)> = vec![];
    let n = |m: &Capt, i: usize| m.get(i).and_then(|x| entier(x.as_str())).unwrap_or(0) as i32;
    let mut noter = |r: &RegexF, f: &dyn Fn(&Capt) -> Option<NaiveDate>| {
        for m in r.captures_iter(texte).flatten() {
            if let Some(d) = f(&m) {
                trouvees.push((m.get(0).unwrap().start(), d));
            }
        }
    };
    noter(ref_!(r"(?<!\d)(\d{4})-(\d{1,2})-(\d{1,2})(?!\d)"), &|m| date_valide(n(m, 1), n(m, 2) as u32, n(m, 3) as u32));
    noter(ref_!(r"(?<!\d)(\d{1,2})\s?[/.\-]\s?(\d{1,2})\s?[/.\-]\s?(\d{4}|\d{2})(?!\d)"), &|m| date_valide(n(m, 3), n(m, 2) as u32, n(m, 1) as u32));
    // « 6 janv. 2026 », « 14 nov 2024 », « 1er sept. 2025 », et les espaces mangés par la lecture des photos (« 6 janv.2026 »).
    noter(ref_!(r"(?<!\d)(\d{1,2})(?:er)?\s*([a-zéûôA-ZÉÛÔ]{3,9})\s*\.?\s*,?\s*(\d{4})(?!\d)"),
        &|m| date_valide(n(m, 3), numero_mois(&sans_accents(&m[2]))?, n(m, 1) as u32));
    noter(ref_!(r"\b([A-Za-z]{3,9})\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})(?!\d)"),
        &|m| date_valide(n(m, 3), numero_mois(&sans_accents(&m[1]))?, n(m, 2) as u32));
    trouvees.sort_by_key(|t| t.0);
    trouvees.dedup_by_key(|t| t.0);
    trouvees
}
pub fn lire_date(texte: &str) -> Option<NaiveDate> {
    trouver_dates(texte).first().map(|x| x.1)
}

/// Un nombre entier écrit avec les chiffres de n'importe quelle écriture (« ٣ », « ३ »), comme int() de Python.
pub fn entier(texte: &str) -> Option<i64> {
    chiffres_latins(texte).trim().parse().ok()
}
pub fn chiffres_latins(texte: &str) -> String {
    if texte.is_ascii() {
        return texte.into();
    }
    // Les blocs de chiffres décimaux d'Unicode commencent tous à un zéro, suivi des neuf autres.
    const ZEROS: [u32; 22] = [0x660, 0x6F0, 0x7C0, 0x966, 0x9E6, 0xA66, 0xAE6, 0xB66, 0xBE6, 0xC66, 0xCE6, 0xD66, 0xE50, 0xED0, 0xF20, 0x1040,
        0x17E0, 0x1810, 0xA8D0, 0xA900, 0xFF10, 0x19D0];
    texte.chars().map(|c| ZEROS.iter().find(|z| (**z..**z + 10).contains(&(c as u32))).map_or(c, |z| char::from(b'0' + (c as u32 - z) as u8))).collect()
}

/// « 1 234,56 € », « 1,234.56 », « 12.5 » -> nombre. None si illisible.
pub fn lire_montant(texte: &str) -> Option<f64> {
    let t = chiffres_latins(texte).replace(['\u{202f}', '\u{a0}'], " ").replace('−', "-");
    let t: String = t.chars().filter(|c| c.is_ascii_digit() || matches!(c, ',' | '.' | '-' | ' ')).collect();
    let t = t.trim();
    if !t.contains(|c: char| c.is_ascii_digit()) {
        return None;
    }
    let negatif = t.starts_with('-');
    let mut t = t.replace(['-', ' '], "");
    match (t.rfind(','), t.rfind('.')) {
        // Le dernier séparateur est celui des décimales.
        (Some(v), Some(p)) if v > p => t = t.replace('.', "").replace(',', "."),
        (Some(_), Some(_)) => t = t.replace(',', ""),
        // « 1,234 » (milliers anglais) est rare en France : virgule décimale, sauf s'il y en a plusieurs.
        (Some(_), None) => t = if t.matches(',').count() > 1 { t.replace(',', "") } else { t.replace(',', ".") },
        (None, Some(p)) if t.matches('.').count() > 1 || (t.len() - p - 1 == 3 && t.len() > 5) => t = t.replace('.', ""),
        _ => {}
    }
    let v: f64 = t.parse().ok()?;
    if !v.is_finite() || v > MONTANT_MAXIMUM { None } else { Some(if negatif { -v } else { v }) }
}

/// Montant tapé dans l'appli : 1234 s'écrit « 1,234 » en anglais et « 1.234 » en espagnol, en allemand et en italien.
pub fn lire_saisie(texte: &str) -> Option<f64> {
    let mut t = texte.replace('٫', ".").replace('٬', "").replace('،', ",");
    if i18n::langue() != "fr" {
        t = chiffres_latins(&t);
        let m = i18n::milliers();
        static PAR_SEPARATEUR: LazyLock<Vec<(&str, RegexF)>> = LazyLock::new(|| [",", ".", "\u{a0}"].into_iter()
            .map(|s| (s, RegexF::new(&format!(r"(?<![\d.,])[1-9]\d{{0,2}}(?:{}\d{{3}})+(?!\d)", regex::escape(s))).unwrap())).collect());
        if let Some((_, r)) = PAR_SEPARATEUR.iter().find(|x| x.0 == m) {
            t = r.replace_all(&t, |c: &Capt| c[0].replace(m, "")).into_owned();
        }
    }
    lire_montant(&t)
}

pub fn pluriel(nombre: i64, mot: &str) -> String {
    pluriel_m(nombre, mot, &format!("{mot}s"))
}
pub fn pluriel_m(nombre: i64, mot: &str, mot_pluriel: &str) -> String {
    i18n::compter(nombre, mot).unwrap_or_else(|| format!("{nombre} {}", if nombre.abs() > 1 { mot_pluriel } else { mot }))
}

/// Les `n` premiers caractères (et non octets).
pub fn debut(texte: &str, n: usize) -> &str {
    texte.char_indices().nth(n).map_or(texte, |(i, _)| &texte[..i])
}
pub fn longueur(texte: &str) -> usize {
    texte.chars().count()
}

/// Nom de fichier sans caractères interdits sous Windows.
pub fn nom_fichier_sur(nom: &str, max: usize) -> String {
    let bords = |c: char| c == ' ' || c == '.';
    let propre: String = nom.chars().filter(|c| !('\u{2066}'..='\u{2069}').contains(c))
        .map(|c| if c < ' ' || r#"<>:"/\|?*"#.contains(c) { '_' } else { c }).collect();
    let mut propre = propre.trim_matches(bords).to_string();
    if longueur(&propre) > max {
        // nom trop long : on raccourcit le nom, jamais l'extension
        propre = match propre.rsplit_once('.') {
            Some((d, e)) if (1..=10).contains(&longueur(e)) => format!("{}.{e}", debut(d, max - longueur(e) - 1).trim_end_matches(bords)),
            _ => debut(&propre, max).trim_end_matches(bords).to_string(),
        };
    }
    if propre.is_empty() { "fichier".into() } else { propre }
}

pub fn echapper(texte: &str) -> String {
    texte.replace('&', "&amp;").replace('<', "&lt;").replace('>', "&gt;").replace('"', "&quot;").replace('\'', "&#x27;")
}

/// Sépare au motif et enlève les morceaux vides.
pub fn morceaux<'a>(r: &Regex, texte: &'a str) -> Vec<&'a str> {
    r.split(texte).filter(|x| !x.is_empty()).collect()
}

// ── Textes à la manière de Python (positions en caractères, pas en octets) ──

/// Les lignes d'un texte, coupées aussi aux sauts de page et aux séparateurs Unicode.
pub fn lignes(texte: &str) -> Vec<&str> {
    let mut v: Vec<&str> = texte.split_inclusive(|c| matches!(c, '\n' | '\u{b}' | '\u{c}' | '\u{1c}'..='\u{1e}' | '\u{85}' | '\u{2028}' | '\u{2029}' | '\r')).collect();
    // « \r\n » ne compte qu'une fois
    let mut i = 1;
    while i < v.len() {
        if v[i] == "\n" && v[i - 1].ends_with('\r') { v.remove(i); } else { i += 1; }
    }
    v.into_iter().map(|l| l.trim_end_matches(|c| matches!(c, '\n' | '\u{b}' | '\u{c}' | '\u{1c}'..='\u{1e}' | '\u{85}' | '\u{2028}' | '\u{2029}' | '\r'))).collect()
}
/// Rang du caractère qui commence à cet octet.
pub fn rang(texte: &str, octet: usize) -> usize {
    texte[..octet].chars().count()
}
fn octet(texte: &str, rang: usize) -> usize {
    texte.char_indices().nth(rang).map_or(texte.len(), |(i, _)| i)
}
/// Les caractères de rang `a` à `b` (exclu).
pub fn tranche(texte: &str, a: usize, b: usize) -> &str {
    if b <= a {
        return "";
    }
    let reste = &texte[octet(texte, a)..];
    &reste[..octet(reste, b - a)]
}
pub fn a_partir(texte: &str, a: usize) -> &str {
    &texte[octet(texte, a)..]
}
pub fn compte(r: &Regex, texte: &str) -> usize {
    r.find_iter(texte).count()
}
pub fn espaces_simples(texte: &str) -> String {
    crate::re!(r"\s+").replace_all(texte, " ").into_owned()
}
/// « LEROY MERLIN » -> « Leroy Merlin ».
pub fn titre(texte: &str) -> String {
    let mut avant = false;
    texte.chars().flat_map(|c| {
        let lettre = c.is_lowercase() || c.is_uppercase();
        let v: Vec<char> = if !lettre { vec![c] } else if avant { c.to_lowercase().collect() } else { c.to_uppercase().collect() };
        avant = lettre;
        v
    }).collect()
}
pub fn tout_en_majuscules(texte: &str) -> bool {
    texte.chars().any(char::is_uppercase) && !texte.chars().any(char::is_lowercase)
}

/// Ressemblance de deux textes, de 0 à 1 : la même mesure que l'appli habituelle (difflib.SequenceMatcher).
pub fn ressemblance(a: &str, b: &str) -> f64 {
    let (a, b): (Vec<char>, Vec<char>) = (a.chars().collect(), b.chars().collect());
    if a.is_empty() && b.is_empty() {
        return 1.0;
    }
    let mut ou: std::collections::HashMap<char, Vec<usize>> = std::collections::HashMap::new();
    for (j, c) in b.iter().enumerate() {
        ou.entry(*c).or_default().push(j);
    }
    if b.len() >= 200 {
        ou.retain(|_, v| v.len() <= b.len() / 100 + 1);
    }
    let (mut pile, mut communs) = (vec![(0, a.len(), 0, b.len())], 0);
    let mut rangs = vec![0usize; b.len() + 1];
    while let Some((a0, a1, b0, b1)) = pile.pop() {
        let (mut mi, mut mj, mut k) = (a0, b0, 0);
        rangs[b0..=b1].fill(0);
        for i in a0..a1 {
            let mut neuf = vec![];
            for &j in ou.get(&a[i]).map(Vec::as_slice).unwrap_or(&[]) {
                if j < b0 { continue; }
                if j >= b1 { break; }
                let n = if j > b0 { rangs[j - 1] } else { 0 } + 1;
                neuf.push((j, n));
                if n > k {
                    (mi, mj, k) = (i + 1 - n, j + 1 - n, n);
                }
            }
            rangs[b0..=b1].fill(0);
            for (j, n) in neuf {
                rangs[j] = n;
            }
        }
        while mi > a0 && mj > b0 && a[mi - 1] == b[mj - 1] {
            (mi, mj, k) = (mi - 1, mj - 1, k + 1);
        }
        while mi + k < a1 && mj + k < b1 && a[mi + k] == b[mj + k] {
            k += 1;
        }
        if k > 0 {
            communs += k;
            if a0 < mi && b0 < mj { pile.push((a0, mi, b0, mj)); }
            if mi + k < a1 && mj + k < b1 { pile.push((mi + k, a1, mj + k, b1)); }
        }
    }
    2.0 * communs as f64 / (a.len() + b.len()) as f64
}
/// Mots simples (lettres et chiffres sans accents), séparés par une espace.
pub fn mots_simples(texte: &str) -> String {
    crate::re!(r"[a-z0-9]+").find_iter(&sans_accents(texte)).map(|m| m.as_str()).collect::<Vec<_>>().join(" ")
}
