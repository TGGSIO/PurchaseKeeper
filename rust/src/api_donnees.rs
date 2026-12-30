//! Accueil, Achats, Garanties, Dépenses et Réglages : ce que la page affiche, déjà mis en mots.

use crate::api::{fichier_de, jeton, ouverte, supprimer_avec_annulation, texte_de};
use crate::base::Base;
use crate::erreur::{Erreur, Genre, R};
use crate::factures::automatique;
use crate::i18n::{actuelle, donnee, majuscule, origine, suite};
use crate::json::*;
use crate::outils::*;
use crate::regles::Garantie;
use crate::{achats, alerte_garantie, chemins, copie_disque, echanges, evenements, fenetre, lancement, ocr, p, sav, securite, stats, tr, veille};
use chrono::{Datelike, NaiveDate};
use std::path::Path;

pub fn appeler(nom: &str, p: &Value) -> Option<R<Value>> {
    Some(match nom {
        "coquille" => coquille(),
        "accueil" => accueil(),
        "achats" => liste_des_achats(p),
        "achats_vue" => ouverte().and_then(|db| db.definir_param("achats_vue", s(p, "vue"))).map(|()| Value::Null),
        "garanties" => garanties(s(p, "filtre")),
        "sav" => dossiers_sav(b(p, "termines")),
        "sav_supprimer" => ouverte().and_then(|db| supprimer_avec_annulation(&db, &tr!("Dossier SAV supprimé."), || sav::supprimer(&db, i(p, "id")))).map(|()| Value::Null),
        "depenses" => depenses(io(p, "annee")),
        "exporter" => exporter(p),
        "reglages" => reglages(),
        "regler" => regler(s(p, "cle"), p),
        "categorie_renommer" => renommer_categorie(p),
        "categorie_ajouter" => ajouter_categorie(),
        "categorie_supprimer" => supprimer_categorie(i(p, "id")),
        "copie_choisir" => choisir_copie(p),
        "copie_arreter" => veille::choisir_copie(None).map(|()| Value::Null),
        "sauvegarder" => sauvegarder(),
        "restaurer_choisir" => Ok(fenetre::choisir_fichiers(&tr!("Restaurer une sauvegarde"), &["zip"], false).first().map_or(Value::Null, |f| json!({"n": jeton(f), "chiffree": echanges::est_chiffree(f)}))),
        "restaurer_verifier" => fichier_de(p, "n").and_then(|f| echanges::verifier(&f, s(p, "secret"), None)).map(|()| Value::Null),
        "restaurer" => fichier_de(p, "n").and_then(|f| lancement::restaurer(&f, s(p, "secret"))).map(|()| Value::Null),
        "importer" => importer(),
        "dossier_choisir" => choisir_dossier(),
        "dossier_changer" => changer_dossier(p),
        "changer_mdp" => changer_mdp(p),
        "nouvelle_cle" => securite::coffre().ok_or_else(|| Erreur::autre("coffre")).and_then(|c| securite::changer_cle_secours(&chemins::dossier_donnees(), &c)).map(Value::from),
        _ => return None,
    })
}
pub fn avis(titre: String, texte: String, erreur: bool) -> Value {
    json!({"titre": titre, "texte": texte, "erreur": erreur})
}

// ── Un achat, sur une ligne ou une étiquette ────────────────────────────────

