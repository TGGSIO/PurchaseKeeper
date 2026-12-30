//! La fenêtre : la page de l'appli dans WebView2, sans barre de titre. Une seconde page, jamais montrée, met en forme les
//! dossiers PDF.

use crate::evenements;
use crate::systeme::{self, NOM};
use crate::{alerte_garantie, api, chemins, i18n, lancement, outils};
use parking_lot::Mutex;
use raw_window_handle::{DisplayHandle, HandleError, HasDisplayHandle, HasWindowHandle, RawWindowHandle, Win32WindowHandle, WindowHandle, WindowsDisplayHandle};
use std::borrow::Cow;
use std::num::NonZeroIsize;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicBool, AtomicIsize, Ordering::SeqCst};
use std::sync::mpsc::{channel, Sender};
use std::sync::OnceLock;
use std::time::{Duration, Instant};
use tao::dpi::PhysicalSize;
use tao::event::{Event, WindowEvent};
use tao::event_loop::{ControlFlow, EventLoop, EventLoopBuilder, EventLoopProxy, EventLoopWindowTarget};
use tao::platform::windows::{IconExtWindows, WindowBuilderExtWindows, WindowExtWindows};
use tao::window::{Icon, Theme, Window, WindowBuilder};
use webview2_com::Microsoft::Web::WebView2::Win32::*;
use webview2_com::{PrintToPdfStreamCompletedHandler, WebMessageReceivedEventHandler};
use windows::core::{Interface, HSTRING, PWSTR};
use windows::Win32::Foundation::{HWND, LPARAM, LRESULT, RECT, WPARAM};
use windows::Win32::Graphics::Dwm::{DwmSetWindowAttribute, DWMWA_USE_IMMERSIVE_DARK_MODE};
use windows::Win32::Graphics::Gdi::{GetMonitorInfoW, MonitorFromWindow, MONITORINFO, MONITOR_DEFAULTTOPRIMARY};
use windows::Win32::UI::HiDpi::{GetDpiForWindow, GetSystemMetricsForDpi};
use windows::Win32::UI::Shell::{DefSubclassProc, SetCurrentProcessExplicitAppUserModelID, SetWindowSubclass, NIN_BALLOONUSERCLICK};
use windows::Win32::UI::WindowsAndMessaging::*;
use wry::http::{Request, Response};
use wry::{WebContext, WebView, WebViewBuilder, WebViewBuilderExtWindows, WebViewExtWindows};

const TAILLE: (i32, i32) = (1176, 808); // 8 px de bords invisibles compris
const MINI: (i32, i32) = (916, 628);
const PAGE: &str = "http://pk.localhost/";

pub enum Ev {
    Montrer,
    Fermer,
    Relancer,
    Theme(bool),
    Page(String),
    /// Ouvre (vrai) ou ferme la page cachée qui met en forme un dossier PDF.
    Dossier(bool),
    Imprimer(Sender<Option<Vec<u8>>>),
}

// ── Services demandés par le reste de l'appli ───────────────────────────────

struct Hote {
    sortie: Mutex<EventLoopProxy<Ev>>,
    hwnd: AtomicIsize,
}
static HOTE: OnceLock<Hote> = OnceLock::new();

pub fn envoyer(e: Ev) -> bool {
    HOTE.get().is_some_and(|h| h.sortie.lock().send_event(e).is_ok())
}
fn hwnd() -> HWND {
    HWND(HOTE.get().map_or(0, |h| h.hwnd.load(SeqCst)) as _)
}
fn commande(quoi: u32) {
    unsafe { let _ = PostMessageW(Some(hwnd()), WM_SYSCOMMAND, WPARAM(quoi as usize), LPARAM(0)); }
}
pub fn reduire() {
    commande(SC_MINIMIZE);
}
pub fn agrandir() {
    commande(if unsafe { IsZoomed(hwnd()) }.as_bool() { SC_RESTORE } else { SC_MAXIMIZE });
}
pub fn visible() -> bool {
    unsafe { IsWindowVisible(hwnd()).as_bool() && !IsIconic(hwnd()).as_bool() }
}

