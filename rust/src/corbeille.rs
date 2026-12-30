//! Pendant une suppression annulable, les fichiers effacés sont mis de côté au lieu d'être détruits, pour que « Annuler »
//! puisse les remettre. La corbeille est vidée au démarrage suivant (les fichiers de plus d'une heure).

use crate::chemins;
use crate::erreur::R;
use parking_lot::Mutex;
use std::path::{Path, PathBuf};
use std::time::{Duration, SystemTime};

pub type Deplaces = Vec<(PathBuf, PathBuf)>;
static EN_COURS: Mutex<Option<Deplaces>> = Mutex::new(None);
static COPIES: Mutex<Vec<PathBuf>> = Mutex::new(vec![]); // fichiers rangés pendant l'opération en cours

fn dossier() -> PathBuf {
    let d = chemins::dossier_donnees().join("corbeille");
    let _ = std::fs::create_dir_all(&d);
    d
}
pub fn commencer() {
    *EN_COURS.lock() = Some(vec![]);
}
pub fn terminer() -> Deplaces {
    EN_COURS.lock().take().unwrap_or_default()
}
fn deplacer(de: &Path, vers: &Path) -> std::io::Result<()> {
    std::fs::rename(de, vers).or_else(|_| std::fs::copy(de, vers).and_then(|_| std::fs::remove_file(de)))
}
/// Supprime un fichier ; pendant une suppression annulable, il est seulement mis à la corbeille.
pub fn effacer(chemin: &Path) {
    if !chemin.is_file() {
        return;
    }
    let mut e = EN_COURS.lock();
    let Some(liste) = e.as_mut() else {
        let _ = std::fs::remove_file(chemin);
        return;
    };
    let quand = SystemTime::now().duration_since(SystemTime::UNIX_EPOCH).map_or(0, |d| d.as_nanos());
    let cible = dossier().join(format!("{quand}_{}", chemins::nom(chemin)));
    if deplacer(chemin, &cible).is_ok() {
        liste.push((chemin.into(), cible));
    }
}
/// Un fichier vient d'être rangé dans les données : il repartira si l'opération en cours échoue.
pub fn copie(chemin: &Path) {
    COPIES.lock().push(chemin.into());
}
/// Fichiers d'une opération « tout ou rien » : si elle échoue, ceux qu'elle a rangés sont retirés et ceux qu'elle a
/// effacés reviennent.
pub fn operation<T>(action: impl FnOnce() -> R<T>) -> R<T> {
    let (annulable, repere) = {
        let mut e = EN_COURS.lock();
        let annulable = e.is_some();
        (annulable, e.get_or_insert_with(Vec::new).len())
    };
    COPIES.lock().clear();
    let resultat = action();
    if resultat.is_err() {
        for c in COPIES.lock().iter() {
            let _ = std::fs::remove_file(c);
        }
        let retires = EN_COURS.lock().as_mut().map(|l| l.split_off(repere)).unwrap_or_default();
        restaurer(&retires);
    } else if !annulable {
        for (_, cible) in EN_COURS.lock().iter().flatten() {
            let _ = std::fs::remove_file(cible); // tenu par un autre programme : vidé à un prochain démarrage
        }
    }
    COPIES.lock().clear();
    if !annulable {
        *EN_COURS.lock() = None;
    }
    resultat
}
pub fn restaurer(deplaces: &[(PathBuf, PathBuf)]) {
    for (origine, cible) in deplaces {
        if let Some(d) = origine.parent() {
            let _ = std::fs::create_dir_all(d);
        }
        let _ = deplacer(cible, origine);
    }
}
pub fn vider(age: Duration) {
    for f in chemins::motif(&dossier(), "", "") {
        if std::fs::metadata(&f).and_then(|m| m.modified()).ok().and_then(|t| t.elapsed().ok()).is_some_and(|a| a > age) {
            let _ = std::fs::remove_file(f);
        }
    }
}