/// Icône d'une catégorie d'après son nom (le premier mot reconnu décide).
pub fn icone_categorie(nom: &str) -> &'static str {
    const MOTS: [(&str, &[&str]); 7] = [
        ("cable", &["câble", "cable", "accessoire", "électricité", "chargeur", "accessor"]),
        ("casque", &["audio", "voiture", "musique", "son", "casque", "music", "headphone"]),
        ("ordinateur", &["informatique", "ordinateur", "écran", "jeu", "réseau", "stockage", "pc", "computer", "network", "game"]),
        ("telephone", &["télépho", "telepho", "mobile", "smartphone", "tablette", "phone", "tablet"]),
        ("outil", &["outil", "brico", "jardin", "atelier", "tool", "garden"]),
        ("machine", &["ménager", "menager", "cuisine", "maison", "appliance", "kitchen"]),
        ("photo", &["photo", "vidéo", "caméra", "image", "camera"]),
    ];
    let nom = origine(nom).to_lowercase();
    MOTS.iter().find(|(_, mots)| mots.iter().any(|m| nom.contains(m))).map_or("boite", |x| x.0)
}
pub fn nom_affiche(a: &Value) -> String {
    espaces_simples(s(a, "nom")) + &if b(a, "occasion") { tr!("  (occasion)") } else { String::new() }
}
/// Part de la garantie qui reste, de 0 (terminée) à 1 ; rien si les dates sont inconnues.
pub fn part_restante(g: &Garantie) -> Option<f64> {
    let (fin, debut) = (g.fin?, g.debut?);
    if !g.active() {
        return Some(0.0);
    }
    Some((g.jours_restants? as f64 / (fin - debut).num_days().max(1) as f64).clamp(0.0, 1.0))
}
/// (texte, part restante, niveau)
fn infos_garantie(a: &Value, jour: NaiveDate) -> (String, Option<f64>, &'static str) {
    if ["vendu", "donné"].contains(&s(a, "etat")) {
        return (donnee(s(a, "etat")), None, "gris");
    }
    let g = achats::garantie(a, jour);
    match g.fin {
        None => (tr!("date d'achat inconnue"), None, "gris"),
        Some(_) if !g.active() => (tr!("garantie terminée"), Some(0.0), "gris"),
        fin => (tr!("garantie jusqu'au {0}", date_fr(fin)), part_restante(&g), g.niveau),
    }
}
/// Première lettre en majuscule, le reste tel quel.
fn capitale(t: &str) -> String {
    let mut c = t.chars();
    c.next().map_or(String::new(), |x| x.to_uppercase().chain(c).collect())
}
fn joindre(morceaux: &[String]) -> String {
    morceaux.iter().filter(|m| !m.is_empty()).cloned().collect::<Vec<_>>().join(", ")
}
fn prix(a: &Value) -> String {
    f(a, "prix_ttc").map_or_else(|| tr!("prix inconnu"), euro)
}
/// Une ligne de liste : icône, nom, détail (et sa couleur), valeur à droite (et sa couleur).
fn ligne(id: i64, icone: &str, nom: String, detail: String, nd: &str, valeur: String, nv: &str) -> Value {
    json!({"id": id, "icone": icone, "nom": nom, "detail": detail, "nd": nd, "valeur": valeur, "nv": nv})
}
fn ligne_achat(a: &Value, jour: NaiveDate) -> Value {
    let (garantie, _, niveau) = infos_garantie(a, jour);
    let origine = joindre(&[s(a, "magasin").into(), date_fr_t(s(a, "date_achat"))]);
    let detail = if origine.is_empty() { capitale(&garantie) } else { format!("{origine}. {}", capitale(&garantie)) };
    ligne(i(a, "id"), icone_categorie(s(a, "categorie")), nom_affiche(a), detail, if niveau == "orange" { "orange" } else { "" }, prix(a), if f(a, "prix_ttc").is_some() { "" } else { "gris" })
}
fn etiquette(a: &Value, jour: NaiveDate) -> Value {
    let (garantie, part, niveau) = infos_garantie(a, jour);
    let categorie = donnee(s(a, "categorie"));
    json!({"id": a["id"], "icone": icone_categorie(s(a, "categorie")), "nom": nom_affiche(a), "categorie": if categorie.is_empty() { tr!("Sans catégorie") } else { categorie }, "prix": prix(a),
        "origine": joindre(&[s(a, "magasin").into(), date_fr_t(s(a, "date_achat"))]), "garantie": capitale(&garantie), "part": part, "niveau": niveau})
}
/// Objets possédés dont la garantie est encore valable mais se termine dans moins de 90 jours.
fn bientot(db: &Base, jour: NaiveDate) -> R<Vec<(Value, Garantie)>> {
    let mut l: Vec<(Value, Garantie)> = achats::possedes(db)?.into_iter().map(|a| { let g = achats::garantie(&a, jour); (a, g) })
        .filter(|(_, g)| g.jours_restants.is_some_and(|j| (0..90).contains(&j))).collect();
    l.sort_by_key(|x| x.1.jours_restants);
    Ok(l)
}

// ── Barre de gauche et Accueil ──────────────────────────────────────────────

