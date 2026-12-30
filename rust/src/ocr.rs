//! Lecture des photos et des pages scannées, avec Tesseract (livré avec l'appli, hors ligne).

use crate::erreur::{Erreur, R};
use crate::pdf::Image;
use crate::{chemins, pdf, tr};
use std::ffi::{c_char, c_int, c_void, CStr, CString};
use std::path::PathBuf;
use std::sync::OnceLock;

pub const LANGUE: &str = "fra";
type H = *mut c_void;

struct Fonctions {
    creer: unsafe extern "C" fn() -> H,
    ouvrir: unsafe extern "C" fn(H, *const c_char, *const c_char) -> c_int,
    segmentation: unsafe extern "C" fn(H, c_int),
    regler: unsafe extern "C" fn(H, *const c_char, *const c_char) -> c_int,
    image: unsafe extern "C" fn(H, *const u8, c_int, c_int, c_int, c_int),
    resolution: unsafe extern "C" fn(H, c_int),
    texte: unsafe extern "C" fn(H) -> *mut c_char,
    confiance: unsafe extern "C" fn(H) -> c_int,
    reconnaitre: unsafe extern "C" fn(H, H) -> c_int,
    iterateur: unsafe extern "C" fn(H) -> H,
    it_texte: unsafe extern "C" fn(H, c_int) -> *mut c_char,
    it_page: unsafe extern "C" fn(H) -> H,
    it_debut: unsafe extern "C" fn(H, c_int) -> c_int,
    it_cadre: unsafe extern "C" fn(H, c_int, *mut c_int, *mut c_int, *mut c_int, *mut c_int) -> c_int,
    it_suivant: unsafe extern "C" fn(H, c_int) -> c_int,
    it_fermer: unsafe extern "C" fn(H),
    liberer: unsafe extern "C" fn(*mut c_char),
    version: unsafe extern "C" fn() -> *const c_char,
    fermer: unsafe extern "C" fn(H),
}

fn fonctions() -> Result<&'static Fonctions, String> {
    static F: OnceLock<Result<Fonctions, String>> = OnceLock::new();
    F.get_or_init(|| {
        let chemin = chemins::motif(chemins::livre("mupdfcpp64.dll").parent().unwrap_or(&PathBuf::new()), "tesseract", ".dll").pop().ok_or("tesseract.dll")?;
        let dll = Box::leak(Box::new(pdf::bibliotheque(&chemin)?)); // gardée tant que l'appli est ouverte
        macro_rules! f { ($n:literal) => { *unsafe { dll.get($n) }.map_err(|e| e.to_string())? } }
        Ok(Fonctions {
            creer: f!(b"TessBaseAPICreate"), ouvrir: f!(b"TessBaseAPIInit3"), segmentation: f!(b"TessBaseAPISetPageSegMode"), regler: f!(b"TessBaseAPISetVariable"),
            image: f!(b"TessBaseAPISetImage"), resolution: f!(b"TessBaseAPISetSourceResolution"), texte: f!(b"TessBaseAPIGetUTF8Text"), confiance: f!(b"TessBaseAPIMeanTextConf"),
            reconnaitre: f!(b"TessBaseAPIRecognize"), iterateur: f!(b"TessBaseAPIGetIterator"), it_texte: f!(b"TessResultIteratorGetUTF8Text"),
            it_page: f!(b"TessResultIteratorGetPageIterator"), it_debut: f!(b"TessPageIteratorIsAtBeginningOf"), it_cadre: f!(b"TessPageIteratorBoundingBox"),
            it_suivant: f!(b"TessResultIteratorNext"), it_fermer: f!(b"TessResultIteratorDelete"), liberer: f!(b"TessDeleteText"), version: f!(b"TessVersion"), fermer: f!(b"TessBaseAPIDelete"),
        })
    }).as_ref().map_err(Clone::clone)
}

/// Chemin Windows « 8.3 » sans accents (Tesseract n'ouvre pas les chemins accentués).
fn chemin_court(chemin: &str) -> String {
    use windows::{core::HSTRING, Win32::Storage::FileSystem::GetShortPathNameW};
    let mut t = [0u16; 1024];
    let n = unsafe { GetShortPathNameW(&HSTRING::from(chemin), Some(&mut t)) } as usize;
    if n > 0 && n < t.len() { String::from_utf16_lossy(&t[..n]) } else { chemin.into() }
}
/// Dossier des données de langue livrées avec l'appli, sous une forme lisible par Tesseract.
fn dossier_tessdata() -> Option<String> {
    let nom = format!("{LANGUE}.traineddata");
    let dossier = chemins::livre("tessdata");
    if !dossier.join(&nom).is_file() {
        return None;
    }
    let mut chemin = dossier.to_string_lossy().into_owned();
    if !chemin.is_ascii() {
        chemin = chemin_court(&chemin);
    }
    if !chemin.is_ascii() {
        // Dernier recours : copie dans un dossier temporaire au nom simple.
        let cible = std::env::temp_dir().join("purchasekeeper_tessdata");
        std::fs::create_dir_all(&cible).ok()?;
        if !cible.join(&nom).is_file() {
            std::fs::copy(dossier.join(&nom), cible.join(&nom)).ok()?;
        }
        chemin = chemin_court(&cible.to_string_lossy());
    }
    Some(chemin)
}

