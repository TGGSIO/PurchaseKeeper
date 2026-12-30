//! Mot de passe principal, clé de secours, chiffrement de toutes les données sur le disque.
//!
//! Même format que l'appli habituelle, octet pour octet : une clé de données au hasard (256 bits) chiffre tout ; elle
//! n'est jamais écrite en clair. `securite.json` en garde deux copies chiffrées, l'une avec une clé tirée du mot de passe
//! (Argon2id), l'autre avec une clé tirée de la clé de secours. Sans l'un des deux, les données sont irrécupérables.
//! Fichier chiffré : « IDE1 » + nonce (12 octets) + données AES-256-GCM (avec leur étiquette de 16 octets).

use crate::erreur::{Erreur, Genre, R};
use crate::json::*;
use crate::{chemins, tr};
use aes_gcm::aead::{Aead, KeyInit, Payload};
use aes_gcm::Aes256Gcm;
use base64::{engine::general_purpose::STANDARD as B64, Engine};
use hmac::{Hmac, Mac};
use parking_lot::RwLock;
use sha2::Sha256;
use std::path::{Path, PathBuf};
use std::sync::Arc;

pub const MAGIC: &[u8] = b"IDE1";
pub const NOM_FICHIER: &str = "securite.json";
pub const LONGUEUR_MINIMUM: usize = 10;
pub const PREFIXE_TEXTE: &str = "chiffre:";
const ALPHABET_SECOURS: &[u8] = b"ABCDEFGHJKLMNPQRSTUVWXYZ23456789"; // sans 0/O ni 1/I/L : se recopie sans erreur

pub fn hasard<const N: usize>() -> [u8; N] {
    let mut o = [0; N];
    getrandom::fill(&mut o).expect("hasard de Windows");
    o
}
fn hkdf(cle: &[u8], sel: Option<&[u8]>, info: &[u8]) -> [u8; 32] {
    let mut o = [0; 32];
    hkdf::Hkdf::<Sha256>::new(sel, cle).expand(info, &mut o).expect("longueur");
    o
}
fn aes(cle: &[u8]) -> Aes256Gcm {
    Aes256Gcm::new_from_slice(cle).expect("clé de 32 octets")
}
fn sceller(cle: &Aes256Gcm, donnees: &[u8], contexte: &[u8]) -> Vec<u8> {
    let nonce = hasard::<12>();
    let mut o = nonce.to_vec();
    o.extend(cle.encrypt(&nonce.into(), Payload { msg: donnees, aad: contexte }).expect("chiffrement"));
    o
}
fn desceller(cle: &Aes256Gcm, brut: &[u8], contexte: &[u8]) -> Option<Vec<u8>> {
    let nonce: [u8; 12] = brut.get(..12)?.try_into().ok()?;
    cle.decrypt(&nonce.into(), Payload { msg: &brut[12..], aad: contexte }).ok()
}

// ── Chiffreur ───────────────────────────────────────────────────────────────

