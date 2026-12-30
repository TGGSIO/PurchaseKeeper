//! Découpage d'un fichier : combien de factures (et d'avoirs) il contient, et quels articles.
//!
//! 1. Un nouveau document commence à chaque NOUVEAU numéro de facture ou d'avoir ; la coupure remonte jusqu'au début de la
//!    page, ou juste après la fin du document précédent sur la même page.
//! 2. Chaque document est lu par l'extraction habituelle ; on y ajoute sa nature, port, remise, dates.
//! 3. Ce qui manque à un document mais figure dans un autre du même fichier est repris de celui-ci.
//! 4. Contrôle : articles + port − remise = total du document, au centime.

use super::extraction::{extraire, frais_de_port, motifs, normaliser, numero, valeurs, Extraction, FACTURE};
use super::resume_commande;
use crate::outils::*;
use crate::{re, ref_, tr};
use chrono::{Duration, NaiveDate};
use fancy_regex::Regex as RegexF;
use regex::Regex;
use serde::{Deserialize, Serialize};
use std::sync::LazyLock;

pub const SEPARATEUR: char = '\u{c}';
const TOLERANCE: f64 = 0.005; // le total doit tomber juste au centime

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(default)]
pub struct Article {
    pub nom: String,
    pub quantite: i64,
    /// prix total de la ligne, tel qu'écrit sur la facture
    pub prix: Option<f64>,
    pub date_achat: Option<String>,
    pub date_reception: Option<String>,
    pub reception_a_confirmer: bool,
    pub categorie_id: Option<i64>,
    /// nom illisible sur la capture : laissé vide, à saisir
    pub illisible: bool,
    /// catégorie proposée (règles ou IA locale), à valider
    pub categorie_suggeree: String,
}
impl Default for Article {
    fn default() -> Self {
        Self { nom: String::new(), quantite: 1, prix: None, date_achat: None, date_reception: None, reception_a_confirmer: false, categorie_id: None, illisible: false, categorie_suggeree: String::new() }
    }
}
impl Article {
    pub fn new(nom: impl Into<String>, quantite: i64, prix: Option<f64>) -> Self {
        Self { nom: nom.into(), quantite, prix, ..Default::default() }
    }
    pub fn prix_unitaire(&self) -> Option<f64> {
        self.prix.map(|p| arrondi(p / self.quantite.max(1) as f64, 2))
    }
}

/// Montant mal lu puis corrigé automatiquement, « à confirmer ».
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Correction {
    pub champ: String,
    pub lu: Option<f64>,
    pub retenu: f64,
    pub origine: String,
}