struct Parent(isize);
impl HasWindowHandle for Parent {
    fn window_handle(&self) -> Result<WindowHandle<'_>, HandleError> {
        let h = NonZeroIsize::new(self.0).ok_or(HandleError::Unavailable)?;
        Ok(unsafe { WindowHandle::borrow_raw(RawWindowHandle::Win32(Win32WindowHandle::new(h))) })
    }
}
impl HasDisplayHandle for Parent {
    fn display_handle(&self) -> Result<DisplayHandle<'_>, HandleError> {
        Ok(unsafe { DisplayHandle::borrow_raw(WindowsDisplayHandle::new().into()) })
    }
}
/// Pour les essais : réponses données d'avance aux choix de fichiers.
#[cfg(debug_assertions)]
pub static REPONSES: Mutex<Option<std::collections::VecDeque<Vec<PathBuf>>>> = Mutex::new(None);

fn choix(faire: impl FnOnce(rfd::FileDialog) -> Vec<PathBuf>, titre: &str, extensions: &[&str]) -> Vec<PathBuf> {
    #[cfg(debug_assertions)]
    if let Some(r) = REPONSES.lock().as_mut() {
        return r.pop_front().unwrap_or_default();
    }
    let mut d = rfd::FileDialog::new().set_title(titre).set_parent(&Parent(hwnd().0 as isize));
    if !extensions.is_empty() {
        d = d.add_filter(extensions.iter().filter(|e| **e != "jpeg").map(|e| e.to_uppercase()).collect::<Vec<_>>().join(", "), extensions);
    }
    faire(d)
}
pub fn choisir_fichiers(titre: &str, extensions: &[&str], plusieurs: bool) -> Vec<PathBuf> {
    choix(|d| if plusieurs { d.pick_files().unwrap_or_default() } else { d.pick_file().into_iter().collect() }, titre, extensions)
}
pub fn choisir_dossier(titre: &str, depart: Option<&Path>) -> Option<PathBuf> {
    choix(|d| match depart { Some(p) => d.set_directory(p), None => d }.pick_folder().into_iter().collect(), titre, &[]).pop()
}
/// Où enregistrer : l'extension est ajoutée si elle manque. Windows demande avant de remplacer un fichier.
pub fn enregistrer_sous(titre: &str, nom: &str, extension: &str) -> Option<PathBuf> {
    let p = choix(|d| d.set_directory(systeme::documents()).set_file_name(nom).save_file().into_iter().collect(), titre, &[extension]).pop()?;
    Some(if chemins::extension(&p) == extension { p } else { PathBuf::from(format!("{}.{extension}", p.display())) })
}

// ── Cadre : une vraie fenêtre Windows, dont seule la barre de titre est retirée ──

