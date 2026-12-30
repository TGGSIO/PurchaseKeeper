//! Messages envoyés par le moteur à la page, sans qu'elle ait rien demandé (avancement, notification, base modifiée…).

use crate::json::*;
use std::sync::OnceLock;

type Envoi = Box<dyn Fn(String) + Send + Sync>;
static ENVOI: OnceLock<Envoi> = OnceLock::new();

/// La fenêtre se branche ici ; sans elle (essais), les messages sont ignorés.
pub fn brancher(envoi: Envoi) {
    let _ = ENVOI.set(envoi);
}
pub fn envoyer(nom: &str, donnees: Value) {
    if let Some(e) = ENVOI.get() {
        e(json!([nom, donnees]).to_string());
    }
}
/// Bulle en bas de la fenêtre. `actions` : [libellé, nom de l'action, paramètre].
pub fn message(texte: &str, niveau: &str, duree: i64, actions: Value) {
    envoyer("message", json!({"texte": texte, "niveau": niveau, "duree": duree, "actions": actions}));
}
/// Les achats ou les factures ont changé : la page se met à jour.
pub fn modifie() {
    envoyer("modifie", Value::Null);
}
