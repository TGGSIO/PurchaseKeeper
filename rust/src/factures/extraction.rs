//! Extraction des champs d'une facture à partir de son texte. Ce sont des règles (mots-clés et motifs), pas de l'IA : le
//! résultat est une PROPOSITION que l'écran de vérification permet de corriger.
//!
//! Les positions sont comptées en caractères : la ligne et sa version sans accents se lisent en parallèle.

use super::magasins::{MAGASINS, PAIEMENTS};
use crate::colis::detecter_dans_texte;
use crate::outils::*;
use crate::{re, ref_};
use chrono::{Datelike, Duration, NaiveDate};
use fancy_regex::Regex as RegexF;
use regex::Regex;
use serde::{Deserialize, Serialize};
use std::sync::LazyLock;

#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(default)]
pub struct Ligne {
    pub nom: String,
    pub quantite: i64,
    /// prix total de la ligne
    pub prix: Option<f64>,
}

#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(default)]
pub struct Extraction {
    pub magasin: String,
    pub magasin_connu: bool,
    pub adresse: String,
    pub telephone: String,
    pub email: String,
    pub site: String,
    pub date: Option<NaiveDate>,
    pub numero_facture: String,
    pub numero_commande: String,
    pub lignes: Vec<Ligne>,
    pub total: Option<f64>,
    pub tva: Option<f64>,
    pub moyen_paiement: String,
    /// « Visa ····1234 » si la facture donne la fin du numéro de carte
    pub carte: String,
    pub numero_suivi: String,
    pub en_ligne: bool,
    pub texte: String,
}

/// Nettoie le texte brut (espaces spéciaux, tirets, petites erreurs fréquentes de la lecture des photos).
pub fn normaliser(texte: &str) -> String {
    let t: String = texte.chars().map(|c| match c {
        '\u{a0}' | '\u{202f}' | '\u{2009}' => ' ',
        '’' | '‘' => '\'',
        '\u{ad}' | '\u{2010}'..='\u{2014}' | '\u{2212}' => '-',
        _ => c,
    }).collect::<String>().replace('\t', "  ");
    // La lecture des photos écrit souvent « 269, 93 » ou « 269 ,93 » pour 269,93.
    let t = ref_!(r"(\d) ?, ?(\d{2})(?!\d)").replace_all(&t, "${1},${2}");
    lignes(&t).into_iter().map(str::trim_end).collect::<Vec<_>>().join("\n")
}

// ── Montants ──

#[derive(Clone, Debug)]
pub struct Montant {
    pub valeur: f64,
    pub debut: usize,
    pub pourcent: bool,
    /// « 2 249,95 » peut vouloir dire 2 249,95 € ou « quantité 2, prix 249,95 » : (2, 249.95, place du 249,95)
    ambigu: Option<(i64, f64, usize)>,
}

