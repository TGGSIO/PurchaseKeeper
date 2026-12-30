//! La fiche d'un achat, « Si ça tombe en panne », les dossiers SAV et les deux dossiers PDF (assurance et panne).

use crate::api::{decrire_relatif, fichiers_de, jeton, ouverte, supprimer_avec_annulation, texte_de};
use crate::api_donnees::{choix_categories, icone_categorie, part_restante};
use crate::base::{maintenant, Base};
use crate::erreur::{Erreur, R};
use crate::evenements::{self, message};
use crate::factures::{automatique, commandes, enregistrement};
use crate::fenetre::{self, Ev};
use crate::i18n::{donnee, majuscule, origine};
use crate::json::*;
use crate::outils::*;
use crate::{achats, dossiers, lancement, p, regles, sav, tr};
use parking_lot::Mutex;
use std::path::{Path, PathBuf};
use std::sync::mpsc::{channel, Sender};
use std::time::Duration;

const ETATS: [&str; 7] = ["en service", "stocké", "prêté", "en panne", "en réparation", "vendu", "donné"];

pub fn appeler(nom: &str, p: &Value) -> Option<R<Value>> {
    let rien = |r: R<()>| r.map(|()| Value::Null);
    Some(match nom {
        "fiche" => fiche(io(p, "id")),
        "fiche_infos" => Ok(infos(p)),
        "detacher_projets" => rien(ouverte().and_then(|db| {
            liste(p, "creation").iter().try_for_each(|x| crate::projets::detacher(&db, x[0].as_i64().unwrap_or(0), x[1].as_i64().unwrap_or(0)))?;
            evenements::modifie();
            Ok(())
        })),
        "montant" => Ok(lire_saisie(s(p, "texte")).map_or_else(|| s(p, "texte").to_string(), |x| decimal(Some(x))).into()),
        "fiche_fichiers" => fichiers(i(p, "id")),
        "fiche_enregistrer" => enregistrer(p),
        "fiche_dupliquer" => ouverte().and_then(|db| achats::dupliquer(&db, i(p, "id"))).map(|x| { evenements::modifie(); x.into() }),
        "fiche_supprimer" => rien(supprimer(i(p, "id"))),
        "fiche_annuler_creation" => annuler_creation(i(p, "id")),
        "fiche_annuler_reanalyse" => annuler_reanalyse(i(p, "id")),
        "photos_ajouter" => ajouter(p, |db, f| achats::ajouter_photo(db, i(p, "id"), f).map(|_| ()), |n| format!("{}.", pluriel_m(n, "photo ajoutée", "photos ajoutées"))),
        "photo_retirer" => rien(ouverte().and_then(|db| supprimer_avec_annulation(&db, &tr!("Photo retirée."), || achats::supprimer_photo(&db, i(p, "photo"))))),
        "factures_joindre" => ajouter(p, |db, f| enregistrement::joindre_fichier(db, i(p, "id"), f).map(|_| ()), |n| format!("{}.", pluriel_m(n, "facture ajoutée", "factures ajoutées"))),
        "facture_delier" => ouverte().and_then(|db| {
            db.executer("DELETE FROM achat_factures WHERE achat_id = ? AND facture_id = ?", p![i(p, "id"), i(p, "facture")])?;
            evenements::modifie();
            message(&tr!("Facture déliée (elle reste dans la page Factures)."), "ok", 0, Value::Null);
            Ok(Value::Null)
        }),
        "factures_a_lier" => a_lier(i(p, "id")),
        "facture_lier" => rien(ouverte().and_then(|db| enregistrement::lier(&db, i(p, "id"), i(p, "facture")))),
        "panne" => panne(i(p, "id")),
        "panne_pdf" => panne_pdf(p),
        "sav_fiche" => sav_fiche(io(p, "id"), io(p, "achat")),
        "sav_enregistrer" => sav_enregistrer(p),
        "sav_note" => rien(ouverte().and_then(|db| sav::ajouter_note(&db, i(p, "id"), s(p, "texte")))),
        "sav_joindre" => ajouter(p, |db, f| sav::ajouter_piece(db, i(p, "id"), f).map(|_| ()), |n| format!("{}.", pluriel_m(n, "pièce jointe ajoutée", "pièces jointes ajoutées"))),
        "sav_piece_retirer" => rien(ouverte().and_then(|db| supprimer_avec_annulation(&db, &tr!("Pièce jointe retirée."), || sav::supprimer_piece(&db, i(p, "piece"))))),
        "assurance" => assurance(),
        "assurance_compte" => compter(p),
        "assurance_manques" => manques(s(p, "cle")),
        "assurance_pdf" => assurance_pdf(p),
        "dossier_page" => Ok(PAGE.lock().as_ref().map_or(Value::Null, |x| x.contenu.clone())),
        "dossier_pret" => {
            if let Some(x) = PAGE.lock().take() {
                let _ = x.sortie.send(liste(p, "places").to_vec());
            }
            Ok(Value::Null)
        }
        _ => return None,
    })
}
pub fn oublier() {
    *PAGE.lock() = None;
}
/// Ajoute des fichiers, tous ou aucun, puis le dit.
fn ajouter(p: &Value, faire: impl Fn(&Base, &Path) -> R<()>, dire: impl Fn(i64) -> String) -> R<Value> {
    let (db, l) = (ouverte()?, fichiers_de(p, "fichiers"));
    if !l.is_empty() {
        db.ensemble(|| l.iter().try_for_each(|f| faire(&db, f)))?;
        evenements::modifie();
        message(&dire(l.len() as i64), "ok", 0, Value::Null);
    }
    Ok(Value::Null)
}

