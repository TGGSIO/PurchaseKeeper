//! Lecture du texte d'un fichier de facture (PDF, JPG, PNG), entièrement hors ligne.
//!
//! - PDF avec du texte : lu directement, en reconstituant les lignes des tableaux ;
//! - image ou PDF scanné : reconnaissance de caractères avec Tesseract en français.

use crate::erreur::R;
use crate::ocr::{MotLu, Ocr, BLOC, LIGNE};
use crate::outils::sans_accents;
use crate::pdf::{Cadre, Document, Image, Mot};
use crate::{chemins, re, securite, tr};
use std::path::Path;

pub const EXTENSIONS: [&str; 4] = ["pdf", "jpg", "jpeg", "png"];
pub const PAGES_MAX: usize = 20; // une commande livrée en plusieurs envois peut faire plusieurs factures dans un seul PDF
pub const SEPARATEUR_PAGES: &str = "\n\u{c}\n"; // le découpage retrouve ainsi les pages
const MIN_CARACTERES: usize = 40; // en dessous, on considère que la page PDF est un scan sans texte
const CONFIANCE_DOUTEUSE: i32 = 60; // en dessous, la page est peut-être de travers : on essaie de la tourner
const CONFIANCE_SUFFISANTE: i32 = 75;

#[derive(Clone, Debug, Default)]
pub struct Lecture {
    pub texte: String,
    /// « texte » (PDF lu directement), « ocr », ou « aucune »
    pub methode: String,
    pub pages: usize,
    pub avertissement: String,
}

/// Texte d'une page PDF, ligne par ligne comme à l'œil : les mots à la même hauteur sont regroupés, avec plusieurs
/// espaces entre deux colonnes éloignées.
pub fn texte_page(mut mots: Vec<Mot>) -> String {
    struct Ligne { y: f64, h: f64, mots: Vec<(f64, f64, String)> }
    let centre = |m: &Mot| (m.cadre.y0 as f64 + m.cadre.y1 as f64) / 2.0;
    mots.sort_by(|a, b| centre(a).total_cmp(&centre(b)).then(a.cadre.x0.total_cmp(&b.cadre.x0)));
    let mut lignes: Vec<Ligne> = vec![];
    for m in mots {
        let (y, h) = (centre(&m), (m.cadre.y1 as f64 - m.cadre.y0 as f64).max(1.0));
        let mot = (m.cadre.x0 as f64, m.cadre.x1 as f64, m.texte);
        match lignes.iter_mut().rev().take(5).find(|l| (l.y - y).abs() <= 0.45 * l.h.min(h)) {
            Some(l) => l.mots.push(mot),
            None => lignes.push(Ligne { y, h, mots: vec![mot] }),
        }
    }
    let sortie: Vec<String> = lignes.into_iter().map(|mut l| {
        l.mots.sort_by(|a, b| a.0.total_cmp(&b.0));
        let caractere = l.mots.iter().map(|m| (m.1 - m.0) / m.2.chars().count().max(1) as f64).sum::<f64>() / l.mots.len() as f64;
        let (mut texte, mut avant) = (String::new(), None);
        for (x0, x1, t) in &l.mots {
            if let Some(fin) = avant {
                texte += if x0 - fin > 2.5 * caractere { "   " } else { " " };
            }
            texte += t;
            avant = Some(*x1);
        }
        texte
    }).collect();
    sortie.join("\n")
}

fn zoom(page: Cadre, pdf: bool) -> f64 {
    // Une image a déjà ses pixels : on agrandit les petites, on réduit les très grandes.
    let mut z = if pdf { 300.0 / 72.0 } else { (2200.0 / page.largeur().max(1.0)).clamp(1.0, 3.0) };
    let plus_grand = page.largeur().max(page.hauteur()) * z;
    if plus_grand > 4200.0 {
        z *= 4200.0 / plus_grand;
    }
    z
}

/// Une photo prise de travers est remise à l'endroit : si le texte lu est peu fiable, on essaie les trois autres sens et
/// on garde le meilleur.
fn ocr_page(ocr: &Ocr, d: &Document, page: usize) -> R<String> {
    let z = zoom(d.taille(page)?, d.pdf);
    let (mut texte, mut confiance) = ocr.lire(&d.image(page, z, 0, None, 1)?, true);
    if confiance >= CONFIANCE_DOUTEUSE {
        return Ok(texte);
    }
    for angle in [90, 270, 180] {
        let (autre, c) = ocr.lire(&d.image(page, z, angle, None, 1)?, true);
        if c > confiance {
            (texte, confiance) = (autre, c);
            if confiance >= CONFIANCE_SUFFISANTE {
                break;
            }
        }
    }
    Ok(texte)
}