pub fn montants(ligne: &str) -> Vec<Montant> {
    if !ligne.contains([',', '.']) {
        return vec![];
    }
    let motif = ref_!(r"(?<![\w\p{No},.])(?P<signe>-\s?)?(?P<nombre>\d{1,3}(?:[ .,]\d{3})+[,.]\d{2}|\d+[,.]\d{2})(?![\d]|[,.]\d)(?P<suite>\s*%)?");
    // Un nombre suivi d'une unité fait partie de la désignation (« piles 1,50 V », « câble 1,80 m »), pas du prix.
    let unite = ref_!(r#"(?i)^\s?(?:v|ah|mah|a|w|kw|wh|mm|cm|m|km|kg|g|mg|l|ml|cl|go|to|mo|gb|tb|mb|hz|ghz|mhz|°c?|"|po|pouces?|bars?|db|lm|lumens?)(?![\w\p{No},.])"#);
    motif.captures_iter(ligne).flatten().filter_map(|m| {
        let (nombre, suite) = (m.name("nombre")?, m.name("suite").is_some());
        if !suite && unite.is_match(&ligne[nombre.end()..]).unwrap_or(false) {
            return None;
        }
        let v = lire_montant(nombre.as_str())?;
        let signe = m.name("signe").is_some();
        let ambigu = re!(r"^(\d{1,2}) (\d{3}[,.]\d{2})$").captures(nombre.as_str()).filter(|_| !signe).and_then(|a| {
            Some((entier(&a[1])?, lire_montant(&a[2])?, rang(ligne, nombre.start()) + longueur(&a[1]) + 1))
        });
        Some(Montant { valeur: if signe { -v } else { v }, debut: rang(ligne, m.get(0)?.start()), pourcent: suite, ambigu })
    }).collect()
}
/// Montants d'une ligne qui ne sont pas des pourcentages.
pub fn valeurs(ligne: &str) -> Vec<f64> {
    montants(ligne).into_iter().filter(|m| !m.pourcent).map(|m| m.valeur).collect()
}

/// Vrai si total = quantité × prix unitaire, éventuellement à la TVA près.
fn coherent(quantite: i64, unitaire: f64, total: f64) -> bool {
    quantite > 0 && unitaire > 0.0 && [1.0, 1.2, 1.1, 1.055, 1.021].iter().any(|t| (total - quantite as f64 * unitaire * t).abs() <= f64::max(0.02, total * 0.004))
}

// ── Lignes d'articles ──

fn hors_article(n: &str) -> bool {
    re!(concat!(r"\b(?:total|sous[- ]?total|tva|t\.v\.a|taxe|hors taxe|remise|reduction|rabais|code promo|promotion|",
        r"livraison|frais de port|frais d'envoi|frais d'expedition|expedition|montant|net a payer|a payer|",
        r"acompte|solde|paiement|paye|payee|reglement|regle|carte bancaire|carte bleue|carte de credit|",
        r"carte visa|cb|visa|mastercard|rendu|especes|eco[- ]?part(?:icipation)?|dont|capital|siret|siren|rcs|",
        r"iban|bic|base ht|base tva|taux|bon d'achat|avoir|fidelite|cagnotte|date|facture|",
        r"commande|page|client|adresse|echeance|penalite|escompte|subtotal|shipping|vat|tax|amount|payment|",
        r"balance|discount|invoice|order)\b")).is_match(n)
}
/// Nombre de mots de colonnes différents (« Désignation   Qté   Prix »).
fn entetes(n: &str) -> usize {
    re!(r"\b(?:designation|description|articles?|produits?|libelle|qte|quantite|prix unitaire|p\.?u\.?|reference|ref\.?|prix|montant)\b")
        .find_iter(n).map(|m| m.as_str()).collect::<std::collections::HashSet<_>>().len()
}
fn fin_tableau(n: &str) -> bool {
    re!(r"^\W*(?:sous[- ]?total|total|net a payer|montant total|subtotal)\b").is_match(n)
}
fn lettres(t: &str) -> usize {
    compte(re!(r"[A-Za-zÀ-ÿ]"), t)
}
fn bords(t: &str) -> &str {
    t.trim_matches(|c| " -:;|.*_".contains(c))
}
pub const LONGUEUR_NOM: usize = 300; // une désignation Amazon dépasse souvent 120 caractères : on la garde entière

/// Tente de lire « désignation [quantité] [prix unitaire] prix total » sur une ligne.
fn lire_article(ligne: &str, precedente: &str) -> Option<Ligne> {
    let mut tous = montants(ligne);
    let reels: Vec<usize> = (0..tous.len()).filter(|i| !tous[*i].pourcent).collect();
    if reels.is_empty() || reels.iter().any(|i| tous[*i].valeur < 0.0) {
        return None;
    }
    // « 2 249,95 249,95 » : le 2 est une quantité, pas un millier. On ne tranche dans ce sens que si un autre montant de la
    // ligne le confirme (2 × 249,95 = 499,90 par exemple).
    for &i in &reels {
        let Some((tete, reste, debut_reste)) = tous[i].ambigu else { continue };
        if reels.iter().any(|&o| o != i && coherent(tete, reste, tous[o].valeur)) {
            (tous[i].valeur, tous[i].debut) = (reste, debut_reste);
        }
    }
    // La désignation s'arrête à la première colonne de chiffres (la quantité séparée ci-dessus reste à sa fin).
    let mut description = tranche(ligne, 0, tous.iter().map(|m| m.debut).min()?).to_string();
    let valeurs: Vec<f64> = reels.iter().map(|i| tous[*i].valeur).collect();
    let prix = *valeurs.last()?;
    let mut quantite = 1;

    // Une colonne « référence » (« PB00123456   Écran Dell… ») ne fait pas partie du nom.
    let colonnes = segments(&description);
    if colonnes.len() >= 2 {
        let gardees: Vec<&str> = colonnes.iter().copied().filter(|c| !(re!(r"^[A-Z0-9\-_./]{4,20}$").is_match(c) && compte(re!(r"\d"), c) >= 3)).collect();
        if !gardees.is_empty() && gardees.len() < colonnes.len() {
            description = gardees.join("   ");
        }
    }
    let nb = |t: &str| entier(t).unwrap_or(1);
    let d = description.clone();
    if let Some(m) = re!(r"^\s*(\d{1,3})\s*[xX×*]\s+(.+)$").captures(&d) { // « 2 x Piles AA »
        (quantite, description) = (nb(&m[1]), m[2].to_string());
    } else if let Some(m) = re!(r"(?:\b[xX×]\s?|\bqt[eé]\.?\s*:?\s*|\bquantit[eé]\s*:?\s*)(\d{1,3})\s*$").captures(&d) {
        (quantite, description) = (nb(&m[1]), d[..m.get(0)?.start()].to_string());
    } else if let Some(m) = re!(r"\s(\d{1,3})\s*[xX×*]\s*$").captures(&d) { // « Pneu  2 x 34,90  69,80 »
        (quantite, description) = (nb(&m[1]), d[..m.get(0)?.start()].to_string());
    } else if let Some(m) = re!(r"^(.*?\S)\s+(\d{1,3})\s*$").captures(&d) { // colonne « Qté »
        let candidat = nb(&m[2]);
        if valeurs[..valeurs.len() - 1].iter().any(|v| coherent(candidat, *v, prix)) || (candidat == 1 && valeurs.len() == 1 && re!(r"\s{2,}1\s*$").is_match(&d)) {
            (quantite, description) = (candidat, m[1].to_string());
        }
    }
    let mut nom = bords(&espaces_simples(&description)).to_string();
    if lettres(&nom) < 3 {
        // Désignation sur la ligne du dessus, chiffres sur celle-ci.
        nom = bords(&espaces_simples(precedente)).to_string();
        if lettres(&nom) < 3 || !montants(precedente).is_empty() {
            return None;
        }
    }
    if hors_article(&sans_accents(&nom)) || prix <= 0.0 {
        return None;
    }
    Some(Ligne { nom: debut(&nom, LONGUEUR_NOM).into(), quantite: quantite.max(1), prix: Some(arrondi(prix, 2)) })
}

/// Fin de ligne qui annonce une suite (« avec 2 batteries et »).
fn liaison(n: &str) -> bool {
    re!(r"(?:[,+/-]|\b(?:et|avec|de|du|des|pour|sans|en|a|sur|la|le|les|d'|l'))\s*$").is_match(n)
}
/// La ligne peut être un morceau de désignation : du texte, aucun prix, rien d'une ligne de total ou d'information.
fn suite_possible(ligne: &str) -> bool {
    let n = sans_accents(ligne);
    let info = re!(r"^\W*(?:asin|ean|sku|gtin|upc|isbn|ref(?:erence)?|code|vendu par|expedie par|couleur|taille|coloris|n[°o] de serie|numero de serie|garantie legale|livraison|date)\b");
    compte(re!(r"[a-z]"), &n) >= 3 && montants(ligne).is_empty() && !hors_article(&n) && !info.is_match(&n) && entetes(&n) < 2 && !fin_tableau(&n)
}
fn commence_en_minuscule(t: &str) -> bool {
    t.chars().find(|c| c.is_alphabetic()).is_some_and(char::is_lowercase)
}
fn fin_description(ligne: &str) -> usize {
    montants(ligne).iter().map(|m| m.debut).min().unwrap_or_else(|| longueur(ligne))
}

pub fn articles(lignes: &[&str], total: Option<f64>) -> Vec<Ligne> {
    let n: Vec<String> = lignes.iter().map(|l| sans_accents(l)).collect();
    // L'en-tête du tableau : une ligne sans montant qui contient au moins deux mots de colonnes.
    let depart = (0..n.len()).find(|&i| entetes(&n[i]) >= 2 && montants(lignes[i]).is_empty()).map_or(0, |i| i + 1);
    for premier in if depart == 0 { vec![0] } else { vec![depart, 0] } {
        let mut trouves: Vec<Ligne> = vec![];
        let mut derniere = -2i64; // dernière ligne qui appartient à un article (pour les noms sur 2 lignes)
        for i in premier..lignes.len() {
            if fin_tableau(&n[i]) && !trouves.is_empty() {
                break;
            }
            if hors_article(&sans_accents(tranche(lignes[i], 0, fin_description(lignes[i])))) {
                continue;
            }
            let article = lire_article(lignes[i], if i > 0 { lignes[i - 1] } else { "" });
            if let Some(mut a) = article.filter(|a| total.is_none_or(|t| a.prix.unwrap_or(0.0) <= t * 1.001 + 0.01)) {
                // Désignation commencée sur la ligne du dessus (« Perceuse … chargeur et » / « coffret de transport »)
                let dessus = if i > premier { lignes[i - 1].trim() } else { "" };
                if !dessus.is_empty() && derniere != i as i64 - 1 && suite_possible(dessus) && a.nom != debut(dessus, LONGUEUR_NOM)
                    && (commence_en_minuscule(&a.nom) || liaison(&sans_accents(dessus))) {
                    a.nom = debut(&format!("{dessus} {}", a.nom), LONGUEUR_NOM).into();
                }
                trouves.push(a);
                derniere = i as i64;
                continue;
            }
            // Suite du nom de l'article précédent, sur la ligne d'après (sauf si c'est le nom de l'article suivant).
            let Some(dernier) = trouves.last_mut().filter(|_| derniere == i as i64 - 1) else { continue };
            if suite_possible(lignes[i]) && (commence_en_minuscule(lignes[i]) || liaison(&sans_accents(&dernier.nom))) {
                let suivante = lignes.get(i + 1).copied().unwrap_or("");
                if !(lire_article(suivante, "").is_none() && lire_article(suivante, lignes[i]).is_some()) {
                    dernier.nom = debut(&format!("{} {}", dernier.nom, lignes[i].trim()), LONGUEUR_NOM).into();
                    derniere = i as i64;
                }
            }
        }
        if !trouves.is_empty() {
            return trouves;
        }
    }
    vec![]
}

// ── Total et TVA ──

/// Premier montant après le mot-clé sur la ligne, sinon dernier montant de la ligne suivante.
fn montant_apres(lignes: &[&str], i: usize, fin_mot: usize) -> Option<f64> {
    let apres: Vec<f64> = montants(lignes[i]).iter().filter(|m| !m.pourcent && m.debut >= fin_mot).map(|m| m.valeur).collect();
    if !apres.is_empty() {
        // « Total TTC  225,00  44,99  269,99 » (chiffres seuls) : le dernier est le TTC. « Total TTC 120,00 dont TVA 20,00 »
        // (autre texte ensuite) : c'est le premier montant.
        let texte = re!(r"[a-z]{2,}").is_match(&sans_accents(a_partir(lignes[i], fin_mot)).replace("eur", ""));
        return if texte { apres.first() } else { apres.last() }.copied();
    }
    let suivante = lignes.get(i + 1)?;
    valeurs(suivante).last().copied().filter(|_| !re!(r"[a-zA-Z]{4,}").is_match(suivante))
}
fn plus_grand(v: &[f64]) -> Option<f64> {
    v.iter().copied().reduce(f64::max).map(|x| arrondi(x, 2))
}
fn total(lignes: &[&str], n: &[String]) -> Option<f64> {
    let fort = re!(concat!(r"total\s*\(?t\.?t\.?c\.?\)?|montant\s*t\.?t\.?c|total a payer|net a payer|montant total|total general|",
        r"total de la commande|total commande|total facture|total de la facture|montant paye|total paye|",
        r"montant du|grand total|order total|total amount|amount paid|total a regler|montant a payer|",
        r"total t\.t\.c|total eur|total en euros|prix total ttc|somme a payer"));
    let exclus = re!(concat!(r"total\s*\(?h\.?t|hors taxe|sous[- ]?total|total tva|total t\.v\.a|total remise|",
        r"total des remises|total articles|total eco|subtotal|total points|total ht"));
    for (motif, exclure) in [(fort, false), (re!(r"\btotal\b"), true)] {
        let mut candidats = vec![];
        for (i, t) in n.iter().enumerate() {
            for mot in motif.find_iter(t) {
                let (a, b) = (rang(t, mot.start()), rang(t, mot.end()));
                if exclure && exclus.is_match(tranche(t, a.saturating_sub(5), b + 12)) {
                    continue;
                }
                candidats.extend(montant_apres(lignes, i, b).filter(|v| *v > 0.0));
            }
        }
        if !candidats.is_empty() {
            return plus_grand(&candidats);
        }
    }
    plus_grand(&lignes.iter().flat_map(|l| valeurs(l)).filter(|v| *v > 0.0).collect::<Vec<_>>())
}
fn tva(lignes: &[&str], n: &[String], total: Option<f64>) -> Option<f64> {
    let mut candidats: Vec<(i32, f64)> = vec![]; // (priorité, montant)
    for (i, t) in n.iter().enumerate() {
        if !re!(r"\btva\b|t\.v\.a|\bvat\b|\btaxes?\b").is_match(t) || re!(r"intracom|n[°o] ?tva|numero de tva|tva non applicable|identifiant tva").is_match(t) {
            continue;
        }
        let positifs = |l: &str| valeurs(l).into_iter().filter(|v| *v > 0.0).collect::<Vec<_>>();
        let mut v = positifs(lignes[i]);
        if v.is_empty() && i + 1 < lignes.len() && !re!(r"[a-zA-Z]{4,}").is_match(lignes[i + 1]) {
            v = positifs(lignes[i + 1]);
        }
        let priorite = if re!(r"total tva|total t\.v\.a|montant tva|dont tva|montant de la tva").is_match(t) { 0 } else { 1 };
        candidats.extend(v.into_iter().filter(|v| total.is_none_or(|t| *v < t * 0.26)).map(|v| (priorite, v)));
    }
    let meilleure = candidats.iter().map(|c| c.0).min()?;
    if let Some(t) = total.filter(|t| *t != 0.0) {
        // Un montant qui correspond exactement à un taux de TVA courant est le plus crédible.
        for taux in [20.0, 10.0, 5.5, 2.1] {
            let attendu = t * taux / (100.0 + taux);
            if let Some(c) = candidats.iter().find(|c| (c.1 - attendu).abs() <= 0.03) {
                return Some(arrondi(c.1, 2));
            }
        }
    }
    candidats.iter().filter(|c| c.0 == meilleure).map(|c| c.1).reduce(f64::min).map(|v| arrondi(v, 2))
}

// ── Numéros de facture et de commande ──

pub const NUM: &str = r"([A-Z0-9][A-Z0-9\-_/.]{2,29})";
pub fn motifs(liste: &[&str]) -> Vec<RegexF> {
    const N: &str = r"(?:n\s?[°ºo*']\.?|no\.?|num[ée]ro|r[ée]f(?:[ée]rence)?\.?)";
    liste.iter().map(|m| RegexF::new(&format!("(?i){}", m.replace("{N}", N).replace("{NUM}", NUM))).unwrap()).collect()
}
pub static FACTURE: LazyLock<Vec<RegexF>> = LazyLock::new(|| motifs(&[
    r"{N}\s*(?:de\s+)?(?:la\s+)?facture\s*(?:n\s?[°ºo]\.?)?\s*[:#]?\s*{NUM}",
    r"facture\s+(?:d'achat\s+|acquitt[ée]e\s+)?(?:n\s?[°ºo*']\.?|no\.?|num[ée]ro|#)\s*[:#]?\s*{NUM}",
    r"invoice\s+(?:number|no\.?|n°|#)\s*[:#]?\s*{NUM}",
    r"facture\s*[:#]\s*{NUM}",
    r"\bfacture\s+{NUM}",
    r"ticket\s+(?:n\s?[°ºo]\.?|no\.?|#)\s*[:#]?\s*{NUM}",
]));
static COMMANDE: LazyLock<Vec<RegexF>> = LazyLock::new(|| motifs(&[
    r"(?<![\d-])(\d{3}-\d{7}-\d{7})(?![\d-])", // Amazon
    r"{N}\s*(?:de\s+)?(?:la\s+)?(?:commande|cde)\s*(?:n\s?[°ºo]\.?)?\s*[:#]?\s*{NUM}",
    r"(?:commande|cde)\s+(?:n\s?[°ºo*']\.?|no\.?|num[ée]ro|#)\s*[:#]?\s*{NUM}",
    r"order\s+(?:number|no\.?|n°|#|id)\s*[:#]?\s*{NUM}",
    r"commande\s*[:#]\s*{NUM}",
]));
pub fn numero(texte: &str, motifs: &[RegexF]) -> String {
    for motif in motifs {
        for m in motif.captures_iter(texte).flatten() {
            let c = m[1].trim_matches(|c| ".-/_".contains(c));
            let date = || re!(r"^[\d/.\-]+$").is_match(c) && !trouver_dates(c).is_empty(); // une date, pas un numéro
            if longueur(c) >= 3 && re!(r"\d").is_match(c) && !date() {
                return c.into();
            }
        }
    }
    String::new()
}

// ── Date ──

fn date(lignes: &[&str], n: &[String], aujourd_hui: NaiveDate) -> Option<NaiveDate> {
    let limite = aujourd_hui + Duration::days(3);
    let par_ligne: Vec<Vec<(usize, NaiveDate)>> = lignes.iter().map(|l| trouver_dates(l).into_iter().filter(|d| d.1 <= limite).map(|(p, d)| (rang(l, p), d)).collect()).collect();
    let exclue = |t: &str| re!(r"echeance|livraison prevue|naissance|valable|garanti|retour|avant le|jusqu|retractation|expire").is_match(t);
    let facture = re!(r"date de (?:la )?factur|date factur|facture du|factur[ée]e? le|date d'emission|emise? le|invoice date|date de vente|date d'achat|date du ticket");
    let commande = re!(r"date de (?:la )?commande|commande du|command[ée]e? le|commande passee|order date|date d'expedition|\bdate\b|\ble \d");
    for (motif, est_facture) in [(facture, true), (commande, false)] {
        for (i, t) in n.iter().enumerate() {
            let Some(mot) = motif.find(t).filter(|_| !exclue(t)) else { continue };
            let ou = rang(t, mot.start());
            if let Some(d) = par_ligne[i].iter().find(|d| d.0 >= ou) {
                return Some(d.1);
            }
            if let Some(d) = par_ligne.get(i + 1).and_then(|l| l.first()).filter(|_| par_ligne[i].is_empty() && est_facture) {
                return Some(d.1);
            }
        }
    }
    par_ligne.iter().zip(n).find(|(d, t)| !d.is_empty() && !exclue(t)).map(|(d, _)| d[0].1).or_else(|| par_ligne.iter().find_map(|d| d.first()).map(|d| d.1))
}

// ── Paiement ──

/// « Visa ····1234 » quand la facture donne la fin du numéro de carte.
fn carte(n: &[String]) -> String {
    let motif = ref_!(concat!(r"\b(visa|mastercard|master card|american express|amex|maestro|cb|carte bancaire|carte)\b[^\n]{0,40}?",
        r"(?:se terminant par|terminant par|finissant par|termine par|ending in|n[°o]|:)?\s*(?:[*x•·.\- ]{2,})?(\d{4})\b(?!\s*[/.-]\s*\d)"));
    n.iter().filter(|t| re!(r"termin|finissant|ending|\*{2,}|x{3,}|•|·{2,}").is_match(t)).find_map(|t| motif.captures(t.as_str()).ok().flatten().map(|m| {
        let nom = match &m[1] { "visa" => "Visa", "mastercard" | "master card" => "Mastercard", "american express" | "amex" => "American Express", "maestro" => "Maestro", "cb" => "CB", _ => "Carte" };
        format!("{nom} ····{}", &m[2])
    })).unwrap_or_default()
}
pub fn paiement(lignes: &[&str]) -> String {
    static MOTIFS: LazyLock<Vec<(&str, Regex)>> = LazyLock::new(|| PAIEMENTS.iter().map(|(n, m)| (*n, Regex::new(m).unwrap())).collect());
    let n: Vec<String> = lignes.iter().map(|l| sans_accents(l)).collect();
    let zone: Vec<&String> = n.iter().filter(|t| re!(r"paiement|paye|payee|regle|reglement|mode de|moyen de|payment|paid").is_match(t)).collect();
    let cherche = |z: &[&String]| MOTIFS.iter().find(|(_, m)| z.iter().any(|t| m.is_match(t))).map(|x| x.0.to_string());
    cherche(&zone).or_else(|| cherche(&n.iter().collect::<Vec<_>>())).unwrap_or_default()
}

// ── Coordonnées du magasin ──

macro_rules! voies { ($($avant:literal, $apres:literal)?) => { concat!($($avant,)? r"\b(?:rue|avenue|av|boulevard|bd|chemin|allee|impasse|place|route|quai|cours|zone|za|zi|zac|parc|square|passage|lieu-dit|bp|cs|rond-point|voie|esplanade|faubourg)\b" $(, $apres)?) } }
fn rue(n: &str) -> bool {
    re!(voies!()).is_match(n)
}
fn client(n: &str) -> bool {
    re!(r"livraison|facturation|client|livre a|destinataire|expedie a|adresse de|envoye a|acheteur|facture a|vendu a|\bm\.|\bmme\b|monsieur|madame").is_match(n)
}
fn code_postal(t: &str) -> Option<Capt<'_>> {
    ref_!(r"(?<![\w\-/])(\d{5})\s+([A-ZÀ-Ý][A-Za-zÀ-ÿ\-' ]{1,40})").captures(t).ok().flatten()
}

