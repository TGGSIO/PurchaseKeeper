//! Factures déposées : lecture (en fond, une à la fois), puis création automatique ou file « À vérifier ».
//!
//! - mode automatique et tous les contrôles verts : l'achat est créé, avec « Voir », « Corriger », « Annuler » ;
//! - sinon rien n'est enregistré : la facture rejoint la file et sa page de vérification s'ouvre.
//! Plusieurs fichiers : un résumé à la fin. Appli verrouillée pendant une lecture : la suite attend le mot de passe.

use crate::base::{base, Base};
use crate::erreur::{Erreur, Genre, R};
use crate::evenements::{self, message};
use crate::factures::decoupage::{decouper, Analyse, Document};
use crate::factures::extraction::Extraction;
use crate::factures::lecture::{self, Lecture, Relecture};
use crate::factures::{automatique, commandes, decoupage, enregistrement, resume_commande};
use crate::ia::{self, client};
use crate::json::*;
use crate::outils::*;
use crate::{chemins, i18n, p, projets, tr};
use parking_lot::Mutex;
use std::collections::{HashMap, VecDeque};
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicBool, Ordering::SeqCst};
use std::time::Duration;

#[derive(Default)]
struct Etat {
    a_traiter: VecDeque<PathBuf>,
    total: usize,
    en_cours: bool,
    avancement: Value,
    /// création -> ce qu'il faut pour « Corriger »
    memoire: Option<HashMap<i64, Lu>>,
    a_enrichir: VecDeque<i64>,
    enrichissement: bool,
}
/// Un fichier lu.
#[derive(Clone)]
pub struct Lu {
    pub chemin: PathBuf,
    pub lecture: Lecture,
    pub empreinte: String,
}
static ETAT: Mutex<Option<Etat>> = Mutex::new(None);
fn etat<T>(f: impl FnOnce(&mut Etat) -> T) -> T {
    f(ETAT.lock().get_or_insert_with(Etat::default))
}
pub fn en_cours() -> bool {
    etat(|e| e.en_cours)
}
/// Pour la page qui vient de s'ouvrir ou d'être déverrouillée.
pub fn avancement() -> Value {
    etat(|e| e.avancement.clone())
}
/// Travaille avec la base ; appli verrouillée entre-temps : attend le mot de passe.
fn avec_base<T>(f: impl FnOnce(&Base) -> T) -> T {
    loop {
        let b = base();
        if b.ouverte() {
            return f(&b);
        }
        drop(b);
        std::thread::sleep(Duration::from_millis(250));
    }
}

