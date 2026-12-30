//! Sauvegarde automatique sur un autre disque : une fois par semaine, quand l'appli est ouverte et le disque branché.
//!
//! La même sauvegarde complète que dans les Réglages, écrite sous un nom provisoire, relue en entier, puis seulement mise à
//! sa place. Le disque est reconnu à son numéro : si sa lettre change, il est retrouvé, et rien n'est écrit sur un autre.

use crate::erreur::R;
use crate::json::*;
use crate::securite::Coffre;
use crate::{chemins, echanges, re};
use chrono::{Duration, Local, NaiveDateTime};
use std::path::{Component, Path, PathBuf};
use windows::core::HSTRING;
use windows::Win32::Storage::FileSystem::*;

const INTERVALLE: Duration = Duration::days(7);
const RETARD: Duration = Duration::days(21); // au-delà, on demande de brancher le disque
const GARDEES: usize = 8; // deux mois de sauvegardes
const PROVISOIRE: &str = "PurchaseKeeper_en_cours.zip";

fn racine(dossier: &Path) -> PathBuf {
    dossier.components().take_while(|c| matches!(c, Component::Prefix(_) | Component::RootDir)).collect()
}
/// Numéro du disque (donné au formatage), ou rien s'il n'est pas branché.
fn numero_volume(dossier: &Path) -> Option<u32> {
    let mut numero = 0;
    unsafe { GetVolumeInformationW(&HSTRING::from(racine(dossier).as_os_str()), None, Some(&mut numero), None, None, None) }.ok()?;
    Some(numero)
}
/// Numéro du disque matériel : deux partitions d'un même disque ont le même.
fn disque_physique(dossier: &Path) -> Option<u32> {
    use windows::Win32::{Foundation::CloseHandle, System::IO::DeviceIoControl};
    let r = racine(dossier).to_string_lossy().into_owned();
    let lettre = re!(r"^[A-Za-z]:").find(&r)?.as_str().to_string();
    unsafe {
        let h = CreateFileW(&HSTRING::from(format!(r"\\.\{lettre}")), 0, FILE_SHARE_READ | FILE_SHARE_WRITE, None, OPEN_EXISTING, FILE_FLAGS_AND_ATTRIBUTES(0), None).ok()?;
        let (mut sortie, mut lu) = ([0u32; 3], 0);
        let ok = DeviceIoControl(h, 0x2D1080, None, 0, Some(sortie.as_mut_ptr().cast()), 12, Some(&mut lu), None); // IOCTL_STORAGE_GET_DEVICE_NUMBER
        let _ = CloseHandle(h);
        ok.ok().map(|()| sortie[1])
    }
}
pub fn meme_disque(dossier: &Path) -> bool {
    let ici = chemins::dossier_donnees();
    match (disque_physique(&ici), disque_physique(dossier)) {
        (Some(a), Some(b)) => a == b,
        _ => racine(dossier) == racine(&ici),
    }
}
pub fn definir(dossier: Option<&Path>) -> R<()> {
    let mut c = chemins::lire_config();
    c.retain(|k, _| !k.starts_with("copie_"));
    if let Some(d) = dossier {
        c.insert("copie_dossier".into(), d.to_string_lossy().into_owned().into());
        c.insert("copie_volume".into(), json!(numero_volume(d)));
    }
    chemins::ecrire_config(&c)
}
pub fn choisi() -> Option<PathBuf> {
    chemins::lire_config().get("copie_dossier").and_then(Value::as_str).filter(|d| !d.is_empty()).map(PathBuf::from)
}
pub fn derniere() -> Option<NaiveDateTime> {
    NaiveDateTime::parse_from_str(chemins::lire_config().get("copie_derniere")?.as_str()?, "%Y-%m-%d %H:%M:%S").ok()
}
pub fn noter_reussie(quand: NaiveDateTime) -> R<()> {
    chemins::regler("copie_derniere", quand.format("%Y-%m-%d %H:%M:%S").to_string().into())
}
/// Vrai si la dernière a une semaine (ou si l'horloge du PC a reculé).
pub fn a_faire(maintenant: NaiveDateTime) -> bool {
    choisi().is_some() && derniere().is_none_or(|f| !(Duration::zero()..INTERVALLE).contains(&(maintenant - f)))
}
pub fn en_retard(maintenant: NaiveDateTime) -> bool {
    choisi().is_some() && derniere().is_some_and(|f| maintenant - f >= RETARD)
}
/// Le dossier choisi, s'il est accessible, même si la lettre du disque a changé. Jamais créé.
pub fn trouver() -> Option<PathBuf> {
    let dossier = choisi()?;
    let Some(numero) = chemins::lire_config().get("copie_volume").and_then(Value::as_u64).map(|n| n as u32) else { return dossier.is_dir().then_some(dossier) };
    if numero_volume(&dossier) == Some(numero) {
        return dossier.is_dir().then_some(dossier);
    }
    if dossier.to_string_lossy().starts_with(r"\\") {
        return None;
    }
    let reste = dossier.strip_prefix(racine(&dossier)).ok()?;
    let lettres = unsafe { GetLogicalDrives() };
    (2..26u8).filter(|i| lettres >> i & 1 == 1).map(|i| PathBuf::from(format!("{}:\\", (b'A' + i) as char))) // sans A: et B: (disquettes)
        .find(|r| numero_volume(r) == Some(numero) && r.join(reste).is_dir()).map(|r| r.join(reste))
}
/// Écrit la sauvegarde, la relit en entier, puis la met en place et retire les plus anciennes. Pour un autre fil que celui de
/// la fenêtre : `octets` et `coffre` sont pris avant.
pub fn sauvegarder(dossier: &Path, octets: &[u8], coffre: &Coffre) -> R<PathBuf> {
    let provisoire = dossier.join(PROVISOIRE);
    let cible = dossier.join(format!("PurchaseKeeper_{}.zip", Local::now().format("%Y-%m-%d")));
    let r = echanges::sauvegarder(&provisoire, octets, coffre).and_then(|()| echanges::verifier(&provisoire, "", Some(coffre))).and_then(|()| Ok(std::fs::rename(&provisoire, &cible)?));
    for reste in [chemins::a_cote(&provisoire, ".ecriture"), provisoire] {
        let _ = std::fs::remove_file(reste);
    }
    r?;
    let mut anciennes = chemins::motif(dossier, "PurchaseKeeper_", ".zip");
    anciennes.retain(|f| re!(r"^PurchaseKeeper_\d{4}-\d{2}-\d{2}\.zip$").is_match(&chemins::nom(f)) && *f != cible);
    for f in &anciennes[..(anciennes.len() + 1).saturating_sub(GARDEES)] {
        let _ = std::fs::remove_file(f);
    }
    Ok(cible)
}
