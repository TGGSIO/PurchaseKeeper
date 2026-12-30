//! Achats : liste filtrée, ajout, duplication, suppression, photos.

use crate::base::{maintenant, Base, ETATS_POSSEDES};
use crate::erreur::{Erreur, Genre, R};
use crate::i18n::donnee;
use crate::json::*;
use crate::outils::*;
use crate::{chemins, corbeille, p, projets, regles, securite, tr};
use std::path::Path;

/// Champs modifiables d'un achat.
pub const CHAMPS: [&str; 35] = [
    "nom", "categorie_id", "marque", "modele", "numero_serie", "date_achat", "date_reception", "prix_ttc", "tva", "magasin_id", "numero_commande",
    "moyen_paiement", "en_ligne", "occasion", "garantie_commerciale_mois", "lieu_stockage", "etat", "notes", "lien", "valeur_manuelle", "etat_physique",
    "pret_a", "pret_retour", "reception_a_confirmer", "quantite", "champs_supposes", "titre_facture", "commande_id", "prix_unitaire", "part_frais", "lot",
    "valeur_manuelle_type", "valeur_manuelle_date", "valeur_manuelle_note", "montants_a_confirmer",
];
/// Champs remplis par une supposition (IA ou réglage par défaut), pas lus sur la facture.
pub fn supposes(achat: &Value) -> Vec<String> {
    s(achat, "champs_supposes").split(',').filter(|c| !c.is_empty()).map(str::to_string).collect()
}
pub fn definir_supposes(db: &Base, achat: i64, mut champs: Vec<String>) -> R<()> {
    champs.sort();
    champs.dedup();
    db.modifier("achats", achat, &json!({"champs_supposes": champs.join(",")}))
}
pub const MOYENS_PAIEMENT: [&str; 11] = ["Carte bancaire", "PayPal", "Virement", "Espèces", "Chèque", "Apple Pay", "Google Pay", "Paiement en plusieurs fois",
    "Carte cadeau", "Paiement à la livraison", "Autre"];

const SELECT: &str = "SELECT a.*, c.nom AS categorie, m.nom AS magasin FROM achats a LEFT JOIN categories c ON c.id = a.categorie_id LEFT JOIN magasins m ON m.id = a.magasin_id";

/// Filtres de la liste ; un champ vide ne filtre pas.
#[derive(Default, serde::Deserialize)]
#[serde(default)]
pub struct Filtres {
    /// Sans accents ni majuscules ; « projet:Clio » ne garde que les achats de ce projet (« projet:sans » : sans projet).
    pub recherche: String,
    pub categorie_id: Option<i64>,
    pub magasin_id: Option<i64>,
    pub annee: Option<i64>,
    pub etat: Option<String>,
    pub occasion: Option<bool>,
}
pub fn lister(db: &Base, f: &Filtres) -> R<Vec<Value>> {
    let (recherche, projet) = projets::extraire_filtre(&f.recherche);
    let (mut conditions, mut params): (Vec<String>, Vec<Value>) = (vec![], vec![]);
    let mut si = |c: &str, v: Option<Value>| if let Some(v) = v { conditions.push(c.into()); params.push(v); };
    si("a.categorie_id = ?", f.categorie_id.filter(|x| *x != 0).map(Into::into));
    si("a.magasin_id = ?", f.magasin_id.filter(|x| *x != 0).map(Into::into));
    si("substr(a.date_achat, 1, 4) = ?", f.annee.filter(|x| *x != 0).map(|a| a.to_string().into()));
    si("a.etat = ?", f.etat.clone().filter(|x| !x.is_empty()).map(Into::into));
    si("a.occasion = ?", f.occasion.map(|o| i64::from(o).into()));
    let ou = if conditions.is_empty() { String::new() } else { format!(" WHERE {}", conditions.join(" AND ")) };
    let mut lignes = db.tous(&format!("{SELECT}{ou} ORDER BY COALESCE(a.date_achat, '') DESC, a.id DESC"), &params)?;
    let cherche = sans_accents(&recherche);
    let mots: Vec<&str> = cherche.split_whitespace().collect();
    if !mots.is_empty() {
        lignes.retain(|a| {
            let champs = ["nom", "marque", "modele", "numero_serie", "categorie", "magasin", "numero_commande", "lieu_stockage", "notes", "etat"].map(|c| s(a, c));
            let texte = sans_accents(&format!("{} {} {}", champs.join(" "), donnee(s(a, "categorie")), donnee(s(a, "etat"))));
            mots.iter().all(|m| texte.contains(m))
        });
    }
    if let Some(nom) = projet {
        let ids = projets::achats_correspondants(db, &nom)?;
        lignes.retain(|a| ids.contains(&i(a, "id")));
    }
    Ok(lignes)
}
pub fn lire(db: &Base, achat: i64) -> R<Option<Value>> {
    db.un(&format!("{SELECT} WHERE a.id = ?"), p![achat])
}
pub fn annees(db: &Base) -> R<Vec<i64>> {
    let l = db.tous("SELECT DISTINCT substr(date_achat, 1, 4) AS an FROM achats WHERE date_achat IS NOT NULL AND date_achat != '' ORDER BY an DESC", &[])?;
    Ok(l.iter().filter_map(|l| s(l, "an").parse().ok()).collect())
}