/// Une facture ou un avoir trouvé dans le fichier.
#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(default)]
pub struct Document {
    /// « facture », « avoir » ou « justificatif » (résumé de commande)
    pub nature: String,
    /// numéros de page, à partir de 1
    pub pages: Vec<usize>,
    pub texte: String,
    pub extraction: Extraction,
    pub articles: Vec<Article>,
    pub port: Option<f64>,
    pub remise: Option<f64>,
    pub date_commande: Option<NaiveDate>,
    pub date_livraison: Option<NaiveDate>,
    /// « règles » ou « IA » (corrigé par l'IA locale)
    pub origine: String,
    /// résumé de commande : « Sous-total » écrit
    pub sous_total: Option<f64>,
    pub corrections: Vec<Correction>,
    /// plusieurs corrections possibles : aucune n'est appliquée
    pub possibles: Vec<Vec<(String, f64)>>,
    /// textes relus en plus grand (contrôle des chiffres)
    pub relectures: Vec<String>,
    /// (montant, comment il a été retrouvé)
    pub confirmations: Vec<(String, String)>,
}
impl Document {
    pub fn new(nature: &str, pages: Vec<usize>, texte: &str, extraction: Extraction) -> Self {
        Self { nature: nature.into(), pages, texte: texte.into(), extraction, origine: "règles".into(), ..Default::default() }
    }
    pub fn avoir(&self) -> bool {
        self.nature == "avoir"
    }
    pub fn justificatif(&self) -> bool {
        self.nature == "justificatif"
    }
    pub fn note_corrections(&self) -> String {
        resume_commande::note_corrections(&self.corrections)
    }
    pub fn numero(&self) -> &str {
        &self.extraction.numero_facture
    }
    pub fn total(&self) -> Option<f64> {
        self.extraction.total
    }
    pub fn somme(&self) -> f64 {
        arrondi(self.articles.iter().map(|a| a.prix.unwrap_or(0.0)).sum::<f64>(), 2) + 0.0
    }
    /// Ce que les lignes donnent : articles + port − remise.
    pub fn attendu(&self) -> f64 {
        arrondi(self.somme() + self.port.unwrap_or(0.0) - self.remise.unwrap_or(0.0), 2)
    }
    pub fn ecart(&self) -> Option<f64> {
        self.total().map(|t| arrondi(t - self.attendu(), 2))
    }
    pub fn coherent(&self) -> bool {
        !self.articles.is_empty() && self.articles.iter().all(|a| a.prix.is_some()) && self.ecart().is_some_and(|e| e.abs() <= TOLERANCE)
    }
    pub fn libelle(&self) -> String {
        let (premiere, derniere) = (self.pages.first().copied().unwrap_or(1), self.pages.last().copied().unwrap_or(1));
        let sans = |n: &str| if n.is_empty() { tr!("(sans numéro)") } else { n.to_string() };
        if self.justificatif() {
            let p = if self.pages.len() == 1 { tr!("capture") } else { tr!("{0} captures", self.pages.len()) };
            return tr!("Justificatif d'achat (pas une facture TVA) · commande {0} · {1}", sans(&self.extraction.numero_commande), p);
        }
        let p = if self.pages.len() == 1 { tr!("page {0}", premiere) } else { tr!("pages {0} à {1}", premiere, derniere) };
        format!("{} {} · {p}", if self.avoir() { tr!("Avoir") } else { tr!("Facture") }, sans(self.numero()))
    }
    /// « 3 articles 120,00 € + port 4,99 € − remise 10,00 € = 114,99 € » et le verdict.
    pub fn explication_total(&self) -> String {
        let mut t = format!("{} {}", pluriel(self.articles.len() as i64, "article"), euro(self.somme()));
        if let [a] = &self.articles[..] {
            if a.quantite > 1 && a.prix.is_some() {
                t += &format!(" ({} × {})", a.quantite, euro(a.prix_unitaire()));
            }
        }
        if let Some(p) = self.port.filter(|p| *p != 0.0) {
            t += &tr!(" + port {0}", euro(p));
        }
        if let Some(r) = self.remise.filter(|r| *r != 0.0) {
            t += &format!(" − {} {}", if self.justificatif() { tr!("rabais") } else { tr!("remise") }, euro(r));
        }
        t += &format!(" = {}", euro(self.attendu()));
        let quoi = if self.justificatif() { tr!("total payé") } else { tr!("total de la facture") };
        match self.total() {
            None => t + &tr!(" ; {0} introuvable", quoi),
            Some(x) if self.coherent() => t + &format!(" = {quoi} {} ✓", euro(x)),
            Some(x) => t + &tr!(", mais le {0} est {1} (écart {2})", quoi, euro(x), euro(self.ecart())),
        }
    }
}

#[derive(Clone, Debug, Default)]
pub struct Analyse {
    pub documents: Vec<Document>,
    pub texte: String,
}
impl Analyse {
    /// Plus d'une facture, ou un avoir : l'écran de découpage remplace l'écran de vérification simple.
    pub fn multiple(&self) -> bool {
        self.documents.len() > 1 || self.documents.iter().any(|d| d.nature != "facture")
    }
    pub fn resume(&self) -> String {
        let nb = |n: &str| self.documents.iter().filter(|d| d.nature == n).count() as i64;
        let mut m = vec![];
        if nb("facture") > 0 {
            m.push(pluriel(nb("facture"), "facture"));
        }
        if nb("justificatif") > 0 {
            m.push(pluriel_m(nb("justificatif"), "justificatif d'achat", "justificatifs d'achat"));
        }
        if nb("avoir") > 0 {
            m.push(pluriel(nb("avoir"), "avoir"));
        }
        m.push(pluriel(self.documents.iter().filter(|d| !d.avoir()).map(|d| d.articles.len()).sum::<usize>() as i64, "article"));
        let commandes: std::collections::HashSet<&str> = self.documents.iter().map(|d| d.extraction.numero_commande.as_str()).filter(|n| !n.is_empty()).collect();
        if !commandes.is_empty() {
            m.push(pluriel(commandes.len() as i64, "commande"));
        }
        m.join(", ")
    }
}

// ── Pages et lignes ──