/// Ajoute des fichiers à traiter. Renvoie le nombre de fichiers acceptés (PDF, JPG, PNG).
pub fn deposer(fichiers: Vec<PathBuf>) -> usize {
    let acceptes: Vec<PathBuf> = fichiers.into_iter().filter(|f| lecture::EXTENSIONS.contains(&chemins::extension(f).as_str()) && f.is_file()).collect();
    if acceptes.is_empty() {
        message(&tr!("Seuls les PDF, JPG et PNG sont acceptés comme factures."), "orange", 0, Value::Null);
        return 0;
    }
    let n = acceptes.len();
    let demarrer = etat(|e| {
        e.total += n;
        e.a_traiter.extend(acceptes);
        !std::mem::replace(&mut e.en_cours, true)
    });
    if demarrer {
        std::thread::spawn(tout_traiter);
    }
    n
}
fn avancer(texte: String) {
    let v = etat(|e| {
        e.avancement = json!({"fait": e.total.saturating_sub(e.a_traiter.len() + 1), "total": e.total, "texte": texte});
        e.avancement.clone()
    });
    evenements::envoyer("traitement", v);
}
fn erreur(fichier: &str, resume: String) -> Value {
    json!({"fichier": fichier, "statut": "erreur", "resume": resume})
}
/// Lit un fichier (sans toucher à la base).
pub fn analyser(chemin: &Path) -> R<Lu> {
    static UN: Mutex<()> = Mutex::new(()); // la lecture n'avance pas plus vite à plusieurs
    let _un = UN.lock();
    Ok(Lu { chemin: chemin.into(), lecture: lecture::lire_fichier(chemin), empreinte: enregistrement::empreinte(chemin)? })
}
fn tout_traiter() {
    let mut resultats: Vec<Value> = vec![];
    loop {
        let mut captures: Vec<Lu> = vec![];
        while let Some(chemin) = etat(|e| e.a_traiter.front().cloned()) {
            let nom = chemins::nom(&chemin);
            let (rang, total) = etat(|e| (e.total - e.a_traiter.len() + 1, e.total));
            avancer(tr!("Lecture de « {0} » ({1} sur {2})… quelques secondes par page d'image", nom, rang, total));
            // Une facture qui pose problème n'arrête pas les suivantes.
            let r = std::panic::catch_unwind(|| analyser(&chemin)).unwrap_or_else(|_| Err(Erreur::autre("lecture")));
            etat(|e| e.a_traiter.pop_front());
            match r {
                Err(e) => resultats.push(erreur(&nom, tr!("lecture impossible : {0}", e))),
                Ok(lu) if resume_commande::est_resume(&lu.lecture.texte) => captures.push(lu), // attend les autres captures du même lot
                Ok(lu) => resultats.push(std::panic::catch_unwind(|| une_facture(&lu)).unwrap_or_else(|_| Err(Erreur::autre("panique"))).unwrap_or_else(|e| erreur(&nom, e.texte))),
            }
        }
        // Captures de commande : regroupées, puis traitées ensemble.
        let jour = aujourd_hui();
        let resumes: Vec<_> = captures.iter().map(|c| resume_commande::lire(&c.lecture.texte, jour)).collect();
        for groupe in resume_commande::regrouper(&resumes) {
            let groupe: Vec<Lu> = groupe.into_iter().map(|i| captures[i].clone()).collect();
            let nom = chemins::nom(&groupe[0].chemin);
            resultats.push(std::panic::catch_unwind(|| une_commande(groupe)).unwrap_or_else(|_| Err(Erreur::autre("panique"))).unwrap_or_else(|e| erreur(&nom, e.texte)));
        }
        let fini = etat(|e| {
            let fini = e.a_traiter.is_empty(); // d'autres fichiers ont pu arriver pendant ces lectures
            if fini {
                (e.en_cours, e.total, e.avancement) = (false, 0, Value::Null);
            }
            fini
        });
        if fini {
            break;
        }
    }
    evenements::envoyer("traitement", Value::Null);
    avec_base(|_| annoncer(resultats));
}

// ── Résumés de commande (AliExpress…) : plusieurs captures pour une même commande ──

