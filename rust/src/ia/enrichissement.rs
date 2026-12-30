//! Fiches complétées après la création d'un achat depuis une facture, sans rien inventer : d'abord sans IA (lot, occasion,
//! moyen de paiement par défaut), puis avec l'IA locale, en fond (nom court, marque, modèle, catégorie). Un champ déjà
//! rempli n'est jamais remplacé ; les valeurs devinées portent l'étiquette « supposé ».

use super::client::{question, Client};
use super::controles::{en_texte, texte_present};
use super::verification::*;
use crate::base::{maintenant, Base};
use crate::erreur::R;
use crate::factures::enregistrement::lier;
use crate::json::*;
use crate::outils::*;
use crate::{achats, re, ref_, tr};

/// Une valeur proposée pour un champ d'un achat.
#[derive(Clone, Debug)]
pub struct Suggestion {
    pub champ: &'static str,
    pub valeur: Value,
    /// deviné (étiquette « supposé ») ou lu tel quel sur la facture
    pub suppose: bool,
}

/// Pièces par lot écrites dans la désignation : « Lot de 4 », « 6 pièces ». Ce n'est PAS la quantité achetée.
pub fn quantite_du_titre(titre: &str) -> Option<i64> {
    let t = sans_accents(titre);
    [re!(r"\b(?:lot|pack|paquet|set|boite|kit|coffret)\s+de\s+(\d{1,3})\b"), re!(r"\b(\d{1,3})\s*(?:pieces|pcs|pc|unites|exemplaires)\b"), re!(r"\b(?:lot|pack)\s*(?:x\s*)?(\d{1,3})\b")]
        .into_iter().filter_map(|r| entier(&r.captures(&t)?[1])).find(|n| (2..=500).contains(n))
}
/// « Câbles USB-C lot de 3 » : 3 objets distincts. « Coffret de 30 embouts » : un seul objet.
fn objets_separables(titre: &str) -> bool {
    let t = sans_accents(titre);
    re!(r"\b(?:lot|pack|paquet)\b").is_match(&t) && !re!(concat!(r"\b(?:coffret|boite|kit|set|jeu|assortiment|malette|mallette|trousse|valise|emboitements?|embouts?|forets?|meches?|vis|chevilles?|clous?|perles?|briques?|",
        r"pieces? detachees)\b")).is_match(&t)
}
fn titre_de(a: &Value) -> &str {
    if s(a, "titre_facture").is_empty() { s(a, "nom") } else { s(a, "titre_facture") }
}
/// Complète une fiche juste créée depuis une facture, sans IA. Renvoie les achats ajoutés (lot séparé en plusieurs fiches).
pub fn completer_sans_ia(db: &Base, achat: i64, carte: &str, creation: Option<i64>) -> R<Vec<i64>> {
    db.ensemble(|| {
        let Some(a) = db.lire("achats", achat)? else { return Ok(vec![]) };
        let titre = titre_de(&a);
        let (mut supposes, mut maj) = (achats::supposes(&a), Map::new());
        let defaut = db.param("paiement_defaut", "").trim().to_string();
        if s(&a, "moyen_paiement").trim().is_empty() && !defaut.is_empty() {
            maj.insert("moyen_paiement".into(), defaut.into());
            supposes.push("moyen_paiement".into());
        }
        if !carte.is_empty() && !s(&a, "notes").contains(carte) {
            maj.insert("notes".into(), format!("{}{}", s(&a, "notes"), tr!("\nPayé avec {0}.", carte)).trim().into());
        }
        let occasion = ref_!(r"\breconditionn|\bd'occasion\b|(?<!toute )(?<!chaque )(?<!grande )(?<!une )(?<!cette )(?<!pour )\boccasion\b(?! speciale)|seconde main|\bused\b|refurbished");
        if !b(&a, "occasion") && occasion.is_match(&sans_accents(titre)).unwrap_or(false) {
            maj.insert("occasion".into(), 1.into()); // écrit sur la facture : pas une supposition
        }
        let mut nouveaux = vec![];
        if let Some(n) = quantite_du_titre(titre).filter(|_| !b(&a, "lot")) {
            if db.param("lots_mode", "quantite") == "objets" && objets_separables(titre) && i(&a, "quantite").max(1) == 1 {
                nouveaux = separer(db, &a, n)?;
            } else {
                maj.insert("lot".into(), n.into());
            }
        }
        if !maj.is_empty() {
            supposes.sort();
            supposes.dedup();
            maj.insert("champs_supposes".into(), supposes.join(",").into());
            achats::enregistrer(db, &Value::Object(maj), Some(achat))?;
        }
        if let Some(c) = creation.filter(|_| !nouveaux.is_empty()) { // pour que « Annuler » supprime aussi les copies
            let l = db.lire("creations_auto", c)?.unwrap_or_default();
            let mut ids: Vec<i64> = serde_json::from_str(s(&l, "achats")).unwrap_or_default();
            ids.extend(&nouveaux);
            db.modifier("creations_auto", c, &json!({"achats": json!(ids).to_string()}))?;
        }
        Ok(nouveaux)
    })
}
/// Réglage « une fiche par objet » : le lot devient `nombre` fiches au prix unitaire (la première absorbe les centimes).
fn separer(db: &Base, a: &Value, nombre: i64) -> R<Vec<i64>> {
    let (prix, nom, ident) = (f(a, "prix_ttc"), s(a, "nom"), i(a, "id"));
    let unitaire = prix.map(|p| arrondi(p / nombre as f64, 2));
    let factures = achats::factures_liees(db, ident)?;
    let mut nouveaux = vec![];
    for n in 2..=nombre {
        let mut copie: Map<String, Value> = achats::CHAMPS.iter().map(|c| (c.to_string(), a[c].clone())).collect();
        copie.extend(json!({"nom": format!("{nom} ({n}/{nombre})"), "prix_ttc": unitaire, "quantite": 1, "numero_serie": ""}).as_object().unwrap().clone());
        let x = achats::enregistrer(db, &Value::Object(copie), None)?;
        factures.iter().try_for_each(|f| lier(db, x, i(f, "id")))?;
        nouveaux.push(x);
    }
    if let (Some(p), Some(u)) = (prix, unitaire) {
        achats::enregistrer(db, &json!({"nom": format!("{nom} (1/{nombre})"), "prix_ttc": arrondi(p - u * (nombre - 1) as f64, 2), "quantite": 1}), Some(ident))?;
    }
    Ok(nouveaux)
}

