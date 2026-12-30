//! Base de données SQLite : schéma, accès simple, sauvegarde automatique.
//!
//! Avec un coffre, le fichier ne contient que la base CHIFFRÉE ; elle est déchiffrée en mémoire à l'ouverture, et
//! réécrite chiffrée après les modifications. Verrouillée, la base est fermée : plus rien n'est lisible.

use crate::erreur::{Erreur, Genre, R};
use crate::json::*;
use crate::outils::lire_montant;
use crate::schema::{CATEGORIES_DEFAUT, MIGRATIONS, SCHEMA, VERSION_SCHEMA};
use crate::securite::{self, Coffre};
use crate::{chemins, corbeille, tr};
use parking_lot::{ReentrantMutex, ReentrantMutexGuard};
use rusqlite::types::ValueRef;
use rusqlite::{Connection, MAIN_DB};
use std::cell::{Cell, OnceCell, RefCell};
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicBool, Ordering::SeqCst};
use std::sync::Arc;

pub const ETATS: [&str; 7] = ["en service", "stocké", "prêté", "en panne", "en réparation", "vendu", "donné"];
pub const ETATS_POSSEDES: [&str; 5] = ["en service", "stocké", "prêté", "en panne", "en réparation"];

/// Une valeur JSON donnée telle quelle à SQLite.
struct P<'a>(&'a Value);
impl rusqlite::ToSql for P<'_> {
    fn to_sql(&self, a: rusqlite::types::Assign) -> rusqlite::Result<()> {
        match self.0 {
            Value::Null => a.assign_null(),
            Value::Bool(b) => a.assign_int(i64::from(*b)),
            Value::Number(n) => match n.as_i64() {
                Some(i) => a.assign_int(i),
                None => a.assign_real(n.as_f64().unwrap_or(0.0)),
            },
            Value::String(s) => a.assign_transient_text(s),
            autre => a.assign_transient_text(&autre.to_string()),
        }
    }
}
fn valeur(v: ValueRef) -> Value {
    match v {
        ValueRef::Null => Value::Null,
        ValueRef::Integer(i) => i.into(),
        ValueRef::Real(f) => json!(f),
        ValueRef::Text(t) => String::from_utf8_lossy(t).into_owned().into(),
        ValueRef::Blob(b) => String::from_utf8_lossy(b).into_owned().into(),
    }
}

/// Paramètres d'une requête : `p![id, nom]`.
#[macro_export]
macro_rules! p { ($($v:expr),* $(,)?) => { &[$(serde_json::json!($v)),*][..] } }

pub struct Base {
    pub chemin: PathBuf,
    cx: RefCell<Option<Connection>>,
    coffre: RefCell<Option<Arc<Coffre>>>,
    /// Une opération « tout ou rien » est en cours.
    ensemble: Cell<bool>,
    sauves: Cell<u64>,
    /// L'appli regroupe les écritures sur le disque au lieu d'écrire à chaque changement.
    pub differee: Cell<bool>,
    verrou: OnceCell<()>,
}

/// Des changements attendent d'être écrits sur le disque (voir `differee`).
pub static A_ECRIRE: AtomicBool = AtomicBool::new(false);
static BASE: std::sync::LazyLock<ReentrantMutex<Base>> = std::sync::LazyLock::new(|| ReentrantMutex::new(Base::fermee(&chemins::chemin_base())));

/// La base de l'appli. Le même fil peut la redemander sans se bloquer ; les autres attendent leur tour.
pub fn base() -> ReentrantMutexGuard<'static, Base> {
    BASE.lock()
}

impl Base {
    pub fn fermee(chemin: &Path) -> Self {
        Self { chemin: chemin.into(), cx: RefCell::new(None), coffre: RefCell::new(None), ensemble: Cell::new(false), sauves: Cell::new(0),
            differee: Cell::new(false), verrou: OnceCell::new() }
    }
    pub fn ouverte(&self) -> bool {
        self.cx.borrow().is_some()
    }
    fn avec<T>(&self, action: impl FnOnce(&Connection) -> rusqlite::Result<T>) -> R<T> {
        let cx = self.cx.borrow();
        let Some(c) = cx.as_ref() else { return Err(Erreur::new(Genre::Verrouille, tr!("base fermée (appli verrouillée)"))) };
        Ok(action(c)?)
    }

