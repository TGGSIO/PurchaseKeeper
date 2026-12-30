//! Catégorie proposée d'après le nom d'un article (simple liste de mots-clés).

use crate::factures::magasins::CATEGORIES;
use crate::outils::sans_accents;
use regex::Regex;
use std::sync::LazyLock;

/// Nom de la catégorie la plus probable, ou rien.
pub fn categorie_probable(nom: &str) -> &'static str {
    static REGLES: LazyLock<Vec<(&str, Regex)>> = LazyLock::new(|| CATEGORIES.iter().map(|(n, m)| (*n, Regex::new(m).unwrap())).collect());
    let t = sans_accents(nom);
    REGLES.iter().find(|r| r.1.is_match(&t)).map_or("", |r| r.0)
}