// ── Fiche d'un achat ────────────────────────────────────────────────────────

/// Les champs de la fiche, écrits comme on les saisit.
fn champs(a: &Value, nouveau: bool) -> Value {
    let entier = |k: &str| io(a, k).filter(|x| *x != 0).map_or(String::new(), |x| x.to_string());
    json!({
        "nom": s(a, "nom"), "categorie_id": a["categorie_id"], "marque": s(a, "marque"), "modele": s(a, "modele"), "numero_serie": s(a, "numero_serie"), "quantite": i(a, "quantite").max(1).to_string(), "lot": entier("lot"),
        "prix_ttc": decimal(f(a, "prix_ttc")), "tva": decimal(f(a, "tva")), "date_achat": if nouveau { date_fr(Some(aujourd_hui())) } else { date_ou_vide(s(a, "date_achat")) }, "date_reception": date_ou_vide(s(a, "date_reception")),
        "magasin": s(a, "magasin"), "numero_commande": s(a, "numero_commande"), "moyen_paiement": donnee(s(a, "moyen_paiement")), "occasion": i64::from(b(a, "occasion")), "etat": if b(a, "etat") { s(a, "etat") } else { "en service" }, "en_ligne": b(a, "en_ligne"),
        "garantie_commerciale_mois": entier("garantie_commerciale_mois"), "lieu_stockage": s(a, "lieu_stockage"), "lien": s(a, "lien"), "notes": s(a, "notes"),
        "reception_a_confirmer": b(a, "reception_a_confirmer"), "montants_a_confirmer": s(a, "montants_a_confirmer"), "supposes": achats::supposes(a),
    })
}
fn fiche(id: Option<i64>) -> R<Value> {
    let db = ouverte()?;
    let a = match id {
        Some(x) => achats::lire(&db, x)?.ok_or_else(|| Erreur::refus(tr!("Ce dossier n'existe plus : son achat a été supprimé.")))?,
        None => Value::Null,
    };
    let mut paiements = vec![json!(["", ""])];
    paiements.extend(achats::MOYENS_PAIEMENT.iter().map(|m| json!([m, donnee(m)])));
    let part = n(&a, "part_frais");
    let avant = f(&a, "prix_ttc").filter(|_| part != 0.0).map(|prix| {
        // Prix payé = prix écrit sur la facture − sa part de remise (rabais) + sa part de port.
        let quoi = if part < 0.0 { tr!("remise ou rabais {0}", euro(-part)) } else { tr!("port {0}", euro(part)) };
        tr!("Prix avant remise : {0} ; {1} : {2}", euro(arrondi(prix - part, 2)), if part < 0.0 { tr!("déduit") } else { tr!("ajouté") }, quoi)
    });
    let mut r = json!({
        "id": id, "champs": champs(&a, id.is_none()), "titre_facture": s(&a, "titre_facture"), "avant_remise": avant,
        "choix": {"categories": choix_categories(&db, tr!("Aucune"))?, "magasins": db.tous("SELECT nom FROM magasins ORDER BY nom COLLATE NOCASE", &[])?.iter().map(|m| m["nom"].clone()).collect::<Vec<_>>(), "paiements": paiements,
            "etats": ETATS.iter().map(|e| json!([e, majuscule(&donnee(e))])).collect::<Vec<_>>()},
    });
    if let Some(x) = id {
        if let Some(c) = automatique::creation_de_l_achat(&db, x)? {
            r["creation"] = json!({"texte": tr!("Créé automatiquement le {0} à partir de « {1} ».", date_fr_t(debut(s(&c, "date"), 10)), s(&c, "fichier")),
                "question": tr!("Supprimer ce que l'appli a créé à partir de « {0} » ({1}) : achats, facture et colis ?", s(&c, "fichier"), s(&c, "resume"))});
        }
        r["commande"] = ligne_commande(&db, x)?.into();
        r["reanalyser"] = achats::factures_liees(&db, x)?.iter().any(|f| b(f, "fichier")).into();
        if let Some(n) = commandes::reanalyse_active(&db, x)? {
            let quand = db.lire("reanalyses", n)?.unwrap_or_default();
            r["reanalyse"] = json!({"id": n, "aide": tr!("Remettre la facture et ses achats comme avant le {0}", date_fr_t(debut(s(&quand, "date"), 10)))});
        }
        r["fichiers"] = fichiers_de_l_achat(&db, x)?;
    }
    Ok(r)
}
/// La commande dont l'achat fait partie, en une phrase.
fn ligne_commande(db: &Base, achat: i64) -> R<String> {
    let Some(g) = commandes::de_l_achat(db, achat)? else { return Ok(String::new()) };
    let (c, articles) = (&g["commande"], liste(&g, "articles"));
    let ou = |t: &str, sinon: String| if t.is_empty() { sinon } else { t.to_string() };
    let mut texte = tr!("Commande {0} ({1}) : {2}, total {3}", ou(s(c, "numero"), tr!("sans numéro")), ou(s(c, "magasin"), tr!("magasin inconnu")), pluriel(articles.len() as i64, "article"), euro(n(&g, "total")));
    let autres: Vec<&Value> = articles.iter().filter(|a| i(a, "id") != achat).collect();
    if !autres.is_empty() {
        let noms: Vec<String> = autres.iter().take(4).map(|a| s(a, "nom").to_string() + &if b(a, "date_reception") { tr!(" (reçu le {0})", date_fr_t(s(a, "date_reception"))) } else { String::new() }).collect();
        texte += &(tr!(", avec ") + &noms.join(", ") + if autres.len() > 4 { "…" } else { "" });
    }
    Ok(texte + ".")
}
/// Garantie, retour et prix, recalculés à chaque frappe.
fn infos(p: &Value) -> Value {
    let (achat, reception, jour) = (lire_date(s(p, "date_achat")), lire_date(s(p, "date_reception")), aujourd_hui());
    let g = regles::garantie(achat, reception, i(p, "occasion") == 1, entier(p, "garantie_commerciale_mois"), jour);
    let (niveau, retour) = regles::info_retour(b(p, "en_ligne"), reception, jour);
    json!({"garantie": [g.texte, g.niveau], "part": part_restante(&g), "retour": [retour, if niveau == "depasse" { "gris" } else { niveau }], "prix": lire_saisie(s(p, "prix_ttc")).map_or_else(|| tr!("prix inconnu"), euro)})
}
fn entier(p: &Value, k: &str) -> Option<i64> {
    lire_saisie(s(p, k)).map(|x| x as i64)
}
fn fichiers(id: i64) -> R<Value> {
    fichiers_de_l_achat(&*ouverte()?, id)
}
fn fichiers_de_l_achat(db: &Base, id: i64) -> R<Value> {
    let photos: Vec<Value> = achats::photos(db, id)?.iter().map(|x| { let mut d = decrire_relatif(s(x, "fichier")); d["id"] = x["id"].clone(); d }).collect();
    let factures: Vec<Value> = achats::factures_liees(db, id)?.iter().map(|x| {
        let mut nom = if s(x, "nature") == "justificatif" { tr!("Justificatif d'achat (pas une facture TVA)") } else { format!("{} {}", if b(x, "magasin") { s(x, "magasin").into() } else { tr!("Facture") }, s(x, "numero_facture")).trim().to_string() };
        if b(x, "nom_original") {
            nom += &format!(" ({})", s(x, "nom_original"));
        }
        json!({"id": x["id"], "icone": "factures", "nom": nom, "detail": date_fr_t(s(x, "date_facture")), "valeur": f(x, "total_ttc").map_or(String::new(), euro), "fichier": if b(x, "fichier") { crate::api_factures::fichier_facture(x) } else { Value::Null }})
    }).collect();
    Ok(json!({"photos": photos, "factures": factures}))
}
/// Ce que contient la fiche, tel qu'il serait enregistré.
fn donnees(c: &Value) -> R<Value> {
    let date = |k: &str| -> R<Value> {
        match s(c, k).trim() {
            "" => Ok(Value::Null),
            t => lire_date(t).map(|d| iso(d).into()).ok_or_else(|| Erreur::refus(tr!("Date illisible : « {0} » (format JJ/MM/AAAA).", t))),
        }
    };
    let mut supposes: Vec<&str> = liste(c, "supposes").iter().filter_map(Value::as_str).collect();
    supposes.sort_unstable();
    let reception = date("date_reception")?;
    Ok(json!({
        "nom": texte_de(c, "nom"), "categorie_id": c["categorie_id"], "marque": texte_de(c, "marque"), "modele": texte_de(c, "modele"), "numero_serie": texte_de(c, "numero_serie"),
        "date_achat": date("date_achat")?, "reception_a_confirmer": i64::from(b(c, "reception_a_confirmer") && !reception.is_null()), "date_reception": reception,
        "prix_ttc": lire_saisie(s(c, "prix_ttc")), "tva": lire_saisie(s(c, "tva")), "magasin": texte_de(c, "magasin"), "numero_commande": texte_de(c, "numero_commande"), "moyen_paiement": origine(&texte_de(c, "moyen_paiement")),
        "en_ligne": b(c, "en_ligne"), "occasion": i(c, "occasion") == 1, "garantie_commerciale_mois": entier(c, "garantie_commerciale_mois"), "lieu_stockage": texte_de(c, "lieu_stockage"), "etat": c["etat"], "notes": texte_de(c, "notes"),
        "lien": texte_de(c, "lien"), "quantite": entier(c, "quantite").unwrap_or(1).max(1), "lot": entier(c, "lot"), "champs_supposes": supposes.join(","), "montants_a_confirmer": ou_nul(s(c, "montants_a_confirmer")),
    }))
}
fn enregistrer(p: &Value) -> R<Value> {
    let db = ouverte()?;
    let mut d = donnees(&p["champs"])?;
    let nom = s(&d, "nom").to_string();
    if nom.is_empty() {
        return Err(Erreur::refus(tr!("Le nom est obligatoire.")));
    }
    // Supprimé entre-temps depuis la liste : la saisie recrée l'achat. Sinon, seulement ce qui a été changé ici : l'état mis par
    // un dossier SAV ou la marque trouvée par l'IA restent.
    let id = match io(p, "id") { Some(x) if db.lire("achats", x)?.is_some() => Some(x), _ => None };
    if id.is_some() {
        let avant = donnees(&p["initiales"])?;
        d.as_object_mut().unwrap().retain(|k, v| *v != avant[k.as_str()]);
    }
    let x = db.ensemble(|| { // un fichier illisible : rien n'est enregistré, la fiche reste ouverte
        if let Some(m) = d.as_object_mut().unwrap().remove("magasin") {
            let m = m.as_str().unwrap_or("").to_string();
            d["magasin_id"] = if m.is_empty() { Value::Null } else { json!(db.id_magasin(&m, true)?) };
        }
        let x = achats::enregistrer(&db, &d, id)?;
        fichiers_de(p, "photos").iter().try_for_each(|f| achats::ajouter_photo(&db, x, f).map(|_| ()))?;
        fichiers_de(p, "factures").iter().try_for_each(|f| enregistrement::joindre_fichier(&db, x, f).map(|_| ()))?;
        liste(p, "lier").iter().filter_map(Value::as_i64).try_for_each(|f| enregistrement::lier(&db, x, f))?;
        Ok(x)
    })?;
    evenements::modifie();
    message(&tr!("Achat « {0} » enregistré.", nom), "ok", 0, Value::Null);
    Ok(x.into())
}
fn supprimer(id: i64) -> R<()> {
    let db = ouverte()?;
    let Some(a) = db.lire("achats", id)? else { return Ok(()) };
    supprimer_avec_annulation(&db, &tr!("« {0} » supprimé (les factures liées restent dans la page Factures).", s(&a, "nom")), || achats::supprimer(&db, id))
}
fn annuler_creation(id: i64) -> R<Value> {
    let db = ouverte()?;
    if let Some(c) = automatique::creation_de_l_achat(&db, id)? {
        automatique::annuler(&db, i(&c, "id"))?;
        evenements::modifie();
        message(&tr!("Création automatique annulée."), "ok", 0, Value::Null);
    }
    Ok(Value::Null)
}
fn annuler_reanalyse(id: i64) -> R<Value> {
    let fait = commandes::annuler_reanalyse(&*ouverte()?, id)?;
    evenements::modifie();
    message(&if fait { tr!("Ré-analyse annulée : tout est comme avant.") } else { tr!("Déjà annulée.") }, if fait { "ok" } else { "orange" }, 0, Value::Null);
    Ok(Value::Null)
}
fn a_lier(id: i64) -> R<Value> {
    let db = ouverte()?;
    let ou = |t: &str, sinon: String| if t.is_empty() { sinon } else { t.to_string() };
    Ok(db.tous("SELECT f.id, f.date_facture, f.numero_facture, f.total_ttc, m.nom AS magasin FROM factures f LEFT JOIN magasins m ON m.id = f.magasin_id \
                WHERE f.id NOT IN (SELECT facture_id FROM achat_factures WHERE achat_id = ?) ORDER BY f.date_facture DESC", p![id])?
        .iter().map(|l| json!([l["id"], format!("{}, {}, {}, {}", date_fr_t(s(l, "date_facture")), ou(s(l, "magasin"), "?".into()), ou(s(l, "numero_facture"), tr!("sans numéro")), euro(f(l, "total_ttc")))])).collect())
}