type LignePage = (usize, String);
fn lignes_par_page(texte: &str) -> Vec<LignePage> {
    texte.split(SEPARATEUR).enumerate().flat_map(|(p, page)| lignes(&normaliser(page)).into_iter().filter(|l| !l.trim().is_empty()).map(|l| (p + 1, l.to_string())).collect::<Vec<_>>()).collect()
}
static AVOIR: LazyLock<Vec<RegexF>> = LazyLock::new(|| motifs(&[
    r"(?:facture d'avoir|avoir|note de cr[ée]dit|credit note)\s*(?:n\s?[°ºo*']\.?|no\.?|num[ée]ro|number|#)\s*[:#]?\s*{NUM}",
    r"^\W*(?:facture d'avoir|avoir|note de cr[ée]dit|credit note)\s*[:#]?\s*{NUM}",
]));
fn mots_avoir(n: &str) -> bool {
    re!(r"\b(?:facture d'avoir|avoir n|avoir\s*:|note de credit|credit note|^\W*avoir\b)").is_match(n)
}
/// Numéro de facture ou d'avoir porté par une ligne.
fn numero_document(ligne: &str) -> Option<String> {
    let mut n = if mots_avoir(&sans_accents(ligne)) { numero(ligne, &AVOIR) } else { String::new() };
    if n.is_empty() {
        n = numero(ligne, &FACTURE);
    }
    (!n.is_empty()).then(|| n.to_uppercase())
}
/// Rangs des lignes où commence un nouveau document.
fn debuts(l: &[LignePage]) -> Vec<usize> {
    let (mut debuts, mut vus): (Vec<usize>, Vec<String>) = (vec![0], vec![]);
    for (i, (_, ligne)) in l.iter().enumerate() {
        let Some(n) = numero_document(ligne) else { continue };
        if vus.contains(&n) {
            continue; // même facture (en-tête répété, rappel du numéro)
        }
        if !vus.is_empty() {
            debuts.push(remonter(l, i, *debuts.last().unwrap()));
        }
        vus.push(n);
    }
    debuts.sort_unstable();
    debuts.dedup();
    debuts
}
/// Début réel du document dont l'en-tête est à la ligne i : début de sa page, ou juste après la fin du précédent.
fn remonter(l: &[LignePage], i: usize, precedent: usize) -> usize {
    let mut j = i;
    while j > precedent + 1 && l[j - 1].0 == l[i].0 {
        if re!(r"^\W*(?:total|net a payer|montant (?:total|paye|rembourse|de l'avoir)|mode de paiement|moyen de paiement|paiement|reglement|paye |merci|page \d)").is_match(&sans_accents(&l[j - 1].1)) {
            return j;
        }
        j -= 1;
    }
    // j vaut 0 seulement si i vaut 0 : la ligne « d'avant » est alors la dernière du fichier
    let avant = if j == 0 { l.len() - 1 } else { j - 1 };
    if l[avant].0 != l[i].0 { j } else { i }
}

// ── Montants complémentaires ──

/// Remises lues sur le document (montant positif), ou rien.
pub fn remise(texte: &str) -> Option<f64> {
    let mut somme = 0.0;
    for ligne in lignes(&normaliser(texte)) {
        let n = sans_accents(ligne);
        if !re!(r"\b(?:remise|reduction|rabais|code promo|promotion|bon de reduction|coupon|discount)\b").is_match(&n) || re!(r"\bdont\b|sans remise").is_match(&n) {
            continue;
        }
        let Some(v) = valeurs(ligne).into_iter().rfind(|v| *v != 0.0).map(f64::abs) else { continue };
        if re!(r"total (?:des )?remises?|remises? totales?").is_match(&n) {
            return Some(arrondi(v, 2));
        }
        somme += v;
    }
    Some(arrondi(somme, 2)).filter(|x| *x != 0.0)
}
fn date_apres(lignes: &[&str], motif: &Regex, aujourd_hui: NaiveDate) -> Option<NaiveDate> {
    let limite = aujourd_hui + Duration::days(3);
    lignes.iter().enumerate().find_map(|(i, l)| {
        let n = sans_accents(l);
        let ou = rang(&n, motif.find(&n)?.start());
        trouver_dates(l).into_iter().find(|(p, d)| rang(l, *p) >= ou && *d <= limite)
            .or_else(|| trouver_dates(lignes.get(i + 1)?).into_iter().find(|d| d.1 <= limite)).map(|d| d.1)
    })
}

// ── Assemblage ──