/// Ouvre un PDF ou une image, déchiffré en mémoire s'il est chiffré (rien de lisible n'est écrit sur le disque).
pub fn ouvrir_document(chemin: &Path) -> R<Document> {
    let genre = match chemins::extension(chemin).as_str() { "" => "pdf".into(), "jpeg" => "jpg".to_string(), e => e.to_string() };
    Document::ouvrir(securite::lire_octets(chemin)?, &genre)
}

/// Lit le texte d'une facture. Ne renvoie pas d'erreur : le problème éventuel est dans `avertissement`.
pub fn lire_fichier(chemin: &Path) -> Lecture {
    let rien = |a: String| Lecture { methode: "aucune".into(), avertissement: a, ..Default::default() };
    if !EXTENSIONS.contains(&chemins::extension(chemin).as_str()) {
        let suffixe = chemin.extension().map_or(String::new(), |e| format!(".{}", e.to_string_lossy()));
        return rien(tr!("Type de fichier non pris en charge ({0}). Formats acceptés : PDF, JPG, PNG.", suffixe));
    }
    match ouvrir_document(chemin) {
        Err(e) => rien(tr!("Fichier illisible : {0}", e)),
        Ok(d) if d.protege => rien(tr!("Ce PDF est protégé par un mot de passe.")),
        Ok(d) => lire_document(&d),
    }
}
fn lire_document(d: &Document) -> Lecture {
    let nombre = d.pages.min(PAGES_MAX);
    let (mut morceaux, mut avertissement, mut ocr) = (vec![], String::new(), None);
    let (mut direct, mut photo) = (false, false);
    for page in 0..nombre {
        let lu = (|| -> R<String> {
            let texte = if d.pdf { texte_page(d.mots(page)?) } else { String::new() };
            if texte.chars().filter(|c| c.is_alphanumeric()).count() >= MIN_CARACTERES {
                direct = true;
                return Ok(texte);
            }
            let moteur = match &ocr { Some(o) => o, None => ocr.insert(Ocr::ouvrir(BLOC)?) };
            let texte = ocr_page(moteur, d, page)?;
            photo = true;
            Ok(texte)
        })();
        match lu {
            Ok(t) => morceaux.push(t.trim().to_string()),
            Err(e) if e.genre == crate::erreur::Genre::Refus => { // la lecture des photos manque
                avertissement = e.texte;
                break;
            }
            Err(e) => { // page abîmée (téléchargement coupé) : on lit les autres
                avertissement = tr!("Fichier illisible : {0}", e);
                morceaux.push(String::new());
            }
        }
    }
    if d.pages > PAGES_MAX {
        avertissement = (avertissement + &tr!(" Seules les {0} premières pages ont été lues.", PAGES_MAX)).trim().to_string();
    }
    // pages vides gardées : numéros exacts
    let texte = if morceaux.iter().any(|m| !m.is_empty()) { morceaux.join(SEPARATEUR_PAGES) } else { String::new() };
    if texte.trim().is_empty() && avertissement.is_empty() {
        avertissement = tr!("Aucun texte n'a pu être lu sur ce document.");
    }
    Lecture { texte, methode: if photo { "ocr" } else if direct { "texte" } else { "aucune" }.into(), pages: nombre, avertissement }
}

pub fn nombre_pages(chemin: &Path) -> usize {
    ouvrir_document(chemin).map_or(0, |d| d.pages)
}
fn page_png(d: &Document, page: usize, largeur: f64) -> R<Vec<u8>> {
    let z = (largeur / d.taille(page)?.largeur().max(1.0)).min(4.0);
    Ok(d.image(page, z, 0, None, 3)?.png())
}
/// Pages du document en PNG, pour un modèle d'IA locale qui sait lire les images.
pub fn images_pour_ia(chemin: &Path, pages: usize, largeur: f64) -> Vec<Vec<u8>> {
    ouvrir_document(chemin).and_then(|d| (0..d.pages.min(pages)).map(|p| page_png(&d, p, largeur)).collect()).unwrap_or_default()
}
/// Image PNG d'une page, pour l'afficher à côté des champs détectés.
pub fn apercu_png(chemin: &Path, page: usize, largeur: f64) -> Option<Vec<u8>> {
    ouvrir_document(chemin).and_then(|d| page_png(&d, page, largeur)).ok()
}