const SYSTEME: &str = "Tu complètes la fiche d'un objet acheté à partir de la désignation écrite sur sa facture. Réponds en JSON : \"nom_court\" (nom court et lisible, fait UNIQUEMENT de mots de la désignation, avec « (lot de N) » si c'est un lot), \"marque\" et \"modele\" (UNIQUEMENT s'ils sont écrits dans la désignation, sinon null), \"categorie\" (une seule, recopiée exactement de la liste) et \"raison\" (une phrase). Pour chaque champ, \"sur\" indique si tu es sûr ; si tu n'es pas sûr, mets null. N'invente rien.";

/// Propositions vérifiées pour une désignation (rien n'est écrit dans la base ici).
pub fn proposer(client: &Client, titre: &str, categories: &[(i64, String)]) -> R<Vec<Suggestion>> {
    let noms: Vec<&str> = categories.iter().map(|c| c.1.as_str()).collect();
    let demande = format!("[tache:fiche]\nCatégories possibles : {}\nDésignation sur la facture : {titre}\nFormat : {{\"nom_court\": \"UGREEN FineTrack Duo Tag (lot de 4)\", \"marque\": \"UGREEN\", \"modele\": \"FineTrack Duo Tag\", \"categorie\": {}, \"raison\": \"phrase courte\", \"sur\": {{\"nom_court\": true, \"marque\": true, \"modele\": true, \"categorie\": true}}}}",
        noms.join(", "), json!(noms.first().unwrap_or(&"")));
    let e = avec_corrections(client, question(SYSTEME, demande), &[], |d| { let (p, f) = analyser(d, titre, categories); (Some(p), f) })?;
    Ok(e.resultat.unwrap_or_default().into_iter().filter(|p| !e.fautes.iter().any(|f| f.cle == p.champ)).collect())
}
fn analyser(d: &Value, titre: &str, categories: &[(i64, String)]) -> (Vec<Suggestion>, Vec<Faute>) {
    let (mut p, mut f) = (vec![], vec![]);
    let sur = |k: &str| d["sur"][k] != Value::Bool(false);
    let mots = |t: &str| re!(r"[a-z0-9]+").find_iter(&sans_accents(t)).map(|m| m.as_str().to_string()).collect::<Vec<_>>();
    let nom = en_texte(&d["nom_court"]);
    if !nom.is_empty() && sur("nom_court") {
        let connus = mots(titre);
        let ajoutes: Vec<String> = mots(&nom).into_iter().filter(|m| !["lot", "de", "pack", "le", "la", "les", "des", "du", "et", "avec", "pour", "x"].contains(&m.as_str()) && !connus.contains(m)).collect();
        let pieces = quantite_du_titre(titre);
        if !ajoutes.is_empty() {
            f.push(faute("nom", format!("le nom court contient des mots absents de la désignation ({}) : n'utilise que les mots de la désignation", ajoutes[..ajoutes.len().min(5)].join(", "))));
        } else if longueur(&nom) > 70 {
            f.push(faute("nom", "le nom court doit faire moins de 70 caractères".into()));
        } else if let Some(n) = pieces.filter(|n| !re!(r"\d+").find_iter(&nom).any(|m| m.as_str() == n.to_string())) {
            f.push(faute("nom", format!("le nom court a perdu le nombre de pièces : garde « (lot de {n}) »")));
        } else if sans_accents(&nom) != sans_accents(titre) {
            p.push(Suggestion { champ: "nom", valeur: nom.into(), suppose: true });
        }
    }
    for (champ, seuil) in [("marque", 1.0), ("modele", 0.8)] {
        let v = en_texte(&d[champ]);
        if v.is_empty() || !sur(champ) {
            continue;
        }
        if texte_present(&v, titre, seuil) {
            p.push(Suggestion { champ, valeur: v.into(), suppose: false });
        } else {
            f.push(faute(champ, format!("« {v} » n'est pas écrit dans la désignation : mets {champ} à null")));
        }
    }
    let categorie = en_texte(&d["categorie"]);
    if !categorie.is_empty() && sur("categorie") {
        match categories.iter().find(|c| sans_accents(&c.1) == sans_accents(&categorie)) {
            Some(c) => p.push(Suggestion { champ: "categorie_id", valeur: c.0.into(), suppose: true }),
            None => f.push(faute("categorie_id", format!("la catégorie « {categorie} » n'est pas dans la liste"))),
        }
    }
    (p, f)
}
/// Écrit les suggestions retenues sans jamais remplacer un champ rempli (sauf le nom quand c'est encore le titre brut de la
/// facture).
pub fn appliquer(db: &Base, achat: i64, suggestions: &[Suggestion]) -> R<usize> {
    let mut faits = 0;
    for x in suggestions {
        let Some(a) = db.lire("achats", achat)? else { continue };
        let mut maj = Map::new();
        if x.champ == "nom" {
            let (titre, nom) = (s(&a, "titre_facture"), s(&a, "nom"));
            let brut = nom == titre || nom.split_once(" × ").is_some_and(|(q, n)| n == titre && !q.is_empty() && q.chars().all(char::is_numeric));
            if !titre.is_empty() && brut {
                maj.insert("nom".into(), x.valeur.clone());
                if !s(&a, "notes").contains(titre) {
                    maj.insert("notes".into(), format!("{}{}", s(&a, "notes"), tr!("\nTitre sur la facture : {0}", titre)).trim().into());
                }
            }
        } else if a[x.champ].is_null() || a[x.champ] == "" {
            maj.insert(x.champ.into(), x.valeur.clone());
        }
        if maj.is_empty() {
            continue;
        }
        let mut supposes = achats::supposes(&a);
        if x.suppose {
            supposes.push(x.champ.into());
        }
        supposes.sort();
        supposes.dedup();
        maj.insert("champs_supposes".into(), supposes.join(",").into());
        maj.insert("modifie_le".into(), maintenant().into());
        db.modifier("achats", achat, &Value::Object(maj))?;
        faits += 1;
    }
    Ok(faits)
}