fn coquille() -> R<Value> {
    let (db, jour) = (ouverte()?, aujourd_hui());
    let l = bientot(&db, jour)?;
    let aide = l.first().map(|(a, g)| tr!("{0} dans moins de 3 mois. La plus proche : {1}, le {2}.", pluriel_m(l.len() as i64, "garantie se termine", "garanties se terminent"), s(a, "nom"), date_fr(g.fin)));
    Ok(json!({"garanties": l.len(), "aide": aide}))
}
fn mois_courts() -> Vec<String> {
    actuelle().mois_courts.iter().map(|m| m.to_string()).collect()
}
fn graphique(db: &Base, annee: i64, jour: NaiveDate) -> R<Value> {
    let (actuelle, avant) = (stats::par_mois(db, annee)?, stats::par_mois(db, annee - 1)?);
    let compare = avant.iter().any(|v| *v != 0.0);
    let maxi = actuelle.iter().chain(&avant).cloned().fold(0.0, f64::max);
    let echelle = echelle_ronde(maxi);
    let mois = mois_courts();
    let bulles: Vec<String> = (0..12).map(|i| {
        let t = format!("{} : {}", mois[i], euro(actuelle[i]));
        if compare { format!("{t}\n{} : {}", annee - 1, euro(avant[i])) } else { t }
    }).collect();
    Ok(json!({"mois": mois, "valeurs": actuelle, "avant": compare.then_some(avant), "legende": [annee.to_string(), if compare { (annee - 1).to_string() } else { String::new() }], "echelle": echelle,
        "graduations": (0..5).map(|i| euro_d(Some(echelle * i as f64 / 4.0), false)).collect::<Vec<_>>(), "bulles": bulles, "courant": (annee == jour.year() as i64).then(|| jour.month0())}))
}
/// Arrondit le haut de l'axe à une valeur lisible (50, 100, 200, 500…).
fn echelle_ronde(maxi: f64) -> f64 {
    if maxi <= 0.0 {
        return 100.0;
    }
    let puissance = 10f64.powi((maxi as i64).to_string().len() as i32 - 1);
    [1.0, 2.0, 4.0, 5.0, 8.0, 10.0].iter().map(|f| f * puissance).find(|h| maxi <= *h).unwrap_or(10.0 * puissance)
}
fn accueil() -> R<Value> {
    let (db, jour) = (ouverte()?, aujourd_hui());
    let annee = jour.year() as i64;
    let tous = achats::lister(&db, &Default::default())?;
    let l = bientot(&db, jour)?;
    let reste = l.len() as i64 - 7;
    let attente = automatique::en_attente(&db)?;
    Ok(json!({
        "resume": tr!("{0}, {1} dépensés en {2}", pluriel(tous.len() as i64, "objet"), euro(stats::total_annee(&db, annee)?), annee),
        "attente": (!attente.is_empty()).then(|| json!({"titre": tr!("{0} à vérifier", pluriel(attente.len() as i64, "facture")), "lignes": attente.iter().take(4).map(|a| {
            let raisons = automatique::raisons_attente(a).into_iter().map(|r| r.1).collect::<Vec<_>>().join(" ; ");
            let nom = s(a, "nom_original");
            ligne(i(a, "id"), "factures", if nom.is_empty() { "facture".into() } else { nom.into() }, raisons, "orange", String::new(), "")
        }).collect::<Vec<_>>()})),
        "garanties": l.iter().take(7).map(|(a, g)| ligne(i(a, "id"), icone_categorie(s(a, "categorie")), espaces_simples(s(a, "nom")), tr!("Garantie jusqu'au {0}", date_fr(g.fin)), "", tr!("dans {0}", pluriel(g.jours_restants.unwrap_or(0), "jour")), "orange")).collect::<Vec<_>>(),
        "autres": if reste > 0 { tr!("et {0}", pluriel(reste, "autre")) } else if l.is_empty() { tr!("Aucune garantie ne se termine dans les 3 prochains mois.") } else { String::new() },
        "derniers": tous.iter().take(6).map(|a| ligne_achat(a, jour)).collect::<Vec<_>>(),
        "titre_graphique": tr!("Dépenses par mois en {0}", annee),
        "graphique": graphique(&db, annee, jour)?,
    }))
}

// ── Achats ──────────────────────────────────────────────────────────────────