    pub fn ouvrir(&self, coffre: Option<Arc<Coffre>>) -> R<()> {
        let mut cx;
        match &coffre {
            None => cx = Connection::open(&self.chemin)?,
            Some(c) => {
                cx = Connection::open_in_memory()?;
                let mut donnees = if self.chemin.is_file() { std::fs::read(&self.chemin)? } else { vec![] };
                if !donnees.is_empty() {
                    if donnees.starts_with(securite::MAGIC) {
                        donnees = dechiffrer_base(&donnees, c)?;
                    }
                    charger(&mut cx, &donnees)?;
                } else if chemins::motif(&self.chemin.with_file_name("sauvegardes"), "inventaire_", ".db").iter().any(|f| f.metadata().is_ok_and(|m| m.len() > 0)) {
                    // Base vide ou disparue alors qu'il y a eu des données : ne pas repartir de zéro par-dessus.
                    return Err(Erreur::new(Genre::Base, "base vide alors que des sauvegardes existent"));
                }
            }
        }
        cx.execute_batch("PRAGMA foreign_keys = ON")?;
        installer(&cx)?;
        *self.cx.borrow_mut() = Some(cx);
        let chiffree = coffre.is_some();
        *self.coffre.borrow_mut() = coffre;
        let _ = self.verrou.get_or_init(|| ());
        if chiffree {
            self.sauver(!securite::est_chiffre(&self.chemin))?;
            self.sauves.set(self.avec(|c| Ok(c.total_changes()))?);
        }
        Ok(())
    }

    /// Réécrit la base chiffrée sur le disque si elle a changé (jamais un fichier à moitié écrit).
    pub fn sauver(&self, force: bool) -> R<()> {
        if self.ensemble.get() || !self.ouverte() {
            return Ok(()); // jamais une opération à moitié faite sur le disque
        }
        let Some(coffre) = self.coffre.borrow().clone() else { return Ok(()) };
        let changes = self.avec(|c| Ok(c.total_changes()))?;
        if !force && changes == self.sauves.get() {
            return Ok(());
        }
        let donnees = match self.cx.borrow_mut().as_mut() {
            Some(c) => c.serialize(MAIN_DB)?.to_vec(),
            None => return Ok(()),
        };
        chemins::ecrire_fichier(&self.chemin, &coffre.chiffreur("base").chiffrer(&donnees, b"base-v1"))?;
        self.sauves.set(changes);
        Ok(())
    }
    /// La base telle qu'elle est maintenant (pour une sauvegarde faite pendant que l'appli continue).
    pub fn octets(&self) -> R<Vec<u8>> {
        self.sauver(false)?;
        match self.cx.borrow_mut().as_mut() {
            Some(c) => Ok(c.serialize(MAIN_DB)?.to_vec()),
            None => Err(Erreur::new(Genre::Verrouille, tr!("base fermée (appli verrouillée)"))),
        }
    }
    /// Nombre de lignes changées depuis l'ouverture (pour savoir si autre chose a bougé depuis une suppression).
    pub fn changements(&self) -> u64 {
        self.avec(|c| Ok(c.total_changes())).unwrap_or(0)
    }
    /// Remet la base telle qu'elle était (annulation d'une suppression).
    pub fn remettre(&self, octets: &[u8]) -> R<()> {
        match self.cx.borrow_mut().as_mut() {
            Some(c) => {
                charger(c, octets)?;
                c.execute_batch("PRAGMA foreign_keys = ON")?;
            }
            None => return Err(Erreur::new(Genre::Verrouille, tr!("base fermée (appli verrouillée)"))),
        }
        self.sauver(true)
    }
    fn apres_ecriture(&self) -> R<()> {
        if self.differee.get() {
            A_ECRIRE.store(true, SeqCst);
            return Ok(());
        }
        self.sauver(false)
    }
    /// Écrit les derniers changements, puis ferme la base : plus aucune donnée en mémoire.
    pub fn fermer(&self) -> R<()> {
        self.sauver(false)?;
        self.oublier();
        Ok(())
    }
    /// Ferme sans écrire (disque débranché : on ne peut plus rien garder).
    pub fn oublier(&self) {
        *self.cx.borrow_mut() = None;
        *self.coffre.borrow_mut() = None;
    }