fn une_commande(mut groupe: Vec<Lu>) -> R<Value> {
    let jour = aujourd_hui();
    let lire = |t: &str| resume_commande::lire(t, jour);
    // La capture qui porte le numéro de commande devient le justificatif principal ; les autres sont jointes.
    groupe.sort_by_key(|c| lire(&c.lecture.texte).numero.is_empty());
    let regles = resume_commande::fusionner(&groupe.iter().map(|c| lire(&c.lecture.texte)).collect::<Vec<_>>());
    // Une image se relit : noms des articles et vendeur sans la photo ni le logo ; et, si le compte ne tombe pas juste ou
    // qu'un chiffre est introuvable, la zone des montants agrandie.
    let mut essai = resume_commande::vers_document(&regles);
    let montants = !essai.coherent() || !automatique::chiffres_absents(&mut essai).is_empty();
    avancer(tr!("Relecture de « {0} »", chemins::nom(&groupe[0].chemin)) + &if montants { tr!(" (montants agrandis)…") } else { "…".into() });
    let relues: Vec<Relecture> = groupe.iter().map(|c| lecture::relire_capture(&c.chemin, montants, 3)).collect();
    let zooms: Vec<String> = relues.iter().flat_map(|r| r.montants.clone()).collect();
    let separateur = decoupage::SEPARATEUR.to_string();
    let textes: Vec<&str> = groupe.iter().map(|c| c.lecture.texte.as_str()).collect();
    let noms = groupe.iter().map(|c| tr!("« {0} »", chemins::nom(&c.chemin))).collect::<Vec<_>>().join(", ");
    let reglages = avec_base(client::Reglages::lire);
    let mut lu_par_ia = None;
    if client::active(&reglages, "factures") && !client::en_cours() {
        // Le code contrôle l'IA sur le texte lu, relectures agrandies comprises.
        let texte = textes.iter().copied().chain(zooms.iter().map(String::as_str)).collect::<Vec<_>>().join(&separateur);
        avancer(tr!("L'IA locale lit {0} (résumé de commande)…", noms));
        lu_par_ia = client::lancer(reglages, "factures", &tr!("L'IA locale lit un résumé de commande…"), |c| {
            let images: Vec<Vec<u8>> = groupe.iter().flat_map(|c| lecture::images_pour_ia(&c.chemin, 1, LARGEUR_IA)).collect();
            ia::resume_commande::lire(c, &images, &texte, jour)
        }).ok();
    }
    let (resume_ia, erreurs_ia) = lu_par_ia.unwrap_or_default();
    let mut doc = resume_commande::vers_document(&ia::resume_commande::completer(&regles, resume_ia.as_ref()));
    relues.iter().for_each(|r| resume_commande::appliquer_relecture(&mut doc, &r.articles));
    let mut relectures: Vec<_> = zooms.iter().map(|t| (resume_commande::montants(&lire(t)), "zoom")).collect();
    relectures.extend(resume_ia.as_ref().map(|r| (resume_commande::montants(r), "ia")));
    doc.relectures = zooms.clone();
    resume_commande::reconcilier(&mut doc, &relectures);
    let lu = Lu { lecture: Lecture { texte: textes.join(&separateur), methode: groupe[0].lecture.methode.clone(), pages: groupe.len(), avertissement: String::new() }, ..groupe[0].clone() };
    avec_base(|db| decider_commande(db, &groupe, lu, doc, &erreurs_ia))
}
const LARGEUR_IA: f64 = 1400.0;

/// Une commande vue sur une ou plusieurs captures, traitée EXACTEMENT comme une facture : créée toute seule si tout est vert
/// (un montant corrigé avec une solution unique reste « à confirmer »), complétée si elle existe déjà, signalée si c'est un
/// doublon, sinon « À vérifier ».
fn decider_commande(db: &Base, groupe: &[Lu], lu: Lu, mut doc: Document, erreurs_ia: &[String]) -> R<Value> {
    let autres: Vec<PathBuf> = groupe[1..].iter().map(|c| c.chemin.clone()).collect();
    let nom = chemins::nom(&lu.chemin) + &if autres.is_empty() { String::new() } else { tr!(" (+ {0} capture{1})", autres.len(), if autres.len() > 1 { "s" } else { "" }) };
    let evaluation = automatique::evaluer_document(db, &lu.lecture, &mut doc, &lu.empreinte, aujourd_hui(), None)?;
    if let Some(raison) = evaluation.raison("doublon") {
        let mut deja = false;
        for c in groupe {
            deja |= !db.valeur("SELECT id FROM factures WHERE empreinte = ?", p![c.empreinte])?.is_null();
        }
        if !deja { // nouvelles captures d'une commande déjà là : on complète
            let faits = db.ensemble(|| groupe.iter().map(|c| commandes::completer_commande(db, &doc, &c.chemin)).collect::<R<Vec<_>>>())?;
            if let Some(Some(fait)) = faits.into_iter().next() {
                evenements::modifie();
                return Ok(json!({"fichier": nom, "statut": "complété", "resume": fait}));
            }
        }
        return Ok(json!({"fichier": nom, "statut": "doublon", "resume": tr!("déjà importé, rien n'a été créé en double : {0}", raison)}));
    }
    let mut raisons = evaluation.raisons();
    if let Some(e) = erreurs_ia.first().filter(|_| !raisons.is_empty()) {
        raisons.push(("ia".into(), tr!("lecture par l'IA écartée en partie après 2 corrections : ") + e));
    }
    if raisons.is_empty() && automatique::mode_automatique(db) {
        let mut c = automatique::creer_documents(db, &lu.chemin, std::slice::from_mut(&mut doc), &chemins::nom(&lu.chemin), 0, &autres)?;
        c["livraison_a_completer"] = doc.date_livraison.is_none().into();
        c["a_confirmer"] = doc.note_corrections().into();
        return Ok(json!({"fichier": nom, "statut": "créé", "resume": c["resume"], "creation": creee(db, c, lu, &doc.extraction)?}));
    }
    let mut r = en_attente(db, &lu, raisons, &autres)?;
    r["fichier"] = nom.into();
    Ok(r)
}