fn telephone(lignes: &[&str], n: &[String]) -> String {
    let numero = ref_!(r"(?<![\d+])(?:(?:(?:\+|00)33\s?(?:\(0\)\s?)?[1-9]|0[1-9])(?:[\s.\-]?\d{2}){4}|0\s?[1-9]\d{2}(?:[\s.]\d{3}){2})(?!\d)"); // 01 23 45 67 89 ou 0 825 020 020
    for prefere in [true, false] {
        for (l, t) in lignes.iter().zip(n) {
            if (prefere && !re!(r"\btel\b|telephone|service client|\bsav\b|contact|appel").is_match(t)) || (client(t) && !t.contains("service client")) {
                continue;
            }
            if let Ok(Some(m)) = numero.find(l) {
                return espaces_simples(m.as_str()).trim().into();
            }
        }
    }
    String::new()
}
fn email(texte: &str, magasin: &str) -> String {
    const MESSAGERIES: [&str; 18] = ["gmail.", "hotmail.", "yahoo.", "outlook.", "live.", "orange.fr", "free.fr", "wanadoo.", "icloud.", "laposte.net",
        "sfr.fr", "bbox.fr", "neuf.fr", "protonmail.", "proton.me", "msn.", "aol.", "gmx."];
    // une adresse personnelle est celle du client, pas celle du magasin
    let pros: Vec<&str> = re!(r"[\w.+\-]+@[\w\-]+(?:\.[\w\-]+)+").find_iter(texte).map(|m| m.as_str())
        .filter(|a| { let a = a.to_lowercase(); let d = a.split('@').nth(1).unwrap_or(""); !MESSAGERIES.iter().any(|m| d.contains(m)) }).collect();
    let cle = sans_accents(magasin).replace(' ', "");
    let cle = debut(&cle, 6);
    pros.iter().find(|a| !cle.is_empty() && a.to_lowercase().contains(cle))
        .or_else(|| pros.iter().find(|a| re!(r"contact|sav|service|client|support|info|commande|hello|bonjour").is_match(&a.to_lowercase())))
        .or(pros.first()).map_or(String::new(), |a| a.to_string())
}
fn site(texte: &str, email: &str) -> String {
    if let Ok(Some(m)) = ref_!(r"(?i)(?<![@\w])(?:https?://)?(?:www\.)[\w\-]+(?:\.[\w\-]+)+").find(texte) {
        return re!(r"(?i)^https?://").replace(m.as_str(), "").to_lowercase();
    }
    if let Ok(Some(m)) = ref_!(r"(?i)(?<![@\w.])[a-z0-9][a-z0-9\-]{1,30}\.(?:fr|com|net|eu|shop|store|io)\b(?!@)").find(texte) {
        return m.as_str().to_lowercase();
    }
    email.split('@').nth(1).map_or(String::new(), |d| format!("www.{}", d.to_lowercase()))
}
/// Colonnes d'une ligne (séparées par au moins deux espaces).
fn segments(ligne: &str) -> Vec<&str> {
    re!(r"\s{2,}").split(ligne).map(str::trim).filter(|x| !x.is_empty()).collect()
}
/// « LDLC - 2 rue des Érables » -> « 2 rue des Érables » (on garde à partir du numéro de rue).
fn depuis_la_rue(texte: &str) -> String {
    let n = sans_accents(texte);
    let debut = re!(voies!(r"(?:\d{1,4}\s*,?\s*(?:bis|ter)?\s*)?", "")).find(&n).map_or(0, |m| rang(&n, m.start()));
    a_partir(texte, debut).trim_matches(|c| " ,-".contains(c)).into()
}
/// Adresse du vendeur. Mieux vaut ne rien proposer que proposer l'adresse du client : on ne retient qu'une adresse située
/// en haut du document ou près du nom du vendeur.
fn adresse(lignes: &[&str], n: &[String], magasin: &str) -> String {
    let segments: Vec<Vec<&str>> = lignes.iter().map(|l| segments(l)).collect();
    let cle = sans_accents(magasin);
    let (mut meilleure, mut meilleur_score) = (String::new(), 0.5);
    for (i, colonnes) in segments.iter().enumerate() {
        for (place, segment) in colonnes.iter().enumerate() {
            let adresse = if let Some(cp) = code_postal(segment) {
                let avant = segment[..cp.get(0).unwrap().start()].trim_matches(|c| " ,-".contains(c));
                if re!(r"commande|facture|\bref\b|reference|numero|n°|siret|siren|\btva\b|client n|total").is_match(&sans_accents(avant)) {
                    continue;
                }
                let ville = re!(r"(?i)\s+(?:tel|telephone|siret|rcs|france|cedex|date|facture)\b").split(&cp[2]).next().unwrap_or("").trim().to_string();
                let fin = format!("{} {ville}", &cp[1]);
                if !avant.is_empty() && rue(&sans_accents(avant)) {
                    format!("{}, {fin}", depuis_la_rue(avant))
                } else {
                    let candidat = if i > 0 { segments[i - 1].get(place).copied().unwrap_or("") } else { "" };
                    if !candidat.is_empty() && rue(&sans_accents(candidat)) && re!(r"\d").is_match(candidat) { format!("{}, {fin}", depuis_la_rue(candidat)) } else { fin }
                }
            } else if rue(&sans_accents(segment)) && ref_!(r"(?<![\w\-/])\d{5}(?!\d)").is_match(segment).unwrap_or(false) {
                depuis_la_rue(segment) // « 67 boulevard du Général Leclerc, Clichy, 92110, France »
            } else {
                continue;
            };
            let mut score = -(i as f64) * 0.05;
            if i < 6 {
                score += 1.5;
            }
            let autour = n[i.saturating_sub(4)..=i].join(" ");
            if (!cle.is_empty() && autour.contains(&cle)) || re!(r"siege|siret|rcs").is_match(&autour) {
                score += 2.0;
            }
            // Mots « client », « livraison »… dans la même colonne, juste au-dessus.
            let colonne: Vec<String> = segments[i.saturating_sub(3)..=i].iter().filter_map(|s| s.get(place)).map(|s| sans_accents(s)).collect();
            if client(&colonne.join(" ")) {
                score -= 3.0;
            }
            if !adresse.contains(',') {
                score -= 1.0; // code postal seul, sans rue
            }
            if score > meilleur_score {
                (meilleure, meilleur_score) = (adresse, score);
            }
        }
    }
    espaces_simples(&meilleure)
}

