//! Petits services de Windows : presse-papiers, ouverture d'un fichier, notification, une seule appli à la fois.

use crate::erreur::R;
use crate::{chemins, securite};
use parking_lot::Mutex;
use std::path::{Path, PathBuf};
use std::time::Duration;
use windows::core::{w, HSTRING, PCWSTR};
use windows::Win32::Foundation::{CloseHandle, GetLastError, GlobalFree, ERROR_ALREADY_EXISTS, HANDLE, HGLOBAL, HWND};
use windows::Win32::System::DataExchange::*;
use windows::Win32::System::LibraryLoader::GetModuleHandleW;
use windows::Win32::System::Memory::{GlobalAlloc, GlobalLock, GlobalSize, GlobalUnlock, GMEM_MOVEABLE};
use windows::Win32::System::Registry::*;
use windows::Win32::System::Threading::CreateMutexW;
use windows::Win32::UI::Shell::*;
use windows::Win32::UI::WindowsAndMessaging::*;

pub const NOM: &str = "PurchaseKeeper";

/// Ouvre un fichier ou une page avec le programme habituel.
pub fn ouvrir(chemin: &str) {
    unsafe { ShellExecuteW(None, w!("open"), &HSTRING::from(chemin), None, None, SW_SHOWNORMAL); }
}
/// Montre un fichier dans l'explorateur.
pub fn montrer_fichier(chemin: &Path) {
    use std::os::windows::process::CommandExt;
    let _ = std::process::Command::new("explorer").raw_arg(format!("/select,\"{}\"", chemin.to_string_lossy().replace('/', "\\"))).spawn();
}
pub fn sombre() -> bool {
    let (mut v, mut n) = (1u32, 4u32);
    unsafe {
        let _ = RegGetValueW(HKEY_CURRENT_USER, w!(r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"), w!("AppsUseLightTheme"), RRF_RT_REG_DWORD, None, Some((&raw mut v).cast()), Some(&mut n));
    }
    v == 0
}
pub fn documents() -> PathBuf {
    unsafe {
        SHGetKnownFolderPath(&FOLDERID_Documents, KF_FLAG_DEFAULT, None).ok().map(|p| {
            let t = p.to_string().unwrap_or_default();
            windows::Win32::System::Com::CoTaskMemFree(Some(p.0.cast()));
            PathBuf::from(t)
        }).unwrap_or_else(chemins::dossier_base)
    }
}
/// Message d'avant la fenêtre (affichage de Windows absent).
pub fn alerte(texte: &str) {
    unsafe { MessageBoxW(None::<HWND>, &HSTRING::from(texte), &HSTRING::from(NOM), MB_ICONINFORMATION); }
}

// ── Presse-papiers ──────────────────────────────────────────────────────────

struct Presse;
impl Presse {
    fn ouvrir() -> Option<Presse> {
        for _ in 0..25 { // un autre programme peut l'occuper un court instant
            if unsafe { OpenClipboard(None) }.is_ok() {
                return Some(Presse);
            }
            std::thread::sleep(Duration::from_millis(20));
        }
        None
    }
}
impl Drop for Presse {
    fn drop(&mut self) {
        unsafe { let _ = CloseClipboard(); }
    }
}
const TEXTE: u32 = 13; // CF_UNICODETEXT
const IMAGE: u32 = 8; // CF_DIB
const FICHIERS: u32 = 15; // CF_HDROP

pub fn copier_texte(texte: &str) -> bool {
    let t: Vec<u16> = texte.encode_utf16().chain([0]).collect();
    unsafe {
        let Some(_p) = Presse::ouvrir() else { return false };
        let _ = EmptyClipboard();
        let Ok(h) = GlobalAlloc(GMEM_MOVEABLE, t.len() * 2) else { return false };
        let p = GlobalLock(h) as *mut u16;
        if p.is_null() {
            let _ = GlobalFree(Some(h));
            return false;
        }
        std::ptr::copy_nonoverlapping(t.as_ptr(), p, t.len());
        let _ = GlobalUnlock(h);
        if SetClipboardData(TEXTE, Some(HANDLE(h.0))).is_err() {
            let _ = GlobalFree(Some(h));
            return false;
        }
        true
    }
}
unsafe fn octets(format: u32) -> Option<Vec<u8>> {
    let h = HGLOBAL(GetClipboardData(format).ok()?.0);
    let p = GlobalLock(h) as *const u8;
    if p.is_null() {
        return None;
    }
    let v = std::slice::from_raw_parts(p, GlobalSize(h)).to_vec();
    let _ = GlobalUnlock(h);
    Some(v)
}
/// Fichiers copiés, ou image copiée (rangée dans le dossier temporaire, effacé à la fermeture).
pub fn coller() -> R<Vec<PathBuf>> {
    let dib = unsafe {
        let Some(_p) = Presse::ouvrir() else { return Ok(vec![]) };
        if IsClipboardFormatAvailable(FICHIERS).is_ok() {
            let Ok(h) = GetClipboardData(FICHIERS) else { return Ok(vec![]) };
            let h = HDROP(h.0);
            return Ok((0..DragQueryFileW(h, u32::MAX, None)).map(|i| {
                let mut t = vec![0u16; DragQueryFileW(h, i, None) as usize + 1];
                let n = DragQueryFileW(h, i, Some(&mut t)) as usize;
                PathBuf::from(String::from_utf16_lossy(&t[..n]))
            }).collect());
        }
        if IsClipboardFormatAvailable(IMAGE).is_err() {
            return Ok(vec![]);
        }
        match octets(IMAGE) { Some(o) if o.len() > 40 => o, _ => return Ok(vec![]) }
    };
    // Un « DIB » est un fichier BMP sans ses 14 premiers octets.
    let n = |i: usize| u32::from_le_bytes(dib[i..i + 4].try_into().unwrap());
    let (entete, bits, compression, palette) = (n(0), u16::from_le_bytes([dib[14], dib[15]]), n(16), n(32));
    let couleurs = if palette > 0 { palette } else if bits <= 8 { 1 << bits } else { 0 };
    let debut = 14 + entete + couleurs * 4 + if entete == 40 && compression == 3 { 12 } else { 0 };
    let mut bmp = b"BM".to_vec();
    bmp.extend((dib.len() as u32 + 14).to_le_bytes());
    bmp.extend([0; 4]);
    bmp.extend(debut.to_le_bytes());
    bmp.extend(&dib);
    let Ok(im) = image::load_from_memory_with_format(&bmp, image::ImageFormat::Bmp) else { return Ok(vec![]) };
    let chemin = securite::dossier_temporaire()?.join(format!("image_{}.png", chrono::Local::now().format("%Y%m%d_%H%M%S%3f")));
    let mut png = std::io::Cursor::new(vec![]);
    if im.to_rgb8().write_to(&mut png, image::ImageFormat::Png).is_err() {
        return Ok(vec![]);
    }
    std::fs::write(&chemin, png.into_inner())?;
    Ok(vec![chemin])
}

// ── Notification à côté de l'heure ──────────────────────────────────────────

pub const CLIC_NOTIFICATION: u32 = WM_APP + 7;
fn icone() -> HICON {
    unsafe { GetModuleHandleW(None).ok().and_then(|m| LoadIconW(Some(m.into()), PCWSTR(1 as _)).ok()).unwrap_or_default() }
}
fn fiche(h: HWND) -> NOTIFYICONDATAW {
    NOTIFYICONDATAW { cbSize: size_of::<NOTIFYICONDATAW>() as u32, hWnd: h, uID: 1, ..Default::default() }
}
pub fn notifier(h: HWND, titre: &str, texte: &str) {
    fn poser(vers: &mut [u16], t: &str) {
        let max = vers.len() - 1;
        for (d, c) in vers[..max].iter_mut().zip(t.encode_utf16()) {
            *d = c;
        }
    }
    let mut d = NOTIFYICONDATAW { uFlags: NIF_ICON | NIF_INFO | NIF_TIP | NIF_MESSAGE, uCallbackMessage: CLIC_NOTIFICATION, hIcon: icone(), hBalloonIcon: icone(), dwInfoFlags: NIIF_USER | NIIF_LARGE_ICON, ..fiche(h) };
    poser(&mut d.szInfoTitle, titre);
    poser(&mut d.szInfo, texte);
    poser(&mut d.szTip, NOM);
    unsafe {
        if !Shell_NotifyIconW(NIM_ADD, &d).as_bool() {
            let _ = Shell_NotifyIconW(NIM_MODIFY, &d);
        }
    }
}
pub fn cacher_notification(h: HWND) {
    unsafe { let _ = Shell_NotifyIconW(NIM_DELETE, &fiche(h)); }
}
/// Barre des tâches prête, et ni plein écran ni présentation en cours : une notification se verrait.
pub fn notifications_visibles() -> bool {
    unsafe { FindWindowW(w!("Shell_TrayWnd"), None).is_ok() && SHQueryUserNotificationState().is_ok_and(|e| e == QUNS_ACCEPTS_NOTIFICATIONS) }
}

// ── Une seule appli à la fois ───────────────────────────────────────────────

/// Nom propre à chaque dossier d'essai : un essai ne se mélange jamais à la vraie appli.
pub fn classe() -> String {
    let essai: String = std::env::var(chemins::VAR_DOSSIER_TEST).unwrap_or_default().chars().filter(|c| c.is_alphanumeric()).collect();
    format!("PurchaseKeeperRust{}", essai.chars().rev().take(24).collect::<String>().chars().rev().collect::<String>())
}
static VERROU: Mutex<isize> = Mutex::new(0);

/// Vrai si l'appli est déjà ouverte : elle vient alors au premier plan. Le verrou est pris avant que la fenêtre existe, sinon
/// deux clics rapprochés ouvriraient deux applis sur la même base.
pub fn deja_lancee() -> bool {
    for _ in 0..20 { // l'autre est en train de s'ouvrir ou de se fermer : 3 s au plus
        unsafe {
            if let Ok(h) = CreateMutexW(None, false, &HSTRING::from(classe() + "-verrou")) {
                if GetLastError() != ERROR_ALREADY_EXISTS {
                    *VERROU.lock() = h.0 as isize;
                    return false;
                }
                let _ = CloseHandle(h);
            }
            if let Ok(h) = FindWindowW(&HSTRING::from(classe()), None) {
                if IsWindowVisible(h).as_bool() {
                    if IsIconic(h).as_bool() {
                        let _ = ShowWindow(h, SW_RESTORE);
                    }
                    let _ = SetForegroundWindow(h);
                    return true;
                }
            }
        }
        std::thread::sleep(Duration::from_millis(150));
    }
    true
}
pub fn rendre_la_place() {
    let h = std::mem::take(&mut *VERROU.lock());
    if h != 0 {
        unsafe { let _ = CloseHandle(HANDLE(h as _)); }
    }
}
/// Rouvre l'appli (changement de langue, de dossier, restauration). Le verrou doit être rendu avant.
pub fn relancer() {
    rendre_la_place();
    if let Ok(exe) = std::env::current_exe() {
        let _ = std::process::Command::new(exe).spawn();
    }
}