    // ── Lecture ─────────────────────────────────────────────────────────────

    pub fn tous(&self, sql: &str, params: &[Value]) -> R<Vec<Value>> {
        self.avec(|c| {
            let mut q = c.prepare_cached(sql)?;
            let noms: Vec<String> = q.column_names().into_iter().map(str::to_string).collect();
            let mut lignes = q.query(rusqlite::params_from_iter(params.iter().map(P)))?;
            let mut sortie = vec![];
            while let Some(l) = lignes.next()? {
                let mut m = Map::with_capacity(noms.len());
                for (i, nom) in noms.iter().enumerate() {
                    m.insert(nom.clone(), valeur(l.get_ref(i)?));
                }
                sortie.push(Value::Object(m));
            }
            Ok(sortie)
        })
    }
    pub fn un(&self, sql: &str, params: &[Value]) -> R<Option<Value>> {
        Ok(self.tous(sql, params)?.into_iter().next())
    }
    /// Première colonne de la première ligne (`Null` s'il n'y en a pas).
    pub fn valeur(&self, sql: &str, params: &[Value]) -> R<Value> {
        self.avec(|c| {
            let mut q = c.prepare_cached(sql)?;
            let mut l = q.query(rusqlite::params_from_iter(params.iter().map(P)))?;
            Ok(l.next()?.map(|l| l.get_ref(0).map(valeur)).transpose()?.unwrap_or(Value::Null))
        })
    }
    pub fn nombre(&self, sql: &str, params: &[Value]) -> R<i64> {
        Ok(self.valeur(sql, params)?.as_f64().unwrap_or(0.0) as i64)
    }
    pub fn lire(&self, table: &str, ident: i64) -> R<Option<Value>> {
        self.un(&format!("SELECT * FROM {table} WHERE id = ?"), p![ident])
    }

    // ── Écriture ────────────────────────────────────────────────────────────

    /// Tout ou rien : si une erreur survient (disque plein, clé USB retirée…), la base et les fichiers reviennent comme
    /// avant. Un ensemble dans un autre en fait simplement partie.
    pub fn ensemble<T>(&self, action: impl FnOnce() -> R<T>) -> R<T> {
        if self.ensemble.get() {
            return action();
        }
        let resultat = corbeille::operation(|| {
            self.avec(|c| c.execute_batch("BEGIN"))?;
            self.ensemble.set(true);
            let fait = std::panic::catch_unwind(std::panic::AssertUnwindSafe(action));
            self.ensemble.set(false);
            match fait {
                Ok(Ok(v)) => self.avec(|c| c.execute_batch("COMMIT")).map(|()| v).inspect_err(|_| { let _ = self.avec(|c| c.execute_batch("ROLLBACK")); }),
                Ok(Err(e)) => {
                    let _ = self.avec(|c| c.execute_batch("ROLLBACK"));
                    Err(e)
                }
                Err(_) => {
                    let _ = self.avec(|c| c.execute_batch("ROLLBACK"));
                    Err(Erreur::autre("erreur interne"))
                }
            }
        })?;
        self.apres_ecriture()?;
        Ok(resultat)
    }
    /// Renvoie l'identifiant de la dernière ligne ajoutée.
    pub fn executer(&self, sql: &str, params: &[Value]) -> R<i64> {
        let ident = self.avec(|c| {
            c.prepare_cached(sql)?.execute(rusqlite::params_from_iter(params.iter().map(P)))?;
            Ok(c.last_insert_rowid())
        })?;
        if !self.ensemble.get() {
            self.apres_ecriture()?;
        }
        Ok(ident)
    }
    pub fn inserer(&self, table: &str, donnees: &Value) -> R<i64> {
        let d = donnees.as_object().expect("ligne");
        let (noms, marques) = (d.keys().cloned().collect::<Vec<_>>().join(", "), vec!["?"; d.len()].join(", "));
        self.executer(&format!("INSERT INTO {table} ({noms}) VALUES ({marques})"), &d.values().cloned().collect::<Vec<_>>())
    }
    pub fn modifier(&self, table: &str, ident: i64, donnees: &Value) -> R<()> {
        let d = donnees.as_object().expect("ligne");
        if d.is_empty() {
            return Ok(());
        }
        let champs = d.keys().map(|k| format!("{k} = ?")).collect::<Vec<_>>().join(", ");
        let mut v: Vec<Value> = d.values().cloned().collect();
        v.push(ident.into());
        self.executer(&format!("UPDATE {table} SET {champs} WHERE id = ?"), &v).map(|_| ())
    }
    pub fn supprimer(&self, table: &str, ident: i64) -> R<()> {
        self.executer(&format!("DELETE FROM {table} WHERE id = ?"), p![ident]).map(|_| ())
    }

