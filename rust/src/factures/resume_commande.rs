//! Résumés de commande des marketplaces (AliExpress, Temu…) : capture d'écran ou PDF, sans vraie facture.
//!
//! Ce n'est pas une facture TVA mais un JUSTIFICATIF D'ACHAT. Une commande est souvent répartie sur plusieurs captures :
//! elles sont regroupées grâce au numéro de commande, et leurs informations fusionnées.
//!
//! Montants mal lus : quand sous-total − rabais + port ≠ total, `reconcilier` essaie dans l'ordre les relectures (zone
//! agrandie, puis IA), les chiffres souvent confondus, puis le rabais déduit. Une valeur corrigée ainsi est « à
//! confirmer » ; rien n'est inventé quand plusieurs corrections sont possibles.

use super::decoupage::{Article, Correction, Document};
use super::extraction::{self, frais_de_port, montants as lire_montants, normaliser, valeurs, Extraction};
use crate::i18n::minuscules;
use crate::outils::*;
use crate::{re, ref_, tr};
use chrono::{Duration, NaiveDate};
use fancy_regex::Regex as RegexF;
use regex::Regex;
use std::collections::HashSet;

const SITES: [(&str, &str); 5] = [("AliExpress", "fr.aliexpress.com"), ("Temu", "www.temu.com"), ("Shein", "fr.shein.com"), ("Wish", "www.wish.com"), ("Joom", "www.joom.com")];
fn site_de(marketplace: &str) -> &'static str {
    SITES.iter().find(|s| s.0 == marketplace).map_or("", |s| s.1)
}

#[derive(Clone, Debug, PartialEq)]
pub struct ArticleResume {
    pub nom: String,
    pub quantite: i64,
    pub prix_unitaire: Option<f64>,
    pub illisible: bool,
}
impl ArticleResume {
    pub fn prix(&self) -> Option<f64> {
        self.prix_unitaire.map(|p| arrondi(p * self.quantite as f64, 2))
    }
}

#[derive(Clone, Debug, Default, PartialEq)]
pub struct Resume {
    pub marketplace: String,
    pub numero: String,
    pub date_commande: Option<NaiveDate>,
    pub date_livraison: Option<NaiveDate>,
    pub vendeur: String,
    pub articles: Vec<ArticleResume>,
    pub sous_total: Option<f64>,
    pub rabais: Option<f64>,
    pub port: Option<f64>,
    pub total: Option<f64>,
    pub paiement: String,
    pub texte: String,
}
impl Resume {
    pub fn coherent(&self) -> bool {
        let Some(prix) = self.articles.iter().map(ArticleResume::prix).collect::<Option<Vec<_>>>() else { return false };
        !prix.is_empty() && self.total.is_some_and(|t| (prix.iter().sum::<f64>() + self.port.unwrap_or(0.0) - self.rabais.unwrap_or(0.0) - t).abs() <= 0.05)
    }
}

