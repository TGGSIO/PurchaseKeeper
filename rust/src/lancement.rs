//! Démarrage, création du mot de passe, verrouillage, restauration et fermeture.

use crate::base::{self, base};
use crate::erreur::{Erreur, Genre, R};
use crate::evenements::{self, message};
use crate::fenetre::{self, Ev};
use crate::ia::client;
use crate::json::*;
use crate::securite::{self, Coffre};
use crate::{chemins, corbeille, echanges, i18n, systeme, tr, veille};
use parking_lot::Mutex;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicBool, Ordering::SeqCst};
use std::sync::Arc;
use std::time::Duration;

/// Copie automatique faite au lancement : vérifiée dès que la clé est connue.
static COPIE_DU_JOUR: Mutex<Option<PathBuf>> = Mutex::new(None);
static PREMIER: AtomicBool = AtomicBool::new(true);
/// Mot de passe en cours de création : (securite.json, clé). Rien n'est écrit avant « Terminer ».
static CREATION: Mutex<Option<(Value, [u8; 32])>> = Mutex::new(None);

pub fn principal() -> i32 {
    let arguments: Vec<String> = std::env::args().collect();
    std::panic::set_hook(Box::new(panique));
    if arguments.iter().any(|a| a == crate::alerte_garantie::OPTION) {
        return fenetre::alerte();
    }
    if systeme::deja_lancee() {
        return 0;
    }
    i18n::demarrer();
    preparer();
    #[cfg(debug_assertions)]
    if let Some(port) = arguments.iter().position(|a| a == "--serveur").and_then(|i| arguments.get(i + 1)) {
        return crate::serveur_essai::servir(port);
    }
    fenetre::ouvrir(theme_sombre())
}
/// Une erreur imprévue : notée sans son message (il peut contenir des données), et signalée dans l'appli.
fn panique(p: &std::panic::PanicHookInfo) {
    let lieu = p.location().map_or(String::new(), |l| format!("{}:{}", l.file(), l.line()));
    chemins::journal(&format!("Erreur imprévue : {lieu}"));
    #[cfg(debug_assertions)]
    eprintln!("{p}");
    message(&tr!("Une erreur inattendue s'est produite ({0}). L'appli continue de fonctionner ; l'endroit du problème est noté dans {1}.", lieu, chemins::dossier_base().join("journal.log").display()), "rouge", 0, Value::Null);
}
fn preparer() {
    if chemins::dossier_absent().is_some() {
        return;
    }
    securite::nettoyer_temporaires(true); // copies déchiffrées laissées par une coupure de courant
    match base::sauvegarde_auto(&chemins::chemin_base(), &chemins::dossier_donnees().join("sauvegardes"), 14) {
        Ok(c) => *COPIE_DU_JOUR.lock() = c,
        Err(e) => chemins::journal(&format!("Sauvegarde automatique impossible ({})", e.nature())), // n'empêche pas de démarrer
    }
    corbeille::vider(Duration::from_secs(3600));
}

// ── Thème ───────────────────────────────────────────────────────────────────

pub fn theme() -> String {
    chemins::lire_config().get("theme").and_then(Value::as_str).filter(|t| ["clair", "sombre", "auto"].contains(t)).unwrap_or("sombre").into()
}
pub fn theme_sombre() -> bool {
    match theme().as_str() { "auto" => systeme::sombre(), t => t == "sombre" }
}
pub fn definir_theme(choisi: &str) -> R<()> {
    let db = base();
    if db.ouverte() {
        db.definir_param("theme", choisi)?;
    }
    chemins::regler("theme", choisi.into())?;
    annoncer_theme();
    Ok(())
}
/// Aussi quand Windows passe du clair au sombre, avec le réglage « automatique ».
pub fn annoncer_theme() {
    fenetre::envoyer(Ev::Theme(theme_sombre()));
    evenements::envoyer("theme", json!({"choisi": theme(), "sombre": theme_sombre()}));
}

// ── Où en est l'appli ───────────────────────────────────────────────────────

