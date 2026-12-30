//! Dialogue avec Ollama, qui tourne sur ce PC (http://127.0.0.1:11434) : rien ne part sur Internet.
//!
//! Réponses en JSON strict, température 0, lues au fil de l'eau (« Annuler » et le délai s'appliquent pendant la
//! génération) ; cache des réponses et journal des erreurs dans un petit fichier `ia.db`, à côté de la base.

use crate::base::{maintenant, Base};
use crate::erreur::{Erreur, Genre, R};
use crate::evenements;
use crate::json::*;
use crate::outils::*;
use crate::{chemins, re, securite, tr};
use base64::Engine;
use std::io::{BufRead, BufReader};
use std::path::PathBuf;
use std::sync::atomic::{AtomicBool, Ordering::SeqCst};
use std::time::{Duration, Instant};

const URL: &str = "http://127.0.0.1:11434";
const MODELE_DEFAUT: &str = "gemma3:4b";
/// Familles de modèles capables de lire une image (quand Ollama ne le dit pas lui-même).
const FAMILLES_VISION: [&str; 12] = ["gemma3", "llava", "bakllava", "qwen2.5vl", "qwen2-vl", "llama3.2-vision", "minicpm-v", "moondream", "granite3.2-vision",
    "mistral-small3.1", "mistral-small3.2", "llama4"];
const CARACTERES_MAX: usize = 6000; // au-delà, le texte envoyé au modèle est resserré

pub fn indisponible() -> String {
    tr!("IA locale non disponible")
}
fn echec(texte: String) -> Erreur {
    Erreur::new(Genre::IaIndisponible, texte)
}
/// Ollama est-il sur cet ordinateur ? Sinon, inutile de rappeler à chaque fois que l'IA manque.
pub fn ollama_installe() -> bool {
    chemins::dossier_local().join("Programs/Ollama/ollama.exe").exists()
        || std::env::var_os("PATH").is_some_and(|p| std::env::split_paths(&p).any(|d| d.join("ollama.exe").is_file()))
}

#[derive(Clone, Debug)]
pub struct Reglages {
    pub actif: bool,
    url: String,
    pub modele: String,
    delai: f64,
    pub corrections: usize,
    factures: bool,
    fiches: bool,
    priorite_basse: bool,
    /// fichier ia.db (sans : ni cache ni journal)
    cache: Option<PathBuf>,
}
impl Reglages {
    pub fn lire(db: &Base) -> Self {
        let ou = |cle: &str, defaut: &str| { let v = db.param(cle, defaut); if v.is_empty() { defaut.to_string() } else { v } };
        Self {
            actif: db.param_oui("ia_actif", true), url: ou("ollama_url", URL).trim_end_matches('/').into(), modele: ou("ollama_modele", MODELE_DEFAUT).trim().into(),
            delai: db.param_nombre("ia_delai", 180.0).max(10.0), corrections: db.param_nombre("ia_corrections", 2.0).clamp(0.0, 5.0) as usize,
            factures: db.param_oui("ia_fonction_factures", true), fiches: db.param_oui("ia_fonction_fiches", true), priorite_basse: db.param_oui("ia_priorite_basse", true),
            cache: Some(chemins::dossier_donnees().join("ia.db")),
        }
    }
    /// Raison pour laquelle cette fonction (« factures » ou « fiches ») ne peut pas servir.
    fn refus(&self, fonction: &str) -> Option<String> {
        if !self.actif {
            return Some(tr!("{0} : l'IA locale est désactivée dans les Paramètres.", indisponible()));
        }
        let (active, nom) = if fonction == "factures" { (self.factures, tr!("Lecture de secours des factures (texte, image, noms d'articles)")) }
            else { (self.fiches, tr!("Fiches complétées après une facture (nom court, marque, modèle, catégorie)")) };
        (!active).then(|| tr!("{0} : la fonction « {1} » est désactivée dans les Paramètres.", indisponible(), nom))
    }
}