/// Crée ou modifie un achat. Seuls les champs connus sont pris en compte.
pub fn enregistrer(db: &Base, donnees: &Value, achat: Option<i64>) -> R<i64> {
    let mut d = Map::new();
    for c in CHAMPS {
        if let Some(v) = donnees.get(c) {
            d.insert(c.into(), if matches!(c, "en_ligne" | "occasion") { i64::from(vrai(v)).into() } else { v.clone() });
        }
    }
    let quand = maintenant();
    d.insert("modifie_le".into(), quand.clone().into());
    if let Some(ident) = achat {
        db.modifier("achats", ident, &Value::Object(d))?;
        return Ok(ident);
    }
    d.entry("nom").or_insert_with(|| tr!("Sans nom").into());
    d.insert("cree_le".into(), quand.into());
    db.inserer("achats", &Value::Object(d))
}
/// Copie un achat (sans numéro de série, photos, factures, retour ni vente).
pub fn dupliquer(db: &Base, achat: i64) -> R<i64> {
    let Some(mut d) = db.lire("achats", achat)? else { return Err(Erreur::autre("achat introuvable")) };
    let m = d.as_object_mut().unwrap();
    for c in ["numero_serie", "valeur_manuelle", "pret_a", "pret_retour", "commande_id", "part_frais", "valeur_manuelle_type", "valeur_manuelle_date", "valeur_manuelle_note"] {
        m.shift_remove(c);
    }
    d["nom"] = tr!("{0} (copie)", s(&d, "nom")).into();
    if ["vendu", "donné", "prêté"].contains(&s(&d, "etat")) {
        d["etat"] = "en service".into();
    }
    db.ensemble(|| enregistrer(db, &d, None))
}
/// Supprime l'achat et ses photos. Les factures restent dans la section Factures.
pub fn supprimer(db: &Base, achat: i64) -> R<()> {
    db.ensemble(|| {
        for sql in ["SELECT fichier FROM photos WHERE achat_id = ?", "SELECT p.fichier FROM sav_pieces p JOIN sav_dossiers d ON d.id = p.dossier_id WHERE d.achat_id = ?",
            "SELECT fichier FROM documents WHERE achat_id = ?"] {
            db.tous(sql, p![achat])?.iter().for_each(|f| effacer(s(f, "fichier")));
        }
        db.supprimer("achats", achat)
    })
}
/// Efface un fichier rangé dans les données (mis de côté pendant une suppression annulable).
pub fn effacer(relatif: &str) {
    if let Some(c) = chemins::absolu(relatif) {
        corbeille::effacer(&c);
    }
}

// ── Fichiers liés ──

