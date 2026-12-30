//! Une seule sorte d'erreur pour toute l'appli : sa nature (pour réagir) et son texte (pour l'afficher).

use std::fmt;

#[derive(Debug, Clone, PartialEq)]
pub enum Genre {
    Autre,
    /// Un fichier chiffré ou la base ont été demandés alors que l'appli est verrouillée.
    Verrouille,
    /// Mot de passe refusé, avec les secondes à attendre avant le prochain essai.
    MotDePasse(i64),
    TropDEssais(i64),
    /// Fichier chiffré devenu illisible (disque en fin de vie, copie coupée).
    FichierAbime,
    /// Fichier que Windows refuse de lire ou d'écrire.
    Fichier(std::io::ErrorKind),
    Base,
    /// Refus attendu, à afficher tel quel (saisie incomplète, sauvegarde invalide…).
    Refus,
    SecretRequis,
    /// Ollama absent, éteint, modèle manquant, délai dépassé.
    IaIndisponible,
    /// Le modèle a répondu autre chose que du JSON : on peut lui demander de se corriger.
    IaIllisible,
    /// Bouton « Annuler ».
    Annule,
}

#[derive(Debug, Clone)]
pub struct Erreur {
    pub genre: Genre,
    pub texte: String,
}

pub type R<T> = Result<T, Erreur>;

impl Erreur {
    pub fn new(genre: Genre, texte: impl Into<String>) -> Self {
        Self { genre, texte: texte.into() }
    }
    pub fn refus(texte: impl Into<String>) -> Self {
        Self::new(Genre::Refus, texte)
    }
    pub fn autre(texte: impl Into<String>) -> Self {
        Self::new(Genre::Autre, texte)
    }
    /// Nom de l'erreur sans aucune donnée (pour le journal).
    pub fn nature(&self) -> String {
        format!("{:?}", self.genre)
    }
}

impl fmt::Display for Erreur {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.texte)
    }
}
impl std::error::Error for Erreur {}

impl From<std::io::Error> for Erreur {
    fn from(e: std::io::Error) -> Self {
        Self::new(Genre::Fichier(e.kind()), e.to_string())
    }
}
impl From<rusqlite::Error> for Erreur {
    fn from(e: rusqlite::Error) -> Self {
        Self::new(Genre::Base, e.to_string())
    }
}
impl From<serde_json::Error> for Erreur {
    fn from(e: serde_json::Error) -> Self {
        Self::autre(e.to_string())
    }
}