/// JSON de la réponse, même entouré de ```json ... ``` ou d'une phrase.
pub fn lire_json(texte: &str) -> R<Value> {
    let propre = re!(r"(?i)^\s*```(?:json)?|```\s*$").replace_all(texte.trim(), "").trim().to_string();
    let illisible = |t: String| Erreur::new(Genre::IaIllisible, t);
    let v: Value = match serde_json::from_str(&propre) {
        Ok(v) => v,
        Err(_) => match (propre.find('{'), propre.rfind('}')) {
            (Some(a), Some(b)) if b > a => serde_json::from_str(&propre[a..=b]).map_err(|_| illisible(tr!("la réponse n'est pas du JSON valide")))?,
            _ => return Err(illisible(tr!("la réponse n'est pas du JSON"))),
        },
    };
    if v.is_object() { Ok(v) } else { Err(illisible("la réponse doit être un objet JSON { ... }".into())) }
}
/// Texte à envoyer au modèle, limité : le début (en-tête), puis les lignes de totaux, puis les autres lignes qui contiennent
/// des chiffres, dans leur ordre d'origine. (texte, raccourci ?)
pub fn resserrer(texte: &str) -> (String, bool) {
    if longueur(texte) <= CARACTERES_MAX {
        return (texte.into(), false);
    }
    let lignes = lignes(texte);
    let (mut gardees, mut taille, mut debut_reste) = (vec![], 0, lignes.len());
    for (i, l) in lignes.iter().enumerate() {
        if (taille + longueur(l) + 1) as f64 > CARACTERES_MAX as f64 * 0.4 {
            debut_reste = i;
            break;
        }
        gardees.push(l.to_string());
        taille += longueur(l) + 1;
    }
    gardees.push("[…]".into());
    let totaux = re!(r"(?i)total|tva|t\.v\.a|net [aà] payer|montant|port|livraison|remise|r[ée]duction");
    let mut candidates: Vec<(bool, usize)> = (debut_reste..lignes.len()).filter_map(|i| if totaux.is_match(lignes[i]) { Some((false, i)) } else { re!(r"\d").is_match(lignes[i]).then_some((true, i)) }).collect();
    candidates.sort_unstable();
    let mut choisies: Vec<usize> = candidates.into_iter().filter_map(|(_, i)| { let n = longueur(lignes[i]) + 1; (taille + n <= CARACTERES_MAX).then(|| { taille += n; i }) }).collect();
    choisies.sort_unstable();
    gardees.extend(choisies.into_iter().map(|i| lignes[i].to_string()));
    (gardees.join("\n"), true)
}