// ── Relecture d'une capture de résumé de commande : montants agrandis, noms sans la photo ──

const LIBELLES_MONTANTS: [&str; 11] = ["sous-total", "subtotal", "rabais", "remise", "reduction", "coupon", "frais", "livraison", "expedition", "shipping", "total"];

#[derive(Clone, Debug, Default)]
pub struct Relecture {
    /// Une lecture des montants par réglage (« Sous-total : 27,59€ / Tous les rabais : … »).
    pub montants: Vec<String>,
    /// Noms des articles relus sans la photo du produit, puis « 37,07€ x2 ».
    pub articles: String,
}

fn a_un_prix(t: &str) -> bool {
    re!(r"\d[,.]\d{2}").is_match(t)
}
fn a_un_chiffre(t: &str) -> bool {
    t.chars().any(|c| c.is_ascii_digit() || (!c.is_ascii() && crate::outils::chiffres_latins(&c.to_string()).is_ascii() || matches!(c, '²' | '³' | '¹')))
}

/// Relit une capture de résumé de commande, sans rien écrire sur le disque : la zone des montants agrandie, chiffre par
/// chiffre (si `montants`), et les noms des articles dans la seule colonne à droite de la photo du produit.
pub fn relire_capture(chemin: &Path, montants: bool, pages: usize) -> Relecture {
    let essai = || -> R<Relecture> {
        let (lignes_api, chiffres_api) = (Ocr::ouvrir(BLOC)?, Ocr::ouvrir(LIGNE)?);
        chiffres_api.regler(c"tessedit_char_whitelist", c"0123456789,.€-");
        let d = ouvrir_document(chemin)?;
        let (mut lectures, mut articles): (Vec<Vec<String>>, Vec<String>) = (vec![vec![]; 6], vec![]);
        for p in 0..d.pages.min(pages) {
            let taille = d.taille(p)?;
            let z = zoom(taille, d.pdf);
            let lignes = lignes_api.lignes(&d.image(p, z, 0, None, 1)?);
            if montants {
                for (libelle, x0, y0, y1) in lignes_de_montant(&lignes) {
                    relire_montant(&d, p, taille, z, &libelle, (x0, y0, y1), &chiffres_api, &mut lectures)?;
                }
            }
            articles.extend(relire_articles(&d, p, taille, z, &lignes, &lignes_api)?);
        }
        Ok(Relecture { montants: lectures.iter().filter(|l| !l.is_empty()).map(|l| l.join("\n")).collect(), articles: articles.join("\n") })
    };
    essai().unwrap_or_default()
}

fn zone(x0: f64, y0: f64, x1: f64, y1: f64) -> Option<Cadre> {
    Some(Cadre { x0: x0 as f32, y0: y0 as f32, x1: x1 as f32, y1: y1 as f32 })
}

#[allow(clippy::too_many_arguments)]
fn relire_montant(d: &Document, page: usize, taille: Cadre, z: f64, libelle: &str, (x0, y0, y1): (i32, i32, i32), api: &Ocr, lectures: &mut [Vec<String>]) -> R<()> {
    let zone = zone(x0 as f64 / z - 3.0, y0 as f64 / z - 3.0, taille.largeur(), y1 as f64 / z + 3.0);
    let base = (500.0 / taille.largeur().max(1.0)).min(1.0); // grandes captures : moins d'agrandissement
    let mut rang = 0;
    for facteur in [2.0, 3.0, 4.0] {
        for couleur in [false, true] {
            let mut i = d.image(page, facteur * base, 0, zone, if couleur { 3 } else { 1 })?;
            if couleur {
                // le canal le plus sombre, contraste renforcé : un texte rouge devient noir
                let octets = i.octets.chunks_exact(3).map(|c| crate::outils::arrondi((*c.iter().min().unwrap() as f64 - 70.0) * 255.0 / 130.0, 0).clamp(0.0, 255.0) as u8).collect();
                i = Image { octets, n: 1, ..i };
            }
            lectures[rang].push(format!("{libelle} {}", api.lire(&i, true).0.trim()));
            rang += 1;
        }
    }
    Ok(())
}