fn marqueurs() -> &'static Regex {
    re!(concat!(r"r[ée]sum[ée] de (?:la )?commande|d[ée]tails? de (?:la )?commande|informations? (?:de|sur) (?:la )?commande|commande pass[ée]e le|",
        r"n[°o] de commande|order summary|order details|total pay[ée]|sous-total|id de (?:la )?commande|temps de (?:la )?commande"))
}
/// Résumé de commande de marketplace, et pas une facture : mots d'un récapitulatif, aucune mention « facture ».
pub fn est_resume(texte: &str) -> bool {
    let n = sans_accents(texte);
    if re!(r"\bfacture\b|\binvoice\b|\bavoir\b").is_match(&n) {
        return false;
    }
    let marques = marqueurs().find_iter(&n).map(|m| m.as_str()).collect::<HashSet<_>>().len();
    marques >= 2 || (marques >= 1 && re!(r"aliexpress|temu|shein|\bwish\b|\bjoom\b").is_match(&n))
}
/// AliExpress, Temu… : nommée sur la capture, ou reconnue au format du numéro de commande.
pub fn marketplace(texte: &str, numero: &str) -> String {
    let n = sans_accents(texte);
    match SITES.iter().find(|s| n.contains(&s.0.to_lowercase())) {
        Some(s) => s.0.into(),
        None if re!(r"^(?:30|80|81|82|83|84)\d{13,15}$").is_match(numero) => "AliExpress".into(),
        None => String::new(),
    }
}
/// Montant (en positif) de la première ligne où apparaît le mot-clé ; « Gratuit » vaut 0.
fn valeur_apres(lignes: &[&str], motif: &RegexF) -> Option<f64> {
    lignes.iter().enumerate().find_map(|(i, l)| {
        let n = sans_accents(l);
        if !motif.is_match(&n).unwrap_or(false) {
            return None;
        }
        let v = valeurs(l);
        if v.is_empty() && re!(r"gratuit|offert|free").is_match(&n) {
            return Some(0.0);
        }
        let v = v.last().copied().or_else(|| valeurs(lignes.get(i + 1).filter(|s| !re!(r"[a-z]{4,}").is_match(&sans_accents(s)))?).last().copied());
        v.map(|x| arrondi(x.abs(), 2))
    })
}
fn date(lignes: &[&str], motif: &Regex, aujourd_hui: NaiveDate) -> Option<NaiveDate> {
    lignes.iter().enumerate().filter(|(_, l)| motif.is_match(&sans_accents(l))).find_map(|(i, l)| {
        trouver_dates(l).into_iter().map(|d| d.1).find(|d| *d <= aujourd_hui + Duration::days(3)).or_else(|| trouver_dates(lignes.get(i + 1)?).first().map(|d| d.1))
    })
}
fn hors_article(n: &str) -> bool {
    re!(r"sous-total|total|rabais|remise|reduction|coupon|code promo|economi|frais|livraison|expedition|paiement|pay[ée]|commande|taxe|tva").is_match(n)
}
fn motifs_vendeur() -> [&'static Regex; 3] {
    [re!(r"(?i)^[^\w\p{No}]*(?:vendeur|boutique|magasin|store|vendu par|sold by)\s*:\s*(?P<nom>.{3,60}?)\s*[>›]?\s*$"), re!(r"(?i)^[^\w\p{No}]*(?P<nom>.{3,60}?)\s*[>›]\s*$"),
        re!(r"(?i)^[^\w\p{No}]*(?P<nom>(?:boutique|magasin)\s.{3,55}|.{3,55}\s(?:store|shop|official store|boutique))\s*$")]
}

/// « Nom de l'article » (une à trois lignes, variantes ignorées) puis « 68,39 € x1 », ou tout sur une ligne.
fn articles(lignes: &[&str]) -> Vec<ArticleResume> {
    let prix_qte = re!(r"^(?P<avant>.*?)(?:€\s*)?(?P<prix>\d{1,5}(?:[ .]\d{3})*[,.]\d{2})\s*€?\s*[xX×]\s*(?P<qte>\d{1,3})\s*$");
    let qte_prix = re!(r"^(?P<avant>.*?)[xX×]\s*(?P<qte>\d{1,3})\s+(?:€\s*)?(?P<prix>\d{1,5}(?:[ .]\d{3})*[,.]\d{2})\s*€?\s*$");
    lignes.iter().enumerate().filter_map(|(i, l)| {
        let l = l.trim();
        let m = prix_qte.captures(l).or_else(|| qte_prix.captures(l))?;
        let prix = chiffres_latins(&ref_!(r"[ .](?=\d{3})").replace_all(&m["prix"], "")).replace(',', ".").parse().ok()?;
        let mut nom = m["avant"].trim_matches(|c| " -:·|".contains(c)).to_string();
        // Devant le prix, seulement quelques lettres (bruit de la photo de l'article) : le nom est au-dessus.
        if compte(re!(r"[A-Za-zÀ-ÿ]"), &nom) < 8 || !re!(r"[A-Za-zÀ-ÿ]{4}").is_match(&nom) {
            let mut morceaux: Vec<&str> = vec![];
            for j in (i.saturating_sub(5)..i).rev() {
                let dessus = lignes[j].trim();
                let n = sans_accents(dessus);
                if re!(r"(?i)^\W*(?:couleur|taille|coloris|modele|style|quantite|specification|type|version|option|color|size)\s*:").is_match(&n) {
                    continue;
                }
                // Titres de rubrique : jamais le nom d'un article.
                let titre = re!(r"^\W*(?:d[ée]tails? (?:de l'|des |du )?(?:articles?|produits?|commande)|articles?|produits?|item details?|items?)\s*:?\s*$");
                if dessus.is_empty() || !lire_montants(dessus).is_empty() || hors_article(&n) || motifs_vendeur().iter().any(|v| v.is_match(dessus))
                    || marqueurs().is_match(&n) || titre.is_match(&n) || morceaux.len() >= 3 {
                    break;
                }
                morceaux.insert(0, dessus);
            }
            // La 1re ligne est le nom ; les suivantes (variante, en gris) ne sont gardées que si elles sont nettes.
            nom = morceaux.iter().enumerate().filter(|(k, l)| *k == 0 || ligne_propre(l)).map(|x| *x.1).collect::<Vec<_>>().join(" ");
        }
        // « 37,07€ x2 » est bien un article, même si son nom est illisible : gardé, nom vide (à saisir).
        let propre = nettoyer_nom(&nom);
        Some(ArticleResume { illisible: propre.is_empty(), nom: debut(&propre, 300).into(), quantite: entier(&m["qte"])?, prix_unitaire: Some(prix) })
    }).collect()
}

