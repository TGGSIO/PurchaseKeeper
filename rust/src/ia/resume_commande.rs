//! Lecture des captures d'un résumé de commande (AliExpress…) par l'IA locale. Chaque valeur doit se retrouver dans le texte
//! reconnu sur les captures ; les valeurs retenues complètent la lecture par règles, elles ne la remplacent jamais.

use super::client::{question, Client};
use super::controles::{self as c, en_texte};
use super::verification::*;
use crate::erreur::R;
use crate::factures::resume_commande::{fusionner, marketplace, variantes, ArticleResume, Resume};
use crate::json::*;
use crate::outils::*;
use crate::tr;
use chrono::NaiveDate;

const SYSTEME: &str = "Tu lis des captures d'écran d'une commande passée sur une marketplace (AliExpress, Temu…). Réponds uniquement en JSON. Recopie les valeurs telles qu'elles sont écrites ; si une valeur n'apparaît pas, mets null. \"vendeur\" est le nom de la boutique qui vend l'article (jamais « AliExpress » seul). Dates au format JJ/MM/AAAA. Montants en nombres avec un point décimal (68.39). \"rabais\" est un nombre positif.";
const EXEMPLE: &str = r#"{"numero_commande": "3012345678901234", "date_commande": "14/11/2024", "date_livraison": null, "vendeur": "nom de la boutique", "articles": [{"nom": "désignation", "quantite": 1, "prix_unitaire": 0.0}], "sous_total": 0.0, "rabais": 0.0, "frais_expedition": 0.0, "total": 0.0, "moyen_paiement": "Apple Pay"}"#;
const PAIEMENTS: [&str; 7] = ["Apple Pay", "Google Pay", "PayPal", "Carte bancaire", "Paiement en plusieurs fois", "Carte cadeau", "Virement"];