// ── « Si ça tombe en panne » ────────────────────────────────────────────────

fn panne(id: i64) -> R<Value> {
    let db = ouverte()?;
    let x = sav::fiche_panne(&db, id, aujourd_hui())?;
    let (a, g, m) = (&x.achat, &x.garantie, &x.magasin);
    let mut lignes = vec![json!([tr!("Garantie"), g.texte, g.niveau])];
    if g.fin_legale.is_some() {
        let mut detail = tr!("légale jusqu'au {0}", date_fr(g.fin_legale));
        if g.fin_commerciale.is_some() {
            detail += &tr!(", commerciale jusqu'au {0}", date_fr(g.fin_commerciale));
        }
        lignes.push(json!([tr!("Détail"), detail, "gris"]));
    }
    lignes.push(json!([tr!("Date d'achat"), date_fr_t(s(a, "date_achat")) + &if b(a, "date_reception") { tr!(" (reçu le {0})", date_fr_t(s(a, "date_reception"))) } else { String::new() }, ""]));
    lignes.push(json!([tr!("Numéro de série"), if b(a, "numero_serie") { s(a, "numero_serie").into() } else { tr!("non renseigné") }, ""]));
    if b(a, "numero_commande") {
        lignes.push(json!([tr!("Numéro de commande"), a["numero_commande"], ""]));
    }
    let contact: Vec<&str> = ["nom", "telephone", "email", "site", "adresse", "sav"].iter().map(|c| s(m, c)).filter(|t| !t.is_empty()).collect();
    lignes.push(if contact.is_empty() { json!([tr!("Magasin"), tr!("non renseigné"), "gris"]) } else { json!([tr!("Magasin"), contact.join("\n"), ""]) });
    let factures: Vec<Value> = x.factures.iter().map(|f| json!([tr!("Facture {0}", s(f, "numero_facture")).trim(), if b(f, "fichier") { crate::api_factures::fichier_facture(f) } else { Value::Null }])).collect();
    Ok(json!({"nom": a["nom"], "lignes": lignes, "factures": factures, "message": x.message, "mon_nom": db.param("mon_nom", ""), "avant": sav::avant_la_panne(), "a_decrire": sav::panne_a_decrire()}))
}
fn panne_pdf(p: &Value) -> R<Value> {
    let nom_objet = {
        let db = ouverte()?;
        if s(p, "message").contains(&sav::panne_a_decrire()) {
            return Err(Erreur::refus(tr!("Dites d'abord ce qui se passe.")));
        }
        db.lire("achats", i(p, "id"))?.map(|a| s(&a, "nom").to_string()).ok_or_else(|| Erreur::refus(tr!("Ce dossier n'existe plus : son achat a été supprimé.")))?
    };
    let nom_fichier = nom_fichier_sur(&format!("{}_{}.pdf", tr!("panne"), debut(&nom_objet, 60)), 80);
    let Some(chemin) = fenetre::enregistrer_sous(&tr!("Dossier de panne"), &nom_fichier, "pdf") else { return Ok(Value::Null) };
    let nom = texte_de(p, "nom");
    let contenu = {
        let db = ouverte()?;
        if nom != db.param("mon_nom", "") {
            db.definir_param("mon_nom", &nom)?;
        }
        dossiers::preparer_panne(&db, i(p, "id"), s(p, "message"), &nom)?
    };
    fabriquer(contenu, &chemin, "")
}