// ── Noms des articles : lettres parasites venues de la photo du produit ──

/// Retire les morceaux parasites (« _ -<<S », « ÿ@ », lettres isolées, petits mots collés devant le nom) ; rien si ce qui
/// reste n'est pas lisible : mieux vaut un champ vide à compléter qu'un nom faux.
pub fn nettoyer_nom(nom: &str) -> String {
    let nom = re!(r"\s+,").replace_all(nom, ",");
    let mut mots: Vec<&str> = nom.split_whitespace().map(|m| m.trim_matches(['\'', '"'])).filter(|m| {
        matches!(*m, "-" | "–" | "/" | "+" | "&") // ponctuation entre deux mots : gardée
            || (re!(r"[A-Za-zÀ-ÿ0-9]").is_match(m) && !re!(r"[<>@«»“”‘’;|_~^=*#{}\[\]\\¤§°¨`©®]").is_match(m)
                && (longueur(m) != 1 || re!(r"^[A-Z0-9&+à]$").is_match(m))) // caractère isolé (« Î », « v »)
    }).collect();
    // « vos VEVOR… », « sos ve re Big Save… » : bruit en tête
    let bruit = mots.iter().take_while(|m| re!(r"^[a-zà-ÿ]{1,3},?$").is_match(m)).count();
    if bruit > 0 && bruit < mots.len() && re!(r"^[A-ZÀ-Ý0-9]").is_match(mots[bruit]) {
        mots.drain(..bruit);
    }
    let texte = mots.join(" ").trim_matches(|c| " -,.".contains(c)).to_string();
    let lisibles = mots.iter().filter(|m| compte(re!(r"[A-Za-zÀ-ÿ]"), m) >= 3).count();
    if lisibles >= 2 || (lisibles == 1 && longueur(&texte) >= 6) { texte } else { String::new() }
}
/// Variante (ligne grise sous le nom) lue nettement : chaque mot ressemble à un mot ou à une référence.
fn ligne_propre(ligne: &str) -> bool {
    let l = re!(r"\s+,").replace_all(ligne, ",");
    let mut mots = l.split_whitespace().peekable();
    mots.peek().is_some() && mots.all(|m| re!(r"^[A-Za-z0-9(][A-Za-z0-9À-ÿ,.+\-/()&%':]*$").is_match(m) && !(longueur(m) <= 2 && re!(r"[À-ÿ]").is_match(m)))
}
fn non_vides(texte: &str) -> Vec<&str> {
    lignes(texte).into_iter().filter(|l| !l.trim().is_empty()).collect()
}
/// Noms des articles et vendeur relus sans la photo du produit ni le logo de la boutique : ils remplacent ceux de la
/// lecture complète.
pub fn appliquer_relecture(d: &mut Document, texte: &str) {
    let lignes = non_vides(texte);
    if lignes.is_empty() {
        return;
    }
    remplacer_noms(d, &articles(&lignes));
    let v = vendeur(&lignes);
    if !v.is_empty() {
        let e = &mut d.extraction;
        let suffixe = re!(r"\(([^()]+)\)$").captures(&e.magasin).map(|m| m[1].to_string()).filter(|m| !site_de(m).is_empty())
            .unwrap_or_else(|| SITES.iter().find(|s| s.1 == e.site).map_or(String::new(), |s| s.0.into()));
        e.magasin = if suffixe.is_empty() { v } else { format!("{v} ({suffixe})") };
        e.magasin_connu = true;
    }
}
fn remplacer_noms(d: &mut Document, relus: &[ArticleResume]) {
    let seul = relus.len() == 1 && d.articles.len() == 1;
    for a in &mut d.articles {
        let relu = relus.iter().find(|r| r.quantite == a.quantite && r.prix().zip(a.prix).is_some_and(|(x, y)| (x - y).abs() < 0.005)).or(relus.first().filter(|_| seul));
        if let Some(r) = relu.filter(|r| !r.nom.is_empty()) {
            (a.nom, a.illisible) = (r.nom.clone(), false);
        }
    }
}
fn vendeur(lignes: &[&str]) -> String {
    for motif in motifs_vendeur() {
        for l in lignes {
            let Some(m) = motif.captures(l.trim()) else { continue };
            let nom = m["nom"].trim_matches(|c| " -:·|".contains(c));
            let n = sans_accents(nom);
            if compte(re!(r"[a-z]"), &n) >= 3 && !hors_article(&n) && !marqueurs().is_match(&n) && !re!(r"aliexpress|temu|shein|voir|details|suivi|aide|contacter").is_match(&n)
                && lire_montants(nom).is_empty() {
                return nom.into();
            }
        }
    }
    String::new()
}