// ── Factures ────────────────────────────────────────────────────────────────

fn une_facture(lu: &Lu) -> R<Value> {
    let jour = aujourd_hui();
    let mut analyse = decouper(&lu.lecture.texte, jour);
    let mut notes = vec![];
    // Un document dont SEUL le total ne tombe pas juste : l'IA locale le relit. Sa version n'est gardée que si tout devient
    // vert ; sinon « À VÉRIFIER ».
    let (reglages, cibles) = avec_base(|db| -> R<_> {
        let r = client::Reglages::lire(db);
        let mut cibles = vec![];
        if automatique::mode_automatique(db) && client::active(&r, "factures") && !client::en_cours() {
            for (i, d) in analyse.documents.iter_mut().enumerate() {
                let douteux = automatique::evaluer_document(db, &lu.lecture, d, &lu.empreinte, jour, None)?.raisons();
                if !douteux.is_empty() && douteux.iter().all(|r| r.0 == "total") {
                    cibles.push(i);
                }
            }
        }
        Ok((r, cibles))
    })?;
    if !cibles.is_empty() {
        avancer(tr!("« {0} » : le total ne tombe pas juste, l'IA locale relit la facture…", chemins::nom(&lu.chemin)));
        let documents: Vec<Document> = cibles.iter().map(|i| analyse.documents[*i].clone()).collect();
        let r = client::lancer(reglages, "factures", &tr!("L'IA locale relit une facture dont le total ne tombe pas juste…"), |c| documents.iter().map(|d| ia::decoupage::corriger(c, d, jour)).collect::<R<Vec<_>>>());
        for (i, (corrige, explication)) in cibles.into_iter().zip(r.unwrap_or_default()) {
            match corrige {
                Some(d) => analyse.documents[i] = d,
                None => notes.push(tr!("{0} : À VÉRIFIER — {1}", analyse.documents[i].libelle(), explication)),
            }
        }
    }
    avec_base(|db| decider(db, lu, analyse, notes))
}
/// Création automatique si tous les documents du fichier sont verts (et le mode automatique activé), sinon file « À vérifier ».
/// Un document déjà importé n'est jamais recréé : il est signalé.
fn decider(db: &Base, lu: &Lu, analyse: Analyse, notes_ia: Vec<String>) -> R<Value> {
    let nom = chemins::nom(&lu.chemin);
    if analyse.documents.is_empty() {
        let mut raisons = automatique::raisons_sans_document(&lu.lecture);
        if raisons.is_empty() {
            raisons.push(("lecture".into(), tr!("rien de lisible")));
        }
        return en_attente(db, lu, raisons, &[]);
    }
    let multiple = analyse.multiple();
    let (mut nouveaux, mut explications, mut raisons) = (vec![], vec![], vec![]);
    for mut d in analyse.documents {
        let ev = automatique::evaluer_document(db, &lu.lecture, &mut d, &lu.empreinte, aujourd_hui(), None)?;
        if let Some(r) = ev.raison("doublon") {
            explications.push(r.to_string());
            continue;
        }
        raisons.extend(ev.raisons().into_iter().map(|(c, t)| (c, if multiple { format!("{} : {t}", d.libelle()) } else { t })));
        nouveaux.push(d);
    }
    if nouveaux.is_empty() {
        let mut uniques: Vec<String> = vec![];
        explications.into_iter().for_each(|e| if !uniques.contains(&e) { uniques.push(e) });
        return Ok(json!({"fichier": nom, "statut": "doublon", "resume": tr!("déjà importé, rien n'a été créé en double : ") + &uniques.join(" ; ")}));
    }
    raisons.extend(notes_ia.into_iter().map(|n| ("ia".to_string(), n)));
    if raisons.is_empty() && automatique::mode_automatique(db) {
        let c = automatique::creer_documents(db, &lu.chemin, &mut nouveaux, &nom, explications.len(), &[])?;
        return Ok(json!({"fichier": nom, "statut": "créé", "resume": c["resume"], "creation": creee(db, c, lu.clone(), &nouveaux[0].extraction)?, "doublons": explications}));
    }
    en_attente(db, lu, raisons, &[])
}
fn creee(db: &Base, mut c: Value, lu: Lu, e: &Extraction) -> R<Value> {
    let ident = i(&c, "id");
    etat(|e| e.memoire.get_or_insert_with(HashMap::new).insert(ident, lu));
    c["achat_ids"] = json!(apres_creation(db, commandes::nombres(&c["achat_ids"]), &e.carte, Some(ident)));
    evenements::modifie();
    Ok(c)
}
fn en_attente(db: &Base, lu: &Lu, mut raisons: Vec<(String, String)>, joints: &[PathBuf]) -> R<Value> {
    if raisons.is_empty() {
        raisons.push(("manuel".into(), tr!("mode automatique désactivé dans les Paramètres")));
    }
    let nom = chemins::nom(&lu.chemin);
    let ident = automatique::mettre_en_attente(db, &lu.chemin, &lu.lecture, &lu.empreinte, &raisons, &nom, joints)?;
    evenements::modifie();
    Ok(json!({"fichier": nom, "statut": "à vérifier", "resume": raisons.iter().map(|r| r.1.as_str()).collect::<Vec<_>>().join(" ; "), "attente_id": ident}))
}

