//! Double vérification de ce que propose le modèle : le code contrôle chaque champ, relance le modèle avec la liste précise
//! des erreurs (2 fois au plus), et ce qui reste incohérent n'est pas deviné.
//!
//! Vert = retrouvé dans le texte et cohérent ; orange = incertain ou corrigé 2 fois ; rouge = non retrouvé (laissé vide).

use super::client::Client;
use super::controles::{self as c, afficher};
use crate::erreur::{Genre, R};
use crate::json::*;
use crate::outils::*;
use crate::tr;
use chrono::NaiveDate;
use std::collections::{HashMap, HashSet};

#[derive(Clone, Debug, PartialEq)]
pub struct Faute {
    /// champ concerné (« total », « ligne2 »…) ou rien pour toute la réponse
    pub cle: String,
    pub message: String,
    /// valeur introuvable dans le texte : le champ sera laissé vide
    pub grave: bool,
}
pub fn faute(cle: &str, message: String) -> Faute {
    Faute { cle: cle.into(), message, grave: false }
}
pub fn grave(cle: &str, message: String) -> Faute {
    Faute { cle: cle.into(), message, grave: true }
}

/// Un champ proposé par le modèle, après contrôle.
#[derive(Clone, Debug, Default, serde::Serialize)]
pub struct Proposition {
    pub cle: String,
    pub libelle: String,
    /// déjà convertie (nombre, date ISO, texte)
    pub valeur: Value,
    /// où se trouve la phrase citée dans le texte (en caractères), pour la surligner
    pub position: Option<(usize, usize)>,
    pub statut: &'static str,
    pub raison: String,
    pub corrections: usize,
}
impl Proposition {
    pub fn new(cle: &str, libelle: String, valeur: Value) -> Self {
        Self { cle: cle.into(), libelle, valeur, statut: "vert", ..Default::default() }
    }
    /// Une valeur rouge (introuvable dans le texte) n'est jamais appliquée.
    pub fn utilisable(&self) -> bool {
        !self.valeur.is_null() && self.valeur != "" && self.statut != "rouge"
    }
    pub fn texte_statut(&self) -> String {
        match self.statut {
            "vert" => tr!("retrouvé dans le texte et cohérent") + &if self.corrections == 1 { tr!(" (corrigé une fois)") } else { String::new() },
            "rouge" if self.raison.is_empty() => tr!("non retrouvé dans le texte"),
            "rouge" => tr!("non retrouvé : ") + &self.raison,
            _ => tr!("À VÉRIFIER : ") + &if self.raison.is_empty() { tr!("incertain") } else { self.raison.clone() },
        }
    }
}
#[derive(Clone, Debug, Default)]
pub struct LigneIa {
    pub nom: Proposition,
    pub quantite: Proposition,
    pub montant: Proposition,
}
#[derive(Clone, Debug, Default)]
pub struct Resultat {
    pub propositions: Vec<Proposition>,
    pub lignes: Vec<LigneIa>,
    pub corrections: usize,
    /// erreurs restantes, en clair
    pub erreurs: Vec<String>,
    pub message: String,
}
impl Resultat {
    pub fn champ(&self, cle: &str) -> Option<&Proposition> {
        self.propositions.iter().find(|p| p.cle == cle)
    }
    pub fn nombre(&self, cle: &str) -> Option<f64> {
        self.champ(cle)?.valeur.as_f64()
    }
    pub fn toutes(&mut self) -> impl Iterator<Item = &mut Proposition> {
        self.propositions.iter_mut().chain(self.lignes.iter_mut().flat_map(|l| [&mut l.nom, &mut l.quantite, &mut l.montant]))
    }
}