/// Lit un résumé de commande (une capture, ou plusieurs séparées par un saut de page).
pub fn lire(texte: &str, aujourd_hui: NaiveDate) -> Resume {
    let propre = normaliser(texte);
    let lignes = non_vides(&propre);
    let mut r = Resume { texte: texte.into(), ..Default::default() };
    let numeros = [ref_!(r"(?i)(?:n[°o]|num[ée]ro|id)\s*(?:de\s*)?(?:la\s*)?commande\s*[:#]?\s*(\d{12,20})"), ref_!(r"(?i)commande\s*(?:n[°o]|#|id)?\s*[:#]?\s*(\d{12,20})"),
        ref_!(r"(?i)order\s*(?:id|number|no\.?|#)\s*[:#]?\s*(\d{12,20})"), ref_!(r"(?<!\d)(\d{15,17})(?!\d)")];
    r.numero = numeros.iter().find_map(|m| m.captures(propre.as_str()).ok().flatten()).map_or(String::new(), |m| m[1].to_string());
    r.marketplace = marketplace(&propre, &r.numero);
    r.date_commande = date(&lignes, re!(concat!(r"commande pass[ée]e le|date de (?:la )?commande|command[ée]e? le|order date|passee le|date de paiement|pay[ée]e? (?:le|sur)|",
        r"temps de (?:la )?commande|heure de (?:la )?commande|commande effectuee|order (?:time|placed)")), aujourd_hui);
    r.date_livraison = date(&lignes, re!(r"livr[ée]e? (?:le|sur)|date de livraison|colis livr|re[çc]ue? (?:le|sur)|delivered|livraison (?:effectuee|confirmee)"), aujourd_hui);
    if r.date_commande.is_none() { // libellé inconnu : la première date passée hors livraison
        r.date_commande = lignes.iter().filter(|l| !re!(r"livr|deliver|expedi|recu").is_match(&sans_accents(l))).flat_map(|l| trouver_dates(l)).map(|d| d.1).find(|d| *d <= aujourd_hui + Duration::days(3));
    }
    r.vendeur = vendeur(&lignes);
    r.articles = articles(&lignes);
    if r.articles.is_empty() { // résumé présenté en tableau (« Article  Quantité  Prix »)
        r.articles = extraction::articles(&lignes, None).into_iter().map(|l| ArticleResume {
            prix_unitaire: l.prix.filter(|p| *p != 0.0).map(|p| arrondi(p / l.quantite.max(1) as f64, 2)), nom: l.nom, quantite: l.quantite, illisible: false }).collect();
    }
    r.sous_total = valeur_apres(&lignes, ref_!(r"sous-total|subtotal|prix des articles"));
    r.rabais = somme_rabais(&lignes);
    // « Livraison   1,99 € » (sans deux-points) : lu comme sur une facture
    r.port = valeur_apres(&lignes, ref_!(r"frais d'expedition|frais de livraison|expedition|livraison :|shipping")).or_else(|| frais_de_port(&propre));
    r.total = valeur_apres(&lignes, ref_!(r"total pay[ée]|montant pay[ée]|^\W*total\b(?!.*sous)"));
    r.paiement = extraction::paiement(&lignes);
    r
}
fn somme_rabais(lignes: &[&str]) -> Option<f64> {
    let total: f64 = lignes.iter().filter(|l| {
        let n = sans_accents(l);
        re!(r"rabais|remise|reduction|coupon|code promo|economi|promotion|discount").is_match(&n) && !re!(r"sous-total|total pay").is_match(&n)
    }).filter_map(|l| valeurs(l).into_iter().rfind(|v| *v != 0.0)).map(f64::abs).sum();
    (total != 0.0).then(|| arrondi(total, 2))
}