unsafe extern "system" fn cadre(h: HWND, msg: u32, w: WPARAM, l: LPARAM, _: usize, _: usize) -> LRESULT {
    if msg == WM_NCCALCSIZE && w.0 != 0 {
        let r = l.0 as *mut RECT;
        let mut haut = (*r).top;
        DefSubclassProc(h, msg, w, l); // bords gauche, droit et bas normaux
        if IsZoomed(h).as_bool() { // agrandie, une fenêtre dépasse un peu de l'écran
            let dpi = GetDpiForWindow(h);
            haut += GetSystemMetricsForDpi(SM_CYSIZEFRAME, dpi) + GetSystemMetricsForDpi(SM_CXPADDEDBORDER, dpi);
        }
        (*r).top = haut;
        return LRESULT(0);
    }
    let r = DefSubclassProc(h, msg, w, l);
    if msg == WM_GETMINMAXINFO {
        let (m, dpi) = (l.0 as *mut MINMAXINFO, GetDpiForWindow(h) as i32);
        (*m).ptMinTrackSize.x = MINI.0 * dpi / 96;
        (*m).ptMinTrackSize.y = MINI.1 * dpi / 96;
    }
    r
}
fn installer(h: HWND) {
    unsafe {
        let _ = SetWindowSubclass(h, Some(cadre), 77, 0);
        let dpi = GetDpiForWindow(h) as i32;
        let mut m = MONITORINFO { cbSize: size_of::<MONITORINFO>() as u32, ..Default::default() };
        let _ = GetMonitorInfoW(MonitorFromWindow(h, MONITOR_DEFAULTTOPRIMARY), &mut m);
        let a = m.rcWork;
        let (w, t) = ((TAILLE.0 * dpi / 96).min(a.right - a.left), (TAILLE.1 * dpi / 96).min(a.bottom - a.top));
        let _ = SetWindowPos(h, None, a.left + (a.right - a.left - w) / 2, a.top + (a.bottom - a.top - t) / 2, w, t, SWP_FRAMECHANGED | SWP_NOZORDER | SWP_NOACTIVATE);
    }
}
fn assombrir(h: HWND, sombre: bool) {
    let v = i32::from(sombre);
    unsafe { let _ = DwmSetWindowAttribute(h, DWMWA_USE_IMMERSIVE_DARK_MODE, (&raw const v).cast(), 4); }
}
fn theme(sombre: bool) -> Option<Theme> {
    Some(if sombre { Theme::Dark } else { Theme::Light })
}
fn fond(sombre: bool) -> (u8, u8, u8, u8) {
    if sombre { (0x1c, 0x1c, 0x1e, 255) } else { (0xf5, 0xf5, 0xf7, 255) }
}

// ── La page ─────────────────────────────────────────────────────────────────

/// Fichiers lâchés sur la fenêtre : la page n'en connaît pas l'adresse, WebView2 la donne au moteur, avec le nom de la zone.
unsafe fn deposes(a: Option<ICoreWebView2WebMessageReceivedEventArgs>) -> windows::core::Result<(String, Vec<PathBuf>)> {
    let Some(a) = a else { return Ok(Default::default()) };
    let mut cible = PWSTR::null();
    a.TryGetWebMessageAsString(&mut cible)?;
    let l = a.cast::<ICoreWebView2WebMessageReceivedEventArgs2>()?.AdditionalObjects()?;
    let mut n = 0;
    l.Count(&mut n)?;
    let fichiers: windows::core::Result<Vec<PathBuf>> = (0..n).map(|i| {
        let mut p = PWSTR::null();
        l.GetValueAtIndex(i)?.cast::<ICoreWebView2File>()?.Path(&mut p)?;
        Ok(webview2_com::take_pwstr(p).into())
    }).collect();
    Ok((webview2_com::take_pwstr(cible), fichiers?))
}
unsafe fn regler(v: &ICoreWebView2) -> windows::core::Result<()> {
    let s = v.Settings()?;
    s.SetIsStatusBarEnabled(false)?;
    s.cast::<ICoreWebView2Settings4>()?.SetIsGeneralAutofillEnabled(false)?; // rien de ce qui est tapé n'est retenu par l'affichage
    s.cast::<ICoreWebView2Settings4>()?.SetIsPasswordAutosaveEnabled(false)?;
    s.cast::<ICoreWebView2Settings5>()?.SetIsPinchZoomEnabled(false)?;
    s.cast::<ICoreWebView2Settings9>()?.SetIsNonClientRegionSupportEnabled(true)?; // les zones « app-region: drag » déplacent la fenêtre
    let mut t = 0;
    v.add_WebMessageReceived(&WebMessageReceivedEventHandler::create(Box::new(|_, a| {
        if let Ok((cible, f)) = deposes(a) {
            if !f.is_empty() {
                std::thread::spawn(move || api::deposes(&cible, f));
            }
        }
        Ok(())
    })), &mut t)
}
/// Fenêtre réduite : l'affichage rend sa mémoire à Windows, et la reprend au retour.
fn alleger(v: &ICoreWebView2, oui: bool) {
    unsafe {
        if let Ok(v) = v.cast::<ICoreWebView2_19>() {
            let _ = v.SetMemoryUsageTargetLevel(if oui { COREWEBVIEW2_MEMORY_USAGE_TARGET_LEVEL_LOW } else { COREWEBVIEW2_MEMORY_USAGE_TARGET_LEVEL_NORMAL });
        }
    }
}
fn repondre(_: wry::WebViewId, q: Request<Vec<u8>>, reponse: wry::RequestAsyncResponder) {
    let faire = move || {
        let (chemin, question) = (q.uri().path().to_string(), q.uri().query().unwrap_or("").to_string());
        let (code, genre, corps) = api::servir(&chemin, &question, q.body());
        reponse.respond(Response::builder().status(code).header("Content-Type", genre).header("Cache-Control", "no-store").body(corps).unwrap_or_else(|_| Response::new(Cow::Borrowed(&b""[..]))));
    };
    // Chaque demande a son fil : une réponse lente ne bloque pas les autres.
    let _ = std::thread::Builder::new().name("page".into()).stack_size(8 << 20).spawn(faire);
}
fn afficheur<'a>(contexte: &'a mut WebContext) -> WebViewBuilder<'a> {
    let v = WebViewBuilder::new_with_web_context(contexte).with_asynchronous_custom_protocol("pk".into(), repondre).with_hotkeys_zoom(false).with_devtools(cfg!(debug_assertions))
        .with_browser_accelerator_keys(cfg!(debug_assertions)).with_default_context_menus(false).with_navigation_handler(|u| u.starts_with(PAGE) || u.starts_with("pk://localhost/") || u == "about:blank").with_url("about:blank");
    // Essais : la vraie fenêtre pilotée par `essais/fenetre.mjs`, avec des réponses données d'avance aux choix de fichiers.
    #[cfg(debug_assertions)]
    if let Ok(port) = std::env::var("PK_PORT") {
        REPONSES.lock().get_or_insert_with(|| std::env::var("PK_REPONSES").ok().and_then(|r| serde_json::from_str::<Vec<Vec<PathBuf>>>(&r).ok()).unwrap_or_default().into());
        return v.with_additional_browser_args(format!("--remote-debugging-port={port}"));
    }
    v
}
fn naviguer(v: &WebView, adresse: &str) {
    unsafe { let _ = v.webview().Navigate(&HSTRING::from(format!("{PAGE}{adresse}"))); }
}