/// AES-256-GCM avec une clé donnée.
pub struct Chiffreur {
    aes: Aes256Gcm,
    cle: [u8; 32],
}
impl Chiffreur {
    pub fn new(cle: [u8; 32]) -> Self {
        Self { aes: aes(&cle), cle }
    }
    pub fn chiffrer(&self, donnees: &[u8], contexte: &[u8]) -> Vec<u8> {
        let mut o = MAGIC.to_vec();
        o.extend(sceller(&self.aes, donnees, contexte));
        o
    }
    pub fn dechiffrer(&self, donnees: &[u8], contexte: &[u8]) -> R<Vec<u8>> {
        if !donnees.starts_with(MAGIC) || donnees.len() < MAGIC.len() + 28 {
            return Err(Erreur::autre(tr!("données non chiffrées par l'appli")));
        }
        desceller(&self.aes, &donnees[4..], contexte).ok_or_else(|| Erreur::new(Genre::FichierAbime, "InvalidTag"))
    }
    pub fn chiffrer_texte(&self, texte: &str) -> String {
        PREFIXE_TEXTE.to_string() + &B64.encode(self.chiffrer(texte.as_bytes(), MAGIC))
    }
    pub fn dechiffrer_texte(&self, texte: &str) -> R<String> {
        let Some(t) = texte.strip_prefix(PREFIXE_TEXTE) else { return Ok(texte.into()) };
        let brut = B64.decode(t).map_err(|e| Erreur::autre(e.to_string()))?;
        String::from_utf8(self.dechiffrer(&brut, MAGIC)?).map_err(|e| Erreur::autre(e.to_string()))
    }
    /// Identifiant stable d'un texte, sans le révéler (clé de cache).
    pub fn empreinte(&self, texte: &str) -> String {
        let mut h = <Hmac<Sha256> as hmac::KeyInit>::new_from_slice(&self.cle).expect("clé");
        h.update(texte.as_bytes());
        hexa(&h.finalize().into_bytes())
    }
}
impl Drop for Chiffreur {
    fn drop(&mut self) {
        effacer(&mut self.cle);
    }
}
/// Met à zéro sans que le compilateur puisse juger l'écriture inutile.
fn effacer(o: &mut [u8]) {
    for x in o {
        unsafe { std::ptr::write_volatile(x, 0) };
    }
}
pub fn hexa(o: &[u8]) -> String {
    o.iter().map(|x| format!("{x:02x}")).collect()
}
pub fn sha256(o: &[u8]) -> String {
    use sha2::Digest;
    hexa(&Sha256::digest(o))
}

/// La clé de données en mémoire, et ses sous-clés par usage.
pub struct Coffre {
    cle: [u8; 32],
    fichiers: Chiffreur,
}
impl Coffre {
    pub fn new(cle: [u8; 32]) -> Self {
        Self { cle, fichiers: Chiffreur::new(hkdf(&cle, None, b"inventaire-fichiers-v1")) }
    }
    pub fn fichiers(&self) -> &Chiffreur {
        &self.fichiers
    }
    /// Usages : base, fichiers, ia, estimation, sauvegarde, instantane.
    pub fn chiffreur(&self, usage: &str) -> Chiffreur {
        Chiffreur::new(hkdf(&self.cle, None, format!("inventaire-{usage}-v1").as_bytes()))
    }
    pub fn cle_brute(&self) -> [u8; 32] {
        self.cle
    }
}
impl Drop for Coffre {
    fn drop(&mut self) {
        effacer(&mut self.cle);
    }
}

static COFFRE: RwLock<Option<Arc<Coffre>>> = RwLock::new(None);

pub fn coffre() -> Option<Arc<Coffre>> {
    COFFRE.read().clone()
}
pub fn activer(c: Option<Arc<Coffre>>) {
    *COFFRE.write() = c;
}
/// Efface la clé de la mémoire et les fichiers déchiffrés temporaires.
pub fn verrouiller() {
    activer(None);
    nettoyer_temporaires(false);
}

// ── Fichiers ────────────────────────────────────────────────────────────────

pub fn est_chiffre(chemin: &Path) -> bool {
    use std::io::Read;
    let mut o = [0; 4];
    std::fs::File::open(chemin).and_then(|mut f| f.read_exact(&mut o)).is_ok() && o == *MAGIC
}
/// Contenu d'un fichier, déchiffré s'il l'est.
pub fn lire_octets(chemin: &Path) -> R<Vec<u8>> {
    let donnees = chemins::patienter(|| std::fs::read(chemin))?;
    if !donnees.starts_with(MAGIC) {
        return Ok(donnees);
    }
    let c = coffre().ok_or_else(|| Erreur::new(Genre::Verrouille, tr!("appli verrouillée : fichier illisible")))?;
    c.fichiers().dechiffrer(&donnees, MAGIC).map_err(|_| Erreur::new(Genre::FichierAbime, chemins::nom(chemin)))
}
/// Écrit un fichier, chiffré si la sécurité est active, jamais à moitié.
pub fn ecrire_octets(chemin: &Path, donnees: &[u8]) -> R<()> {
    if let Some(d) = chemin.parent() {
        std::fs::create_dir_all(d)?;
    }
    match coffre() {
        Some(c) => chemins::ecrire_fichier(chemin, &c.fichiers().chiffrer(donnees, MAGIC))?,
        None => chemins::ecrire_fichier(chemin, donnees)?,
    }
    Ok(())
}
/// Copie un fichier dans le dossier de l'appli : déchiffré à la lecture, (re)chiffré à l'écriture.
pub fn copier(source: &Path, cible: &Path) -> R<()> {
    ecrire_octets(cible, &lire_octets(source)?)
}