// ── Plusieurs captures d'une même commande ──

/// Une commande vue sur plusieurs captures : chaque information est prise là où elle se trouve ; les articles vus sur
/// plusieurs captures ne sont comptés qu'une fois.
pub fn fusionner(resumes: &[Resume]) -> Resume {
    let mut f = Resume { texte: resumes.iter().map(|r| r.texte.as_str()).collect::<Vec<_>>().join("\u{c}"), ..Default::default() };
    for r in resumes {
        for (a, b) in [(&mut f.marketplace, &r.marketplace), (&mut f.numero, &r.numero), (&mut f.vendeur, &r.vendeur), (&mut f.paiement, &r.paiement)] {
            if a.is_empty() {
                a.clone_from(b);
            }
        }
        f.date_commande = f.date_commande.or(r.date_commande);
        f.date_livraison = f.date_livraison.or(r.date_livraison);
        f.sous_total = f.sous_total.or(r.sous_total);
        f.rabais = f.rabais.or(r.rabais);
        f.port = f.port.or(r.port);
        f.total = f.total.or(r.total);
        for a in &r.articles {
            if !f.articles.iter().any(|b| meme_article(a, b)) {
                f.articles.push(a.clone());
            }
        }
    }
    f
}
fn meme_article(a: &ArticleResume, b: &ArticleResume) -> bool {
    let mots = |t: &str| re!(r"[a-z0-9]{3,}").find_iter(&sans_accents(t)).map(|m| m.as_str().to_string()).collect::<HashSet<_>>();
    let (x, y) = (mots(&a.nom), mots(&b.nom));
    a.prix_unitaire == b.prix_unitaire && a.quantite == b.quantite && x.intersection(&y).count() as f64 / x.len().min(y.len()).max(1) as f64 >= 0.5
}
/// Captures regroupées par commande. Une capture sans numéro rejoint la seule commande du lot, sinon elle reste seule.
pub fn regrouper(resumes: &[Resume]) -> Vec<Vec<usize>> {
    let (mut groupes, mut sans): (Vec<(&str, Vec<usize>)>, Vec<usize>) = (vec![], vec![]);
    for (i, r) in resumes.iter().enumerate() {
        if r.numero.is_empty() {
            sans.push(i);
        } else if let Some(g) = groupes.iter_mut().find(|g| g.0 == r.numero) {
            g.1.push(i);
        } else {
            groupes.push((&r.numero, vec![i]));
        }
    }
    if groupes.len() == 1 {
        groupes[0].1.append(&mut sans);
        groupes[0].1.sort_unstable();
    }
    groupes.into_iter().map(|g| g.1).chain(sans.into_iter().map(|i| vec![i])).collect()
}