pub fn choix_categories(db: &Base, vide: String) -> R<Vec<Value>> {
    let mut l = vec![json!([null, vide])];
    l.extend(db.categories()?.iter().map(|c| json!([c["id"], donnee(s(c, "nom"))])));
    Ok(l)
}
fn liste_des_achats(p: &Value) -> R<Value> {
    let (db, jour) = (ouverte()?, aujourd_hui());
    let filtres: achats::Filtres = serde_json::from_value(p["filtres"].clone()).unwrap_or_default();
    let mut lignes = achats::lister(&db, &filtres)?;
    let total: f64 = lignes.iter().map(|a| n(a, "prix_ttc")).sum();
    let texte = |a: &Value, c: &str| s(a, c).to_string();
    match s(p, "tri") {
        "nom" => lignes.sort_by_key(|a| s(a, "nom").to_lowercase()),
        "categorie" => lignes.sort_by_key(|a| donnee(s(a, "categorie"))),
        "magasin" => lignes.sort_by_key(|a| texte(a, "magasin")),
        "date" => lignes.sort_by_key(|a| std::cmp::Reverse(texte(a, "date_achat"))),
        "prix" => lignes.sort_by(|a, b| f(b, "prix_ttc").unwrap_or(-1e18).total_cmp(&f(a, "prix_ttc").unwrap_or(-1e18))),
        "garantie" => lignes.sort_by_key(|a| match achats::garantie(a, jour).fin {
            _ if ["vendu", "donné"].contains(&s(a, "etat")) => "9999".to_string(),
            None => "9998".into(),
            Some(f) => iso(f),
        }),
        _ => {}
    }
    let vue = if s(p, "vue").is_empty() { db.param("achats_vue", "liste") } else { s(p, "vue").into() };
    let en_etiquettes = vue == "etiquettes";
    let mut magasins = vec![json!([null, tr!("Tous les magasins")])];
    magasins.extend(db.tous("SELECT id, nom FROM magasins ORDER BY nom COLLATE NOCASE", &[])?.iter().map(|m| json!([m["id"], m["nom"]])));
    let mut annees = vec![json!([null, tr!("Toutes les années")])];
    annees.extend(achats::annees(&db)?.iter().map(|a| json!([a, a.to_string()])));
    Ok(json!({
        "aucun": db.nombre("SELECT COUNT(*) FROM achats", &[])? == 0, "vue": if en_etiquettes { "etiquettes" } else { "liste" },
        "resume": if lignes.is_empty() { String::new() } else { tr!("{0}, total {1}", pluriel(lignes.len() as i64, "achat"), euro(total)) },
        "lignes": lignes.iter().map(|a| if en_etiquettes { etiquette(a, jour) } else { ligne_achat(a, jour) }).collect::<Vec<_>>(),
        "categories": choix_categories(&db, tr!("Toutes les catégories"))?, "magasins": magasins, "annees": annees,
    }))
}

// ── Garanties et dossiers SAV ───────────────────────────────────────────────

fn reste(jours: i64) -> String {
    if jours < 60 {
        return if jours == 0 { tr!("dernier jour") } else { tr!("encore {0}", pluriel(jours, "jour")) };
    }
    let mois = (jours as f64 / 30.44).round() as i64;
    if mois < 24 {
        return tr!("encore {0} mois", mois);
    }
    tr!("encore {0}", pluriel(mois / 12, "an")) + &if mois % 12 != 0 { tr!(" et {0} mois", mois % 12) } else { String::new() }
}
fn garanties(filtre: &str) -> R<Value> {
    let (db, jour) = (ouverte()?, aujourd_hui());
    let mut l: Vec<(i64, Value)> = vec![];
    for a in achats::possedes(&db)? {
        let g = achats::garantie(&a, jour);
        let garder = match filtre {
            "toutes" => true,
            _ if g.fin.is_none() => false,
            "bientot" => g.jours_restants.is_some_and(|j| (0..90).contains(&j)),
            "expirees" => !g.active(),
            _ => g.active(),
        };
        if !garder {
            continue;
        }
        let fin = g.fin.map_or(String::new(), |f| if g.active() { tr!("Garantie jusqu'au ") } else { tr!("Garantie terminée le ") } + &date_fr(Some(f)));
        let magasin = s(&a, "magasin");
        let mut detail = joindre(&[magasin.into(), if magasin.is_empty() { fin } else { suite(&fin) }]);
        if g.fin_commerciale.is_some() && g.fin_commerciale != g.fin {
            detail += &tr!(", commerciale jusqu'au {0}", date_fr(g.fin_commerciale));
        }
        let valeur = match g.jours_restants { None => tr!("date inconnue"), Some(j) if j < 0 => tr!("terminée"), Some(j) => reste(j) };
        let mut r = ligne(i(&a, "id"), icone_categorie(s(&a, "categorie")), nom_affiche(&a), detail, "", valeur, if g.niveau == "orange" { "orange" } else if g.active() { "" } else { "gris" });
        r["part"] = json!(part_restante(&g));
        r["niveau"] = g.niveau.into();
        l.push((g.jours_restants.unwrap_or(1_000_000_000), r));
    }
    l.sort_by_key(|x| x.0);
    let ouverts = sav::lister(&db, Some(false))?.len();
    let (titre, texte) = match filtre {
        "bientot" => (tr!("Rien à surveiller"), tr!("Aucune garantie ne se termine dans moins de 3 mois.")),
        "expirees" => (tr!("Aucune garantie terminée"), String::new()),
        "toutes" => (tr!("Aucun objet à suivre pour l'instant"), String::new()),
        _ => (tr!("Aucune garantie en cours"), tr!("Elles apparaissent ici dès qu'un achat a une date.")),
    };
    Ok(json!({"resume": if l.is_empty() { String::new() } else { pluriel(l.len() as i64, "objet") }, "lignes": l.into_iter().map(|x| x.1).collect::<Vec<_>>(), "vide": [titre, texte],
        "onglet_sav": if ouverts > 0 { tr!("Dossiers SAV ({0})", ouverts) } else { tr!("Dossiers SAV") }}))
}
pub fn niveau_sav(statut: &str) -> &'static str {
    match statut { "ouvert" | "envoyé" | "en réparation" => "orange", "remplacé" | "remboursé" => "ok", "clos" => "gris", _ => "" }
}
fn dossiers_sav(termines: bool) -> R<Value> {
    let db = ouverte()?;
    let l: Vec<Value> = sav::lister(&db, if termines { None } else { Some(false) })?.iter().map(|d| {
        let si = |c: &str, t: &dyn Fn() -> String| if b(d, c) { t() } else { String::new() };
        let detail = joindre(&[si("date_panne", &|| tr!("Panne le {0}", date_fr_t(s(d, "date_panne")))), s(d, "magasin").into(), si("numero_dossier", &|| tr!("dossier {0}", s(d, "numero_dossier"))),
            si("date_envoi", &|| tr!("envoyé le {0}", date_fr_t(s(d, "date_envoi")))), s(d, "description").replace('\n', " ")]);
        ligne(i(d, "id"), "outil", s(d, "objet").into(), detail, "", majuscule(&donnee(s(d, "statut"))), niveau_sav(s(d, "statut")))
    }).collect();
    let vide = if termines { [tr!("Aucun dossier SAV"), String::new()] } else { [tr!("Aucun dossier SAV en cours"), tr!("En cas de panne, ouvrez un dossier pour garder les dates, les messages et les pièces jointes au même endroit.")] };
    Ok(json!({"lignes": l, "vide": vide}))
}