/// Nom du vendeur quand ce n'est pas un grand magasin : raison sociale, sinon première ligne.
fn nom_inconnu(lignes: &[&str]) -> String {
    let joli = |nom: &str| { let nom = bords(nom); if tout_en_majuscules(nom) && longueur(nom) > 4 { titre(nom) } else { nom.to_string() } };
    let haut: Vec<&str> = lignes.iter().take(15).filter_map(|l| segments(l).first().copied()).collect();
    for s in &haut {
        if longueur(s) < 80 && re!(r"(?i)\b(?:sas|sarl|sasu|eurl|s\.a\.s\.?|s\.a\.r\.l\.?|s\.a\.|sa|snc|gmbh|ltd|limited|inc|bv|srl)\b").is_match(s) {
            let nom = re!(r"(?i)\bau capital\b|,|\s-\s").split(s).next().unwrap_or("").trim();
            if longueur(nom) >= 3 {
                return joli(nom);
            }
        }
    }
    haut.iter().find(|s| {
        let n = sans_accents(s);
        compte(re!(r"[a-z]"), &n) >= 3 && !re!(r"^(?:facture|ticket|recu|invoice|bon de|duplicata|page|date|commande|client|merci|bienvenue|original|copie)\b").is_match(&n)
            && trouver_dates(s).is_empty() && montants(s).is_empty() && code_postal(s).is_none() && longueur(s) <= 50
    }).map_or(String::new(), |s| joli(s))
}