// ── Vers un document à enregistrer ──

pub fn vers_document(r: &Resume) -> Document {
    // Le vendeur tiers, avec la marketplace entre parenthèses (« Boutique Lutin blocs jouets (AliExpress) »).
    let magasin = if !r.vendeur.is_empty() && !r.marketplace.is_empty() { format!("{} ({})", r.vendeur, r.marketplace) } else { format!("{}{}", r.vendeur, r.marketplace) };
    let e = Extraction { magasin, magasin_connu: !r.vendeur.is_empty(), site: site_de(&r.marketplace).into(), date: r.date_commande, numero_commande: r.numero.clone(), total: r.total,
        moyen_paiement: r.paiement.clone(), en_ligne: true, texte: r.texte.clone(), ..Default::default() };
    let mut d = Document::new("justificatif", (1..=r.texte.matches('\u{c}').count() + 1).collect(), &r.texte, e);
    (d.port, d.remise, d.date_commande, d.date_livraison, d.sous_total) = (r.port, r.rabais, r.date_commande, r.date_livraison, r.sous_total);
    d.articles = r.articles.iter().map(|a| Article { illisible: a.illisible, ..Article::new(a.nom.as_str(), a.quantite, a.prix()) }).collect();
    dater(&mut d);
    d
}
/// Réception = date de livraison écrite ; sinon date de commande, « à confirmer ».
pub fn dater(d: &mut Document) {
    let achat = d.date_commande.or(d.extraction.date);
    let reception = d.date_livraison.or(achat);
    for a in &mut d.articles {
        (a.date_achat, a.date_reception, a.reception_a_confirmer) = (achat.map(iso), reception.map(iso), d.date_livraison.is_none());
    }
}

// ── Montants mal lus : relectures, chiffres confondus, rabais déduit ──

const CHAMPS: [&str; 5] = ["sous_total", "rabais", "port", "total", "article"];
const SOUS_TOTAL: usize = 0;
const RABAIS: usize = 1;
const PORT: usize = 2;
const TOTAL: usize = 3;
const ARTICLE: usize = 4;
/// Montants d'une lecture, dans l'ordre de `CHAMPS`.
pub type Montants = [Option<f64>; 5];
/// Montants changés pour que le compte tombe juste.
type Choix = Vec<(usize, f64)>;