// ── Dépenses ────────────────────────────────────────────────────────────────

fn depenses(annee: Option<i64>) -> R<Value> {
    let (db, jour) = (ouverte()?, aujourd_hui());
    let ici = jour.year() as i64;
    let par_annee = stats::par_annee(&db)?;
    let mut annees: Vec<i64> = par_annee.iter().map(|a| a.0).chain([ici]).collect();
    annees.sort_by_key(|a| std::cmp::Reverse(*a));
    annees.dedup();
    let annee = annee.filter(|a| annees.contains(a)).unwrap_or(ici);
    let (actuelle, avant) = (stats::par_mois(&db, annee)?, stats::par_mois(&db, annee - 1)?);
    let (total, somme) = (arrondi(actuelle.iter().sum(), 2), avant.iter().sum::<f64>());
    let compare = avant.iter().any(|v| *v != 0.0);
    let comparaison = stats::evolution(total, somme).filter(|_| compare).map(|e| tr!("{0} par rapport à {1} ({2})", pourcent(Some(e)), annee - 1, euro(somme)));
    let categories = stats::par_categorie(&db, annee)?;
    let mois = actuelle_mois();
    let mut lignes: Vec<Value> = (0..12).map(|i| json!([capitale(&mois[i]), euro(actuelle[i]), euro(avant[i])])).collect();
    lignes.push(json!([tr!("Total"), euro(total), euro(arrondi(somme, 2))]));
    Ok(json!({
        "vide": par_annee.is_empty(), "annee": annee, "annees": annees.iter().map(|a| json!([a, a.to_string()])).collect::<Vec<_>>(),
        "resume": tr!("{0} en {1}", euro(total), annee), "comparaison": comparaison, "graphique": graphique(&db, annee, jour)?, "categories": repartition(&categories, 10), "mois": lignes,
        "toutes": par_annee.iter().map(|(a, t, n)| json!([a.to_string(), euro(*t), n.to_string(), euro(arrondi(t / if *a == ici { jour.month() as f64 } else { 12.0 }, 2))])).collect::<Vec<_>>(),
    }))
}
fn actuelle_mois() -> Vec<String> {
    actuelle().mois.iter().map(|m| m.to_string()).collect()
}
/// « libellé, part de la barre, montant » ; au-delà de `max` lignes, le reste est regroupé.
fn repartition(donnees: &[(String, f64)], max: usize) -> Vec<Value> {
    let mut l: Vec<(String, f64)> = donnees.iter().take(max).map(|(n, v)| (donnee(n), *v)).collect();
    if donnees.len() > max {
        l[max - 1] = (tr!("Autres"), arrondi(donnees[max - 1..].iter().map(|x| x.1).sum(), 2));
    }
    let maxi = l.iter().map(|x| x.1).fold(0.0, f64::max);
    l.iter().map(|(n, v)| json!([n, if maxi > 0.0 { v.max(0.0) / maxi } else { 0.0 }, euro(*v)])).collect()
}
fn exporter(p: &Value) -> R<Value> {
    let (format, annee, mdp) = (s(p, "format"), i(p, "annee"), s(p, "mdp"));
    if !mdp.is_empty() {
        lancement::verifier_nouveau(mdp, s(p, "confirmation"))?;
    }
    let extension = if format == "csv" && !mdp.is_empty() { "zip" } else { format };
    let nom = format!("depenses_{annee}{}.{extension}", if mdp.is_empty() { "" } else { "_protege" });
    let Some(chemin) = fenetre::enregistrer_sous(&tr!("Exporter les dépenses de {0}", annee), &nom, extension) else { return Ok(Value::Null) };
    let db = ouverte()?;
    match if format == "csv" { echanges::exporter_csv(&db, annee, &chemin, mdp) } else { echanges::exporter_excel(&db, annee, &chemin, mdp) } {
        Ok(n) => Ok(avis(tr!("Export terminé"), tr!("{0} pour {1} :\n{2}", pluriel_m(n as i64, "achat exporté", "achats exportés"), annee, chemin.display()), false)),
        Err(e) => Ok(avis(tr!("Export impossible"), tr!("Le fichier n'a pas pu être écrit (est-il ouvert dans Excel ?)\n{0}", e), true)),
    }
}

