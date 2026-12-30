//! Lecture de secours des factures par l'IA locale : relecture du texte, lecture de l'image, noms d'articles. Le résultat est
//! une liste de PROPOSITIONS contrôlées ; rien n'est repris dans le formulaire sans un clic.

use super::client::{question, resserrer, Client};
use super::controles::{self as c, afficher, en_texte};
use super::verification::*;
use crate::erreur::R;
use crate::factures::extraction::{frais_de_port, normaliser, Extraction};
use crate::json::*;
use crate::outils::*;
use crate::{re, tr};
use chrono::NaiveDate;
use std::collections::{BTreeSet, HashMap};

const SYSTEME: &str = r#"Tu relis des factures et des tickets de caisse français pour en extraire les informations. Règles absolues :
- n'invente rien : chaque valeur doit être recopiée du document ; si elle n'y figure pas, mets null ;
- pour chaque champ, donne "valeur", "phrase" (la ligne exacte du document où tu l'as lue, recopiée telle quelle) et "sur" (false si tu hésites) ;
- dates au format JJ/MM/AAAA (jour d'abord) ; montants en nombres avec un point décimal (12.50) ;
- "montant" d'un article = prix total de la ligne (quantité × prix unitaire) ;
- réponds uniquement avec un objet JSON, sans texte autour."#;
const EXEMPLE: &str = r#"{"magasin": {"valeur": "nom du vendeur", "phrase": "ligne du document", "sur": true}, "date": {"valeur": "JJ/MM/AAAA", "phrase": "...", "sur": true}, "numero_facture": {"valeur": null, "phrase": "", "sur": true}, "numero_commande": {"valeur": null, "phrase": "", "sur": true}, "numero_suivi": {"valeur": null, "phrase": "", "sur": true}, "total": {"valeur": 0.0, "phrase": "...", "sur": true}, "tva": {"valeur": null, "phrase": "", "sur": true}, "frais_port": {"valeur": null, "phrase": "", "sur": true}, "remise": {"valeur": null, "phrase": "", "sur": true}, "articles": [{"nom": "désignation", "quantite": 1, "prix_unitaire": 0.0, "montant": 0.0, "phrase": "...", "sur": true}]}"#;

/// (clé, libellé, sorte de contrôle)
fn champs() -> [(&'static str, String, &'static str); 9] {
    [("magasin", tr!("Magasin"), "texte"), ("date", tr!("Date"), "date"), ("numero_facture", tr!("N° de facture"), "facture"), ("numero_commande", tr!("N° de commande"), "commande"),
        ("numero_suivi", tr!("N° de suivi"), "suivi"), ("total", tr!("Total TTC"), "nombre"), ("tva", tr!("TVA"), "nombre"), ("frais_port", tr!("Frais de port"), "nombre"), ("remise", tr!("Remise"), "nombre")]
}
/// Champs sur lesquels les règles simples ne sont pas sûres (affichés pour proposer « Relire avec l'IA »).
pub fn champs_incertains(e: &Extraction) -> Vec<String> {
    let mut d: Vec<String> = vec![];
    if e.magasin.is_empty() || !e.magasin_connu {
        d.push("magasin".into());
    }
    if e.date.is_none() {
        d.push("date".into());
    }
    if e.total.is_none() {
        d.push("total".into());
    }
    if e.lignes.is_empty() {
        d.push("articles".into());
    } else if let Some(t) = e.total {
        let somme = arrondi(e.lignes.iter().map(|l| l.prix.unwrap_or(0.0)).sum(), 2);
        let port = frais_de_port(&e.texte).unwrap_or(0.0);
        if (somme - t).abs() > 0.05 && (somme + port - t).abs() > 0.05 {
            d.push(tr!("articles (la somme des lignes ne fait pas le total)"));
        }
    }
    if e.numero_facture.is_empty() && e.numero_commande.is_empty() {
        d.push("numéros".into());
    }
    d
}
fn demande(tache: &str, consigne: &str, doutes: &[String]) -> String {
    let doutes = if doutes.is_empty() { String::new() } else { format!("Les règles automatiques ne sont pas sûres de : {}. Sois particulièrement attentif.\n", doutes.join(", ")) };
    format!("{tache}\n{consigne}\n{doutes}Format de réponse attendu (exemple) :\n{EXEMPLE}")
}
/// Relecture du texte lu (PDF ou photo) : chaque valeur doit se retrouver dans ce texte.
pub fn relire_texte(client: &Client, texte: &str, aujourd_hui: NaiveDate, doutes: &[String]) -> R<Resultat> {
    let source = normaliser(texte);
    let (envoye, raccourci) = resserrer(&source);
    let consigne = format!("Voici le texte d'une facture{} :\n<<<\n{envoye}\n>>>", if raccourci { " (raccourci : seules les lignes utiles sont gardées)" } else { "" });
    let e = avec_corrections(client, question(SYSTEME, demande("[tache:facture-texte]", &consigne, doutes)), &[], |d| analyser(d, Some(&source), aujourd_hui, false))?;
    Ok(resumer(finaliser(e)))
}
/// Lecture de l'image par un modèle capable de vision (ticket froissé, mal cadré…). Quand la lecture habituelle a trouvé du
/// texte, chaque valeur doit s'y retrouver ; sinon elle est marquée « À VÉRIFIER ».
pub fn lire_image(client: &Client, images: &[Vec<u8>], texte_lu: &str, aujourd_hui: NaiveDate) -> R<Resultat> {
    let lu = normaliser(texte_lu);
    let exploitable = lu.chars().filter(|c| c.is_alphanumeric()).count() >= 40;
    let consigne = "Lis l'image jointe : c'est une facture ou un ticket de caisse, peut-être froissé ou mal cadré. Pour \"phrase\", recopie le texte tel qu'il est écrit sur l'image.";
    let e = avec_corrections(client, question(SYSTEME, demande("[tache:facture-image]", consigne, &[])), images, |d| analyser(d, exploitable.then_some(lu.as_str()), aujourd_hui, true))?;
    let mut r = finaliser(e);
    if !exploitable {
        for p in r.toutes().filter(|p| p.statut == "vert") {
            (p.statut, p.raison) = ("orange", tr!("lu sur l'image ; aucun texte OCR pour le contrôler"));
        }
    }
    Ok(resumer(r))
}
/// Contrôle d'une réponse du modèle. Sans `texte`, rien pour vérifier la présence des valeurs.
fn analyser(donnees: &Value, texte: Option<&str>, aujourd_hui: NaiveDate, image: bool) -> (Option<Resultat>, Vec<Faute>) {
    let (mut r, mut f) = (Resultat::default(), vec![]);
    for (cle, libelle, sorte) in champs() {
        if let Some((p, fautes)) = controler_champ(donnees, cle, libelle, sorte, texte, aujourd_hui, !image) {
            r.propositions.push(p);
            f.extend(if image { adapter_image(fautes) } else { fautes });
        }
    }
    let total = r.nombre("total");
    if let (Some(tva), Some(t)) = (r.nombre("tva"), total) {
        if tva > t * 0.25 {
            f.push(faute("tva", tr!("la TVA ({0}) dépasse 25 % du total : ce n'est pas plausible", euro(tva))));
        }
    }
    for (i, a) in liste(donnees, "articles").iter().enumerate() {
        if !en_texte(&a["nom"]).is_empty() {
            let (ligne, fautes) = controler_article(i + 1, a, texte, image);
            r.lignes.push(ligne);
            f.extend(fautes);
        }
    }
    if total.is_some() {
        // Frais de port : ceux proposés par le modèle, sinon ceux que les règles lisent dans le texte.
        let port = r.nombre("frais_port").or_else(|| frais_de_port(texte?));
        let montants: Vec<f64> = r.lignes.iter().filter_map(|l| l.montant.valeur.as_f64()).collect();
        f.extend(c::controler_total(&montants, total, r.nombre("tva"), port, r.nombre("remise")).into_iter().map(|m| faute("total", m)));
    }
    (Some(r), f)
}
/// Lecture d'image : une valeur absente du texte reconnu n'est pas forcément fausse (la lecture a pu échouer).
fn adapter_image(fautes: Vec<Faute>) -> Vec<Faute> {
    let absent = tr!("n'apparaît pas dans le texte");
    fautes.into_iter().filter(|f| !f.message.contains(&tr!("la phrase citée")) && !f.message.contains(&tr!("ne figure pas dans la phrase")))
        .map(|f| if f.message.contains(&absent) { faute(&f.cle, f.message.replace(&absent, &tr!("lu sur l'image mais absent du texte reconnu par l'OCR"))) } else { f }).collect()
}
fn controler_article(numero: usize, a: &Value, texte: Option<&str>, image: bool) -> (LigneIa, Vec<Faute>) {
    let cle = format!("ligne{numero}");
    let nom = en_texte(&a["nom"]);
    let phrase = if vrai(&a["phrase"]) { afficher(&a["phrase"]) } else { String::new() };
    let mut f = vec![];
    let mut quantite = c::lire_nombre(&a["quantite"]).filter(|q| *q != 0.0).unwrap_or(1.0);
    if quantite.fract() != 0.0 || !(1.0..=999.0).contains(&quantite) {
        f.push(faute(&cle, tr!("ligne {0} : la quantité « {1} » n'est pas plausible", numero, afficher(&a["quantite"]))));
        quantite = 1.0;
    }
    let unitaire = c::lire_nombre(&a["prix_unitaire"]);
    let montant = c::lire_nombre(&a["montant"]).or_else(|| unitaire.map(|u| arrondi(u * quantite, 2)));
    let mut l = LigneIa { nom: Proposition::new(&cle, tr!("Article {0}", numero), nom.clone().into()), quantite: Proposition::new(&cle, tr!("Quantité ligne {0}", numero), (quantite as i64).into()),
        montant: Proposition::new(&cle, tr!("Montant ligne {0}", numero), json!(montant.map(|m| arrondi(m, 2)))) };
    if let Some(t) = texte {
        if !c::texte_present(&nom, t, 0.6) {
            f.push(grave(&cle, tr!("ligne {0} : l'article « {1} » n'apparaît pas dans le texte", numero, nom)));
        }
        if let Some(m) = montant.filter(|m| !c::nombre_present(*m, t)) {
            f.push(grave(&cle, tr!("ligne {0} : le montant {1} n'apparaît pas dans le texte", numero, euro(m))));
        }
        if let Some(u) = unitaire.filter(|u| quantite > 1.0 && !c::nombre_present(*u, t)) {
            f.push(faute(&cle, tr!("ligne {0} : le prix unitaire {1} n'apparaît pas dans le texte", numero, euro(u))));
        }
        let position = if phrase.is_empty() { None } else { c::localiser(&phrase, t) };
        if !phrase.is_empty() && position.is_none() && !image {
            f.push(faute(&cle, tr!("ligne {0} : la phrase citée n'apparaît pas dans le texte", numero)));
        }
        l.nom.position = position.or_else(|| c::localiser(&nom, t));
    }
    if montant.is_none() {
        f.push(faute(&cle, tr!("ligne {0} : montant manquant pour « {1} »", numero, nom)));
    }
    f.extend(c::controler_ligne(numero, Some(quantite), unitaire, montant).into_iter().map(|m| faute(&cle, m)));
    if a["sur"] == Value::Bool(false) {
        f.push(faute(&cle, tr!("ligne {0} : tu as indiqué un doute ; relis cette ligne", numero)));
    }
    (l, if image { adapter_image(f) } else { f })
}
fn resumer(mut r: Resultat) -> Resultat {
    let nb = |x: &str| r.propositions.iter().chain(r.lignes.iter().map(|l| &l.nom)).filter(|p| p.statut == x).count();
    let (verts, oranges, rouges) = (nb("vert"), nb("orange"), nb("rouge"));
    let s = |n: usize| if n > 1 { "s" } else { "" };
    let mut m = vec![tr!("{0} vérifié{1}", verts, s(verts))];
    if oranges > 0 {
        m.push(tr!("{0} à vérifier", oranges));
    }
    if rouges > 0 {
        m.push(tr!("{0} non retrouvé{1} (laissé{2} vide{3})", rouges, s(rouges), s(rouges), s(rouges)));
    }
    let correction = match r.corrections { 0 => String::new(), 1 => tr!(", après 1 correction"), n => tr!(", après {0} corrections", n) };
    r.message = tr!("Propositions de l'IA : {0}{1}.", m.join(", "), correction);
    r
}

// ── Nettoyage des noms d'articles ──

const SYSTEME_NOMS: &str = "Tu rends lisibles des noms d'articles abrégés écrits sur des factures (souvent en majuscules). Sépare marque, modèle, capacité et couleur. N'ajoute AUCUN chiffre qui n'est pas dans le nom d'origine (256GB devient 256 Go, mais n'invente ni capacité ni numéro de modèle). Si tu n'es pas sûr d'une partie, laisse-la vide. Réponds uniquement en JSON.";
const EXEMPLE_NOMS: &str = r#"{"articles": [{"n": 1, "nom": "iPhone 15 Pro 256 Go, titane naturel", "marque": "Apple", "modele": "iPhone 15 Pro", "capacite": "256 Go", "couleur": "titane naturel"}]}"#;

/// Version lisible de chaque nom. L'original reste toujours proposé : l'utilisateur choisit.
pub fn nettoyer_noms(client: &Client, noms: &[String]) -> R<Vec<Value>> {
    let mut sortie = vec![];
    for lot in noms.chunks(12) {
        let liste = lot.iter().enumerate().map(|(i, n)| format!("{}. {n}", i + 1)).collect::<Vec<_>>().join("\n");
        let demande = format!("[tache:noms-articles]\nNoms à rendre lisibles :\n{liste}\nFormat (exemple pour « APPLE IPHONE 15 PRO 256GB NAT TIT ») :\n{EXEMPLE_NOMS}");
        let e = avec_corrections(client, question(SYSTEME_NOMS, demande), &[], |d| analyser_noms(d, lot))?;
        for (i, original) in lot.iter().enumerate() {
            let cle = format!("nom{}", i + 1);
            let p = e.resultat.as_ref().and_then(|m| m.get(&(i + 1))).cloned().unwrap_or(Value::Null);
            let texte = |k: &str| if vrai(&p[k]) { afficher(&p[k]) } else { String::new() };
            let restante = e.fautes.iter().rfind(|f| f.cle == cle);
            if texte("nom").is_empty() || restante.is_some() {
                sortie.push(json!({"original": original, "propose": "", "marque": "", "modele": "", "capacite": "", "couleur": "", "statut": if restante.is_some() { "orange" } else { "gris" },
                    "raison": restante.map_or_else(|| tr!("pas de proposition"), |f| f.message.clone())}));
                continue;
            }
            let supposes: Vec<&str> = ["marque", "couleur"].into_iter().filter(|k| !texte(k).is_empty() && !c::texte_present(&texte(k), original, 1.0)).collect();
            let deux_fois = e.compte.get(&cle).is_some_and(|n| *n >= 2);
            let raison = if !supposes.is_empty() { tr!("{0} supposé{1} d'après le nom", supposes.join(&tr!(" et ")), if supposes.len() > 1 { "s" } else { "" }) }
                else if deux_fois { tr!("corrigé 2 fois") } else { tr!("aucun chiffre ajouté") };
            sortie.push(json!({"original": original, "propose": texte("nom"), "marque": texte("marque"), "modele": texte("modele"), "capacite": texte("capacite"), "couleur": texte("couleur"),
                "statut": if !supposes.is_empty() || deux_fois { "orange" } else { "vert" }, "raison": raison}));
        }
    }
    Ok(sortie)
}
fn analyser_noms(donnees: &Value, lot: &[String]) -> (Option<HashMap<usize, Value>>, Vec<Faute>) {
    let (mut trouves, mut f) = (HashMap::new(), vec![]);
    let chiffres = |t: &str| re!(r"\d+").find_iter(t).map(|m| m.as_str().to_string()).collect::<BTreeSet<_>>();
    for a in liste(donnees, "articles") {
        let n = a["n"].as_f64().map(|n| n as i64).or_else(|| a["n"].as_str()?.trim().parse().ok()).unwrap_or(0);
        let Some(original) = usize::try_from(n - 1).ok().and_then(|i| lot.get(i)) else { continue };
        let origine = chiffres(original);
        let ajoutes: BTreeSet<String> = ["nom", "modele", "capacite"].iter().flat_map(|k| chiffres(&en_texte(&a[k]))).filter(|x| !origine.contains(x)).collect();
        if !ajoutes.is_empty() {
            f.push(faute(&format!("nom{n}"), tr!("article {0} (« {1} ») : les chiffres {2} n'existent pas dans le nom d'origine, ne les invente pas", n, original, ajoutes.into_iter().collect::<Vec<_>>().join(", "))));
        }
        trouves.insert(n as usize, a.clone());
    }
    (Some(trouves), f)
}
