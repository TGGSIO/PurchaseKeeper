//! Pour les essais seulement (absent du programme final) : l'appli servie sur ce PC, à ouvrir dans un navigateur. Les messages
//! du moteur sont demandés à `/evenements`.

use crate::{api, evenements, fenetre, lancement};
use parking_lot::Mutex;
use std::io::{BufRead, BufReader, Read, Write};
use std::net::{TcpListener, TcpStream};
use std::path::PathBuf;

static MESSAGES: Mutex<Vec<String>> = Mutex::new(vec![]);

pub fn servir(port: &str) -> i32 {
    if std::env::var_os(crate::chemins::VAR_DOSSIER_TEST).is_none() {
        eprintln!("dossier d'essai obligatoire");
        return 1;
    }
    *fenetre::REPONSES.lock() = Some(Default::default());
    evenements::brancher(Box::new(|m| MESSAGES.lock().push(m)));
    let prise = TcpListener::bind(format!("127.0.0.1:{port}")).unwrap();
    for c in prise.incoming().flatten() {
        std::thread::Builder::new().stack_size(8 << 20).spawn(move || { let _ = repondre(c); }).unwrap();
    }
    0
}
fn repondre(mut c: TcpStream) -> std::io::Result<()> {
    let mut l = BufReader::new(c.try_clone()?);
    let (mut ligne, mut taille) = (String::new(), 0usize);
    l.read_line(&mut ligne)?;
    let adresse = ligne.split(' ').nth(1).unwrap_or("/").to_string();
    loop {
        let mut e = String::new();
        l.read_line(&mut e)?;
        if e.trim().is_empty() {
            break;
        }
        if let Some(t) = e.to_lowercase().strip_prefix("content-length:") {
            taille = t.trim().parse().unwrap_or(0);
        }
    }
    let mut corps = vec![0; taille];
    l.read_exact(&mut corps)?;
    let (chemin, question) = adresse.split_once('?').unwrap_or((&adresse, ""));
    let (code, genre, contenu) = match chemin {
        "/evenements" => (200, "application/json", format!("[{}]", std::mem::take(&mut *MESSAGES.lock()).join(",")).into_bytes().into()),
        // Réponses des prochains choix de fichiers : une liste de listes de chemins.
        "/reponses" => {
            let r: Vec<Vec<PathBuf>> = serde_json::from_slice(&corps).unwrap_or_default();
            *fenetre::REPONSES.lock() = Some(r.into());
            (200, "text/plain", b"ok"[..].into())
        }
        "/arret" => {
            lancement::fermer();
            std::process::exit(0);
        }
        _ => api::servir(chemin, question, &corps),
    };
    write!(c, "HTTP/1.1 {code} OK\r\nContent-Type: {genre}\r\nContent-Length: {}\r\nCache-Control: no-store\r\nConnection: close\r\n\r\n", contenu.len())?;
    c.write_all(&contenu)
}