// ── Fiches complétées (sans IA tout de suite, avec l'IA en fond) ──

/// Après une création (automatique ou validée à la main) : quantité, occasion, paiement par défaut sans IA, puis nom court,
/// marque, modèle et catégorie par l'IA locale, en fond. Ne bloque jamais la création. Renvoie les achats (plus nombreux si le
/// lot a été séparé en plusieurs fiches).
pub fn apres_creation(db: &Base, achats: Vec<i64>, carte: &str, creation: Option<i64>) -> Vec<i64> {
    let mut ids = achats.clone();
    for a in achats {
        match ia::enrichissement::completer_sans_ia(db, a, carte, creation) {
            Ok(nouveaux) => ids.extend(nouveaux),
            Err(e) => message(&tr!("Fiche non complétée ({0}).", e.nature()), "orange", 0, Value::Null),
        }
    }
    if let Err(e) = ranger_dans_les_projets(db, &ids, creation) {
        message(&tr!("Projet non proposé ({0}).", e.nature()), "orange", 0, Value::Null);
    }
    let demarrer = etat(|e| {
        e.a_enrichir.extend(&ids);
        !std::mem::replace(&mut e.enrichissement, true)
    });
    if demarrer {
        std::thread::spawn(enrichir);
    }
    ids
}
/// Projet ÉVIDENT (un mot propre à un seul projet écrit dans la désignation) : rattaché tout seul en mode automatique, avec
/// « Annuler » ; sinon seulement proposé.
fn ranger_dans_les_projets(db: &Base, ids: &[i64], creation: Option<i64>) -> R<()> {
    let tous = projets::tous(db)?;
    let seul = creation.is_some() && automatique::mode_automatique(db);
    let (mut rattaches, mut noms, mut premiere) = (vec![], vec![], String::new());
    for &a in ids.iter().filter(|_| !tous.is_empty()) {
        let Some(achat) = db.lire("achats", a)?.filter(|_| !projets::a_un_projet(db, a).unwrap_or(true)) else { continue };
        let titre = if s(&achat, "titre_facture").is_empty() { s(&achat, "nom") } else { s(&achat, "titre_facture") };
        let Some((projet, raison)) = projets::evident(&tous, titre) else { continue };
        if !seul {
            projets::proposer(db, a, projet, &raison, &tr!("règles"))?;
            continue;
        }
        projets::rattacher(db, a, projet)?;
        rattaches.push([a, projet]);
        noms.extend(tous.iter().find(|p| i(p, "id") == projet).map(|p| s(p, "nom").to_string()));
        if premiere.is_empty() {
            premiere = raison;
        }
    }
    if !rattaches.is_empty() {
        noms.sort();
        noms.dedup();
        message(&tr!("{0} au projet « {1} » ({2}).", pluriel_m(rattaches.len() as i64, "achat rattaché", "achats rattachés"), noms.join(", "), premiere), "info", 12000,
            json!([[i18n::actuelle().defaire, "detacher_projets", rattaches]]));
    }
    Ok(())
}
fn enrichir() {
    static ABSENCE_SIGNALEE: AtomicBool = AtomicBool::new(false);
    while let Some(achat) = etat(|e| { let a = e.a_enrichir.pop_front(); e.enrichissement = a.is_some(); a }) {
        while client::en_cours() {
            std::thread::sleep(Duration::from_secs(2)); // une autre tâche d'IA tourne : on attend
        }
        let (a, reglages, categories) = avec_base(|db| (db.lire("achats", achat).ok().flatten(), client::Reglages::lire(db), db.categories().unwrap_or_default()));
        let Some(a) = a else { continue };
        let titre = if s(&a, "titre_facture").is_empty() { s(&a, "nom") } else { s(&a, "titre_facture") };
        let categories: Vec<(i64, String)> = categories.iter().map(|c| (i(c, "id"), s(c, "nom").to_string())).collect();
        let active = client::active(&reglages, "fiches");
        match client::lancer(reglages, "fiches", &tr!("L'IA complète la fiche « {0} »…", debut(titre, 50)), |c| ia::enrichissement::proposer(c, titre, &categories)) {
            Ok(v) => {
                if avec_base(|db| ia::enrichissement::appliquer(db, achat, &v)).unwrap_or(0) > 0 {
                    evenements::modifie();
                }
            }
            Err(e) if e.genre == Genre::Refus => etat(|e| e.a_enrichir.push_front(achat)), // une autre tâche est passée devant
            Err(_) => {
                let restants = etat(|e| std::mem::take(&mut e.a_enrichir).len() as i64) + 1; // l'IA n'est pas là : inutile d'insister
                // Une seule fois par session, et seulement si Ollama est installé : sans lui, rien ne manque.
                if active && client::ollama_installe() && !ABSENCE_SIGNALEE.swap(true, SeqCst) {
                    message(&tr!("L'achat est bien créé. {0} non complétée{1} par l'IA, qui n'est pas disponible sur ce PC.", pluriel(restants, "fiche"), if restants > 1 { "s" } else { "" }), "info", 0, Value::Null);
                }
            }
        }
    }
}