pub struct Essais<T> {
    pub resultat: Option<T>,
    pub essais: usize,
    /// nombre de réponses où chaque champ était en erreur
    pub compte: HashMap<String, usize>,
    pub fautes: Vec<Faute>,
}
/// Interroge le modèle, contrôle, relance avec les erreurs. La meilleure réponse (le moins d'erreurs, la plus récente à
/// égalité) est gardée.
pub fn avec_corrections<T>(client: &Client, messages: Vec<Value>, images: &[Vec<u8>], analyser: impl Fn(&Value) -> (Option<T>, Vec<Faute>)) -> R<Essais<T>> {
    let max = client.reglages.corrections;
    let mut historique = messages;
    let (mut meilleur, mut dernieres): (Option<(T, Vec<Faute>)>, Vec<Faute>) = (None, vec![]);
    let (mut compte, mut essais) = (HashMap::new(), 0);
    for essai in 0..=max {
        essais += 1;
        let (donnees, brut) = client.json(&historique, images); // l'image est remontrée à chaque correction
        let (resultat, fautes) = match donnees {
            Ok(d) => analyser(&d),
            Err(e) if e.genre == Genre::IaIllisible => (None, vec![faute("", tr!("ta réponse n'est pas utilisable ({0}) ; réponds en JSON", e.texte))]),
            Err(e) => return Err(e),
        };
        for cle in fautes.iter().map(|f| &f.cle).collect::<HashSet<_>>() {
            *compte.entry(cle.clone()).or_insert(0) += 1;
        }
        let fini = fautes.is_empty();
        if !fini && essai < max {
            let liste = fautes.iter().map(|f| format!("- {}", f.message)).collect::<Vec<_>>().join("\n");
            historique.push(json!({"role": "assistant", "content": if brut.is_empty() { tr!("(réponse vide)") } else { brut }}));
            historique.push(json!({"role": "user", "content": format!("Une vérification automatique de ta réponse a trouvé ces erreurs :\n{liste}\n\nCorrige-les en t'appuyant UNIQUEMENT sur le texte fourni. \
Si une valeur ne figure pas dans le texte, mets null au lieu de l'inventer. Recopie les phrases sources exactement. Réponds avec le JSON complet corrigé, au même format, sans rien d'autre.")}));
        }
        match resultat {
            Some(r) if meilleur.as_ref().is_none_or(|m| fautes.len() <= m.1.len()) => meilleur = Some((r, fautes)),
            _ => dernieres = fautes,
        }
        if fini {
            break;
        }
    }
    let (resultat, fautes) = match meilleur {
        Some((r, f)) => (Some(r), f),
        None if dernieres.is_empty() => (None, vec![faute("", tr!("le modèle n'a pas donné de réponse utilisable"))]),
        None => (None, dernieres),
    };
    Ok(Essais { resultat, essais, compte, fautes })
}

/// Couleur finale de chaque champ, d'après les erreurs restantes et le nombre de corrections.
pub fn finaliser(e: Essais<Resultat>) -> Resultat {
    let mut r = e.resultat.unwrap_or_default();
    r.corrections = e.essais - 1;
    for p in r.toutes() {
        p.corrections = e.compte.get(&p.cle).copied().unwrap_or(0);
        let restantes: Vec<&Faute> = e.fautes.iter().filter(|f| f.cle == p.cle).collect();
        p.statut = if !restantes.is_empty() {
            p.raison = restantes.iter().map(|f| f.message.as_str()).collect::<Vec<_>>().join(" ; ");
            if restantes.iter().any(|f| f.grave) { "rouge" } else { "orange" }
        } else if p.corrections >= 2 {
            p.raison = tr!("corrigé 2 fois par le modèle : vérifiez");
            "orange"
        } else {
            "vert"
        };
    }
    r.erreurs = e.fautes.into_iter().map(|f| f.message).collect();
    r
}