fn nom_champ(c: &str) -> String {
    match c { "sous_total" => tr!("Sous-total"), "rabais" => tr!("Rabais"), "port" => tr!("Frais de port"), "total" => tr!("Total payé"), "article" => tr!("Prix de l'article"), _ => c.into() }
}
fn nom_origine(o: &str) -> String {
    match o {
        "zoom" => tr!("relecture agrandie de la capture"),
        "ia" => tr!("lecture de l'image par l'IA"),
        "chiffres" => tr!("chiffre souvent confondu à la lecture : 1/7, 3/8, 5/6, 0/8, 0/9 ou 0/2"),
        "port" => tr!("port de quelques centimes, souvent affiché sans être compté dans le total payé"),
        "deduit" => tr!("déduit du sous-total et du total payé"),
        _ => o.into(),
    }
}
/// Montants obtenus en changeant UN chiffre souvent confondu (2,11 → 2,71, 2,17, 7,11…), du plus petit au plus grand.
pub fn variantes(valeur: f64) -> Vec<f64> {
    let t = format!("{:.2}", valeur.abs());
    let mut v: Vec<f64> = t.char_indices().flat_map(|(i, c)| {
        let autres = match c { '1' => "7", '7' => "1", '3' => "8", '8' => "30", '5' => "6", '6' => "5", '0' => "892", '9' => "0", '2' => "0", _ => "" };
        autres.chars().map(|a| format!("{}{a}{}", &t[..i], &t[i + 1..]).parse().unwrap()).collect::<Vec<f64>>()
    }).filter(|x| *x != arrondi(valeur.abs(), 2)).collect();
    v.sort_by(f64::total_cmp);
    v.dedup();
    v
}
fn somme_prix(prix: impl Iterator<Item = Option<f64>>) -> Option<f64> {
    let p: Vec<f64> = prix.collect::<Option<_>>()?;
    (!p.is_empty()).then(|| arrondi(p.iter().sum(), 2))
}
/// Montants d'une lecture (règles, relecture agrandie, IA), pour `reconcilier`.
pub fn montants(r: &Resume) -> Montants {
    [r.sous_total, r.rabais, r.port, r.total, somme_prix(r.articles.iter().map(ArticleResume::prix))]
}
/// Le sous-total est égal au prix des articles : deux lectures qui se confirment.
fn confirmes(v: &Montants) -> bool {
    v[SOUS_TOTAL].zip(v[ARTICLE]).is_some_and(|(a, b)| (a - b).abs() <= 0.005)
}
/// Sous-total (ou prix des articles) − rabais + port = total AU CENTIME, et sous-total = prix des articles.
fn juste(v: &Montants) -> bool {
    let (Some(base), Some(total)) = (v[SOUS_TOTAL].or(v[ARTICLE]), v[TOTAL]) else { return false };
    (v[SOUS_TOTAL].is_none() || v[ARTICLE].is_none() || confirmes(v)) && (base - v[RABAIS].unwrap_or(0.0) + v[PORT].unwrap_or(0.0) - total).abs() <= 0.005
}
fn avec(v: &Montants, choix: &[(usize, f64)]) -> Montants {
    let mut v = *v;
    choix.iter().for_each(|(c, x)| v[*c] = Some(*x));
    v
}
/// Toutes les façons de prendre `k` éléments, dans l'ordre.
fn combinaisons<T: Clone>(l: &[T], k: usize) -> Vec<Vec<T>> {
    if k == 0 {
        return vec![vec![]];
    }
    (0..l.len()).flat_map(|i| combinaisons(&l[i + 1..], k - 1).into_iter().map(move |mut r| { r.insert(0, l[i].clone()); r })).collect()
}
/// Le moins possible de montants repris d'une relecture pour que le compte tombe juste.
fn par_relecture(v: &Montants, autre: &Montants, surs: &[usize]) -> Option<Choix> {
    let ecarts: Choix = (0..5).filter(|c| !surs.contains(c)).filter_map(|c| autre[c].filter(|x| v[c].is_none_or(|y| (x - y).abs() > 0.005)).map(|x| (c, x))).collect();
    (1..=ecarts.len()).find_map(|k| combinaisons(&ecarts, k).into_iter().find(|c| juste(&avec(v, c))))
}
/// Valeurs à essayer : port de quelques centimes à 0,00 € d'abord, puis chiffres confondus.
fn candidats(v: &Montants, champ: usize) -> Vec<(f64, bool)> {
    let x = v[champ].unwrap_or(0.0);
    let port = champ == PORT && 0.0 < x && x < 0.10;
    port.then_some((0.0, true)).into_iter().chain(variantes(x).into_iter().filter(|x| !port || *x != 0.0).map(|x| (x, false))).collect()
}
/// Toutes les façons de tomber juste en changeant un montant, sinon deux ; et comment, quand il n'y en a qu'une.
fn par_confusions(v: &Montants, surs: &[usize], article_modifiable: bool) -> (Vec<Choix>, &'static str) {
    let champs: Vec<usize> = (0..5).filter(|c| v[*c].is_some() && !surs.contains(c) && (*c != ARTICLE || article_modifiable)).collect();
    for k in 1..=2 {
        let (mut solutions, mut origine): (Vec<Choix>, _) = (vec![], "");
        for choix in combinaisons(&champs, k) {
            let mut essais: Vec<(Choix, bool)> = vec![(vec![], false)];
            for c in choix {
                let possibles = candidats(v, c);
                essais = essais.into_iter().flat_map(|(e, p)| possibles.iter().map(move |(x, port)| { let mut e = e.clone(); e.push((c, *x)); (e, p || *port) }).collect::<Vec<_>>()).collect();
            }
            for (e, port) in essais {
                if juste(&avec(v, &e)) && !solutions.contains(&e) {
                    if solutions.is_empty() {
                        origine = if port { "port" } else { "chiffres" };
                    }
                    solutions.push(e);
                }
            }
        }
        if !solutions.is_empty() {
            return (solutions, origine);
        }
    }
    (vec![], "")
}

