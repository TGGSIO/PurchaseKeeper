//! Le lien entre la page et le moteur : pages du programme, images déchiffrées en mémoire, et appels de `/api`.
//!
//! La page ne connaît aucun chemin de fichier : chaque fichier qu'elle peut montrer porte un numéro, oublié au verrouillage.

use crate::base::{base, Base};
use crate::erreur::{Erreur, Genre, R};
use crate::evenements::{self, message};
use crate::factures::lecture;
use crate::fenetre::{self, Ev};
use crate::json::*;
use crate::{api_donnees, api_factures, api_fiche, chemins, corbeille, i18n, lancement, securite, systeme, tr, traitement, veille};
use parking_lot::Mutex;
use std::borrow::Cow;
use std::path::{Path, PathBuf};
use std::time::{Duration, Instant};

include!(concat!(env!("OUT_DIR"), "/pages.rs"));
type Reponse = (u16, &'static str, Cow<'static, [u8]>);

/// Répond à une adresse de la page.
pub fn servir(chemin: &str, question: &str, corps: &[u8]) -> Reponse {
    if chemin == "/api" {
        let v = serde_json::from_slice::<(String, Value)>(corps).map_err(Erreur::from).and_then(|(nom, p)| {
            std::panic::catch_unwind(|| appeler(&nom, &p)).unwrap_or_else(|_| Err(Erreur::new(Genre::Annule, "")))
        });
        let v = match v {
            Ok(v) => json!({"v": v}),
            Err(e) => {
                let (genre, attente) = match e.genre {
                    Genre::Verrouille => ("verrouille", 0),
                    Genre::MotDePasse(a) => ("mot_de_passe", a),
                    Genre::TropDEssais(a) => ("trop_d_essais", a),
                    Genre::SecretRequis => ("secret", 0),
                    Genre::Annule => ("annule", 0),
                    Genre::Refus => ("refus", 0),
                    _ => ("autre", 0),
                };
                json!({"erreur": e.texte, "genre": genre, "attente": attente})
            }
        };
        return (200, "application/json", Cow::Owned(v.to_string().into_bytes()));
    }
    if let Some(n) = chemin.strip_prefix("/image/").and_then(|n| n.parse().ok()) {
        let lire = |cle: &str, defaut: f64| question.split('&').find_map(|x| x.strip_prefix(cle)?.strip_prefix('=')?.parse().ok()).unwrap_or(defaut);
        let image = fichier(n).and_then(|f| lecture::apercu_png(&f, lire("p", 0.0) as usize, lire("l", 900.0).clamp(40.0, 4000.0)));
        return match image {
            Some(i) => (200, "image/png", Cow::Owned(i)),
            None => (404, "text/plain", Cow::Borrowed(b"")),
        };
    }
    let nom = if chemin == "/" { "index.html" } else { &chemin[1..] };
    match PAGES.iter().find(|p| p.0 == nom) {
        Some(&(nom, contenu)) => (200, match nom.rsplit('.').next().unwrap_or("") {
            "html" => "text/html; charset=utf-8", "css" => "text/css", "js" => "text/javascript", "woff2" => "font/woff2", "png" => "image/png", "svg" => "image/svg+xml", _ => "application/octet-stream",
        }, Cow::Borrowed(contenu)),
        None => (404, "text/plain", Cow::Borrowed(b"")),
    }
}

// ── Fichiers montrés par la page ────────────────────────────────────────────