// Différent de l'appli habituelle : chacune n'efface que ses propres copies.
const PREFIXE_TEMPORAIRE: &str = "PurchaseKeeperRust_clair_";

pub fn dossier_temporaire() -> R<PathBuf> {
    let d = std::env::temp_dir().join(format!("{PREFIXE_TEMPORAIRE}{}", std::process::id()));
    std::fs::create_dir_all(&d)?;
    Ok(d)
}
/// Chemin lisible par un autre programme : le fichier lui-même s'il n'est pas chiffré, sinon une copie déchiffrée,
/// supprimée au verrouillage et à la fermeture de l'appli.
pub fn fichier_clair(chemin: &Path) -> R<PathBuf> {
    if !est_chiffre(chemin) {
        return Ok(chemin.into());
    }
    let cible = dossier_temporaire()?.join(chemins::nom(chemin));
    let contenu = lire_octets(chemin)?;
    match std::fs::write(&cible, contenu) {
        Err(e) if !cible.is_file() => Err(e.into()), // sinon : déjà ouvert dans un autre programme, le même
        _ => Ok(cible),
    }
}
/// Supprime les copies déchiffrées (de ce programme, ou de tous, au démarrage).
pub fn nettoyer_temporaires(tous: bool) -> usize {
    let moi = if tous { PREFIXE_TEMPORAIRE.to_string() } else { format!("{PREFIXE_TEMPORAIRE}{}", std::process::id()) };
    let trouves: Vec<PathBuf> = chemins::motif(&std::env::temp_dir(), &moi, "").into_iter().filter(|p| tous || chemins::nom(p) == moi).collect();
    for d in &trouves {
        let _ = std::fs::remove_dir_all(d);
    }
    trouves.len()
}

// ── securite.json ───────────────────────────────────────────────────────────

pub fn configure(dossier: &Path) -> bool {
    dossier.join(NOM_FICHIER).is_file()
}
pub fn lire_config(dossier: &Path) -> R<Value> {
    Ok(serde_json::from_slice(&std::fs::read(dossier.join(NOM_FICHIER))?)?)
}
pub fn ecrire_config(dossier: &Path, config: &Value) -> R<()> {
    Ok(chemins::ecrire_fichier(&dossier.join(NOM_FICHIER), &serde_json::to_vec_pretty(config)?)?)
}
fn d64(v: &Value, cle: &str) -> R<Vec<u8>> {
    B64.decode(s(v, cle)).map_err(|e| Erreur::autre(e.to_string()))
}

fn cle_mot_de_passe(mot_de_passe: &str, sel: &[u8], p: &Value) -> R<[u8; 32]> {
    let (mut o, m) = ([0; 32], mot_de_passe.as_bytes());
    if p.get("kdf").and_then(Value::as_str).unwrap_or("argon2id") == "argon2id" {
        let reglages = argon2::Params::new(i(p, "memory_cost") as u32, i(p, "iterations") as u32, i(p, "lanes") as u32, Some(32)).map_err(|e| Erreur::autre(e.to_string()))?;
        argon2::Argon2::new(argon2::Algorithm::Argon2id, argon2::Version::V0x13, reglages).hash_password_into(m, sel, &mut o).map_err(|e| Erreur::autre(e.to_string()))?;
    } else {
        scrypt::scrypt(m, sel, &scrypt::Params::new(17, 8, 1).expect("réglages"), &mut o).map_err(|e| Erreur::autre(e.to_string()))?;
    }
    Ok(o)
}
fn cle_secours(cle: &str, sel: &[u8]) -> [u8; 32] {
    hkdf(normaliser_cle_secours(cle).as_bytes(), Some(sel), b"inventaire-secours-v1")
}
fn envelopper(cle: &[u8; 32], donnees: &[u8; 32], nom: &str) -> String {
    B64.encode(sceller(&aes(cle), donnees, format!("enveloppe-{nom}-v1").as_bytes()))
}
fn ouvrir_enveloppe(cle: &[u8; 32], enveloppe: &[u8], nom: &str) -> Option<[u8; 32]> {
    desceller(&aes(cle), enveloppe, format!("enveloppe-{nom}-v1").as_bytes())?.try_into().ok()
}