/// Un client par tâche. Il ne touche jamais à la base de l'appli.
pub struct Client {
    pub reglages: Reglages,
    fonction: &'static str,
    /// réponses écrites d'avance (essais), et ce qui a été demandé
    #[cfg(test)]
    pub scenario: parking_lot::Mutex<(std::collections::VecDeque<String>, Vec<String>)>,
}
pub fn question(systeme: &str, demande: String) -> Vec<Value> {
    vec![json!({"role": "system", "content": systeme}), json!({"role": "user", "content": demande})]
}
impl Client {
    pub fn new(reglages: Reglages, fonction: &'static str) -> Self {
        Self { reglages, fonction, #[cfg(test)] scenario: Default::default() }
    }
    fn agent(&self, delai: f64) -> ureq::Agent {
        ureq::Agent::config_builder().proxy(None).http_status_as_error(false).timeout_connect(Some(Duration::from_secs(5))).timeout_global(Some(Duration::from_secs_f64(delai))).build().into()
    }
    fn modeles(&self) -> Option<Vec<String>> {
        let mut r = self.agent(2.0).get(format!("{}/api/tags", self.reglages.url)).call().ok().filter(|r| r.status() == 200)?;
        let v: Value = serde_json::from_slice(&r.body_mut().read_to_vec().ok()?).ok()?;
        Some(liste(&v, "models").iter().map(|m| s(m, "name").to_string()).filter(|m| !m.is_empty()).collect())
    }
    /// Une erreur avec une explication si l'IA ne peut pas servir maintenant.
    fn verifier(&self) -> R<()> {
        let modele = &self.reglages.modele;
        let Some(m) = self.modeles() else { return Err(echec(tr!("{0} : Ollama ne répond pas sur ce PC (pas installé ou pas lancé).", indisponible()))) };
        let voulu = if modele.contains(':') { modele.clone() } else { format!("{modele}:latest") };
        if m.iter().any(|x| x == modele || *x == voulu) { Ok(()) } else { Err(echec(tr!("{0} : le modèle « {1} » n'est pas installé (commande : ollama pull {2}).", indisponible(), modele, modele))) }
    }
    /// Le modèle choisi sait-il lire une image ? (Ollama le dit)
    pub fn lit_les_images(&self) -> bool {
        let demande = json!({"model": self.reglages.modele}).to_string();
        if let Some(mut r) = self.agent(5.0).post(format!("{}/api/show", self.reglages.url)).header("Content-Type", "application/json").send(demande).ok().filter(|r| r.status() == 200) {
            let v: Value = r.body_mut().read_to_vec().ok().and_then(|o| serde_json::from_slice(&o).ok()).unwrap_or(Value::Null);
            if let Some(c) = v["capabilities"].as_array() {
                return c.iter().any(|x| x == "vision");
            }
        }
        let nom = self.reglages.modele.to_lowercase();
        FAMILLES_VISION.iter().any(|f| nom.starts_with(f)) && !nom.starts_with("gemma3:1b")
    }

    /// (données, texte brut) d'une demande qui attend du JSON.
    pub fn json(&self, messages: &[Value], images: &[Vec<u8>]) -> (R<Value>, String) {
        match self.discuter(messages, images) {
            Ok(t) => match lire_json(&t) { Ok(v) => (Ok(v), t), e => (e, String::new()) },
            Err(e) => (Err(e), String::new()),
        }
    }
    fn discuter(&self, messages: &[Value], images: &[Vec<u8>]) -> R<String> {
        #[cfg(test)]
        {
            let mut x = self.scenario.lock();
            if let Some(t) = x.0.pop_front() {
                x.1.push(json!(messages).to_string());
                return Ok(t);
            }
            return Err(echec("scénario fini".into()));
        }
        #[cfg(not(test))]
        self.demander(messages, images)
    }
    fn demander(&self, messages: &[Value], images: &[Vec<u8>]) -> R<String> {
        let cle = self.cle(messages, images);
        if let Some(t) = self.lire_cache(&cle) {
            return Ok(t);
        }
        annule()?;
        let mut envoyes = messages.to_vec();
        if let Some(dernier) = envoyes.last_mut().filter(|_| !images.is_empty()) {
            dernier["images"] = json!(images.iter().map(|i| base64::engine::general_purpose::STANDARD.encode(i)).collect::<Vec<_>>());
        }
        let texte = self.generer(&json!({"model": self.reglages.modele, "messages": envoyes, "stream": true, "format": "json", "options": {"temperature": 0, "num_ctx": 8192, "num_predict": 2048}}))?;
        self.ecrire_cache(&cle, &texte);
        Ok(texte)
    }
    fn generer(&self, corps: &Value) -> R<String> {
        let (debut, delai) = (Instant::now(), self.reglages.delai);
        let secondes = format!("{delai:.0}");
        let mut r = self.agent(delai).post(format!("{}/api/chat", self.reglages.url)).header("Content-Type", "application/json").send(corps.to_string()).map_err(|e| echec(match e {
            ureq::Error::Timeout(_) => tr!("le modèle n'a pas répondu en {0} s (délai maximum)", secondes),
            _ => tr!("{0} : Ollama ne répond pas ({1})", indisponible(), "connexion"),
        }))?;
        if r.status() != 200 {
            let detail: Value = r.body_mut().read_to_vec().ok().and_then(|o| serde_json::from_slice(&o).ok()).unwrap_or(Value::Null);
            let suite = if s(&detail, "error").is_empty() { tr!(" (modèle « {0} » installé ?)", self.reglages.modele) } else { format!(" : {}", s(&detail, "error")) };
            return Err(echec(tr!("Ollama a répondu {0}", r.status().as_u16()) + &suite));
        }
        let mut texte = String::new();
        for ligne in BufReader::new(r.into_body().into_reader()).lines() {
            annule()?;
            if debut.elapsed().as_secs_f64() > delai {
                return Err(echec(tr!("le modèle n'a pas fini en {0} s (délai maximum)", secondes)));
            }
            let ligne = ligne.map_err(|_| echec(tr!("la réponse d'Ollama a été coupée ({0})", "connexion")))?;
            let Ok(m) = serde_json::from_str::<Value>(&ligne) else { continue };
            if !s(&m, "error").is_empty() {
                return Err(echec(tr!("erreur d'Ollama : {0}", s(&m, "error"))));
            }
            texte += s(&m["message"], "content");
            if b(&m, "done") {
                break;
            }
        }
        Ok(texte)
    }

    // ── Cache et journal (chiffrés si la sécurité est active) ──

    fn cle(&self, messages: &[Value], images: &[Vec<u8>]) -> String {
        let mut o = json!([self.reglages.modele, messages]).to_string().into_bytes();
        images.iter().for_each(|i| o.extend(securite::sha256(i).bytes()));
        securite::sha256(&o)
    }
    fn fichier<T>(&self, action: impl FnOnce(&rusqlite::Connection) -> rusqlite::Result<T>) -> Option<T> {
        let cx = rusqlite::Connection::open(self.reglages.cache.as_ref()?).ok()?;
        let _ = cx.busy_timeout(Duration::from_secs(10));
        cx.execute_batch("CREATE TABLE IF NOT EXISTS cache (cle TEXT PRIMARY KEY, modele TEXT, date TEXT, reponse TEXT);
            CREATE TABLE IF NOT EXISTS journal (id INTEGER PRIMARY KEY, date TEXT, fonction TEXT, message TEXT)").ok()?;
        action(&cx).ok()
    }
    fn lire_cache(&self, cle: &str) -> Option<String> {
        let t: String = self.fichier(|c| c.query_row("SELECT reponse FROM cache WHERE cle = ?", [cle], |l| l.get(0)))?;
        if !t.starts_with(securite::PREFIXE_TEXTE) {
            return Some(t);
        }
        securite::coffre()?.chiffreur("ia").dechiffrer_texte(&t).ok()
    }
    fn ecrire_cache(&self, cle: &str, texte: &str) {
        if !texte.trim().is_empty() {
            self.fichier(|c| c.execute("INSERT OR REPLACE INTO cache (cle, modele, date, reponse) VALUES (?, ?, ?, ?)", (cle, &self.reglages.modele, maintenant(), proteger(texte))));
        }
    }
    /// Note une erreur dans le journal de l'IA (les 300 dernières sont gardées).
    fn journaliser(&self, message: &str) {
        self.fichier(|c| {
            c.execute("INSERT INTO journal (date, fonction, message) VALUES (?, ?, ?)", (maintenant(), self.fonction, proteger(debut(message, 500))))?;
            c.execute("DELETE FROM journal WHERE id NOT IN (SELECT id FROM journal ORDER BY id DESC LIMIT 300)", [])
        });
    }
}
fn proteger(t: &str) -> String {
    securite::coffre().map_or_else(|| t.into(), |c| c.chiffreur("ia").chiffrer_texte(t))
}

// ── Une tâche à la fois, avec son avancement et « Annuler » ──

static EN_COURS: AtomicBool = AtomicBool::new(false);
static ANNULATION: AtomicBool = AtomicBool::new(false);

pub fn en_cours() -> bool {
    EN_COURS.load(SeqCst)
}
pub fn annuler() {
    if en_cours() {
        ANNULATION.store(true, SeqCst);
        etat(0, 0, &tr!("Arrêt en cours…"));
    }
}
fn annule() -> R<()> {
    if ANNULATION.load(SeqCst) { Err(Erreur::new(Genre::Annule, tr!("Annulé : rien n'a été modifié."))) } else { Ok(()) }
}
pub fn etat(fait: usize, total: usize, texte: &str) {
    evenements::envoyer("ia", json!({"fait": fait, "total": total, "texte": texte}));
}
pub fn active(r: &Reglages, fonction: &str) -> bool {
    r.refus(fonction).is_none()
}
/// Lance une tâche dans le fil qui appelle (jamais celui de la fenêtre) : présence d'Ollama et du modèle, priorité basse,
/// puis le travail. Le résultat est PROPOSÉ par l'écran ; rien n'est enregistré ici.
pub fn lancer<T>(reglages: Reglages, fonction: &'static str, texte: &str, travail: impl FnOnce(&Client) -> R<T>) -> R<T> {
    if let Some(raison) = reglages.refus(fonction) {
        return Err(echec(raison));
    }
    if EN_COURS.swap(true, SeqCst) {
        return Err(Erreur::refus(tr!("Une autre tâche de l'IA est déjà en cours : attendez qu'elle finisse ou annulez-la.")));
    }
    ANNULATION.store(false, SeqCst);
    etat(0, 0, texte);
    let client = Client::new(reglages, fonction);
    let r = client.verifier().and_then(|()| {
        let _p = client.reglages.priorite_basse.then(Priorite::baisser);
        std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| travail(&client))).unwrap_or_else(|_| Err(Erreur::autre(tr!("Erreur pendant le travail de l'IA ({0} : {1}).", "panique", ""))))
    });
    if let Err(e) = r.as_ref().map_err(|e| e.clone()) {
        if e.genre != Genre::Annule {
            client.journaliser(&e.texte);
        }
    }
    EN_COURS.store(false, SeqCst);
    evenements::envoyer("ia", Value::Null);
    r
}