// ── Dossiers SAV ────────────────────────────────────────────────────────────

fn sav_fiche(id: Option<i64>, achat: Option<i64>) -> R<Value> {
    let db = ouverte()?;
    let d = match id {
        Some(x) => db.lire("sav_dossiers", x)?.ok_or_else(|| Erreur::refus(tr!("Ce dossier n'existe plus : son achat a été supprimé.")))?,
        None => json!({"achat_id": achat, "date_panne": iso(aujourd_hui()), "statut": "ouvert"}),
    };
    let mut r = json!({
        "id": id, "objets": db.tous("SELECT id, nom FROM achats ORDER BY nom COLLATE NOCASE", &[])?.iter().map(|a| json!([a["id"], a["nom"]])).collect::<Vec<_>>(), "statuts": sav::STATUTS.iter().map(|x| json!([x, majuscule(&donnee(x))])).collect::<Vec<_>>(),
        "champs": {"achat_id": d["achat_id"], "statut": s(&d, "statut"), "date_panne": date_ou_vide(s(&d, "date_panne")), "date_envoi": date_ou_vide(s(&d, "date_envoi")), "numero_dossier": s(&d, "numero_dossier"), "description": s(&d, "description")},
    });
    if let Some(x) = id {
        r["historique"] = sav::historique(&db, x)?.iter().map(|h| { let q = s(h, "date"); json!([format!("{} {}", date_fr_t(debut(q, 10)), q.get(11..16).unwrap_or("")), h["texte"]]) }).collect();
        r["pieces"] = sav::pieces(&db, x)?.iter().map(|f| { let mut d = decrire_relatif(s(f, "fichier")); d["id"] = f["id"].clone(); if b(f, "nom_original") { d["nom"] = f["nom_original"].clone(); } d }).collect();
    }
    Ok(r)
}
fn sav_enregistrer(p: &Value) -> R<Value> {
    let (db, c) = (ouverte()?, &p["champs"]);
    if let Some(x) = io(p, "id") {
        if db.lire("sav_dossiers", x)?.is_none() {
            message(&tr!("Ce dossier n'existe plus : son achat a été supprimé."), "orange", 0, Value::Null);
            return Ok(Value::Null);
        }
    }
    let Some(achat) = io(c, "achat_id") else { return Err(Erreur::refus(tr!("Choisissez l'objet concerné (ajoutez-le d'abord dans les Achats)."))) };
    let date = |k: &str| -> R<Option<String>> {
        match s(c, k).trim() { "" => Ok(None), t => lire_date(t).map(|d| Some(iso(d))).ok_or_else(|| Erreur::refus(tr!("Date illisible : « {0} » (format JJ/MM/AAAA).", t))) }
    };
    let d = json!({"date_panne": date("date_panne")?, "description": texte_de(c, "description"), "date_envoi": date("date_envoi")?, "numero_dossier": texte_de(c, "numero_dossier"), "statut": s(c, "statut")});
    let x = db.ensemble(|| {
        let x = match io(p, "id") {
            Some(x) => x,
            None => {
                let x = sav::creer(&db, achat, d["date_panne"].as_str(), s(&d, "description"))?;
                db.modifier("achats", achat, &json!({"etat": "en panne", "modifie_le": maintenant()}))?;
                x
            }
        };
        sav::modifier(&db, x, &d)?;
        Ok(x)
    })?;
    evenements::modifie();
    Ok(x.into())
}