/// Pour chaque ligne « 37,07€ x2 » : la zone au-dessus, depuis l'abscisse du prix (la colonne du nom, à droite de la
/// photo), relue seule. Renvoie « nom », « variante », « 37,07€ x2 » pour chaque article.
fn relire_articles(d: &Document, page: usize, taille: Cadre, z: f64, lignes: &[Vec<MotLu>], api: &Ocr) -> R<Vec<String>> {
    let (mut resultat, mut haut) = (vec![], 0);
    let quantite = re!(r"[xX×]\s?\d{1,3}$");
    for mots in lignes {
        let texte = mots.iter().map(|m| m.0.as_str()).collect::<Vec<_>>().join(" ").trim().to_string();
        let bas = mots.iter().map(|m| m.1[3]).max().unwrap_or(0);
        if re!(r"d.tails? de l.article|d.tail de la commande|articles?\s*$").is_match(&sans_accents(&texte)) {
            haut = bas;
            continue;
        }
        let (Some(prix), Some(q)) = (mots.iter().find(|m| a_un_prix(&m.0)), quantite.find(&texte)) else { continue };
        let (x0, y_prix) = (prix.1[0], mots.iter().map(|m| m.1[1]).min().unwrap_or(0));
        if haut == 0 || y_prix - haut < 10 {
            continue;
        }
        let i = d.image(page, z, 0, zone(x0 as f64 / z - 2.0, haut as f64 / z + 2.0, taille.largeur(), y_prix as f64 / z), 1)?;
        let nom = api.lire(&i, false).0;
        resultat.extend(nom.lines().map(str::trim).filter(|l| !l.is_empty()).take(3).map(str::to_string));
        resultat.push(format!("{} {}", prix.0, q.as_str().replace(' ', "")));
        haut = bas;
        let vendeur = relire_vendeur(d, page, taille, z, lignes, api, x0, bas, bas - y_prix)?;
        if !vendeur.is_empty() {
            resultat.push(format!("Vendeur : {vendeur}"));
        }
    }
    Ok(resultat)
}

/// La boutique est écrite juste sous la ligne du prix, dans la colonne du nom : relue sans son logo.
#[allow(clippy::too_many_arguments)]
fn relire_vendeur(d: &Document, page: usize, taille: Cadre, z: f64, lignes: &[Vec<MotLu>], api: &Ocr, x0: i32, bas_prix: i32, hauteur: i32) -> R<String> {
    // Seuls comptent les mots de la colonne (la photo, à gauche, peut être lue sur la même ligne).
    let dessous = lignes.iter().map(|l| l.iter().filter(|m| m.1[0] >= x0 - hauteur).collect::<Vec<_>>()).filter(|l| !l.is_empty())
        .map(|l| (l.iter().map(|m| m.1[1]).min().unwrap(), l)).filter(|(h, l)| (0..3 * hauteur).contains(&(h - bas_prix)) && !l.iter().any(|m| a_un_prix(&m.0)));
    let Some((_, ligne)) = dessous.min_by_key(|x| x.0) else { return Ok(String::new()) };
    let bas = ligne.iter().map(|m| m.1[3]).max().unwrap();
    let i = d.image(page, z, 0, zone(x0 as f64 / z - 2.0, bas_prix as f64 / z + 1.0, taille.largeur(), bas as f64 / z + 2.0), 1)?;
    Ok(api.lire(&i, false).0.split_whitespace().collect::<Vec<_>>().join(" "))
}

/// (libellé, x du premier chiffre, haut, bas) des lignes « Sous-total : 27,59 € », « Total : … ».
fn lignes_de_montant(lignes: &[Vec<MotLu>]) -> Vec<(String, i32, i32, i32)> {
    lignes.iter().filter_map(|mots| {
        let (avec, sans): (Vec<&MotLu>, Vec<&MotLu>) = mots.iter().partition(|m| a_un_chiffre(&m.0));
        let libelle = sans.iter().map(|m| m.0.as_str()).collect::<Vec<_>>().join(" ");
        let propre = sans_accents(&libelle);
        if avec.is_empty() || !mots.iter().any(|m| a_un_prix(&m.0)) || !LIBELLES_MONTANTS.iter().any(|m| propre.contains(m)) {
            return None;
        }
        Some((libelle, avec.iter().map(|m| m.1[0]).min()?, avec.iter().map(|m| m.1[1]).min()?, avec.iter().map(|m| m.1[3]).max()?))
    }).collect()
}