fn document(l: &[LignePage], aujourd_hui: NaiveDate) -> Document {
    let simples: Vec<&str> = l.iter().map(|x| x.1.as_str()).collect();
    let texte = simples.join("\n");
    let haut = sans_accents(&simples[..simples.len().min(8)].join("\n"));
    let avoir = mots_avoir(&haut) || re!(r"(?m)^\W*avoir\b").is_match(&haut);
    // Avoir : les montants sont souvent écrits en négatif ; on les lit en positif.
    let mut lu = if avoir { extraire(&ref_!(r"(?<![\w\-])-\s?(?=\d)").replace_all(&texte, ""), aujourd_hui) } else { extraire(&texte, aujourd_hui) };
    if avoir {
        let n = numero(&texte, &AVOIR);
        if !n.is_empty() {
            lu.numero_facture = n;
        }
    }
    let mut pages: Vec<usize> = l.iter().map(|x| x.0).collect();
    pages.dedup();
    let articles = lu.lignes.iter().map(|a| Article::new(a.nom.as_str(), a.quantite.max(1), a.prix)).collect();
    let mut d = Document::new(if avoir { "avoir" } else { "facture" }, pages, &texte, lu);
    d.articles = articles;
    d.port = frais_de_port(&texte);
    d.remise = remise(&texte);
    d.date_commande = date_apres(&simples, re!(r"date de (?:la )?commande|commande(?: passee)? le|command[ée]e? le|commande du|order date|date d'achat"), aujourd_hui);
    d.date_livraison = date_apres(&simples, re!(r"date de (?:la )?livraison|livr[ée]e? le|livraison le|delivered|date d'expedition|expedi[ée]e? le|date de l'envoi|envoye le"), aujourd_hui);
    d
}
/// Achat = date de commande (sinon de la facture) ; réception = date de livraison écrite (sinon celle de la facture, « à
/// confirmer » pour un achat à distance).
fn dater(d: &mut Document) {
    let (achat, reception) = (d.date_commande.or(d.extraction.date), d.date_livraison.or(d.extraction.date));
    let a_confirmer = d.extraction.en_ligne && d.date_livraison.is_none() && reception.is_some();
    for a in &mut d.articles {
        (a.date_achat, a.date_reception, a.reception_a_confirmer) = (achat.map(iso), reception.map(iso), a_confirmer);
    }
}
/// Sépare les factures et avoirs d'un texte lu, et les articles de chacun.
pub fn decouper(texte: &str, aujourd_hui: NaiveDate) -> Analyse {
    if resume_commande::est_resume(texte) {
        // Une capture par page : chaque information est prise là où elle se trouve (articles comptés une fois).
        let resumes: Vec<_> = texte.split(SEPARATEUR).filter(|p| !p.trim().is_empty()).map(|p| resume_commande::lire(p, aujourd_hui)).collect();
        let mut d = resume_commande::vers_document(&resume_commande::fusionner(&resumes));
        resume_commande::reconcilier(&mut d, &[]);
        return Analyse { documents: vec![d], texte: texte.into() };
    }
    let l = lignes_par_page(texte);
    let mut a = Analyse { documents: vec![], texte: texte.into() };
    if l.is_empty() {
        return a;
    }
    let mut bornes = debuts(&l);
    bornes.push(l.len());
    a.documents = bornes.windows(2).filter(|b| b[1] > b[0]).map(|b| document(&l[b[0]..b[1]], aujourd_hui)).collect();
    completer(&mut a.documents);
    a.documents.iter_mut().for_each(dater);
    a
}
/// Un document à qui il manque le magasin ou le numéro de commande les reprend d'un autre du même fichier.
fn completer(docs: &mut [Document]) {
    let reference = docs.iter().find(|d| d.extraction.magasin_connu).or_else(|| docs.iter().find(|d| !d.extraction.magasin.is_empty())).map(|d| d.extraction.clone());
    let commandes: std::collections::HashSet<String> = docs.iter().map(|d| d.extraction.numero_commande.clone()).filter(|n| !n.is_empty()).collect();
    let unique = if commandes.len() == 1 { commandes.into_iter().next().unwrap() } else { String::new() };
    for d in docs {
        let e = &mut d.extraction;
        if let Some(r) = &reference {
            if e.magasin.is_empty() || (!e.magasin_connu && r.magasin_connu) {
                let r = r.clone();
                (e.magasin, e.magasin_connu, e.adresse, e.telephone, e.email, e.site, e.en_ligne) = (r.magasin, r.magasin_connu, r.adresse, r.telephone, r.email, r.site, r.en_ligne);
            }
            if e.moyen_paiement.is_empty() {
                e.moyen_paiement = r.moyen_paiement.clone();
            }
        }
        if e.numero_commande.is_empty() {
            e.numero_commande = unique.clone();
        }
    }
}