// ── Dossier pour l'assurance ────────────────────────────────────────────────

fn provenance(a: &Value) -> String {
    [s(a, "magasin").to_string(), date_ou_vide(s(a, "date_achat"))].into_iter().filter(|x| !x.is_empty()).collect::<Vec<_>>().join(", ")
}
fn assurance() -> R<Value> {
    let db = ouverte()?;
    let tous = achats::possedes(&db)?;
    let mut objets = vec![];
    for a in &tous {
        let cherche = ["nom", "marque", "modele", "numero_serie", "magasin"].iter().map(|c| s(a, c)).collect::<Vec<_>>().join(" ");
        objets.push(json!({"id": a["id"], "nom": a["nom"], "detail": provenance(a), "prix": euro(f(a, "prix_ttc")), "cherche": sans_accents(&cherche).to_lowercase(), "a": dossiers::presents(&db, a)?}));
    }
    let manque = |cle: &str| objets.iter().filter(|o| !b(&o["a"], cle)).count() as i64;
    let (facture, photo, serie) = (manque("facture"), manque("photo"), manque("serie"));
    let ligne = |cle: &str, n: i64, texte: String, titre: String| (n > 0).then(|| json!({"cle": cle, "texte": texte, "titre": titre}));
    let manques: Vec<Value> = [
        ligne("facture", facture, tr!("{0} sans facture", pluriel(facture, "objet")), tr!("Objets sans facture")),
        ligne("photo", photo, tr!("{0} sans photo", pluriel(photo, "objet")), tr!("Objets sans photo")),
        ligne("serie", serie, tr!("{0} sans numéro de série", pluriel(serie, "objet")), tr!("Objets sans numéro de série")),
    ].into_iter().flatten().collect();
    let identite = [db.param("assurance_identite", ""), db.param("mon_nom", "")].into_iter().find(|x| !x.is_empty()).unwrap_or_default();
    Ok(json!({"objets": objets, "manques": manques, "identite": identite}))
}
fn idents(p: &Value) -> Option<Vec<i64>> {
    p["choisis"].as_array().map(|l| l.iter().filter_map(Value::as_i64).collect())
}
/// Ce que contiendra le dossier, d'après les objets choisis.
fn compter(p: &Value) -> R<Value> {
    let db = ouverte()?;
    let pris = dossiers::choisis(&db, idents(p))?;
    let presents = pris.iter().map(|a| dossiers::presents(&db, a)).collect::<R<Vec<_>>>()?;
    let sur = |cle: &str| tr!("{0} sur {1}", pluriel(presents.iter().filter(|x| b(x, cle)).count() as i64, "objet"), pris.len());
    Ok(json!({"nombre": pris.len(), "photos": sur("photo"), "factures": sur("facture"), "resume": format!("{}, {}", pluriel(pris.len() as i64, "objet"), euro(pris.iter().map(|a| n(a, "prix_ttc")).sum::<f64>()))}))
}
fn manques(cle: &str) -> R<Value> {
    let db = ouverte()?;
    let mut l = vec![];
    for a in achats::possedes(&db)? {
        if !b(&dossiers::presents(&db, &a)?, cle) {
            l.push(json!({"id": a["id"], "icone": icone_categorie(s(&a, "categorie")), "nom": a["nom"], "detail": provenance(&a), "valeur": euro(f(&a, "prix_ttc"))}));
        }
    }
    Ok(l.into())
}
fn assurance_pdf(p: &Value) -> R<Value> {
    let mdp = if b(p, "proteger") { s(p, "mdp") } else { "" };
    if b(p, "proteger") {
        if dossiers::mot_de_passe_du_pdf(mdp).len() > dossiers::MOT_DE_PASSE_MAXI {
            return Err(Erreur::refus(tr!("Ce mot de passe est trop long pour un PDF ({0} caractères au plus).", dossiers::MOT_DE_PASSE_MAXI)));
        }
        lancement::verifier_nouveau(mdp, s(p, "confirmation"))?;
    }
    let nom = nom_fichier_sur(&format!("{}_{}.pdf", tr!("assurance"), iso(aujourd_hui())), 80);
    let Some(chemin) = fenetre::enregistrer_sous(&tr!("Dossier pour l'assurance"), &nom, "pdf") else { return Ok(Value::Null) };
    let identite = texte_de(p, "identite");
    let contenu = {
        let db = ouverte()?;
        if identite != db.param("assurance_identite", "") {
            db.definir_param("assurance_identite", &identite)?;
        }
        dossiers::preparer(&db, dossiers::choisis(&db, idents(p))?, b(p, "photos"), b(p, "factures"), &identite)?
    };
    fabriquer(contenu, &chemin, mdp)
}