/// Grand magasin le plus probable. Le haut du document compte triple : c'est là que se trouve l'en-tête du vendeur.
pub fn reconnaitre(n: &str) -> Option<usize> {
    static MOTIFS: LazyLock<Vec<Vec<Regex>>> = LazyLock::new(|| MAGASINS.iter().map(|m| m.1.iter().map(|x| Regex::new(x).unwrap()).collect()).collect());
    let entete = debut(n, 700);
    let (mut meilleur, mut score_max, mut place_max) = (None, 0, 0);
    for (rang, motifs) in MOTIFS.iter().enumerate() {
        let (mut score, mut place) = (0, n.len());
        for m in motifs {
            let Some(premier) = m.find(n) else { continue };
            place = place.min(premier.start());
            score += m.find_iter(n).take(3).count() + 3 * m.find_iter(entete).take(2).count();
        }
        if score > score_max || (score == score_max && score > 0 && place < place_max) {
            (meilleur, score_max, place_max) = (Some(rang), score, place);
        }
    }
    meilleur
}

/// Lit tous les champs d'une facture. Les champs non trouvés restent vides.
pub fn extraire(texte: &str, aujourd_hui: NaiveDate) -> Extraction {
    let propre = normaliser(texte);
    let mut r = Extraction { texte: propre.clone(), ..Default::default() };
    let lignes: Vec<&str> = lignes(&propre).into_iter().filter(|l| !l.trim().is_empty()).collect();
    if lignes.is_empty() {
        return r;
    }
    let (normalise, n) = (sans_accents(&propre), lignes.iter().map(|l| sans_accents(l)).collect::<Vec<_>>());
    let connu = reconnaitre(&normalise).map(|i| MAGASINS[i]);
    r.magasin = connu.map_or_else(|| nom_inconnu(&lignes), |m| m.0.into());
    r.magasin_connu = connu.is_some();
    r.date = date(&lignes, &n, aujourd_hui);
    r.numero_facture = numero(&propre, &FACTURE);
    r.numero_commande = numero(&propre, &COMMANDE);
    r.total = total(&lignes, &n);
    r.tva = tva(&lignes, &n, r.total);
    r.lignes = articles(&lignes, r.total);
    r.moyen_paiement = paiement(&lignes);
    r.carte = carte(&n);
    if !r.carte.is_empty() && r.moyen_paiement.is_empty() {
        r.moyen_paiement = "Carte bancaire".into();
    }
    r.numero_suivi = detecter_dans_texte(&propre);
    r.telephone = telephone(&lignes, &n);
    r.email = email(&propre, &r.magasin);
    r.site = connu.map_or_else(|| site(&propre, &r.email), |m| m.2.into());
    r.adresse = adresse(&lignes, &n, &r.magasin);
    r.en_ligne = if re!(r"ticket de caisse|caisse n|caissier|hote de caisse|hotesse|a bientot dans|rendu monnaie|especes").is_match(&normalise) {
        false
    } else {
        // Un numéro de commande ou de suivi indique presque toujours un achat à distance.
        connu.is_some_and(|m| m.3) || !r.numero_suivi.is_empty() || !r.numero_commande.is_empty()
            || re!(r"livraison|expedi|colis|suivi|commande n|commande passee|transporteur|adresse de facturation|order").is_match(&normalise)
    };
    r
}

/// Frais de livraison lus sur la facture (sert à expliquer l'écart entre les lignes et le total).
pub fn frais_de_port(texte: &str) -> Option<f64> {
    lignes(&normaliser(texte)).into_iter().filter(|l| re!(r"\b(?:livraison|frais de port|frais d'envoi|frais d'expedition|expedition|shipping)\b").is_match(&sans_accents(l)))
        .find_map(|l| valeurs(l).into_iter().rfind(|v| *v > 0.0))
}
pub fn annee_plausible(d: NaiveDate, aujourd_hui: NaiveDate) -> bool {
    d.year() >= 2000 && d <= aujourd_hui + Duration::days(3)
}
