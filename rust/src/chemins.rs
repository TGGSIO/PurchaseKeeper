//! Emplacements des fichiers de l'appli.
//!
//! La version Rust a SON dossier (`%LOCALAPPDATA%\PurchaseKeeper Rust`) : elle ne touche jamais à celui de l'appli
//! habituelle. Dans la base, les fichiers sont enregistrés en chemin relatif au dossier des données.

use crate::erreur::R;
use serde_json::{Map, Value};
use std::io::Write;
use std::path::{Path, PathBuf};
use std::time::Duration;

pub const NOM_DOSSIER: &str = "PurchaseKeeper Rust";
pub const NOM_BASE: &str = "inventaire.db";
pub const SOUS_DOSSIERS: [&str; 4] = ["factures", "photos", "pieces", "sauvegardes"];
pub const ATTENTE: &str = "attente"; // factures « À vérifier », créé à la première
/// Variable utilisée par les essais pour ne jamais toucher aux vraies données.
pub const VAR_DOSSIER_TEST: &str = "INVENTAIRE_DOSSIER";

/// Un antivirus ou une synchronisation tient parfois un fichier un court instant : on réessaie (1 s environ).
pub fn patienter<T>(mut action: impl FnMut() -> std::io::Result<T>) -> std::io::Result<T> {
    for n in 0..7 {
        match action() {
            // 32 : fichier tenu par un autre programme
            Err(e) if e.kind() == std::io::ErrorKind::PermissionDenied || e.raw_os_error() == Some(32) => std::thread::sleep(Duration::from_millis(30 * (n + 1))),
            autre => return autre,
        }
    }
    action()
}

/// Écrit à côté, attend que ce soit vraiment sur le disque, puis remplace : après une coupure de courant, le fichier est
/// l'ancien ou le nouveau, jamais vide ni à moitié écrit.
pub fn ecrire_fichier(chemin: &Path, contenu: &[u8]) -> std::io::Result<()> {
    let provisoire = a_cote(chemin, ".ecriture");
    {
        let mut f = std::fs::File::create(&provisoire)?;
        f.write_all(contenu)?;
        f.sync_all()?;
    }
    patienter(|| std::fs::rename(&provisoire, chemin))
}
pub fn a_cote(chemin: &Path, suffixe: &str) -> PathBuf {
    let mut nom = chemin.file_name().unwrap_or_default().to_os_string();
    nom.push(suffixe);
    chemin.with_file_name(nom)
}
pub fn nom(chemin: &Path) -> String {
    chemin.file_name().unwrap_or_default().to_string_lossy().into_owned()
}
/// Extension en minuscules, sans le point.
pub fn extension(chemin: &Path) -> String {
    chemin.extension().unwrap_or_default().to_string_lossy().to_lowercase()
}

pub fn dossier_base() -> PathBuf {
    let d = match std::env::var_os(VAR_DOSSIER_TEST).filter(|x| !x.is_empty()) {
        Some(force) => PathBuf::from(force),
        None => dossier_local().join(NOM_DOSSIER),
    };
    let _ = std::fs::create_dir_all(&d);
    d
}
pub fn dossier_local() -> PathBuf {
    std::env::var_os("LOCALAPPDATA").filter(|x| !x.is_empty()).map(PathBuf::from).unwrap_or_else(|| profil().join("AppData").join("Local"))
}
pub fn profil() -> PathBuf {
    std::env::var_os("USERPROFILE").map(PathBuf::from).unwrap_or_else(std::env::temp_dir)
}

pub fn lire_config() -> Map<String, Value> {
    std::fs::read(dossier_base().join("config.json")).ok()
        .and_then(|o| serde_json::from_slice::<Value>(&o).ok()).and_then(|v| v.as_object().cloned()).unwrap_or_default()
}
pub fn ecrire_config(config: &Map<String, Value>) -> R<()> {
    Ok(ecrire_fichier(&dossier_base().join("config.json"), &serde_json::to_vec_pretty(config)?)?)
}
/// Change un seul réglage (`Null` : l'enlève).
pub fn regler(cle: &str, valeur: Value) -> R<()> {
    let mut c = lire_config();
    if valeur.is_null() { c.shift_remove(cle); } else { c.insert(cle.into(), valeur); }
    ecrire_config(&c)
}

fn dossier_choisi() -> Option<PathBuf> {
    lire_config().get("dossier_donnees").and_then(Value::as_str).filter(|x| !x.is_empty()).map(PathBuf::from)
}
/// Le dossier choisi dans les Réglages, s'il n'est pas accessible (disque débranché, dossier renommé).
pub fn dossier_absent() -> Option<PathBuf> {
    dossier_choisi().filter(|d| !d.is_dir())
}
pub fn dossier_donnees() -> PathBuf {
    let mut d = dossier_choisi().unwrap_or_else(dossier_base);
    if std::fs::create_dir_all(&d).is_err() {
        d = dossier_base(); // dossier choisi inaccessible : on retombe sur le dossier de base
    }
    for nom in SOUS_DOSSIERS {
        let _ = std::fs::create_dir_all(d.join(nom));
    }
    d
}
pub fn definir_dossier_donnees(dossier: Option<&Path>) -> R<()> {
    let choix = dossier.filter(|d| *d != dossier_base()).map_or(Value::Null, |d| Value::String(d.to_string_lossy().into_owned()));
    regler("dossier_donnees", choix)
}
pub fn chemin_base() -> PathBuf {
    dossier_donnees().join(NOM_BASE)
}
/// Chemin complet d'un fichier enregistré en relatif dans la base.
pub fn absolu(relatif: &str) -> Option<PathBuf> {
    (!relatif.is_empty()).then(|| dossier_donnees().join(relatif))
}

/// Fichier livré à côté du programme (lecture des PDF et des photos).
pub fn livre(relatif: &str) -> PathBuf {
    let ici = std::env::current_exe().ok().and_then(|p| p.parent().map(Path::to_path_buf)).unwrap_or_default();
    let a_cote = ici.join("moteurs").join(relatif);
    if cfg!(debug_assertions) && !a_cote.exists() { Path::new(env!("CARGO_MANIFEST_DIR")).join("moteurs").join(relatif) } else { a_cote }
}

/// Une ligne dans le journal, sans aucune donnée personnelle.
pub fn journal(texte: &str) {
    if let Ok(mut f) = std::fs::OpenOptions::new().append(true).create(true).open(dossier_base().join("journal.log")) {
        let _ = writeln!(f, "[{}] {texte}", chrono::Local::now().format("%Y-%m-%d %H:%M:%S"));
    }
}

/// Tous les fichiers d'un dossier et de ses sous-dossiers, dans l'ordre des noms.
pub fn fichiers(dossier: &Path) -> Vec<PathBuf> {
    let mut sortie = vec![];
    let Ok(lus) = std::fs::read_dir(dossier) else { return sortie };
    for e in lus.flatten() {
        let p = e.path();
        if p.is_dir() { sortie.extend(fichiers(&p)) } else { sortie.push(p) }
    }
    sortie.sort();
    sortie
}
/// Fichiers ou dossiers d'un dossier dont le nom commence et finit ainsi, dans l'ordre des noms.
pub fn motif(dossier: &Path, debut: &str, fin: &str) -> Vec<PathBuf> {
    let mut v: Vec<PathBuf> = std::fs::read_dir(dossier).map(|l| l.flatten().map(|e| e.path()).collect()).unwrap_or_default();
    v.retain(|p| { let n = nom(p); n.starts_with(debut) && n.ends_with(fin) && n.len() >= debut.len() + fin.len() });
    v.sort();
    v
}