/// (disponible, explication) pour l'affichage dans les Réglages et la page Factures.
pub fn etat() -> (bool, String) {
    if dossier_tessdata().is_none() {
        return (false, tr!("Données de langue française introuvables (fra.traineddata)."));
    }
    match fonctions() {
        Ok(f) => (true, tr!("Tesseract {0} intégré, français, hors ligne.", unsafe { CStr::from_ptr((f.version)()) }.to_string_lossy())),
        Err(_) => (false, tr!("Tesseract n'est pas disponible : les images et PDF scannés ne peuvent pas être lus. Installez-le avec la commande « winget install UB-Mannheim.TesseractOCR » puis relancez l'appli.")),
    }
}

pub const BLOC: c_int = 6; // un seul bloc de texte
pub const LIGNE: c_int = 7; // une seule ligne
const RIL_LIGNE: c_int = 2;
const RIL_MOT: c_int = 3;

/// Un mot lu et son cadre (x0, y0, x1, y1).
pub type MotLu = (String, [i32; 4]);

/// Moteur ouvert le temps de lire un fichier.
pub struct Ocr {
    h: H,
    f: &'static Fonctions,
}
impl Ocr {
    pub fn ouvrir(segmentation: c_int) -> R<Self> {
        let refus = || Erreur::refus(etat().1);
        let (dossier, f) = (dossier_tessdata().ok_or_else(refus)?, fonctions().map_err(|_| refus())?);
        let (dossier, langue) = (CString::new(dossier).unwrap_or_default(), CString::new(LANGUE).unwrap());
        unsafe {
            let o = Self { h: (f.creer)(), f };
            if (f.ouvrir)(o.h, dossier.as_ptr(), langue.as_ptr()) != 0 {
                return Err(refus());
            }
            (f.segmentation)(o.h, segmentation);
            Ok(o)
        }
    }
    pub fn regler(&self, nom: &CStr, valeur: &CStr) {
        unsafe { (self.f.regler)(self.h, nom.as_ptr(), valeur.as_ptr()) };
    }
    fn montrer(&self, i: &Image, resolution: bool) {
        unsafe {
            (self.f.image)(self.h, i.octets.as_ptr(), i.w as c_int, i.h as c_int, i.n as c_int, (i.w * i.n) as c_int);
            if resolution {
                (self.f.resolution)(self.h, 300);
            }
        }
    }
    unsafe fn prendre(&self, t: *mut c_char) -> String {
        if t.is_null() {
            return String::new();
        }
        let s = CStr::from_ptr(t).to_string_lossy().into_owned();
        (self.f.liberer)(t);
        s
    }
    /// Texte d'une image en gris, et confiance moyenne de 0 à 100.
    pub fn lire(&self, i: &Image, resolution: bool) -> (String, i32) {
        if i.w == 0 || i.h == 0 {
            return (String::new(), 0);
        }
        self.montrer(i, resolution);
        unsafe { (self.prendre((self.f.texte)(self.h)), (self.f.confiance)(self.h)) }
    }
    /// Mots de chaque ligne lue, avec leur cadre.
    pub fn lignes(&self, i: &Image) -> Vec<Vec<MotLu>> {
        self.montrer(i, false);
        let (mut lignes, mut mots) = (vec![], vec![]);
        unsafe {
            (self.f.reconnaitre)(self.h, std::ptr::null_mut());
            let it = (self.f.iterateur)(self.h);
            if it.is_null() {
                return lignes;
            }
            let page = (self.f.it_page)(it);
            loop {
                if (self.f.it_debut)(page, RIL_LIGNE) != 0 && !mots.is_empty() {
                    lignes.push(std::mem::take(&mut mots));
                }
                let (texte, mut b) = (self.prendre((self.f.it_texte)(it, RIL_MOT)), [0; 4]);
                let [x0, y0, x1, y1] = &mut b;
                if (self.f.it_cadre)(page, RIL_MOT, x0, y0, x1, y1) != 0 && !texte.is_empty() {
                    mots.push((texte, b));
                }
                if (self.f.it_suivant)(it, RIL_MOT) == 0 {
                    break;
                }
            }
            (self.f.it_fermer)(it);
        }
        if !mots.is_empty() {
            lignes.push(mots);
        }
        lignes
    }
}
impl Drop for Ocr {
    fn drop(&mut self) {
        unsafe { (self.f.fermer)(self.h) }
    }
}