    // ── Paramètres ──────────────────────────────────────────────────────────

    pub fn param(&self, cle: &str, defaut: &str) -> String {
        self.valeur("SELECT valeur FROM parametres WHERE cle = ?", p![cle]).ok().and_then(|v| v.as_str().map(str::to_string)).unwrap_or_else(|| defaut.into())
    }
    pub fn param_nombre(&self, cle: &str, defaut: f64) -> f64 {
        let t = self.param(cle, "");
        if t.is_empty() { defaut } else { t.replace(',', ".").trim().parse().ok().or_else(|| lire_montant(&t)).unwrap_or(defaut) }
    }
    pub fn param_oui(&self, cle: &str, defaut: bool) -> bool {
        self.param(cle, if defaut { "1" } else { "0" }) == "1"
    }
    pub fn definir_param(&self, cle: &str, valeur: &str) -> R<()> {
        self.executer("INSERT INTO parametres (cle, valeur) VALUES (?, ?) ON CONFLICT(cle) DO UPDATE SET valeur = excluded.valeur", p![cle, valeur]).map(|_| ())
    }

    // ── Catégories et magasins ──────────────────────────────────────────────

    pub fn categories(&self) -> R<Vec<Value>> {
        self.tous("SELECT * FROM categories ORDER BY ordre, nom", &[])
    }
    fn id_par_nom(&self, table: &str, nom: &str) -> R<Option<i64>> {
        Ok(self.valeur(&format!("SELECT id FROM {table} WHERE nom = ?"), p![nom])?.as_i64())
    }
    pub fn id_categorie(&self, nom: &str, creer: bool) -> R<Option<i64>> {
        let nom = nom.trim();
        if nom.is_empty() {
            return Ok(None);
        }
        match self.id_par_nom("categories", nom)? {
            None if creer => {
                let ordre = self.nombre("SELECT MAX(ordre) FROM categories", &[])? + 1;
                Ok(Some(self.inserer("categories", &json!({"nom": nom, "depreciation": 15, "ordre": ordre}))?))
            }
            autre => Ok(autre),
        }
    }
    pub fn id_magasin(&self, nom: &str, creer: bool) -> R<Option<i64>> {
        let nom = nom.trim();
        if nom.is_empty() {
            return Ok(None);
        }
        match self.id_par_nom("magasins", nom)? {
            None if creer => Ok(Some(self.inserer("magasins", &json!({"nom": nom}))?)),
            autre => Ok(autre),
        }
    }
    /// Crée le magasin s'il manque et remplit seulement les champs encore vides.
    pub fn completer_magasin(&self, nom: &str, infos: &[(&str, &str)]) -> R<Option<i64>> {
        let Some(ident) = self.id_magasin(nom, true)? else { return Ok(None) };
        let actuel = self.lire("magasins", ident)?.unwrap_or_default();
        let ajouts: Map<String, Value> = infos.iter().filter(|(c, v)| !v.trim().is_empty() && s(&actuel, c).trim().is_empty())
            .map(|(c, v)| (c.to_string(), v.trim().into())).collect();
        self.modifier("magasins", ident, &Value::Object(ajouts))?;
        Ok(Some(ident))
    }
}