/// Les processus d'Ollama passent en priorité « inférieure à la normale » le temps d'une tâche : le PC reste fluide.
struct Priorite;
impl Priorite {
    fn baisser() -> Self {
        regler_ollama(windows::Win32::System::Threading::BELOW_NORMAL_PRIORITY_CLASS);
        Self
    }
}
impl Drop for Priorite {
    fn drop(&mut self) {
        regler_ollama(windows::Win32::System::Threading::NORMAL_PRIORITY_CLASS);
    }
}
fn regler_ollama(classe: windows::Win32::System::Threading::PROCESS_CREATION_FLAGS) {
    use windows::Win32::Foundation::CloseHandle;
    use windows::Win32::System::Diagnostics::ToolHelp::*;
    use windows::Win32::System::Threading::*;
    unsafe {
        let Ok(cliche) = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0) else { return };
        let mut e = PROCESSENTRY32W { dwSize: size_of::<PROCESSENTRY32W>() as u32, ..Default::default() };
        let mut existe = Process32FirstW(cliche, &mut e).is_ok();
        while existe {
            let nom = String::from_utf16_lossy(&e.szExeFile).trim_end_matches('\0').to_lowercase();
            if ["ollama.exe", "ollama_llama_server.exe", "llama-server.exe"].contains(&nom.split('\0').next().unwrap_or("")) {
                if let Ok(p) = OpenProcess(PROCESS_SET_INFORMATION | PROCESS_QUERY_LIMITED_INFORMATION, false, e.th32ProcessID) {
                    let _ = SetPriorityClass(p, classe);
                    let _ = CloseHandle(p);
                }
            }
            existe = Process32NextW(cliche, &mut e).is_ok();
        }
        let _ = CloseHandle(cliche);
    }
}
