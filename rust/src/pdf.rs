//! PDF et images, avec MuPDF : la même bibliothèque que l'appli habituelle, donc exactement les mêmes textes.

use crate::chemins;
use crate::erreur::{Erreur, R};
use parking_lot::Mutex;
use std::ffi::{c_char, c_int, c_void, CStr, CString};
use std::path::Path;
use std::sync::OnceLock;

#[repr(C)]
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Cadre {
    pub x0: f32,
    pub y0: f32,
    pub x1: f32,
    pub y1: f32,
}
impl Cadre {
    pub fn largeur(&self) -> f64 {
        (self.x1 - self.x0) as f64
    }
    pub fn hauteur(&self) -> f64 {
        (self.y1 - self.y0) as f64
    }
}
#[repr(C)]
#[derive(Clone, Copy)]
struct Matrice([f32; 6]);

type Recevoir = extern "C" fn(*mut c_void, *const Cadre, *const c_char, usize);
type RecevoirImage = extern "C" fn(*mut c_void, *const u8, c_int, c_int, c_int);
extern "C" {
    fn pk_erreur() -> *const c_char;
    fn pk_charger(dll: *mut c_void) -> c_int;
    fn pk_ouvrir(o: *const u8, n: usize, t: *const c_char, d: *mut *mut c_void, pages: *mut c_int, pdf: *mut c_int, protege: *mut c_int) -> c_int;
    fn pk_fermer(d: *mut c_void);
    fn pk_taille(d: *mut c_void, page: c_int, r: *mut Cadre) -> c_int;
    fn pk_mots(d: *mut c_void, page: c_int, dire: Recevoir, u: *mut c_void) -> c_int;
    fn pk_image(d: *mut c_void, page: c_int, m: *const Matrice, zone: *const Cadre, n: c_int, dire: RecevoirImage, u: *mut c_void) -> c_int;
    fn pk_cuire(d: *mut c_void) -> c_int;
    fn pk_poser_page(cible: *mut c_void, page: c_int, source: *mut c_void, n: c_int, zone: *const Cadre, numero: c_int) -> c_int;
    fn pk_poser_image(cible: *mut c_void, page: c_int, o: *const u8, n: usize, zone: *const Cadre, numero: c_int) -> c_int;
    fn pk_ecrire(d: *mut c_void, secret: *const c_char, createur: *const c_char, dire: extern "C" fn(*mut c_void, *const u8, usize), u: *mut c_void) -> c_int;
}

/// MuPDF ne travaille qu'avec un fil à la fois.
static VERROU: Mutex<()> = Mutex::new(());
static PRET: OnceLock<Result<(), String>> = OnceLock::new();

fn message() -> String {
    unsafe { CStr::from_ptr(pk_erreur()) }.to_string_lossy().into_owned()
}
fn code(c: c_int) -> R<()> {
    if c == 0 { Ok(()) } else { Err(Erreur::autre(message())) }
}
/// Ouvre une bibliothèque livrée, avec les siennes prises dans le même dossier.
pub fn bibliotheque(chemin: &Path) -> Result<libloading::os::windows::Library, String> {
    unsafe { libloading::os::windows::Library::load_with_flags(chemin, libloading::os::windows::LOAD_WITH_ALTERED_SEARCH_PATH) }.map_err(|e| e.to_string())
}
/// Prépare MuPDF (à la première facture, ou en avance pendant que l'on tape son mot de passe).
pub fn preparer() -> R<()> {
    PRET.get_or_init(|| {
        let dll = bibliotheque(&chemins::livre("mupdfcpp64.dll"))?.into_raw();
        let _un = VERROU.lock();
        if unsafe { pk_charger(dll as _) } == 0 { Ok(()) } else { Err(message()) }
    }).clone().map_err(Erreur::autre)
}

pub struct Document {
    d: *mut c_void,
    _octets: Box<[u8]>,
    pub pages: usize,
    pub pdf: bool,
    pub protege: bool,
}
// Chaque appel prend le verrou : le document peut passer d'un fil à l'autre.
unsafe impl Send for Document {}

pub struct Mot {
    pub cadre: Cadre,
    pub texte: String,
}
pub struct Image {
    pub octets: Vec<u8>,
    pub w: usize,
    pub h: usize,
    pub n: usize,
}
impl Image {
    pub fn png(&self) -> Vec<u8> {
        use image::ImageEncoder;
        let mut o = vec![];
        let genre = if self.n == 1 { image::ExtendedColorType::L8 } else { image::ExtendedColorType::Rgb8 };
        image::codecs::png::PngEncoder::new_with_quality(&mut o, image::codecs::png::CompressionType::Fast, image::codecs::png::FilterType::Up)
            .write_image(&self.octets, self.w as u32, self.h as u32, genre).expect("image");
        o
    }
}