/// L'écran à montrer, et ce qu'il doit dire.
pub fn etat() -> Value {
    if let Some(d) = chemins::dossier_absent() {
        return json!({"ecran": "erreur", "texte": tr!("Le dossier de vos données n'est pas accessible :\n{0}\n\nVos données ne sont pas perdues : branchez le disque, puis rouvrez l'appli.", d.display()), "habituel": true});
    }
    if base().ouverte() {
        return json!({"ecran": "appli"});
    }
    let dossier = chemins::dossier_donnees();
    if securite::configure(&dossier) {
        let attente = securite::lire_config(&dossier).map_or(0, |c| securite::attente_restante(&c));
        return json!({"ecran": "verrou", "attente": attente});
    }
    if securite::est_chiffre(&chemins::chemin_base()) {
        chemins::journal("Ouverture de la base impossible (securite.json absent)");
        return json!({"ecran": "erreur", "texte": tr!("La base de données ne peut pas être ouverte :\n{0}\n\nDossier : {1}\nUne copie récente se trouve dans le sous-dossier « sauvegardes ».", "base chiffrée mais fichier « securite.json » absent", dossier.display())});
    }
    let fichiers = a_chiffrer(&dossier).len();
    let existant = chemins::chemin_base().is_file() || fichiers > 0;
    json!({"ecran": "creation", "existant": existant})
}
pub fn dossier_habituel() -> R<()> {
    chemins::definir_dossier_donnees(None)?;
    fenetre::envoyer(Ev::Relancer);
    Ok(())
}

// ── Mot de passe ────────────────────────────────────────────────────────────

fn a_chiffrer(dossier: &Path) -> Vec<PathBuf> {
    ["factures", "photos", "pieces", chemins::ATTENTE].iter().flat_map(|d| chemins::fichiers(&dossier.join(d))).filter(|f| !chemins::nom(f).ends_with(".ecriture") && !securite::est_chiffre(f)).collect()
}
pub fn verifier_nouveau(mdp: &str, confirmation: &str) -> R<()> {
    if mdp.chars().count() < securite::LONGUEUR_MINIMUM {
        return Err(Erreur::refus(tr!("Le mot de passe doit faire au moins {0} caractères.", securite::LONGUEUR_MINIMUM)));
    }
    if mdp != confirmation {
        return Err(Erreur::refus(tr!("Les deux mots de passe ne sont pas identiques.")));
    }
    if securite::solidite(mdp).0 < 1 {
        return Err(Erreur::refus(tr!("Ce mot de passe est trop facile à deviner.")));
    }
    Ok(())
}
/// Première étape : renvoie la clé de secours à noter.
pub fn creer(mdp: &str, confirmation: &str) -> R<String> {
    verifier_nouveau(mdp, confirmation)?;
    if securite::configure(&chemins::dossier_donnees()) {
        return Err(Erreur::autre("déjà configuré"));
    }
    let (config, cle, secours) = securite::preparer(mdp)?;
    *CREATION.lock() = Some((config, cle));
    Ok(secours)
}
/// Seconde étape : la clé est notée. Les fichiers déjà là (aucun, en général) sont chiffrés un par un, chacun en entier ou pas
/// du tout.
pub fn terminer_creation() -> R<()> {
    let Some((config, cle)) = CREATION.lock().take() else { return Err(Erreur::autre("création")) };
    let dossier = chemins::dossier_donnees();
    let echec = |e: Erreur| Erreur::refus(tr!("Le chiffrement n'a pas pu se faire ({0}). Rien n'a été modifié : vos données sont intactes. Vérifiez la place libre sur le disque puis réessayez.", e));
    let essai = (|| -> R<()> {
        securite::ecrire_config(&dossier, &config)?;
        securite::activer(Some(Arc::new(Coffre::new(cle))));
        for f in a_chiffrer(&dossier) {
            securite::ecrire_octets(&f, &std::fs::read(&f)?)?;
        }
        Ok(())
    })();
    if let Err(e) = essai {
        if a_chiffrer(&dossier).len() == chemins::fichiers(&dossier).len() {
            let _ = std::fs::remove_file(dossier.join(securite::NOM_FICHIER));
        }
        securite::activer(None);
        *CREATION.lock() = Some((config, cle));
        return Err(echec(e));
    }
    securite::activer(None);
    ouvrir(Coffre::new(cle))?;
    message(&tr!("Mot de passe créé : vos données sont maintenant chiffrées sur le disque."), "ok", 20000, Value::Null);
    Ok(())
}
pub fn deverrouiller(mdp: &str) -> R<()> {
    ouvrir(securite::deverrouiller(&chemins::dossier_donnees(), mdp)?)
}
pub fn deverrouiller_secours(cle: &str, nouveau: &str, confirmation: &str) -> R<()> {
    verifier_nouveau(nouveau, confirmation)?;
    let dossier = chemins::dossier_donnees();
    let c = securite::deverrouiller_secours(&dossier, cle)?;
    securite::changer_mot_de_passe(&dossier, &c, nouveau)?;
    ouvrir(c)
}
fn ouvrir(coffre: Coffre) -> R<()> {
    let coffre = Arc::new(coffre);
    let db = base();
    db.ouvrir(Some(coffre.clone())).map_err(|e| Erreur::refus(tr!("La base de données ne peut pas être ouverte ({0}). Une copie récente se trouve dans le sous-dossier « sauvegardes ».", e.nature())))?;
    db.differee.set(true);
    securite::activer(Some(coffre.clone()));
    let choisi = db.param("theme", "sombre");
    drop(db);
    if theme() != choisi {
        let _ = chemins::regler("theme", choisi.into());
        annoncer_theme();
    }
    if PREMIER.swap(false, SeqCst) {
        let mut config = chemins::lire_config();
        if let Some(m) = config.shift_remove("message_demarrage") { // laissé par une restauration
            let _ = chemins::ecrire_config(&config);
            message(s(&m, "texte"), s(&m, "niveau"), 15000, Value::Null);
        }
        verifier_copie_du_jour(coffre);
        veille::demarrer();
    }
    veille::bouger();
    Ok(())
}
fn verifier_copie_du_jour(coffre: Arc<Coffre>) {
    let Some(copie) = COPIE_DU_JOUR.lock().take().filter(|c| securite::est_chiffre(c)) else { return };
    std::thread::spawn(move || if base::verifier_sauvegarde(&copie, &coffre) {
        message(&tr!("Sauvegarde automatique du jour faite et vérifiée : elle est chiffrée et s'ouvre correctement."), "ok", 0, Value::Null);
    } else {
        chemins::journal("Sauvegarde automatique : vérification échouée");
        message(&tr!("La sauvegarde automatique du jour n'a pas passé la vérification. Faites une sauvegarde complète dans Réglages > Données."), "rouge", 20000, Value::Null);
    });
}
/// Cache tout, écrit les derniers changements, ferme la base et efface la clé de la mémoire.
pub fn verrouiller() {
    if securite::coffre().is_none() {
        return;
    }
    client::annuler();
    evenements::envoyer("verrouille", Value::Null); // d'abord : plus rien d'affiché
    let db = base();
    crate::api::oublier();
    if db.fermer().is_err() {
        db.oublier(); // disque débranché : rien ne peut plus être gardé, mais les données ne restent pas en mémoire
    }
    drop(db);
    securite::verrouiller();
}