/// Caractères faciles à recopier, en groupes de 4.
pub fn nouvelle_cle_secours() -> String {
    // 32 signes possibles : chaque octet au hasard en désigne un sans en favoriser
    let c: Vec<char> = hasard::<28>().iter().map(|x| ALPHABET_SECOURS[(x & 31) as usize] as char).collect();
    c.chunks(4).map(|g| g.iter().collect::<String>()).collect::<Vec<_>>().join("-")
}
pub fn normaliser_cle_secours(texte: &str) -> String {
    texte.to_uppercase().chars().filter(char::is_ascii_alphanumeric).map(|c| match c { '0' => 'O', '1' => 'I', _ => c }).collect()
}

/// Nouvelle configuration : (à écrire dans securite.json, clé de données, clé de secours à montrer). N'écrit rien.
pub fn preparer(mot_de_passe: &str) -> R<(Value, [u8; 32], String)> {
    let (cle, secours) = (hasard::<32>(), nouvelle_cle_secours());
    let (sel_mdp, sel_secours) = (hasard::<16>(), hasard::<16>());
    let parametres = json!({"kdf": "argon2id", "iterations": 3, "lanes": 4, "memory_cost": 131072}); // 128 Mo par essai
    let config = json!({
        "version": 1, "chiffrement": "AES-256-GCM", "parametres": parametres,
        "sel_mot_de_passe": B64.encode(sel_mdp),
        "cle_par_mot_de_passe": envelopper(&cle_mot_de_passe(mot_de_passe, &sel_mdp, &parametres)?, &cle, "mdp"),
        "sel_secours": B64.encode(sel_secours),
        "cle_par_secours": envelopper(&cle_secours(&secours, &sel_secours), &cle, "secours"),
        "echecs": 0, "dernier_echec": 0,
    });
    Ok((config, cle, secours))
}

fn maintenant() -> f64 {
    std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map_or(0.0, |d| d.as_secs_f64())
}
/// Secondes à attendre avant un nouvel essai (délai croissant après 3 erreurs).
pub fn attente_restante(config: &Value) -> i64 {
    let echecs = i(config, "echecs");
    if echecs < 3 {
        return 0;
    }
    let delai = 2i64.pow((echecs - 2).min(20) as u32).min(300) as f64;
    let ecoule = maintenant() - n(config, "dernier_echec");
    if ecoule >= 0.0 { (delai - ecoule).max(0.0) as i64 } else { 0 } // horloge du PC reculée : pas d'attente sans fin
}
fn noter_echecs(dossier: &Path, config: &mut Value, nombre: i64) {
    config["echecs"] = nombre.into();
    config["dernier_echec"] = if nombre > 0 { json!(maintenant()) } else { json!(0) };
    let _ = ecrire_config(dossier, config); // disque plein : le bon mot de passe doit ouvrir quand même
}
fn verifier_attente(config: &Value) -> R<()> {
    match attente_restante(config) {
        0 => Ok(()),
        a => Err(Erreur::new(Genre::TropDEssais(a), tr!("trop d'essais : attendez {0} s", a))),
    }
}
fn refuse(attente: i64) -> Erreur {
    Erreur::new(Genre::MotDePasse(attente), tr!("mot de passe incorrect"))
}

fn par_mot_de_passe(config: &Value, mdp: &str) -> R<Option<[u8; 32]>> {
    Ok(ouvrir_enveloppe(&cle_mot_de_passe(mdp, &d64(config, "sel_mot_de_passe")?, &config["parametres"])?, &d64(config, "cle_par_mot_de_passe")?, "mdp"))
}
fn par_secours(config: &Value, cle: &str) -> R<Option<[u8; 32]>> {
    Ok(ouvrir_enveloppe(&cle_secours(cle, &d64(config, "sel_secours")?), &d64(config, "cle_par_secours")?, "secours"))
}