/// Le PDF de la page cachée, gardé en mémoire : rien n'est écrit en clair sur le disque.
unsafe fn imprimer(v: &ICoreWebView2, sortie: Sender<Option<Vec<u8>>>) -> windows::core::Result<()> {
    let r: ICoreWebView2PrintSettings = v.cast::<ICoreWebView2_2>()?.Environment()?.cast::<ICoreWebView2Environment6>()?.CreatePrintSettings()?;
    r.SetPageWidth(595.0 / 72.0)?;
    r.SetPageHeight(842.0 / 72.0)?;
    r.SetMarginTop(0.0)?;
    r.SetMarginBottom(0.0)?;
    r.SetMarginLeft(0.0)?;
    r.SetMarginRight(0.0)?;
    r.SetShouldPrintBackgrounds(true)?;
    r.SetShouldPrintHeaderAndFooter(false)?;
    v.cast::<ICoreWebView2_16>()?.PrintToPdfStream(&r, &PrintToPdfStreamCompletedHandler::create(Box::new(move |fait, flux| {
        let mut o = vec![];
        if let (Ok(()), Some(f)) = (fait, flux) {
            let mut bloc = vec![0u8; 1 << 16];
            loop {
                let mut n = 0u32;
                let _ = f.Read(bloc.as_mut_ptr().cast(), bloc.len() as u32, Some(&mut n));
                if n == 0 {
                    break;
                }
                o.extend_from_slice(&bloc[..n as usize]);
            }
        }
        let _ = sortie.send((!o.is_empty()).then_some(o));
        Ok(())
    })))
}
/// Le PDF mis en page par `dossier.html` (la page appelle `dossier_pret` quand tout est posé).
pub fn pdf_de_la_page_cachee() -> Option<Vec<u8>> {
    let (envoi, retour) = channel();
    envoyer(Ev::Imprimer(envoi)).then(|| retour.recv_timeout(Duration::from_secs(60)).ok().flatten()).flatten()
}