/// (valeur, phrase source, sûr ?) d'un champ, sous la forme {"valeur": …, "phrase": …, "sur": …}.
fn lire_champ(donnees: &Value, cle: &str) -> (Value, String, bool) {
    let vide = |v: &Value| if v.as_str().is_some_and(|t| ["", "null", "none", "inconnu", "n/a", "aucun", "-"].contains(&t.trim().to_lowercase().as_str())) { Value::Null } else { v.clone() };
    let brut = &donnees[cle];
    let Some(o) = brut.as_object() else { return (vide(brut), String::new(), true) };
    let phrase = [&brut["phrase"], &brut["source"]].into_iter().find(|v| vrai(v)).map_or(String::new(), afficher);
    let sur = o.get("sur").or(o.get("sûr")).unwrap_or(&Value::Null);
    (vide(o.get("valeur").or(o.get("value")).unwrap_or(&Value::Null)), phrase, *sur != Value::Bool(false))
}
/// Contrôle un champ simple. `sorte` : texte, nombre, date, facture, commande, suivi. Sans texte source (image sans texte
/// reconnu), la présence ne peut pas être vérifiée.
pub fn controler_champ(donnees: &Value, cle: &str, libelle: String, sorte: &str, texte: Option<&str>, aujourd_hui: NaiveDate, exiger_phrase: bool) -> Option<(Proposition, Vec<Faute>)> {
    let (valeur, phrase, sur) = lire_champ(donnees, cle);
    if valeur.is_null() {
        return None;
    }
    let (mut p, mut f) = (Proposition::new(cle, libelle.clone(), Value::Null), vec![]);
    let absente = |v: String| grave(cle, tr!("« {0} » : « {1} » n'apparaît pas dans le texte", libelle, v));
    let identifiant = matches!(sorte, "facture" | "commande" | "suivi");
    if sorte == "nombre" {
        let Some(n) = c::lire_nombre(&valeur) else { return Some((p, vec![grave(cle, tr!("« {0} » : « {1} » n'est pas un nombre", libelle, afficher(&valeur)))])) };
        p.valeur = arrondi(n, 2).into();
        if texte.is_some_and(|t| !c::nombre_present(n, t)) {
            f.push(grave(cle, tr!("« {0} » : {1} n'apparaît pas dans le texte", libelle, euro(n))));
        }
    } else if sorte == "date" {
        let d = c::lire_date_ia(&valeur);
        p.valeur = json!(d.map(iso));
        for m in c::controler_date(&valeur, texte, aujourd_hui, 3) {
            f.push(Faute { cle: cle.into(), grave: d.is_none() || m.contains(&tr!("n'apparaît pas")), message: tr!("« {0} » : {1}", libelle, m) });
        }
    } else {
        let v = afficher(&valeur).trim().to_string();
        if identifiant {
            f.extend(c::controler_format(sorte, &v).map(|m| faute(cle, m)));
        }
        if texte.is_some_and(|t| if identifiant { !c::identifiant_present(&v, t) } else { !c::texte_present(&v, t, 0.8) }) {
            f.push(absente(v.clone()));
        }
        p.valeur = v.into();
    }
    if let Some(t) = texte {
        let position = if phrase.is_empty() { None } else { c::localiser(&phrase, t) };
        if phrase.is_empty() {
            if exiger_phrase {
                f.push(faute(cle, tr!("« {0} » : indique la phrase exacte du texte où tu l'as trouvé", libelle)));
            }
        } else if position.is_none() {
            f.push(faute(cle, tr!("« {0} » : la phrase citée (« {1} ») n'apparaît pas dans le texte", libelle, debut(&phrase, 80))));
        } else if !c::phrase_contient(&phrase, &valeur, if identifiant { "identifiant" } else { sorte }) {
            f.push(faute(cle, tr!("« {0} » : la valeur « {1} » ne figure pas dans la phrase citée", libelle, afficher(&valeur))));
        }
        p.position = position.or_else(|| c::localiser(&afficher(&valeur), t));
    }
    if !sur {
        f.push(faute(cle, tr!("« {0} » : tu as indiqué un doute ; relis le texte et confirme ou mets null", libelle)));
    }
    Some((p, f))
}
