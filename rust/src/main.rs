//! PurchaseKeeper, version Rust : point d'entrée.
#![cfg_attr(not(test), windows_subsystem = "windows")]
#![allow(dead_code)]

mod alerte_garantie;
mod api;
mod api_donnees;
mod api_factures;
mod api_fiche;
mod base;
mod chemins;
mod colis;
mod achats;
mod copie_disque;
mod corbeille;
mod dossiers;
mod echanges;
mod excel;
mod erreur;
mod evenements;
mod factures;
mod fenetre;
mod i18n;
mod ia;
mod json;
mod lancement;
#[macro_use]
mod outils;
mod ocr;
mod pdf;
mod projets;
mod regles;
mod sav;
mod schema;
mod securite;
mod stats;
mod suggestions;
mod systeme;
mod traitement;
mod veille;
#[cfg(debug_assertions)]
mod serveur_essai;
#[cfg(test)]
mod essais;

fn main() {
    std::process::exit(lancement::principal());
}