// ── Réglages ────────────────────────────────────────────────────────────────

fn reglages() -> R<Value> {
    let db = ouverte()?;
    let donnees = chemins::dossier_donnees();
    let copies = chemins::motif(&donnees.join("sauvegardes"), "inventaire_", ".db");
    let derniere = copies.iter().max().and_then(|f| std::fs::metadata(f).ok()?.modified().ok()).map(|t| chrono::DateTime::<chrono::Local>::from(t).format(&tr!("%d/%m/%Y à %H:%M")).to_string());
    let nombre = copies.len();
    let (ocr_bon, ocr_texte) = ocr::etat();
    let mut paiements = vec![json!(["", tr!("Aucun")])];
    paiements.extend(achats::MOYENS_PAIEMENT.iter().map(|m| json!([m, donnee(m)])));
    Ok(json!({
        "dossier": donnees.display().to_string(),
        "sauvegardes": tr!("La base est sauvegardée automatiquement à chaque démarrage (les 14 dernières sont gardées dans le sous-dossier « sauvegardes »). {0} disponible{1}", pluriel(nombre as i64, "sauvegarde"), if nombre > 1 { "s" } else { "" })
            + &derniere.map_or(".".into(), |d| tr!(", la dernière du {0}.", d)),
        "copie": etat_copie(), "alerte": alerte_garantie::delai(), "verrou_minutes": db.param_nombre("verrou_minutes", 15.0) as i64,
        "factures_auto": db.param_oui("factures_auto", true), "paiement_defaut": db.param("paiement_defaut", ""), "paiements": paiements, "lots_mode": db.param("lots_mode", "quantite"),
        "ocr": [ocr_texte, if ocr_bon { "ok" } else { "rouge" }],
        "categories": db.categories()?.iter().map(|c| json!([c["id"], donnee(s(c, "nom"))])).collect::<Vec<_>>(),
        "version": tr!("Version {0}", env!("CARGO_PKG_VERSION")),
    }))
}
fn etat_copie() -> Value {
    let choisi = copie_disque::choisi();
    let (texte, niveau) = match &choisi {
        None => (tr!("Chaque semaine, automatiquement. Protège vos données si ce disque tombe en panne."), ""),
        Some(_) if veille::copie_en_cours() => (tr!("Copie en cours…"), ""),
        Some(d) if veille::copie_ratee() => (tr!("La dernière copie a échoué. Dossier : {0}", d.display()), "rouge"),
        Some(d) if copie_disque::trouver().is_none() => (tr!("Disque non branché. Dossier : {0}", d.display()), "orange"),
        Some(d) => (match copie_disque::derniere() {
            None => tr!("Chaque semaine, dans {0}", d.display()),
            Some(f) => tr!("Chaque semaine, dans {0}. Dernière : {1}", d.display(), date_fr(Some(f.date()))),
        }, ""),
    };
    json!({"texte": texte, "niveau": niveau, "active": choisi.is_some(), "en_cours": veille::copie_en_cours()})
}
fn regler(cle: &str, p: &Value) -> R<Value> {
    let db = ouverte()?;
    let texte = match &p["valeur"] { Value::Bool(o) => i64::from(*o).to_string(), Value::Number(n) => n.to_string(), v => v.as_str().unwrap_or("").into() };
    match cle {
        "alerte" => alerte_garantie::definir_delai(texte.parse().unwrap_or(0), &veille::fins(&db)?)?,
        "factures_auto" | "paiement_defaut" | "lots_mode" | "verrou_minutes" => db.definir_param(cle, &texte)?,
        _ => return Err(Erreur::autre(cle)),
    }
    Ok(Value::Null)
}
fn renommer_categorie(p: &Value) -> R<Value> {
    let nom = origine(&texte_de(p, "nom")); // une catégorie de départ reste en français dans la base
    let r = if nom.is_empty() { Err(Erreur::refus(tr!("Le nom ne peut pas être vide."))) } else {
        ouverte()?.modifier("categories", i(p, "id"), &json!({"nom": nom})).map_err(|e| if e.genre == Genre::Base { Erreur::refus(tr!("Une catégorie porte déjà ce nom.")) } else { e })
    };
    evenements::modifie();
    r.map(|()| Value::Null)
}
fn ajouter_categorie() -> R<Value> {
    let db = ouverte()?;
    let (mut nom, mut numero) = (tr!("Nouvelle catégorie"), 2);
    while db.un("SELECT 1 AS x FROM categories WHERE nom = ?", p![nom])?.is_some() {
        nom = tr!("Nouvelle catégorie {0}", numero);
        numero += 1;
    }
    let id = db.id_categorie(&nom, true)?;
    evenements::modifie();
    Ok(json!(id))
}
fn supprimer_categorie(id: i64) -> R<Value> {
    let db = ouverte()?;
    let Some(c) = db.lire("categories", id)? else { return Ok(Value::Null) };
    let nombre = db.nombre("SELECT COUNT(*) FROM achats WHERE categorie_id = ?", p![id])?;
    let texte = tr!("Catégorie « {0} » supprimée.", donnee(s(&c, "nom"))) + &if nombre > 0 { tr!("\n{0} resteront sans catégorie.", pluriel(nombre, "achat")) } else { String::new() };
    supprimer_avec_annulation(&db, &texte, || db.supprimer("categories", id)).map(|()| Value::Null)
}
fn dans(dossier: &Path, parent: &Path) -> bool {
    match (std::fs::canonicalize(dossier), std::fs::canonicalize(parent)) { (Ok(d), Ok(p)) => d.starts_with(p), _ => dossier.starts_with(parent) }
}
/// Demande le dossier, puis (`accord` absent) signale un dossier du même disque avant de l'utiliser.
fn choisir_copie(p: &Value) -> R<Value> {
    let dossier = if b(p, "n") { fichier_de(p, "n")? } else {
        let Some(d) = fenetre::choisir_dossier(&tr!("Choisir un dossier sur un autre disque"), copie_disque::trouver().as_deref()) else { return Ok(Value::Null) };
        if dans(&d, &chemins::dossier_donnees()) {
            return Err(Erreur::refus(tr!("Choisissez un dossier en dehors de celui des données.")));
        }
        if copie_disque::meme_disque(&d) {
            return Ok(json!({"meme_disque": jeton(&d)}));
        }
        d
    };
    veille::choisir_copie(Some(&dossier)).map(|()| Value::Null)
}
fn sauvegarder() -> R<Value> {
    let quand = chrono::Local::now();
    let nom = format!("inventaire_sauvegarde_{}.zip", quand.format("%Y-%m-%d"));
    let Some(chemin) = fenetre::enregistrer_sous(&tr!("Sauvegarde complète"), &nom, "zip") else { return Ok(Value::Null) };
    let (octets, coffre) = { let db = ouverte()?; (db.octets()?, securite::coffre().ok_or_else(|| Erreur::autre("coffre"))?) };
    if let Err(e) = echanges::sauvegarder(&chemin, &octets, &coffre) {
        return Ok(json!({"avis": avis(tr!("Sauvegarde"), tr!("La sauvegarde a échoué ({0}).", e), true)}));
    }
    // Relue en entier (déchiffrée en mémoire) avant d'annoncer qu'elle est bonne.
    if let Err(e) = echanges::verifier(&chemin, "", Some(&coffre)) {
        return Ok(json!({"avis": avis(tr!("Sauvegarde"), tr!("La sauvegarde n'a pas passé la vérification."), true),
            "etat": [tr!("La sauvegarde du {0} n'a PAS passé la vérification ({1}). Recommencez sur un autre disque.", quand.format(&tr!("%d/%m/%Y à %H:%M")), e), "rouge"]}));
    }
    let taille = format!("{:.1}", std::fs::metadata(&chemin)?.len() as f64 / 1_048_576.0);
    let (ou, chiffree) = (chemin.display(), tr!("chiffrée, "));
    Ok(json!({"avis": avis(tr!("Sauvegarde terminée et vérifiée"), tr!("Base, photos et factures enregistrées dans :\n{0}\n({1}{2} Mo)", ou, chiffree, taille), false),
        "etat": [tr!("Dernière sauvegarde complète : {0} ({1}{2} Mo), vérifiée : elle se relit en entier sans erreur.", ou, chiffree, taille), "ok"]}))
}
fn importer() -> R<Value> {
    let Some(chemin) = fenetre::choisir_fichiers(&tr!("Importer des achats"), &["csv", "txt"], false).pop() else { return Ok(Value::Null) };
    let r = match ouverte().and_then(|db| echanges::importer_achats(&db, &chemin)) {
        Ok(r) => r,
        Err(e) => return Ok(avis(tr!("Import"), tr!("Le fichier n'a pas pu être lu : {0}", e), true)),
    };
    evenements::modifie();
    let mut l = vec![pluriel_m(r.importes as i64, "achat importé", "achats importés") + "."];
    if r.ignores > 0 {
        l.push(pluriel_m(r.ignores as i64, "ligne ignorée", "lignes ignorées") + ".");
    }
    if !r.colonnes_ignorees.is_empty() {
        l.push(tr!("Colonnes non reconnues : ") + &r.colonnes_ignorees.join(", ") + ".");
    }
    if !r.erreurs.is_empty() {
        l.push(String::new());
        l.extend(r.erreurs.iter().take(12).cloned());
        if r.erreurs.len() > 12 {
            l.push(tr!("… et {0} autres remarques.", r.erreurs.len() - 12));
        }
    }
    Ok(avis(tr!("Import terminé"), l.join("\n"), r.importes == 0))
}