// ── Relance et fermeture ────────────────────────────────────────────────────

pub fn fermer() {
    client::annuler();
    if let Err(e) = base().fermer() {
        chemins::journal(&format!("Enregistrement impossible à la fermeture ({})", e.nature()));
    }
    securite::verrouiller();
    systeme::rendre_la_place();
}
pub fn redemarrer() {
    fenetre::envoyer(Ev::Relancer);
}
fn au_prochain_demarrage(texte: String, niveau: &str) {
    let _ = chemins::regler("message_demarrage", json!({"texte": texte, "niveau": niveau}));
}
pub fn restaurer(source: &Path, secret: &str) -> R<()> {
    echanges::verifier(source, secret, None).map_err(|e| Erreur::refus(match e.genre {
        Genre::SecretRequis => tr!("Restauration impossible : cette sauvegarde est chiffrée, il faut son mot de passe."),
        Genre::MotDePasse(_) => tr!("Restauration impossible : mot de passe ou clé de secours incorrect pour cette sauvegarde."),
        _ => tr!("Restauration impossible : {0}", e),
    }))?;
    client::annuler();
    evenements::envoyer("verrouille", Value::Null);
    base().fermer()?;
    match echanges::restaurer(source, secret) {
        Ok(ancien) => au_prochain_demarrage(tr!("Restauration terminée : les données ont été restaurées. Les anciennes sont dans : {0}", ancien.display()), "ok"),
        Err(e) => {
            chemins::journal(&format!("Restauration impossible ({})", e.nature()));
            au_prochain_demarrage(tr!("La restauration a échoué ({0}) : rien n'a été remplacé.", e), "rouge");
        }
    }
    securite::verrouiller();
    redemarrer();
    Ok(())
}