// ── Fabrication du PDF ──────────────────────────────────────────────────────

/// Ce que `dossier.html` met en page, dans la fenêtre cachée.
struct Page {
    contenu: Value,
    sortie: Sender<Vec<Value>>,
}
static PAGE: Mutex<Option<Page>> = Mutex::new(None);
static UN_SEUL: Mutex<()> = Mutex::new(());

/// Les pages de texte sont dessinées par la page cachée, imprimées en mémoire, puis les factures y sont recopiées à leur place.
fn fabriquer(mut contenu: dossiers::Contenu, chemin: &PathBuf, mdp: &str) -> R<Value> {
    let _seul = UN_SEUL.lock();
    let pieces = dossiers::lire_pieces(&mut contenu)?;
    let mut page = contenu.page.clone();
    page["photos"] = contenu.photos.iter().map(|x| jeton(x)).collect();
    page["date"] = date_longue(Some(aujourd_hui())).into();
    let (envoi, retour) = channel();
    *PAGE.lock() = Some(Page { contenu: page, sortie: envoi });
    fenetre::envoyer(Ev::Dossier(true));
    let places = retour.recv_timeout(Duration::from_secs(120));
    let pdf = if places.is_ok() { fenetre::pdf_de_la_page_cachee() } else { None };
    fenetre::envoyer(Ev::Dossier(false));
    *PAGE.lock() = None;
    drop(ouverte()?); // verrouillée entre-temps : rien ne doit être écrit
    let (Ok(places), Some(pdf)) = (places, pdf) else { return Err(Erreur::refus(tr!("Création impossible"))) };
    let d = dossiers::assembler(pdf, &places, &pieces, mdp)?;
    dossiers::ecrire(&d.octets, chemin)?;
    let fichier = crate::api::decrire(chemin);
    if !mdp.is_empty() { // il ne s'ouvre qu'avec son mot de passe : on dit seulement où il est
        message(&tr!("Dossier créé : {0}", pluriel(d.pages as i64, "page")), "ok", 0, json!([[tr!("Afficher dans le dossier"), "fichier_montrer", fichier["n"]]]));
    }
    if d.illisibles > 0 {
        message(&tr!("Illisible et non ajouté : {0}", pluriel(d.illisibles as i64, "facture")), "orange", 0, Value::Null);
    }
    Ok(json!({"fichier": fichier, "voir": mdp.is_empty()}))
}