fn boucle() -> EventLoop<Ev> {
    EventLoopBuilder::<Ev>::with_user_event().build()
}
struct Cachee {
    vue: WebView,
    _fenetre: Window,
}
fn page_cachee(cible: &EventLoopWindowTarget<Ev>, contexte: &mut WebContext) -> Option<Cachee> {
    let f = WindowBuilder::new().with_visible(false).with_inner_size(PhysicalSize::new(900, 1200)).with_window_classname(systeme::classe() + "-pdf").build(cible).ok()?;
    let vue = afficheur(contexte).build(&f).ok()?;
    naviguer(&vue, "dossier.html");
    Some(Cachee { vue, _fenetre: f })
}

pub fn ouvrir(sombre: bool) -> i32 {
    unsafe { let _ = SetCurrentProcessExplicitAppUserModelID(&HSTRING::from("PurchaseKeeperRust")); }
    if wry::webview_version().is_err() {
        chemins::journal("Affichage WebView2 absent");
        systeme::alerte(if i18n::langue() == "fr" { "Il manque à Windows un composant pour afficher la fenêtre : WebView2, de Microsoft. Sa page de téléchargement va s'ouvrir." } else { "Windows is missing a component needed to display the window: Microsoft WebView2. Its download page will open now." });
        systeme::ouvrir("https://go.microsoft.com/fwlink/p/?LinkId=2124703");
        return 1;
    }
    let boucle = boucle();
    let _ = HOTE.set(Hote { sortie: Mutex::new(boucle.create_proxy()), hwnd: AtomicIsize::new(0) });
    let fenetre = WindowBuilder::new().with_title(NOM).with_visible(false).with_inner_size(PhysicalSize::new(TAILLE.0, TAILLE.1)).with_background_color(fond(sombre)).with_theme(theme(sombre))
        .with_window_icon(Icon::from_resource(1, None).ok()).with_window_classname(systeme::classe()).with_drag_and_drop(false).build(&boucle).expect("fenêtre");
    let h = HWND(fenetre.hwnd() as _);
    HOTE.get().unwrap().hwnd.store(fenetre.hwnd(), SeqCst);
    installer(h);
    assombrir(h, sombre);

    let profil = chemins::dossier_base().join("affichage");
    let _ = std::fs::create_dir_all(&profil);
    let mut contexte = WebContext::new(Some(profil));
    let vue = afficheur(&mut contexte).with_background_color(fond(sombre)).build(&fenetre).expect("affichage");
    let web: ICoreWebView2 = vue.webview();
    if let Err(e) = unsafe { regler(&web) } {
        chemins::journal(&format!("Réglages de l'affichage : {e}"));
    }
    evenements::brancher(Box::new(|s| { envoyer(Ev::Page(s)); }));
    naviguer(&vue, &format!("index.html#{}", if sombre { "sombre" } else { "clair" }));
    // La page n'a pas répondu en 8 s : on montre quand même la fenêtre.
    std::thread::spawn(|| { std::thread::sleep(Duration::from_secs(8)); envoyer(Ev::Montrer); });

    let (mut reduite, mut cachee, montree) = (false, None::<Cachee>, AtomicBool::new(false));
    boucle.run(move |evenement, cible, suite| {
        *suite = ControlFlow::Wait;
        let _ = &vue;
        match evenement {
            Event::WindowEvent { event: WindowEvent::CloseRequested, window_id, .. } if window_id == fenetre.id() => {
                fenetre.set_visible(false);
                lancement::fermer();
                std::process::exit(0);
            }
            Event::WindowEvent { event: WindowEvent::Resized(_), window_id, .. } if window_id == fenetre.id() => {
                let m = fenetre.is_minimized();
                if m != reduite {
                    reduite = m;
                    alleger(&web, m);
                }
            }
            Event::UserEvent(e) => match e {
                Ev::Montrer => if !montree.swap(true, SeqCst) {
                    fenetre.set_visible(true);
                    fenetre.set_focus();
                    let _ = vue.focus();
                },
                Ev::Fermer | Ev::Relancer => {
                    fenetre.set_visible(false);
                    lancement::fermer();
                    if matches!(e, Ev::Relancer) {
                        systeme::relancer();
                    }
                    std::process::exit(0);
                }
                Ev::Theme(d) => {
                    fenetre.set_theme(theme(d));
                    assombrir(h, d);
                }
                Ev::Page(s) => unsafe { let _ = web.PostWebMessageAsJson(&HSTRING::from(s)); },
                Ev::Dossier(oui) => cachee = if oui { page_cachee(cible, &mut contexte) } else { None },
                Ev::Imprimer(sortie) => {
                    let fait = cachee.as_ref().is_some_and(|c| unsafe { imprimer(&c.vue.webview(), sortie.clone()) }.is_ok());
                    if !fait {
                        let _ = sortie.send(None);
                    }
                }
            },
            _ => {}
        }
    });
}