/// Premier temps : le dossier choisi, et la question à poser.
fn choisir_dossier() -> R<Value> {
    let actuel = chemins::dossier_donnees();
    let Some(d) = fenetre::choisir_dossier(&tr!("Choisir le dossier des données"), Some(&actuel)).filter(|d| *d != actuel) else { return Ok(Value::Null) };
    if d.join(chemins::NOM_BASE).exists() {
        return Ok(json!({"n": jeton(&d), "texte": tr!("Ce dossier contient déjà des données de l'appli.\nLes utiliser telles quelles ? (vos données actuelles restent dans l'ancien dossier)"), "oui": tr!("Utiliser ce dossier")}));
    }
    if dans(&d, &actuel) {
        return Err(Erreur::refus(tr!("Choisissez un dossier en dehors de celui des données.")));
    }
    Ok(json!({"n": jeton(&d), "texte": tr!("Copier vos données dans :\n{0}\n\nL'ancien dossier est conservé tel quel, vous pourrez le supprimer ensuite. L'appli va redémarrer.", d.display()), "oui": tr!("Copier et redémarrer")}))
}
fn changer_dossier(p: &Value) -> R<Value> {
    let (cible, actuel) = (fichier_de(p, "n")?, chemins::dossier_donnees());
    if !cible.join(chemins::NOM_BASE).exists() {
        let db = ouverte()?;
        let copier = || -> R<()> {
            for nom in chemins::SOUS_DOSSIERS.iter().copied().chain([chemins::ATTENTE]) {
                for f in chemins::fichiers(&actuel.join(nom)) {
                    let vers = cible.join(f.strip_prefix(&actuel).unwrap_or(&f));
                    std::fs::create_dir_all(vers.parent().unwrap_or(&cible))?;
                    std::fs::copy(&f, &vers)?;
                }
            }
            // La base en dernier : une copie interrompue ne passe jamais pour un dossier complet.
            db.sauver(true)?;
            let provisoire = cible.join(format!("{}.copie", chemins::NOM_BASE));
            std::fs::copy(chemins::chemin_base(), &provisoire)?;
            std::fs::copy(actuel.join(securite::NOM_FICHIER), cible.join(securite::NOM_FICHIER))?;
            Ok(std::fs::rename(&provisoire, cible.join(chemins::NOM_BASE))?)
        };
        copier().map_err(|e| Erreur::refus(tr!("La copie a échoué :\n{0}", e)))?;
    }
    chemins::definir_dossier_donnees(Some(&cible))?;
    lancement::redemarrer();
    Ok(Value::Null)
}
fn changer_mdp(p: &Value) -> R<Value> {
    lancement::verifier_nouveau(s(p, "mdp"), s(p, "confirmation"))?;
    let dossier = chemins::dossier_donnees();
    let c = securite::coffre().ok_or_else(|| Erreur::autre("coffre"))?;
    securite::deverrouiller(&dossier, s(p, "ancien")).map_err(|e| match e.genre {
        Genre::TropDEssais(a) => Erreur::refus(tr!("Trop d'essais : réessayez dans {0} s.", a)),
        Genre::MotDePasse(_) => Erreur::refus(tr!("Le mot de passe actuel est incorrect.")),
        _ => e,
    })?;
    securite::changer_mot_de_passe(&dossier, &c, s(p, "mdp"))?;
    Ok(tr!("Mot de passe changé. Il sera demandé au prochain déverrouillage.").into())
}