// ── Après le traitement ─────────────────────────────────────────────────────

fn annoncer(resultats: Vec<Value>) {
    let de = |x: &str| resultats.iter().filter(|r| s(r, "statut") == x).count();
    if let [r] = resultats.as_slice() {
        let (fichier, resume) = (s(r, "fichier"), s(r, "resume"));
        let phrase = tr!("« {0} » : {1}.", fichier, resume);
        match s(r, "statut") {
            "créé" => {
                annoncer_creation(&r["creation"]);
                let deja = commandes_textes(&r["doublons"]);
                if !deja.is_empty() {
                    message(&tr!("Déjà importé, non recréé : {0}.", deja.join(" ; ")), "info", 10000, Value::Null);
                }
            }
            "doublon" => message(&phrase, "orange", 10000, Value::Null),
            "complété" => message(&phrase, "ok", 10000, Value::Null),
            "à vérifier" => {
                message(&tr!("« {0} » est à vérifier : {1}.", fichier, resume), "orange", 0, Value::Null);
                evenements::envoyer("verifier", r["attente_id"].clone());
            }
            _ => message(&tr!("« {0} » : {1}", fichier, resume), "rouge", 0, Value::Null),
        }
        return;
    }
    let (crees, a_verifier, erreurs, doublons) = (de("créé"), de("à vérifier"), de("erreur"), de("doublon"));
    let s = |n: usize| if n > 1 { "s" } else { "" };
    let mut texte = tr!("{0} automatiquement, {1} à vérifier", pluriel_m(crees as i64, "facture créée", "factures créées"), a_verifier);
    if erreurs > 0 {
        texte += &tr!(", {0} illisible{1}", erreurs, s(erreurs));
    }
    if doublons > 0 {
        texte += &tr!(", {0} déjà importée{1}", doublons, s(doublons));
    }
    texte.push('.');
    message(&texte, if a_verifier + erreurs == 0 { "ok" } else { "orange" }, 10000, Value::Null);
    evenements::envoyer("resume_factures", json!({"titre": texte, "resultats": resultats}));
}
fn commandes_textes(v: &Value) -> Vec<&str> {
    v.as_array().into_iter().flatten().filter_map(Value::as_str).collect()
}
/// « Achat créé : magasin, total » avec « Voir », « Corriger », « Annuler ».
pub fn annoncer_creation(c: &Value) {
    let premier = c["achat_ids"].get(0).cloned().unwrap_or_default();
    let mut texte = tr!("Achat créé : {0}", s(c, "resume"));
    let mut voir = tr!("Voir");
    if b(c, "livraison_a_completer") { // la fiche s'ouvre sur le champ à compléter
        voir = tr!("Date de livraison");
        texte += &tr!(", livraison à compléter");
    }
    let a_confirmer = s(c, "a_confirmer");
    if !a_confirmer.is_empty() { // montant corrigé automatiquement : créé quand même, en orange sur la fiche
        texte += &format!(", {a_confirmer}");
    }
    message(&texte, if a_confirmer.is_empty() { "ok" } else { "orange" }, 15000, json!([[voir, "voir_achat", premier], [tr!("Corriger"), "corriger_creation", c["id"]], [i18n::actuelle().defaire, "annuler_creation", c["id"]]]));
}
pub fn annuler_creation(db: &Base, creation: i64) -> R<bool> {
    let fait = automatique::annuler(db, creation)?;
    evenements::modifie();
    message(&if fait { tr!("Création annulée : achat, facture et colis supprimés.") } else { tr!("Cette création a déjà été annulée.") }, if fait { "ok" } else { "orange" }, 0, Value::Null);
    Ok(fait)
}
/// Défait la création et rend la facture, pour la page de vérification. Rien si le fichier d'origine n'est plus là.
pub fn corriger_creation(db: &Base, creation: i64) -> R<Option<Lu>> {
    let Some(lu) = etat(|e| e.memoire.as_ref().and_then(|m| m.get(&creation).cloned())).filter(|l| l.chemin.is_file()) else {
        message(&tr!("Le fichier d'origine n'est plus disponible : ouvrez l'achat pour le corriger."), "orange", 0, Value::Null);
        return Ok(None);
    };
    automatique::annuler(db, creation)?;
    evenements::modifie();
    Ok(Some(lu))
}