static FICHIERS: Mutex<Vec<PathBuf>> = Mutex::new(vec![]);
pub fn jeton(chemin: &Path) -> usize {
    let mut l = FICHIERS.lock();
    l.iter().position(|f| f == chemin).unwrap_or_else(|| { l.push(chemin.into()); l.len() - 1 }) + 1
}
pub fn fichier(n: usize) -> Option<PathBuf> {
    FICHIERS.lock().get(n.checked_sub(1)?).cloned()
}
pub fn fichier_de(p: &Value, cle: &str) -> R<PathBuf> {
    fichier(i(p, cle) as usize).ok_or_else(|| Erreur::refus(i18n::majuscule(&tr!("fichier introuvable")) + "."))
}
pub fn fichiers_de(p: &Value, cle: &str) -> Vec<PathBuf> {
    liste(p, cle).iter().filter_map(|n| fichier(n.as_u64()? as usize)).collect()
}
/// Ce que la page doit savoir d'un fichier : son numéro et son nom.
pub fn decrire(chemin: &Path) -> Value {
    json!({"n": jeton(chemin), "nom": crate::achats::nom_d_origine(chemin), "image": est_image(chemin), "apercu": est_image(chemin) || chemins::extension(chemin) == "pdf"})
}
pub fn est_image(chemin: &Path) -> bool {
    ["jpg", "jpeg", "png", "webp", "bmp", "gif"].contains(&chemins::extension(chemin).as_str())
}
/// Fichier rangé dans les données (chemin relatif de la base).
pub fn decrire_relatif(relatif: &str) -> Value {
    match chemins::absolu(relatif).filter(|c| c.is_file()) {
        Some(c) => decrire(&c),
        None => json!({"n": 0, "nom": relatif.rsplit('/').next().unwrap_or(relatif), "absent": true}),
    }
}
/// Fichiers lâchés dans la fenêtre ; `cible` : la zone de la page où ils sont tombés.
pub fn deposes(cible: &str, fichiers: Vec<PathBuf>) {
    veille::bouger();
    evenements::envoyer("fichiers", json!({"cible": cible, "fichiers": fichiers.iter().filter(|f| f.is_file()).map(|f| decrire(f)).collect::<Vec<_>>()}));
}
/// Au verrouillage : plus aucun numéro ne mène à un fichier, et rien n'est gardé en mémoire.
pub fn oublier() {
    FICHIERS.lock().clear();
    *ANNULATION.lock() = None;
    api_factures::oublier();
    api_fiche::oublier();
}

// ── Suppression annulable ───────────────────────────────────────────────────

struct Annulation {
    numero: i64,
    avant: Vec<u8>,
    changements: u64,
    fichiers: corbeille::Deplaces,
    quand: Instant,
}
static ANNULATION: Mutex<Option<Annulation>> = Mutex::new(None);

/// Supprime tout de suite, avec « Annuler » pendant 8 secondes. Une copie de la base est gardée en mémoire juste avant ; les
/// fichiers effacés vont dans la corbeille de l'appli.
pub fn supprimer_avec_annulation(db: &Base, texte: &str, action: impl FnOnce() -> R<()>) -> R<()> {
    static NUMERO: std::sync::atomic::AtomicI64 = std::sync::atomic::AtomicI64::new(1);
    let avant = db.octets()?;
    corbeille::commencer();
    let r = db.ensemble(action);
    let fichiers = corbeille::terminer();
    r?;
    let numero = NUMERO.fetch_add(1, std::sync::atomic::Ordering::SeqCst);
    *ANNULATION.lock() = Some(Annulation { numero, avant, changements: db.changements(), fichiers, quand: Instant::now() });
    message(texte, "ok", 8000, json!([[i18n::actuelle().defaire, "annuler_suppression", numero]]));
    evenements::modifie();
    std::thread::spawn(move || {
        std::thread::sleep(Duration::from_secs(10));
        let mut a = ANNULATION.lock();
        if a.as_ref().is_some_and(|x| x.numero == numero) {
            *a = None;
        }
    });
    Ok(())
}
fn annuler_suppression(numero: i64) -> R<()> {
    let db = base();
    let a = { let mut l = ANNULATION.lock(); if l.as_ref().is_some_and(|x| x.numero == numero) { l.take() } else { None } };
    let Some(a) = a.filter(|a| a.quand.elapsed() < Duration::from_secs(9)) else {
        message(&tr!("Annulation impossible : délai dépassé."), "orange", 0, Value::Null);
        return Ok(());
    };
    if db.changements() != a.changements {
        message(&tr!("Annulation impossible : d'autres modifications ont été faites depuis."), "orange", 0, Value::Null);
        return Ok(());
    }
    db.remettre(&a.avant)?;
    corbeille::restaurer(&a.fichiers);
    evenements::modifie();
    message(&tr!("Suppression annulée."), "ok", 0, Value::Null);
    Ok(())
}

// ── Appels ──────────────────────────────────────────────────────────────────