// ── Opérations du tableau de validation ──

/// Deux lignes n'en font qu'une : même article compté deux fois, ou désignation coupée en deux.
pub fn fusionner(a: &Article, b: &Article) -> Article {
    let meme = proches(&a.nom, &b.nom, 0.82);
    Article {
        nom: if meme { a.nom.clone() } else { format!("{} {}", a.nom, b.nom).trim().into() },
        quantite: if meme { a.quantite + b.quantite } else { a.quantite.max(b.quantite) },
        prix: (a.prix.is_some() || b.prix.is_some()).then(|| arrondi(a.prix.unwrap_or(0.0) + b.prix.unwrap_or(0.0), 2)),
        categorie_id: a.categorie_id.filter(|x| *x != 0).or(b.categorie_id),
        date_achat: a.date_achat.clone(), date_reception: a.date_reception.clone(), reception_a_confirmer: a.reception_a_confirmer, ..Default::default()
    }
}
pub const SEPARATION_MAX: i64 = 200; // au-delà, c'est une faute de frappe dans la quantité
/// Une ligne de quantité N devient N lignes de quantité 1 au prix unitaire (la dernière absorbe les centimes).
pub fn separer(a: &Article) -> Vec<Article> {
    if !(2..=SEPARATION_MAX).contains(&a.quantite) {
        return vec![a.clone()];
    }
    let u = a.prix_unitaire();
    (0..a.quantite).map(|n| Article {
        quantite: 1,
        prix: if n == a.quantite - 1 { a.prix.zip(u).map(|(p, u)| arrondi(p - u * (a.quantite - 1) as f64, 2)) } else { u },
        illisible: false, categorie_suggeree: String::new(), ..a.clone()
    }).collect()
}
/// Part du port (+) et de la remise (−) de chaque article, au prorata de son prix. La somme des parts est exactement port −
/// remise (la dernière ligne absorbe les centimes).
pub fn repartir(articles: &[Article], port: Option<f64>, remise: Option<f64>) -> Vec<f64> {
    let montant = arrondi(port.unwrap_or(0.0) - remise.unwrap_or(0.0), 2);
    let somme: f64 = articles.iter().map(|a| a.prix.unwrap_or(0.0)).sum();
    if articles.is_empty() || montant == 0.0 || somme <= 0.0 {
        return vec![0.0; articles.len()];
    }
    let mut parts: Vec<f64> = articles[..articles.len() - 1].iter().map(|a| arrondi(montant * a.prix.unwrap_or(0.0) / somme, 2)).collect();
    parts.push(arrondi(montant - parts.iter().sum::<f64>(), 2));
    parts
}

// ── Doublons ──

fn proches(a: &str, b: &str, seuil: f64) -> bool {
    ressemblance(&mots_simples(a), &mots_simples(b)) >= seuil
}
/// Empreinte du CONTENU (magasin, nature, date, total, articles) : la même facture renvoyée dans un autre fichier a la même
/// signature ; le même achat refait un autre jour, non.
pub fn signature(d: &Document) -> String {
    use sha1::Digest;
    let mut articles: Vec<String> = d.articles.iter().map(|a| format!("{}:{:.2}:{}", debut(&mots_simples(&a.nom), 40), a.prix.unwrap_or(0.0), a.quantite)).collect();
    articles.sort();
    let mut base = vec![debut(&mots_simples(&d.extraction.magasin), 20).to_string(), d.nature.clone(), d.extraction.date.map_or(String::new(), iso), format!("{:.2}", d.total().unwrap_or(0.0))];
    base.extend(articles);
    crate::securite::hexa(&sha1::Sha1::digest(base.join("|").as_bytes()))
}
/// Candidat dont le nom ressemble le plus à `nom` (article remboursé par un avoir), ou rien.
pub fn correspondance(nom: &str, candidats: &[(i64, String)]) -> Option<i64> {
    let cible = mots_simples(nom);
    let (mut meilleur, mut score) = (None, 0.0);
    for (ident, autre) in candidats {
        let mots = mots_simples(autre);
        let mut r = ressemblance(&cible, &mots);
        let a: std::collections::HashSet<&str> = cible.split_whitespace().collect();
        if a.intersection(&mots.split_whitespace().collect()).count() >= 2 {
            r = r.max(0.7);
        }
        if r > score {
            (meilleur, score) = (Some(*ident), r);
        }
    }
    meilleur.filter(|_| score >= 0.6)
}