fn installer(cx: &Connection) -> R<()> {
    let mut version: i64 = cx.query_row("PRAGMA user_version", [], |l| l.get(0))?;
    if version == 0 {
        cx.execute_batch(SCHEMA)?;
        for (ordre, (nom, taux)) in CATEGORIES_DEFAUT.iter().enumerate() {
            cx.execute("INSERT INTO categories (nom, depreciation, ordre) VALUES (?, ?, ?)", (nom, taux, ordre as i64))?;
        }
        cx.execute_batch("PRAGMA user_version = 1")?;
        version = 1;
    }
    if version > VERSION_SCHEMA {
        return Err(Erreur::new(Genre::Base, tr!("Cette base a été créée par une version plus récente de l'appli.")));
    }
    for (numero, sql) in MIGRATIONS.iter().filter(|m| m.0 > version) {
        // Chaque évolution est appliquée en entier ou pas du tout.
        if let Err(e) = cx.execute_batch(&format!("BEGIN;\n{sql}\nPRAGMA user_version = {numero};\nCOMMIT;")) {
            let _ = cx.execute_batch("ROLLBACK");
            return Err(e.into());
        }
    }
    Ok(())
}
fn charger(cx: &mut Connection, donnees: &[u8]) -> R<()> {
    Ok(cx.deserialize_read_exact(MAIN_DB, donnees, donnees.len(), false)?)
}
pub fn dechiffrer_base(donnees: &[u8], c: &Coffre) -> R<Vec<u8>> {
    c.chiffreur("base").dechiffrer(donnees, b"base-v1")
}
/// La base contenue dans ces octets est-elle saine ?
pub fn saine(donnees: &[u8]) -> bool {
    let essai = || -> R<bool> {
        let mut cx = Connection::open_in_memory()?;
        charger(&mut cx, donnees)?;
        cx.query_row("SELECT COUNT(*) FROM achats", [], |l| l.get::<_, i64>(0))?;
        Ok(cx.query_row("PRAGMA integrity_check", [], |l| l.get::<_, String>(0))? == "ok")
    };
    essai().unwrap_or(false)
}
pub fn maintenant() -> String {
    chrono::Local::now().format("%Y-%m-%d %H:%M:%S").to_string()
}

/// Copie la base dans le dossier des sauvegardes. Appelée à chaque démarrage, avant d'ouvrir la base.
pub fn sauvegarde_auto(chemin: &Path, dossier: &Path, garder: usize) -> R<Option<PathBuf>> {
    if !chemin.metadata().is_ok_and(|m| m.len() > 0) {
        return Ok(None);
    }
    std::fs::create_dir_all(dossier)?;
    let cible = dossier.join(format!("inventaire_{}.db", chrono::Local::now().format("%Y-%m-%d_%H%M%S")));
    if securite::est_chiffre(chemin) {
        std::fs::copy(chemin, &cible)?;
    } else {
        copier_base(chemin, &cible)?;
    }
    // Les plus récentes, et la dernière de chaque jour : ouvrir l'appli 14 fois le même jour n'efface pas les sauvegardes
    // des jours d'avant.
    let copies = chemins::motif(dossier, "inventaire_", ".db");
    let mut par_jour: Vec<&PathBuf> = vec![];
    for (n, f) in copies.iter().enumerate() {
        let jour = |p: &Path| chemins::nom(p).get(11..21).unwrap_or("").to_string();
        if copies.get(n + 1).is_none_or(|s| jour(s) != jour(f)) {
            par_jour.push(f);
        }
    }
    let fin = |v: usize| v.saturating_sub(garder);
    let gardees: Vec<&PathBuf> = copies[fin(copies.len())..].iter().chain(par_jour[fin(par_jour.len())..].iter().copied()).collect();
    for f in copies.iter().filter(|f| !gardees.contains(f)) {
        let _ = std::fs::remove_file(f);
    }
    Ok(Some(cible))
}
/// Une sauvegarde chiffrée se déchiffre et la base qu'elle contient est saine.
pub fn verifier_sauvegarde(chemin: &Path, c: &Coffre) -> bool {
    std::fs::read(chemin).ok().and_then(|o| dechiffrer_base(&o, c).ok()).is_some_and(|d| saine(&d))
}
/// Copie cohérente d'une base SQLite, même si elle est ouverte.
pub fn copier_base(source: &Path, cible: &Path) -> R<()> {
    let (src, mut dst) = (Connection::open(source)?, Connection::open(cible)?);
    rusqlite::backup::Backup::new(&src, &mut dst)?.run_to_completion(200, std::time::Duration::ZERO, None)?;
    Ok(())
}