/// La base ouverte, ou une erreur « verrouillé ».
pub fn ouverte() -> R<parking_lot::ReentrantMutexGuard<'static, Base>> {
    let db = base();
    if db.ouverte() { Ok(db) } else { Err(Erreur::new(Genre::Verrouille, tr!("base fermée (appli verrouillée)"))) }
}
pub fn texte_de(p: &Value, cle: &str) -> String {
    s(p, cle).trim().to_string()
}
fn appeler(nom: &str, p: &Value) -> R<Value> {
    let rien = |r: R<()>| r.map(|()| Value::Null);
    match nom {
        "page_prete" => { fenetre::envoyer(Ev::Montrer); }
        "fen_reduire" => fenetre::reduire(),
        "fen_agrandir" => fenetre::agrandir(),
        "fen_fermer" => { fenetre::envoyer(Ev::Fermer); }
        "actif" => veille::bouger(),
        "demarrage" => return Ok(json!({"etat": lancement::etat(), "langue": i18n::pour_la_page(), "theme": {"choisi": lancement::theme(), "sombre": lancement::theme_sombre()},
            "version": env!("CARGO_PKG_VERSION"), "traitement": traitement::avancement()})),
        "dossier_habituel" => return rien(lancement::dossier_habituel()),
        "theme" => return rien(lancement::definir_theme(s(p, "nom"))),
        "langue" => {
            chemins::regler("langue", s(p, "code").into())?;
            lancement::redemarrer();
        }

        "solidite" => { let (score, conseil) = securite::solidite(s(p, "mdp")); return Ok(json!([score, conseil])) }
        "creer" => return Ok(lancement::creer(s(p, "mdp"), s(p, "confirmation"))?.into()),
        "terminer_creation" => return rien(lancement::terminer_creation()),
        "deverrouiller" => return rien(lancement::deverrouiller(s(p, "mdp"))),
        "deverrouiller_secours" => return rien(lancement::deverrouiller_secours(s(p, "cle"), s(p, "mdp"), s(p, "confirmation"))),
        "verrouiller" => lancement::verrouiller(),
        "enregistrer_cle" => return enregistrer_cle(s(p, "cle")),
        "copier" => return Ok(systeme::copier_texte(s(p, "texte")).into()),

        "choisir_fichiers" => {
            let extensions: Vec<&str> = liste(p, "extensions").iter().filter_map(Value::as_str).collect();
            let choisis = fenetre::choisir_fichiers(s(p, "titre"), &extensions, p.get("plusieurs") != Some(&json!(false)));
            return Ok(choisis.iter().map(|f| decrire(f)).collect());
        }
        "coller" => return Ok(systeme::coller()?.iter().filter(|f| f.is_file()).map(|f| decrire(f)).collect()),
        "fichier_pages" => return Ok(lecture::nombre_pages(&fichier_de(p, "n")?).into()),
        "fichier_ouvrir" => systeme::ouvrir(&securite::fichier_clair(&fichier_de(p, "n")?)?.to_string_lossy()),
        "fichier_montrer" => {
            let f = fichier_de(p, "n")?;
            systeme::montrer_fichier(&if b(p, "tel_quel") { f } else { securite::fichier_clair(&f)? });
        }
        "ouvrir_adresse" => {
            let a = s(p, "adresse");
            if a.starts_with("https://") || a.starts_with("http://") {
                systeme::ouvrir(a);
            }
        }
        "annuler_suppression" => return rien(annuler_suppression(i(p, "id"))),
        _ => return api_donnees::appeler(nom, p).or_else(|| api_fiche::appeler(nom, p)).or_else(|| api_factures::appeler(nom, p)).unwrap_or_else(|| Err(Erreur::autre(format!("« {nom} » ?")))),
    }
    Ok(Value::Null)
}
/// La clé de secours, dans un fichier texte choisi par la personne. Renvoie [texte à afficher, niveau].
fn enregistrer_cle(cle: &str) -> R<Value> {
    let Some(chemin) = fenetre::enregistrer_sous(&tr!("Enregistrer la clé de secours"), &tr!("Inventaire - cle de secours.txt"), "txt") else { return Ok(Value::Null) };
    let texte = tr!("{0} : clé de secours\n\n{1}\n\nElle permet de choisir un nouveau mot de passe si vous oubliez le vôtre. Gardez ce fichier hors de l'ordinateur (clé USB, papier).\n", systeme::NOM, cle);
    Ok(match std::fs::write(&chemin, texte) {
        Ok(()) => json!([tr!("Clé enregistrée dans : {0}", chemin.display()), "ok"]),
        Err(e) => json!([tr!("Enregistrement impossible ({0}).", e), "rouge"]),
    })
}
