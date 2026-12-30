//! Ce que l'appli surveille quand elle est ouverte : l'écriture des changements, le verrouillage après un temps sans rien
//! faire, la sauvegarde sur un autre disque, la fin des garanties, le changement de jour et de thème de Windows.

use crate::base::{base, Base};
use crate::erreur::R;
use crate::evenements::{self, message};
use crate::json::*;
use crate::outils::*;
use crate::{achats, alerte_garantie, chemins, copie_disque, fenetre, lancement, securite, systeme, tr};
use chrono::NaiveDate;
use parking_lot::Mutex;
use std::path::Path;
use std::sync::atomic::{AtomicBool, Ordering::SeqCst};
use std::time::{Duration, Instant};

static ACTIVITE: Mutex<Option<Instant>> = Mutex::new(None);
/// Clavier ou souris utilisés dans l'appli : le délai avant verrouillage repart de zéro.
pub fn bouger() {
    *ACTIVITE.lock() = Some(Instant::now());
}

pub fn demarrer() {
    std::thread::spawn(|| {
        let toutes = |d: u64| Duration::from_secs(d);
        let (mut jour, mut sombre, mut changements, mut ratee) = (aujourd_hui(), systeme::sombre(), 0, false);
        let mut prochaine = Instant::now() + toutes(3);
        let mut tour = 0u64;
        loop {
            std::thread::sleep(Duration::from_millis(500));
            tour += 1;
            let maintenant = systeme::sombre();
            if maintenant != sombre {
                sombre = maintenant;
                if lancement::theme() == "auto" {
                    lancement::annoncer_theme();
                }
            }
            let db = base();
            if !db.ouverte() {
                continue;
            }
            match db.sauver(false) { // les écritures d'un même geste sont regroupées
                Ok(()) => ratee = false,
                Err(e) if !ratee => { // disque plein, débranché : un seul message, et on réessaie
                    ratee = true;
                    message(&tr!("Vos derniers changements n'ont pas pu être enregistrés ({0}). Vérifiez qu'il reste de la place sur le disque. L'appli réessaie toute seule.", e), "rouge", 0, Value::Null);
                }
                Err(_) => {}
            }
            if jour != aujourd_hui() { // appli restée ouverte après minuit
                jour = aujourd_hui();
                evenements::modifie();
            }
            if tour % 3 == 0 && db.changements() != changements {
                changements = db.changements();
                let _ = noter_garanties(&db);
            }
            if tour % 20 == 0 {
                let minutes = db.param_nombre("verrou_minutes", 15.0);
                if minutes > 0.0 && ACTIVITE.lock().is_some_and(|a| a.elapsed().as_secs_f64() >= minutes * 60.0) {
                    drop(db);
                    lancement::verrouiller();
                    continue;
                }
            }
            if Instant::now() >= prochaine {
                prochaine = Instant::now() + toutes(30 * 60);
                let _ = noter_garanties(&db).and_then(|()| prevenir(&db));
                drop(db);
                if copie_disque::a_faire(chrono::Local::now().naive_local()) {
                    copier(false);
                }
            }
        }
    });
}

// ── Garanties ───────────────────────────────────────────────────────────────

fn garanties(db: &Base) -> R<Vec<(String, NaiveDate)>> {
    let jour = aujourd_hui();
    Ok(achats::possedes(db)?.iter().filter_map(|a| {
        let g = achats::garantie(a, jour);
        g.fin.filter(|_| g.active()).map(|f| (s(a, "nom").to_string(), f))
    }).collect())
}
pub fn fins(db: &Base) -> R<Vec<NaiveDate>> {
    Ok(garanties(db)?.into_iter().map(|g| g.1).collect())
}
fn noter_garanties(db: &Base) -> R<()> {
    if alerte_garantie::delai() > 0 { alerte_garantie::noter_fins(&fins(db)?) } else { Ok(()) }
}
/// Appli ouverte et visible : le message s'affiche dedans, avec le nom de l'objet.
fn prevenir(db: &Base) -> R<()> {
    let jour = aujourd_hui();
    let dues = if fenetre::visible() { alerte_garantie::a_prevenir(jour, true) } else { vec![] };
    if dues.is_empty() {
        return Ok(());
    }
    let noms: Vec<String> = garanties(db)?.into_iter().filter(|g| dues.contains(&g.1)).map(|g| g.0).collect();
    let texte = match noms.as_slice() {
        [nom] => tr!("La garantie de « {0} » se termine {1}.", nom, alerte_garantie::quand(dues[0], jour)),
        _ => tr!("{0} garanties se terminent bientôt", dues.len()) + ".",
    };
    message(&texte, "orange", 15000, json!([[tr!("Voir"), "page", "garanties"]]));
    alerte_garantie::noter_faites(&dues, jour, true)
}

// ── Sauvegarde sur un autre disque ──────────────────────────────────────────

static EN_COURS: AtomicBool = AtomicBool::new(false);
static ERREUR: AtomicBool = AtomicBool::new(false);
pub fn copie_en_cours() -> bool {
    EN_COURS.load(SeqCst)
}
pub fn copie_ratee() -> bool {
    ERREUR.load(SeqCst)
}
fn change() {
    evenements::envoyer("reglages", Value::Null);
}
pub fn choisir_copie(dossier: Option<&Path>) -> R<()> {
    copie_disque::definir(dossier)?;
    ERREUR.store(false, SeqCst);
    change();
    if dossier.is_some() {
        copier(true);
    }
    Ok(())
}
pub fn copier(demandee: bool) {
    static RETARD_DIT: AtomicBool = AtomicBool::new(false);
    static ERREUR_DITE: AtomicBool = AtomicBool::new(false);
    let (octets, coffre) = {
        let db = base();
        if !db.ouverte() {
            return;
        }
        let Some(coffre) = securite::coffre() else { return };
        if copie_disque::trouver().is_none() {
            change();
            if copie_disque::en_retard(chrono::Local::now().naive_local()) && !RETARD_DIT.swap(true, SeqCst) {
                message(&tr!("La sauvegarde sur l'autre disque date de plus de 3 semaines. Branchez ce disque."), "orange", 0, Value::Null);
            }
            return;
        }
        if EN_COURS.swap(true, SeqCst) {
            return;
        }
        (db.octets(), coffre)
    };
    change();
    let choisi = copie_disque::choisi();
    std::thread::spawn(move || {
        let r = octets.and_then(|o| copie_disque::sauvegarder(&copie_disque::trouver().unwrap_or_default(), &o, &coffre));
        EN_COURS.store(false, SeqCst);
        match r {
            Ok(_) => {
                ERREUR.store(false, SeqCst);
                if copie_disque::choisi() == choisi { // sinon, le dossier a été changé entre-temps
                    let _ = copie_disque::noter_reussie(chrono::Local::now().naive_local());
                }
                if demandee {
                    message(&tr!("Sauvegarde faite et vérifiée sur l'autre disque."), "ok", 0, Value::Null);
                }
            }
            Err(e) if base().ouverte() => { // verrouillée pendant la copie : elle sera refaite, sans alarme
                chemins::journal(&format!("Sauvegarde sur l'autre disque impossible ({})", e.nature()));
                ERREUR.store(true, SeqCst);
                if !ERREUR_DITE.swap(true, SeqCst) || demandee {
                    message(&tr!("La sauvegarde sur l'autre disque a échoué. Vérifiez qu'il est branché et qu'il reste de la place."), "rouge", 0, Value::Null);
                }
            }
            Err(_) => {}
        }
        change();
    });
}