/// Traduit une erreur de disque en une phrase simple (clé USB retirée, disque plein…).
pub fn fichier_lisible<T>(source: &Path, resultat: R<T>) -> R<T> {
    use std::io::ErrorKind::*;
    resultat.map_err(|e| {
        let raison = match e.genre {
            Genre::Fichier(NotFound) => tr!("fichier introuvable"),
            Genre::Fichier(StorageFull) => tr!("il n'y a plus de place sur le disque"),
            Genre::Fichier(PermissionDenied) => tr!("accès refusé"),
            Genre::Fichier(_) => e.texte,
            _ => return e,
        };
        Erreur::refus(tr!("« {0} » n'a pas pu être lu ou copié ({1}). Rien n'a été enregistré.", chemins::nom(source), raison))
    })
}
/// Nom du fichier tel que l'utilisateur l'a déposé, même après un passage par la file « À vérifier ».
pub fn nom_d_origine(chemin: &Path) -> String {
    let nom = chemins::nom(chemin);
    if chemin.parent() == Some(&chemins::dossier_donnees().join(chemins::ATTENTE)) { nom.strip_prefix("attente_").unwrap_or(&nom).into() } else { nom }
}
/// Copie un fichier dans le dossier des données et renvoie son chemin relatif.
pub fn copier_fichier(source: &Path, sous_dossier: &str, prefixe: &str) -> R<String> {
    let dossier = chemins::dossier_donnees().join(sous_dossier);
    fichier_lisible(source, std::fs::create_dir_all(&dossier).map_err(Into::into))?;
    let nom = nom_fichier_sur(&format!("{prefixe}_{}", nom_d_origine(source)), 80);
    let (mut cible, mut numero) = (dossier.join(&nom), 1);
    let (racine, suffixe) = nom.rsplit_once('.').filter(|x| !x.0.is_empty()).map_or((nom.as_str(), String::new()), |(a, b)| (a, format!(".{b}")));
    while cible.exists() {
        cible = dossier.join(format!("{racine}_{numero}{suffixe}"));
        numero += 1;
    }
    fichier_lisible(source, securite::copier(source, &cible))?; // chiffré si la sécurité est active
    corbeille::copie(&cible); // retiré si la suite de l'enregistrement échoue
    Ok(format!("{sous_dossier}/{}", chemins::nom(&cible)))
}
pub fn ajouter_photo(db: &Base, achat: i64, source: &Path) -> R<i64> {
    db.ensemble(|| {
        let relatif = copier_fichier(source, "photos", &format!("achat{achat}"))?;
        db.inserer("photos", &json!({"achat_id": achat, "fichier": relatif}))
    })
}
pub fn supprimer_photo(db: &Base, photo: i64) -> R<()> {
    db.ensemble(|| {
        let Some(l) = db.lire("photos", photo)? else { return Ok(()) };
        effacer(s(&l, "fichier"));
        db.supprimer("photos", photo)
    })
}
pub fn photos(db: &Base, achat: i64) -> R<Vec<Value>> {
    db.tous("SELECT * FROM photos WHERE achat_id = ? ORDER BY id", p![achat])
}
pub fn factures_liees(db: &Base, achat: i64) -> R<Vec<Value>> {
    db.tous("SELECT f.*, m.nom AS magasin FROM factures f JOIN achat_factures af ON af.facture_id = f.id LEFT JOIN magasins m ON m.id = f.magasin_id \
             WHERE af.achat_id = ? ORDER BY f.id", p![achat])
}

pub fn garantie(achat: &Value, aujourd_hui: chrono::NaiveDate) -> regles::Garantie {
    regles::garantie(en_date(s(achat, "date_achat")), en_date(s(achat, "date_reception")), b(achat, "occasion"), io(achat, "garantie_commerciale_mois"), aujourd_hui)
}
/// Objets encore à moi (ni vendus, ni donnés, ni renvoyés et remboursés).
pub fn possedes(db: &Base) -> R<Vec<Value>> {
    db.tous(&format!("{SELECT} WHERE a.etat IN (?, ?, ?, ?, ?) AND a.retour_statut NOT IN ('renvoye', 'remboursement_attendu', 'rembourse') ORDER BY a.prix_ttc DESC"),
        &ETATS_POSSEDES.map(Value::from))
}