pub fn deverrouiller(dossier: &Path, mot_de_passe: &str) -> R<Coffre> {
    let mut config = lire_config(dossier)?;
    verifier_attente(&config)?;
    let Some(cle) = par_mot_de_passe(&config, mot_de_passe)? else {
        let n = i(&config, "echecs") + 1;
        noter_echecs(dossier, &mut config, n);
        return Err(refuse(attente_restante(&config)));
    };
    if i(&config, "echecs") != 0 {
        noter_echecs(dossier, &mut config, 0);
    }
    Ok(Coffre::new(cle))
}
pub fn deverrouiller_secours(dossier: &Path, secours: &str) -> R<Coffre> {
    let mut config = lire_config(dossier)?;
    verifier_attente(&config)?;
    let Some(cle) = par_secours(&config, secours)? else {
        let n = i(&config, "echecs") + 1;
        noter_echecs(dossier, &mut config, n);
        return Err(refuse(attente_restante(&config)));
    };
    Ok(Coffre::new(cle))
}
/// Nouveau mot de passe (l'ancien a été vérifié avant) : seule l'enveloppe change, pas les données.
pub fn changer_mot_de_passe(dossier: &Path, c: &Coffre, nouveau: &str) -> R<()> {
    let (mut config, sel) = (lire_config(dossier)?, hasard::<16>());
    config["sel_mot_de_passe"] = B64.encode(sel).into();
    config["cle_par_mot_de_passe"] = envelopper(&cle_mot_de_passe(nouveau, &sel, &config["parametres"])?, &c.cle, "mdp").into();
    config["echecs"] = 0.into();
    config["dernier_echec"] = 0.into();
    ecrire_config(dossier, &config)
}
/// Nouvelle clé de secours (l'ancienne ne marche plus). Renvoie la clé à noter.
pub fn changer_cle_secours(dossier: &Path, c: &Coffre) -> R<String> {
    let (mut config, sel, secours) = (lire_config(dossier)?, hasard::<16>(), nouvelle_cle_secours());
    config["sel_secours"] = B64.encode(sel).into();
    config["cle_par_secours"] = envelopper(&cle_secours(&secours, &sel), &c.cle, "secours").into();
    ecrire_config(dossier, &config)?;
    Ok(secours)
}
/// Clé d'une configuration (celle d'une sauvegarde) avec un mot de passe OU une clé de secours.
pub fn ouvrir_avec(config: &Value, secret: &str) -> R<Coffre> {
    match par_mot_de_passe(config, secret)?.or(par_secours(config, secret)?) {
        Some(cle) => Ok(Coffre::new(cle)),
        None => Err(refuse(0)),
    }
}

/// (0 à 4, conseil) : indicateur simple, sans jargon.
pub fn solidite(m: &str) -> (i32, String) {
    let long = m.chars().count();
    if long < LONGUEUR_MINIMUM {
        return (0, tr!("Trop court : au moins {0} caractères.", LONGUEUR_MINIMUM));
    }
    let familles = [m.contains(|c: char| c.is_ascii_lowercase()), m.contains(|c: char| c.is_ascii_uppercase()),
        m.contains(char::is_numeric), m.contains(|c: char| !c.is_ascii_alphanumeric())].iter().filter(|x| **x).count();
    let mut score = 1 + i32::from(long >= 14) + i32::from(long >= 20) + i32::from(familles >= 3);
    let differents: std::collections::HashSet<char> = m.chars().collect();
    if differents.len() <= 3 || matches!(m.to_lowercase().as_str(), "motdepasse" | "azertyuiop" | "1234567890" | "password12") {
        score = 1;
    }
    (score, match score {
        1 => tr!("Faible : allongez-le, ou ajoutez des chiffres et des symboles."),
        2 => tr!("Correct. Une phrase de plusieurs mots est encore mieux."),
        3 => tr!("Bon."),
        _ => tr!("Très bon."),
    })
}