/// (résumé vérifié, erreurs restantes). Le résumé ne contient que les valeurs qui ont passé les contrôles.
pub fn lire(client: &Client, images: &[Vec<u8>], texte: &str, aujourd_hui: NaiveDate) -> R<(Option<Resume>, Vec<String>)> {
    let demande = format!("[tache:resume-commande]\nLis la ou les captures jointes (une même commande).\nFormat attendu : {EXEMPLE}");
    let e = avec_corrections(client, question(SYSTEME, demande), &images[..images.len().min(3)], |d| { let (r, f) = analyser(d, texte, aujourd_hui); (Some(r), f) })?;
    let mut r = e.resultat;
    if let Some(r) = &mut r {
        for f in &e.fautes { // ce qui reste faux après 2 corrections est écarté
            match f.cle.as_str() {
                "articles" => r.articles.clear(),
                "sous_total" => r.sous_total = None, "rabais" => r.rabais = None, "port" => r.port = None, "total" => r.total = None,
                "date_commande" => r.date_commande = None, "date_livraison" => r.date_livraison = None,
                "numero" => r.numero.clear(), "vendeur" => r.vendeur.clear(),
                _ => {}
            }
        }
    }
    Ok((r, e.fautes.into_iter().map(|f| f.message).collect()))
}
fn analyser(d: &Value, texte: &str, aujourd_hui: NaiveDate) -> (Resume, Vec<Faute>) {
    let (mut r, mut f) = (Resume { texte: texte.into(), ..Default::default() }, vec![]);
    let present = texte.chars().filter(|c| c.is_alphanumeric()).count() >= 40; // texte utilisable pour contrôler
    r.numero = en_texte(&d["numero_commande"]);
    if !r.numero.is_empty() && present && !c::identifiant_present(&r.numero, texte) {
        f.push(faute("numero", tr!("le numéro de commande « {0} » n'apparaît pas sur les captures", r.numero)));
    }
    r.marketplace = marketplace(texte, &r.numero);
    for (cle, champ) in [("date_commande", &mut r.date_commande), ("date_livraison", &mut r.date_livraison)] {
        if d[cle].is_null() || d[cle] == "" {
            continue;
        }
        if let Some(m) = c::controler_date(&d[cle], present.then_some(texte), aujourd_hui, 3).first() {
            f.push(faute(cle, format!("{} : {m}", cle.replace('_', " "))));
        }
        *champ = c::lire_date_ia(&d[cle]);
    }
    r.vendeur = en_texte(&d["vendeur"]);
    if !r.vendeur.is_empty() {
        if ["aliexpress", "temu", "shein"].contains(&r.vendeur.to_lowercase().as_str()) {
            f.push(faute("vendeur", tr!("« vendeur » doit être le nom de la boutique, pas la marketplace")));
        } else if present && !c::texte_present(&r.vendeur, texte, 0.8) {
            f.push(faute("vendeur", tr!("le vendeur « {0} » n'apparaît pas sur les captures", r.vendeur)));
        }
    }
    // Le nombre est sur les captures, tel quel ou avec un chiffre souvent confondu : ce n'est alors qu'une proposition.
    let lu = |n: f64| c::nombre_present(n, texte) || variantes(n).into_iter().any(|v| c::nombre_present(v, texte));
    for (cle, champ, place) in [("sous_total", "sous_total", &mut r.sous_total), ("rabais", "rabais", &mut r.rabais), ("frais_expedition", "port", &mut r.port), ("total", "total", &mut r.total)] {
        let Some(n) = c::lire_nombre(&d[cle]).map(f64::abs) else { continue };
        if present && n != 0.0 && !lu(n) {
            f.push(faute(champ, tr!("{0} : {1} n'apparaît pas sur les captures", cle.replace('_', " "), euro(n))));
        }
        *place = Some(arrondi(n, 2));
    }
    let paiement = en_texte(&d["moyen_paiement"]);
    r.paiement = PAIEMENTS.iter().find(|p| p.to_lowercase() == paiement.to_lowercase()).copied().unwrap_or(if paiement.is_empty() { "" } else { "Carte bancaire" }).into();
    for a in liste(d, "articles") {
        let nom = en_texte(&a["nom"]);
        if nom.is_empty() {
            continue;
        }
        let quantite = c::lire_nombre(&a["quantite"]).filter(|q| *q != 0.0).unwrap_or(1.0);
        let unitaire = c::lire_nombre(&a["prix_unitaire"]);
        if present && !c::texte_present(&nom, texte, 0.6) {
            f.push(faute("articles", tr!("l'article « {0} » n'apparaît pas sur les captures", debut(&nom, 50))));
        }
        if let Some(u) = unitaire.filter(|u| present && !lu(*u)) {
            f.push(faute("articles", tr!("le prix {0} de « {1} » n'apparaît pas", euro(u), debut(&nom, 40))));
        }
        r.articles.push(ArticleResume { nom: debut(&nom, 300).into(), quantite: (quantite as i64).max(1), prix_unitaire: unitaire, illisible: false });
    }
    let prix: Option<Vec<f64>> = r.articles.iter().map(ArticleResume::prix).collect();
    if let (Some(p), Some(t)) = (prix.filter(|p| !p.is_empty()), r.total) {
        let somme = arrondi(p.iter().sum(), 2);
        match r.sous_total {
            Some(st) if (somme - st).abs() > 0.05 => f.push(faute("articles", tr!("les articles font {0} mais le sous-total est {1}", euro(somme), euro(st)))),
            _ if !r.coherent() => f.push(faute("total", tr!("articles {0} + port {1} − rabais {2} ne font pas le total payé {3}", euro(somme), euro(r.port.unwrap_or(0.0)), euro(r.rabais.unwrap_or(0.0)), euro(t)))),
            _ => {}
        }
    }
    (r, f)
}
/// Les règles d'abord ; l'IA (vérifiée) ne fait que remplir ce qui manque. Si les articles des règles ne tombent pas juste et
/// que ceux de l'IA si, on garde ceux de l'IA.
pub fn completer(regles: &Resume, ia: Option<&Resume>) -> Resume {
    let Some(ia) = ia else { return regles.clone() };
    let mut r = fusionner(&[regles.clone(), ia.clone()]);
    r.texte = regles.texte.clone();
    r.articles = if regles.articles.is_empty() { ia.articles.clone() } else { regles.articles.clone() }; // jamais les deux listes mélangées
    if !r.coherent() && !ia.articles.is_empty() {
        let avant = std::mem::replace(&mut r.articles, ia.articles.clone());
        if !r.coherent() {
            r.articles = avant;
        }
    }
    r
}