// ── `--alerte` : notification à l'ouverture de session, sans ouvrir l'appli ──

static CLIQUEE: AtomicBool = AtomicBool::new(false);
unsafe extern "system" fn clic(h: HWND, msg: u32, w: WPARAM, l: LPARAM, _: usize, _: usize) -> LRESULT {
    if msg == systeme::CLIC_NOTIFICATION && matches!(l.0 as u32 & 0xffff, NIN_BALLOONUSERCLICK | WM_LBUTTONUP) {
        CLIQUEE.store(true, SeqCst);
    }
    DefSubclassProc(h, msg, w, l)
}
/// Prévient s'il le faut, au bon moment, reste 5 minutes pour qu'un clic ouvre l'appli, puis s'arrête.
pub fn alerte() -> i32 {
    const PAS: Duration = Duration::from_secs(5);
    if alerte_garantie::a_prevenir(outils::aujourd_hui(), false).is_empty() {
        return 0;
    }
    i18n::demarrer();
    let boucle = boucle();
    let fenetre = WindowBuilder::new().with_visible(false).with_window_classname(systeme::classe() + "-alerte").build(&boucle).expect("fenêtre");
    let h = HWND(fenetre.hwnd() as _);
    unsafe { let _ = SetWindowSubclass(h, Some(clic), 78, 0); }
    let (debut, mut calme, mut montre, mut prochain, mut fin) = (Instant::now(), 0, vec![], Instant::now(), None::<Instant>);
    let sortir = move || -> ! {
        systeme::cacher_notification(h);
        std::process::exit(0)
    };
    boucle.run(move |_, _, suite| {
        *suite = ControlFlow::WaitUntil(prochain.min(Instant::now() + Duration::from_millis(500)));
        let _ = &fenetre;
        if CLIQUEE.load(SeqCst) {
            systeme::relancer();
            sortir();
        }
        // Personne devant l'écran de la journée : rien n'est noté, nouvel essai à la prochaine ouverture de session.
        if fin.is_some_and(|f| Instant::now() > f) || (fin.is_none() && debut.elapsed() > Duration::from_secs(12 * 3600)) {
            sortir();
        }
        if fin.is_some() || Instant::now() < prochain {
            return;
        }
        prochain = Instant::now() + PAS;
        let (pret, jour) = (systeme::notifications_visibles(), outils::aujourd_hui());
        if !montre.is_empty() {
            if pret {
                let _ = alerte_garantie::noter_faites(&montre, jour, false);
                fin = Some(Instant::now() + Duration::from_secs(300));
            } else { // un jeu a été lancé juste à ce moment : on recommencera après
                systeme::cacher_notification(h);
                (calme, montre) = (0, vec![]);
            }
            return;
        }
        calme = if pret { calme + 1 } else { 0 };
        if calme >= 3 { // trois contrôles bons de suite : barre des tâches prête et pas de plein écran
            montre = alerte_garantie::a_prevenir(jour, false); // l'appli, ouverte entre-temps, a pu déjà prévenir
            if montre.is_empty() {
                sortir();
            }
            let (titre, texte) = alerte_garantie::texte(&montre, jour);
            systeme::notifier(h, &titre, &texte);
        }
    });
}