impl Document {
    /// `genre` : « pdf », « jpg », « png »…
    pub fn ouvrir(octets: Vec<u8>, genre: &str) -> R<Self> {
        preparer()?;
        if octets.is_empty() {
            return Err(Erreur::autre("Cannot open empty document"));
        }
        let (octets, genre) = (octets.into_boxed_slice(), CString::new(genre).unwrap_or_default());
        let (mut d, mut pages, mut pdf, mut protege) = (std::ptr::null_mut(), 0, 0, 0);
        let _un = VERROU.lock();
        code(unsafe { pk_ouvrir(octets.as_ptr(), octets.len(), genre.as_ptr(), &mut d, &mut pages, &mut pdf, &mut protege) })?;
        Ok(Self { d, _octets: octets, pages: pages.max(0) as usize, pdf: pdf != 0, protege: protege != 0 })
    }
    pub fn taille(&self, page: usize) -> R<Cadre> {
        let mut r = Cadre::default();
        let _un = VERROU.lock();
        code(unsafe { pk_taille(self.d, page as c_int, &mut r) })?;
        Ok(r)
    }
    pub fn mots(&self, page: usize) -> R<Vec<Mot>> {
        extern "C" fn dire(u: *mut c_void, r: *const Cadre, t: *const c_char, n: usize) {
            unsafe {
                let texte = String::from_utf8_lossy(std::slice::from_raw_parts(t as *const u8, n)).into_owned();
                (*(u as *mut Vec<Mot>)).push(Mot { cadre: *r, texte });
            }
        }
        let mut v: Vec<Mot> = vec![];
        let _un = VERROU.lock();
        code(unsafe { pk_mots(self.d, page as c_int, dire, &mut v as *mut _ as _) })?;
        Ok(v)
    }
    /// Image d'une page agrandie `zoom` fois et tournée d'un multiple de 90°, en gris (`n` = 1) ou en couleurs (3).
    pub fn image(&self, page: usize, zoom: f64, angle: i32, zone: Option<Cadre>, n: usize) -> R<Image> {
        extern "C" fn dire(u: *mut c_void, o: *const u8, w: c_int, h: c_int, pas: c_int) {
            unsafe {
                let i = &mut *(u as *mut Image);
                (i.w, i.h) = (w as usize, h as usize);
                let ligne = i.w * i.n;
                i.octets.reserve_exact(ligne * i.h);
                for y in 0..i.h {
                    i.octets.extend_from_slice(std::slice::from_raw_parts(o.add(y * pas as usize), ligne));
                }
            }
        }
        let z = zoom as f32;
        let m = Matrice(match angle.rem_euclid(360) { 90 => [0.0, z, -z, 0.0, 0.0, 0.0], 180 => [-z, 0.0, 0.0, -z, 0.0, 0.0], 270 => [0.0, -z, z, 0.0, 0.0, 0.0], _ => [z, 0.0, 0.0, z, 0.0, 0.0] });
        let mut i = Image { octets: vec![], w: 0, h: 0, n };
        let _un = VERROU.lock();
        code(unsafe { pk_image(self.d, page as c_int, &m, zone.as_ref().map_or(std::ptr::null(), |z| z), n as c_int, dire, &mut i as *mut _ as _) })?;
        Ok(i)
    }
}
// ── Dossiers PDF : pages de factures recopiées telles quelles ──
impl Document {
    /// Tampons et champs remplis : dessinés dans la page.
    pub fn cuire(&self) -> R<()> {
        let _un = VERROU.lock();
        code(unsafe { pk_cuire(self.d) })
    }
    /// Recopie la page `n` d'un autre PDF dans `zone` (points, depuis le haut à gauche).
    pub fn poser_page(&self, page: usize, source: &Document, n: usize, zone: Cadre) -> R<()> {
        let _un = VERROU.lock();
        code(unsafe { pk_poser_page(self.d, page as c_int, source.d, n as c_int, &zone, page as c_int + 1) })
    }
    pub fn poser_image(&self, page: usize, octets: &[u8], zone: Cadre) -> R<()> {
        let _un = VERROU.lock();
        code(unsafe { pk_poser_image(self.d, page as c_int, octets.as_ptr(), octets.len(), &zone, page as c_int + 1) })
    }
    /// Le PDF entier, protégé par un mot de passe s'il n'est pas vide.
    pub fn ecrire(&self, secret: &str) -> R<Vec<u8>> {
        extern "C" fn dire(u: *mut c_void, o: *const u8, n: usize) {
            unsafe { (*(u as *mut Vec<u8>)).extend_from_slice(std::slice::from_raw_parts(o, n)) }
        }
        let (mut v, secret) = (Vec::<u8>::new(), CString::new(secret).map_err(|_| Erreur::autre("mot de passe"))?);
        let _un = VERROU.lock();
        code(unsafe { pk_ecrire(self.d, secret.as_ptr(), c"PurchaseKeeper".as_ptr(), dire, &mut v as *mut _ as _) })?;
        Ok(v)
    }
}
impl Drop for Document {
    fn drop(&mut self) {
        let _un = VERROU.lock();
        unsafe { pk_fermer(self.d) }
    }
}