/// Corrige les montants d'un justificatif dont le compte ne tombe pas juste. Une correction n'est faite que si elle est la
/// SEULE possible ; elle est notée dans `corrections` (« à confirmer »). Sinon elles sont gardées dans `possibles`.
pub fn reconcilier(d: &mut Document, relectures: &[(Montants, &str)]) {
    if !d.justificatif() || d.coherent() {
        return;
    }
    let v: Montants = [d.sous_total, d.remise, d.port, d.total(), somme_prix(d.articles.iter().map(|a| a.prix))];
    let surs: &[usize] = if confirmes(&v) { &[SOUS_TOTAL, ARTICLE, TOTAL] } else { &[] };
    let mut trouve = relectures.iter().find_map(|(autre, cle)| par_relecture(&v, autre, surs).map(|c| (c, *cle)));
    if trouve.is_none() {
        let (mut solutions, origine) = par_confusions(&v, surs, d.articles.len() == 1);
        if solutions.len() > 1 {
            d.possibles = solutions.into_iter().map(|s| s.into_iter().map(|(c, x)| (CHAMPS[c].to_string(), x)).collect()).collect();
            return;
        }
        trouve = solutions.pop().map(|s| (s, origine));
    }
    if trouve.is_none() && !surs.is_empty() {
        if let (Some(st), Some(t)) = (v[SOUS_TOTAL], v[TOTAL]) {
            let rabais = arrondi(st + v[PORT].unwrap_or(0.0) - t, 2);
            trouve = (0.0 < rabais && rabais < st).then(|| (vec![(RABAIS, rabais)], "deduit"));
        }
    }
    let Some((choix, origine)) = trouve else { return };
    for (c, x) in choix {
        match c {
            RABAIS => d.remise = Some(x).filter(|x| *x != 0.0),
            PORT => d.port = Some(x),
            TOTAL => d.extraction.total = Some(x),
            SOUS_TOTAL => d.sous_total = Some(x),
            _ => d.articles[0].prix = Some(x), // un seul article : son prix (quantité gardée)
        }
        let note = Correction { champ: CHAMPS[c].into(), lu: v[c], retenu: x, origine: origine.into() };
        match d.corrections.iter_mut().find(|n| n.champ == note.champ) {
            Some(n) => *n = note,
            None => d.corrections.push(note),
        }
    }
    d.possibles.clear();
}

/// « Plusieurs corrections possibles : port 0,00 € ou rabais 12,34 € ».
pub fn note_possibles(possibles: &[Vec<(String, f64)>]) -> String {
    let textes: Vec<String> = possibles.iter().take(4).map(|s| s.iter().map(|(c, x)| format!("{} {}", minuscules(&nom_champ(c)), euro(*x))).collect::<Vec<_>>().join(&tr!(" et "))).collect();
    tr!("Plusieurs corrections possibles (") + &textes.join(&tr!(" ou ")) + &tr!(") : choisissez la bonne en modifiant le montant")
}
/// « Rabais corrigé automatiquement : lu 2,11 €, retenu 2,71 € (chiffres souvent confondus) — à confirmer ».
pub fn note_corrections(corrections: &[Correction]) -> String {
    if corrections.is_empty() {
        return String::new();
    }
    corrections.iter().map(|c| tr!("{0} corrigé automatiquement : {1}, retenu {2} ({3})", nom_champ(&c.champ), c.lu.map_or_else(|| tr!("non lu"), |x| tr!("lu {0}", euro(x))),
        euro(c.retenu), nom_origine(&c.origine))).collect::<Vec<_>>().join(" ; ") + &tr!(" — à confirmer")
}
