//! Factures : la liste, la file « À vérifier », l'écran de vérification et l'écran de découpage.
//!
//! Les factures ouvertes à l'écran vivent ici : la page envoie chaque correction, le moteur refait les contrôles et renvoie ce
//! qu'il faut montrer. Rien n'est enregistré avant « Valider ».

use crate::api::{decrire, decrire_relatif, fichiers_de, ouverte, supprimer_avec_annulation, texte_de};
use crate::api_donnees::choix_categories;
use crate::base::{base, Base};
use crate::erreur::{Erreur, R};
use crate::evenements::{self, message};
use crate::factures::commandes::{self, Commun, Options};
use crate::factures::decoupage::{self, decouper, Analyse, Article, Document};
use crate::factures::enregistrement::{self, LigneSaisie, Saisie};
use crate::factures::extraction::{extraire, frais_de_port, Extraction};
use crate::factures::lecture::{self, Lecture, Relecture};
use crate::factures::{automatique, resume_commande};
use crate::i18n::{actuelle, donnee, majuscule, origine};
use crate::ia::{self, client};
use crate::json::*;
use crate::outils::*;
use crate::{achats, chemins, ocr, p, suggestions, tr, traitement};
use parking_lot::Mutex;
use std::collections::HashMap;
use std::path::PathBuf;
use std::sync::atomic::{AtomicI64, Ordering::SeqCst};
use std::sync::{Arc, LazyLock};

pub fn appeler(nom: &str, p: &Value) -> Option<R<Value>> {
    Some(match nom {
        "factures" => factures(),
        "factures_deposer" => Ok(traitement::deposer(fichiers_de(p, "fichiers")).into()),
        "facture_fichier" => ouverte().and_then(|db| Ok(db.lire("factures", i(p, "id"))?.map_or(Value::Null, |f| fichier_facture(&f)))),
        "facture_supprimer" => ouverte().and_then(|db| supprimer_avec_annulation(&db, &tr!("Facture supprimée (les achats liés sont conservés)."), || enregistrement::supprimer_facture(&db, i(p, "id")))).map(|()| Value::Null),
        "attente_retirer" => ouverte().and_then(|db| supprimer_avec_annulation(&db, &tr!("Facture retirée de la file « À vérifier »."), || automatique::retirer_attente(&db, i(p, "id")))).map(|()| Value::Null),
        "attente_liste" => ouverte().and_then(|db| Ok(automatique::en_attente(&db)?.iter().map(|a| a["id"].clone()).collect())),
        "verifier" => verifier(i(p, "id")),
        "corriger_creation" => corriger(i(p, "id")),
        "annuler_creation" => ouverte().and_then(|db| traitement::annuler_creation(&db, i(p, "id"))).map(Value::from),
        "reanalyser" => reanalyser(i(p, "id")),
        "annuler_reanalyse" => annuler_reanalyse(i(p, "id")),
        "verif_fermer" => fermer(p),
        "verif_ecart" => session(p).and_then(|v| Ok(ecart(&v.lock(), p))),
        "verif_doublons" => session(p).and_then(|v| { let l = doublons(&v.lock(), p)?; Ok(json!(texte_doublons(&l))) }),
        "verif_fusionner" => fusionner(p),
        "verif_separer" => separer(p),
        "verif_valider" => valider(p),
        "decoupage" => session(p).and_then(|v| vue_decoupage(&v.lock())),
        "decoupage_modifier" => session(p).and_then(|v| { let mut v = v.lock(); modifier(&mut v, p)?; vue_decoupage(&v) }),
        "decoupage_relire" => session(p).map(|v| { relire(i(p, "s"), v); Value::Null }),
        "decoupage_valider" => session(p).and_then(|v| valider_decoupage(&mut v.lock(), p)),
        _ => return None,
    })
}

// ── Listes ──────────────────────────────────────────────────────────────────

fn factures() -> R<Value> {
    let db = ouverte()?;
    let l = enregistrement::lister(&db)?;
    let lignes: Vec<Value> = l.iter().map(|f| {
        let ou = |t: &str, sinon: String| if t.is_empty() { sinon } else { t.to_string() };
        let detail: Vec<String> = [date_fr_t(s(f, "date_facture")), if s(f, "nature") == "justificatif" { tr!("Justificatif d'achat (pas une facture TVA)") } else { s(f, "numero_facture").into() }, ou(s(f, "achats"), tr!("aucun achat lié"))].into_iter().filter(|t| !t.is_empty()).collect();
        json!({"id": f["id"], "icone": "factures", "nom": ou(s(f, "magasin"), tr!("Magasin inconnu")), "detail": detail.join(", "), "valeur": crate::json::f(f, "total_ttc").map_or(String::new(), euro)})
    }).collect();
    let attente: Vec<Value> = automatique::en_attente(&db)?.iter().map(|a| {
        let nom = s(a, "nom_original");
        json!({"id": a["id"], "icone": "factures", "nom": if nom.is_empty() { "facture" } else { nom }, "detail": automatique::raisons_attente(a).into_iter().map(|r| r.1).collect::<Vec<_>>().join(" ; "), "nd": "orange",
            "valeur": date_fr_t(debut(s(a, "ajoute_le"), 10)), "nv": "gris"})
    }).collect();
    let (bon, texte) = ocr::etat();
    Ok(json!({"etat": if bon { String::new() } else { texte }, "resume": if l.is_empty() { String::new() } else { pluriel(l.len() as i64, "facture") }, "lignes": lignes,
        "onglet": if attente.is_empty() { tr!("À vérifier") } else { tr!("À vérifier ({0})", attente.len()) }, "attente": attente}))
}
/// Le fichier d'une facture, sous son nom d'origine.
pub fn fichier_facture(f: &Value) -> Value {
    let mut d = decrire_relatif(s(f, "fichier"));
    if b(f, "nom_original") {
        d["nom"] = f["nom_original"].clone();
    }
    d
}

// ── Factures ouvertes à l'écran ─────────────────────────────────────────────

#[derive(Default)]
struct Session {
    numero: i64,
    titre: String,
    chemin: PathBuf,
    lu: Lecture,
    empreinte: String,
    raisons: Vec<(String, String)>,
    /// La facture vient de la file « À vérifier ».
    attente: Option<i64>,
    extraction: Extraction,
    // découpage
    documents: Vec<Document>,
    coches: Vec<bool>,
    doublons: Vec<String>,
    joints: Vec<PathBuf>,
    /// (facture, achat) : ré-analyse d'une facture déjà importée
    reanalyse: Option<(i64, i64)>,
    relecture: String,
    /// Le nom exact du vendeur écrit sur la capture.
    vendeur: String,
}
type Partagee = Arc<Mutex<Session>>;
static OUVERTES: LazyLock<Mutex<HashMap<i64, Partagee>>> = LazyLock::new(Default::default);

pub fn oublier() {
    OUVERTES.lock().clear();
}
fn session(p: &Value) -> R<Partagee> {
    OUVERTES.lock().get(&i(p, "s")).cloned().ok_or_else(|| Erreur::autre("facture fermée"))
}
/// Une seule facture : l'écran de vérification. Plusieurs factures, un avoir ou un résumé de commande : le découpage.
fn ouvrir(db: &Base, mut v: Session) -> R<Value> {
    static NUMERO: AtomicI64 = AtomicI64::new(1);
    v.numero = NUMERO.fetch_add(1, SeqCst);
    let multiple = v.reanalyse.is_some() || {
        let a = decouper(&v.lu.texte, aujourd_hui());
        let multiple = a.multiple();
        if multiple {
            v.documents = a.documents;
        }
        multiple
    };
    let nom = v.titre.clone();
    let vue = if multiple {
        let sauf = v.reanalyse.map(|r| r.0);
        for d in &v.documents {
            v.doublons.push(commandes::doublon(db, d, sauf)?);
        }
        if sauf.is_none() && !v.empreinte.is_empty() && db.un("SELECT id FROM factures WHERE empreinte = ?", p![v.empreinte])?.is_some() {
            v.doublons.iter_mut().filter(|d| d.is_empty()).for_each(|d| *d = tr!("ce fichier a déjà été importé"));
        }
        // Un résumé de commande est toujours coché au départ : même doublon, il est signalé et redemandé à la validation.
        v.coches = v.documents.iter().zip(&v.doublons).map(|(d, x)| x.is_empty() || d.justificatif()).collect();
        suggerer(db, &mut v)?;
        v.titre = if v.reanalyse.is_some() { tr!("Ré-analyser la facture : {0}", nom) } else { tr!("Découper la facture : {0}", nom) };
        json!({"genre": "decoupage", "fixe": fixe_decoupage(db, &v)?, "vue": vue_decoupage(&v)?})
    } else {
        v.extraction = extraire(&v.lu.texte, aujourd_hui());
        v.titre = tr!("Vérifier la facture : {0}", nom);
        json!({"genre": "verification", "vue": vue_verification(db, &v)?})
    };
    let n = v.numero;
    OUVERTES.lock().insert(n, Arc::new(Mutex::new(v)));
    let mut r = vue;
    r["s"] = n.into();
    Ok(r)
}
fn verifier(id: i64) -> R<Value> {
    let db = ouverte()?;
    let Some(a) = db.lire("factures_attente", id)? else { return Ok(Value::Null) };
    let chemin = chemins::absolu(s(&a, "fichier")).unwrap_or_default();
    let nom = if b(&a, "nom_original") { s(&a, "nom_original").to_string() } else { chemins::nom(&chemin) };
    ouvrir(&db, Session { titre: nom, lu: automatique::relire_attente(&a), empreinte: s(&a, "empreinte").into(), raisons: automatique::raisons_attente(&a), joints: automatique::joints_attente(&a), attente: Some(id), chemin, ..Default::default() })
}
/// Défait la création puis ouvre la vérification avec la même facture. Rien si son fichier d'origine n'est plus là.
fn corriger(creation: i64) -> R<Value> {
    let db = ouverte()?;
    match traitement::corriger_creation(&db, creation)? {
        Some(l) => ouvrir(&db, Session { titre: chemins::nom(&l.chemin), chemin: l.chemin, lu: l.lecture, empreinte: l.empreinte, ..Default::default() }),
        None => Ok(Value::Null),
    }
}
/// « Ré-analyser cette facture » depuis la fiche d'un achat.
fn reanalyser(achat: i64) -> R<Value> {
    let refuser = |t: String| { message(&t, "orange", 0, Value::Null); Ok(Value::Null) };
    let facture = achats::factures_liees(&*ouverte()?, achat)?.into_iter().find(|f| b(f, "fichier"));
    let Some(f) = facture else { return refuser(tr!("Cet achat n'a pas de fichier de facture à ré-analyser.")) };
    let Some(chemin) = chemins::absolu(s(&f, "fichier")).filter(|c| c.is_file()) else { return refuser(tr!("Le fichier de cette facture est introuvable.")) };
    let texte = s(&f, "texte");
    let lu = if texte.contains(decoupage::SEPARATEUR) { Lecture { texte: texte.into(), methode: "texte".into(), pages: texte.matches(decoupage::SEPARATEUR).count() + 1, avertissement: String::new() } } else { lecture::lire_fichier(&chemin) };
    let documents = decouper(&lu.texte, aujourd_hui()).documents;
    if documents.iter().all(|d| d.articles.is_empty()) {
        return refuser(tr!("Aucun article n'a pu être lu sur cette facture."));
    }
    let titre = if b(&f, "nom_original") { s(&f, "nom_original").to_string() } else { chemins::nom(&chemin) };
    ouvrir(&*ouverte()?, Session { titre, chemin, lu, documents, reanalyse: Some((i(&f, "id"), achat)), ..Default::default() })
}
fn annuler_reanalyse(id: i64) -> R<Value> {
    let fait = commandes::annuler_reanalyse(&*ouverte()?, id)?;
    evenements::modifie();
    message(&if fait { tr!("Ré-analyse annulée : la facture et ses achats sont comme avant.") } else { tr!("Cette ré-analyse a déjà été annulée.") }, if fait { "ok" } else { "orange" }, 0, Value::Null);
    Ok(fait.into())
}
/// « Ignorer » (la facture quitte la file) ou « Retour » (elle y reste).
fn fermer(p: &Value) -> R<Value> {
    let v = OUVERTES.lock().remove(&i(p, "s"));
    if let (Some(v), true) = (v, b(p, "ignorer")) {
        let v = v.lock();
        if let Some(id) = v.attente {
            let db = ouverte()?;
            let nom = db.lire("factures_attente", id)?.map_or(String::new(), |a| s(&a, "nom_original").into());
            automatique::retirer_attente(&db, id)?;
            message(&tr!("« {0} » ignorée (rien n'a été enregistré).", nom), "info", 0, Value::Null);
        }
    }
    evenements::modifie();
    Ok(Value::Null)
}
/// Facture validée : elle quitte la file, l'écran se ferme.
fn terminee(db: &Base, v: &Session) -> R<()> {
    if let Some(id) = v.attente {
        automatique::retirer_attente(db, id)?;
    }
    OUVERTES.lock().remove(&v.numero);
    evenements::modifie();
    Ok(())
}
/// Valeurs proposées dans les listes communes aux deux écrans.
fn choix(db: &Base) -> R<Value> {
    let mut paiements = vec![json!(["", ""])];
    paiements.extend(achats::MOYENS_PAIEMENT.iter().map(|m| json!([m, donnee(m)])));
    Ok(json!({"categories": choix_categories(db, tr!("Aucune"))?, "magasins": db.tous("SELECT nom FROM magasins ORDER BY nom COLLATE NOCASE", &[])?.iter().map(|m| m["nom"].clone()).collect::<Vec<_>>(), "paiements": paiements}))
}
fn question(titre: String, texte: String) -> Value {
    json!({"question": {"titre": titre, "texte": texte, "oui": tr!("Enregistrer quand même")}})
}

// ── Vérification d'une facture ──────────────────────────────────────────────

fn jour(d: Option<chrono::NaiveDate>) -> String {
    date_fr(d)
}
fn categorie_probable(db: &Base, nom: &str) -> R<Option<i64>> {
    match suggestions::categorie_probable(nom) { "" => Ok(None), c => db.id_categorie(c, false) }
}
fn vue_verification(db: &Base, v: &Session) -> R<Value> {
    let (e, mut bandeaux) = (&v.extraction, vec![]);
    if !v.raisons.is_empty() {
        bandeaux.push(json!([tr!("À vérifier (l'appli n'a rien enregistré toute seule) : ") + &v.raisons.iter().map(|r| r.1.as_str()).collect::<Vec<_>>().join(" ; ") + &tr!(". Les champs en cause sont encadrés en orange."), "orange"]));
    }
    if !v.lu.avertissement.is_empty() {
        bandeaux.push(json!([v.lu.avertissement, "rouge"]));
    }
    match v.lu.methode.as_str() {
        "ocr" => bandeaux.push(json!([tr!("Document lu par reconnaissance de caractères (OCR) : les chiffres peuvent contenir des erreurs, comparez-les avec la facture à droite."), "orange"])),
        "texte" => bandeaux.push(json!([tr!("Texte lu directement dans le PDF. Vérifiez quand même les champs."), "ok"])),
        _ => {}
    }
    let mut lignes = vec![];
    for l in &e.lignes {
        lignes.push(json!({"nom": l.nom, "quantite": l.quantite.to_string(), "prix": decimal(l.prix), "categorie_id": categorie_probable(db, &l.nom)?}));
    }
    let mut douteux: Vec<&str> = vec![];
    for (cle, _) in &v.raisons {
        douteux.extend(match cle.as_str() { "magasin" => &["magasin"][..], "date" => &["date"], "total" => &["total"], "articles" => &["articles"], "chiffres" => &["articles", "total"], _ => &[] });
    }
    Ok(json!({
        "titre": v.titre, "bandeaux": bandeaux, "douteux": douteux, "fichier": decrire(&v.chemin), "texte": if e.texte.is_empty() { tr!("(aucun texte lu)") } else { e.texte.clone() }, "choix": choix(db)?,
        "champs": {"magasin": e.magasin, "adresse": e.adresse, "telephone": e.telephone, "email": e.email, "site": e.site, "date": jour(e.date), "numero_facture": e.numero_facture, "numero_commande": e.numero_commande,
            "total": decimal(e.total), "tva": decimal(e.tva), "paiement": donnee(&e.moyen_paiement), "suivi": e.numero_suivi, "suivre": !e.numero_suivi.is_empty(), "en_ligne": e.en_ligne},
        "lignes": lignes, "nom_unique": if let [l] = e.lignes.as_slice() { l.nom.as_str() } else { "" }, "indication_nom": tr!("Achat {0}", e.magasin).trim(), "nouvelle_categorie": Value::Null,
    }))
}
fn quantite(texte: &str) -> i64 {
    lire_saisie(texte).map_or(1, |q| (q as i64).max(1))
}
fn lignes_saisies(p: &Value) -> Vec<LigneSaisie> {
    liste(p, "lignes").iter().map(|l| LigneSaisie { nom: texte_de(l, "nom"), quantite: quantite(s(l, "quantite")), prix: lire_saisie(s(l, "prix")), categorie_id: io(l, "categorie_id") }).collect()
}
/// (écart entre le total et la somme des lignes, à proposer en répartition ou non)
fn calcul_ecart(lignes: &[LigneSaisie], total: Option<f64>, par_ligne: bool) -> (f64, f64, bool) {
    let somme = arrondi(lignes.iter().filter_map(|l| l.prix).sum(), 2);
    let e = total.filter(|_| !lignes.is_empty()).map_or(0.0, |t| arrondi(t - somme, 2));
    (somme, e, !lignes.is_empty() && e.abs() >= 0.01 && somme > 0.0 && par_ligne)
}
fn ecart(v: &Session, p: &Value) -> Value {
    let lignes: Vec<LigneSaisie> = lignes_saisies(p).into_iter().filter(|l| !l.nom.is_empty()).collect();
    let total = lire_saisie(s(p, "total"));
    let (somme, e, montrer) = calcul_ecart(&lignes, total, b(p, "par_ligne"));
    let mut texte = tr!("{0}, somme des lignes : {1}", pluriel(lignes.len() as i64, "article"), euro(somme));
    if let Some(t) = total {
        texte += &tr!(", total de la facture : {0}", euro(t));
    }
    if montrer {
        let raison = frais_de_port(&v.extraction.texte).filter(|x| *x != 0.0 && (x - e).abs() < 0.01).map_or(String::new(), |x| tr!(" (frais de port lus : {0})", euro(x)));
        texte += &tr!(", écart : {0}{1}", euro(e), raison);
    }
    json!({"texte": texte, "repartir": montrer})
}
fn doublons(v: &Session, p: &Value) -> R<Vec<String>> {
    enregistrement::chercher_doublons(&*ouverte()?, s(p, "numero_facture"), lire_saisie(s(p, "total")), lire_date(s(p, "date")).map(iso).as_deref(), &v.empreinte)
}
fn texte_doublons(l: &[String]) -> String {
    if l.is_empty() { String::new() } else { tr!("Doublon possible : ") + &l.join(" ; ") + &tr!(". Vous pouvez l'ignorer, ou l'enregistrer quand même.") }
}
fn ligne_vue(a: &Article, categorie: Option<i64>) -> Value {
    json!({"nom": a.nom, "quantite": a.quantite.to_string(), "prix": decimal(a.prix), "categorie_id": categorie})
}
fn fusionner(p: &Value) -> R<Value> {
    let l = lignes_saisies(p);
    if l.len() < 2 {
        return Err(Erreur::refus(tr!("Choisissez au moins deux lignes (Ctrl + clic) pour les fusionner.")));
    }
    let article = |l: &LigneSaisie| Article { categorie_id: l.categorie_id, ..Article::new(l.nom.clone(), l.quantite, l.prix) };
    let r = l[1..].iter().fold(article(&l[0]), |a, x| decoupage::fusionner(&a, &article(x)));
    Ok(ligne_vue(&r, r.categorie_id))
}
fn separer(p: &Value) -> R<Value> {
    match lignes_saisies(p).as_slice() {
        [l] if l.quantite > 1 => Ok(decoupage::separer(&Article::new(l.nom.clone(), l.quantite, l.prix)).iter().map(|a| ligne_vue(a, l.categorie_id)).collect()),
        _ => Err(Erreur::refus(tr!("Choisissez une ligne dont la quantité est supérieure à 1."))),
    }
}
fn date_saisie(texte: &str) -> R<Option<String>> {
    match texte.trim() {
        "" => Ok(None),
        t => lire_date(t).map(|d| Some(iso(d))).ok_or_else(|| Erreur::refus(tr!("Date illisible : « {0} » (format JJ/MM/AAAA).", t))),
    }
}
fn valider(p: &Value) -> R<Value> {
    let partagee = session(p)?;
    let v = partagee.lock();
    let c = &p["champs"];
    let par_ligne = b(p, "par_ligne");
    let mut lignes: Vec<LigneSaisie> = lignes_saisies(p).into_iter().filter(|l| !l.nom.is_empty()).collect();
    let total = lire_saisie(s(c, "total"));
    if par_ligne && lignes.is_empty() {
        return Err(Erreur::refus(tr!("Ajoutez au moins un article, ou choisissez « Un seul achat ».")));
    }
    if !par_ligne && total.is_none() && lignes.is_empty() {
        return Err(Erreur::refus(tr!("Indiquez au moins le total de la facture.")));
    }
    let date = date_saisie(s(c, "date"))?;
    let deja = doublons(&v, c)?;
    if !deja.is_empty() && !b(p, "accord") {
        return Ok(question(tr!("Doublon possible"), tr!("Cette facture semble déjà enregistrée :\n\n- ") + &deja.join("\n- ") + &tr!("\n\nL'enregistrer quand même ?")));
    }
    let (somme, _, a_repartir) = calcul_ecart(&lignes, total, par_ligne);
    if let (true, true, Some(t)) = (a_repartir, b(p, "repartir"), total) {
        // L'écart (port, remise) est réparti selon les prix ; la dernière ligne absorbe les centimes.
        let (derniere, autres) = lignes.split_last_mut().unwrap();
        let mut reste = t;
        for l in autres {
            let x = arrondi(l.prix.unwrap_or(0.0) * t / somme, 2);
            l.prix = Some(x);
            reste -= x;
        }
        derniere.prix = Some(arrondi(reste, 2));
    }
    let saisie = Saisie {
        fichier: Some(v.chemin.clone()), magasin: texte_de(c, "magasin"), adresse: texte_de(c, "adresse"), telephone: texte_de(c, "telephone"), email: texte_de(c, "email"), site: texte_de(c, "site"), date,
        numero_facture: texte_de(c, "numero_facture"), numero_commande: texte_de(c, "numero_commande"), total, tva: lire_saisie(s(c, "tva")), moyen_paiement: origine(&texte_de(c, "paiement")), numero_suivi: texte_de(c, "suivi"),
        en_ligne: b(c, "en_ligne"), occasion: b(c, "occasion"), categorie_id: None, lignes, un_achat_par_ligne: par_ligne, nom_achat: texte_de(p, "nom_unique"), suivre_colis: b(c, "suivre"), texte: v.extraction.texte.clone(),
    };
    let db = ouverte()?;
    let r = enregistrement::enregistrer(&db, &saisie)?;
    traitement::apres_creation(&db, r.achat_ids, &v.extraction.carte, None);
    terminee(&db, &v)?;
    Ok(json!({"fini": true}))
}

// ── Découpage ───────────────────────────────────────────────────────────────

/// Catégorie d'après le nom, marquée « suggérée » (en orange).
fn suggerer(db: &Base, v: &mut Session) -> R<()> {
    for a in v.documents.iter_mut().filter(|d| !d.avoir()).flat_map(|d| &mut d.articles).filter(|a| a.categorie_id.is_none()) {
        a.categorie_id = categorie_probable(db, &a.nom)?;
        a.categorie_suggeree = if a.categorie_id.is_some() { "règles".into() } else { String::new() };
    }
    Ok(())
}
/// Ce qui ne change pas pendant la correction.
fn fixe_decoupage(db: &Base, v: &Session) -> R<Value> {
    let e = &v.documents.iter().find(|d| !d.extraction.magasin.is_empty()).unwrap_or(&v.documents[0]).extraction;
    let suivi = v.documents.iter().map(|d| d.extraction.numero_suivi.as_str()).find(|n| !n.is_empty()).unwrap_or("");
    let mut texte = tr!("Ce fichier contient {0}.", Analyse { documents: v.documents.clone(), texte: String::new() }.resume());
    if v.reanalyse.is_some() {
        texte += &tr!(" Les anciens achats de cette facture sont réutilisés (photos, documents et SAV restent attachés) ; tout peut être annulé ensuite.");
    }
    if !v.raisons.is_empty() {
        texte += &(tr!(" À vérifier : ") + &v.raisons.iter().map(|r| r.1.as_str()).collect::<Vec<_>>().join(" ; ") + ".");
    }
    Ok(json!({"titre": v.titre, "bandeau": [texte, if v.raisons.is_empty() { "ok" } else { "orange" }], "fichier": decrire(&v.chemin), "choix": choix(db)?,
        "texte": if v.lu.texte.is_empty() { tr!("(aucun texte lu)") } else { v.lu.texte.replace(decoupage::SEPARATEUR, &tr!("\n— page suivante —\n")) },
        "commun": {"magasin": e.magasin, "paiement": donnee(&e.moyen_paiement), "en_ligne": e.en_ligne, "suivi": suivi, "suivre": !suivi.is_empty()}}))
}
fn vue_decoupage(v: &Session) -> R<Value> {
    let mut lignes = vec![];
    for (di, d) in v.documents.iter().enumerate() {
        let numero = [d.numero(), &d.extraction.numero_commande].into_iter().find(|x| !x.is_empty()).map_or_else(|| tr!("n° {0}", di + 1), str::to_string);
        let nom = match d.nature.as_str() { "avoir" => tr!("Avoir "), "justificatif" => tr!("Justificatif "), _ => tr!("Facture ") } + &numero;
        let aide = d.libelle() + &if d.avoir() { tr!(" (remboursement d'un article)") } else { String::new() };
        for (ai, (a, part)) in d.articles.iter().zip(decoupage::repartir(&d.articles, d.port, d.remise)).enumerate() {
            let suggeree = match a.categorie_suggeree.as_str() { "IA" => tr!("suggérée par l'IA locale"), "règles" => tr!("suggérée d'après le nom"), _ => String::new() };
            lignes.push(json!({"d": di, "a": ai, "document": nom, "aide": aide, "nom": a.nom, "illisible": a.illisible && a.nom.trim().is_empty(), "quantite": a.quantite.to_string(), "unitaire": decimal(a.prix_unitaire()),
                "prix": decimal(a.prix), "paye": decimal(a.prix.map(|x| arrondi(x + part, 2))), "achat": a.date_achat.as_deref().map(date_fr_t), "reception": a.date_reception.as_deref().map(date_fr_t), "categorie_id": a.categorie_id, "suggeree": suggeree, "avoir": d.avoir()}));
        }
    }
    let documents: Vec<Value> = v.documents.iter().enumerate().map(|(n, d)| {
        let (texte, niveau) = verdict(v, n);
        json!({"libelle": d.libelle(), "coche": v.coches[n], "port": decimal(d.port), "remise": decimal(d.remise), "total": decimal(d.total()), "nom_remise": if d.justificatif() { tr!("Rabais") } else { tr!("Remise") }, "verdict": [texte, niveau],
            "livraison": d.justificatif().then(|| match d.date_livraison {
                None => json!({"valeur": "", "note": [tr!("Date de livraison inconnue : en attendant, le délai de retour de 14 jours et la garantie partent de la date de commande (« à confirmer »). Complétez-la dès réception."), "orange"]}),
                x => json!({"valeur": jour(x), "note": [tr!("Les délais de retour et de garantie partent de cette date de livraison."), "ok"]}),
            })})
    }).collect();
    Ok(json!({"titre_documents": tr!("Documents trouvés ({0})", v.documents.len()), "documents": documents, "lignes": lignes, "vendeur": v.vendeur}))
}
/// Le contrôle d'un document, en une phrase et une couleur.
fn verdict(v: &Session, n: usize) -> (String, &'static str) {
    let (d, doublon) = (&v.documents[n], &v.doublons[n]);
    if !v.coches[n] {
        return (if doublon.is_empty() { tr!("Ignoré (non coché) : rien ne sera créé pour ce document.") } else { tr!("Ignoré : {0}.", doublon) }, "gris");
    }
    let coherent = d.coherent();
    let mut texte = d.explication_total() + &if d.origine == "IA" { tr!(" (corrigé par l'IA)") } else { String::new() };
    let mut niveau = if coherent { "ok" } else { "orange" };
    if !d.corrections.is_empty() {
        texte += &tr!(". {0} : vérifiez sur la capture, à droite.", d.note_corrections());
        niveau = "orange";
    } else if !coherent && d.justificatif() {
        if !d.possibles.is_empty() {
            texte += &format!(". {}", resume_commande::note_possibles(&d.possibles));
        }
        texte += &tr!(". Le compte ne tombe pas juste au centime : corrigez si besoin le port, le rabais, le total ou le prix de l'article (double-clic dans le tableau), puis validez. Vous pouvez aussi valider tel quel.");
    } else if !coherent {
        niveau = if d.ecart().is_some_and(|e| e.abs() < 0.10) { "orange" } else { "rouge" };
    }
    let illisibles = d.articles.iter().filter(|a| a.illisible && a.nom.trim().is_empty()).count() as i64;
    if illisibles > 0 {
        texte += &tr!(" {0} sur la capture : saisissez-le dans la case en orange.", pluriel_m(illisibles, "nom d’article illisible", "noms d’articles illisibles"));
        niveau = "orange";
    }
    if d.articles.iter().any(|a| a.categorie_suggeree == "IA") {
        texte += &tr!(" Catégorie suggérée par l'IA locale (cadre orange) : à valider.");
    }
    if !v.relecture.is_empty() && !coherent {
        texte += &format!(" {}", v.relecture);
    }
    if !doublon.is_empty() {
        return (tr!("Doublon : {0}. Décochez-le pour ne rien créer en double. {1}", doublon, texte), "orange");
    }
    (texte, niveau)
}
/// Une correction faite dans l'écran de découpage.
fn modifier(v: &mut Session, p: &Value) -> R<()> {
    let choisies: Vec<(usize, usize)> = liste(p, "lignes").iter().filter_map(|l| Some((l.get(0)?.as_u64()? as usize, l.get(1)?.as_u64()? as usize)))
        .filter(|(d, a)| v.documents.get(*d).is_some_and(|x| *a < x.articles.len())).collect();
    let (d, valeur) = (i(p, "d") as usize, s(p, "valeur").trim().to_string());
    match s(p, "quoi") {
        "coche" => if let Some(c) = v.coches.get_mut(d) { *c = b(p, "oui") },
        "montant" => {
            let Some(doc) = v.documents.get_mut(d) else { return Ok(()) };
            let x = lire_saisie(&valeur);
            match s(p, "champ") { "port" => doc.port = x, "remise" => doc.remise = x.map(f64::abs).filter(|r| *r != 0.0), _ => doc.extraction.total = x }
            // Un montant corrigé automatiquement que vous changez n'est plus « à confirmer » : c'est le vôtre.
            let (port, remise, total) = (doc.port, doc.remise, doc.total());
            doc.corrections.retain(|c| match c.champ.as_str() { "rabais" => remise, "port" => port, "total" => total, _ => Some(c.retenu) }.is_some_and(|x| arrondi(x, 2) == arrondi(c.retenu, 2)));
        }
        "livraison" => {
            let date = date_saisie(&valeur)?;
            if let Some(doc) = v.documents.get_mut(d) {
                doc.date_livraison = date.as_deref().and_then(en_date);
                resume_commande::dater(doc);
            }
        }
        "case" => {
            let Some(a) = v.documents.get_mut(d).and_then(|x| x.articles.get_mut(i(p, "a") as usize)) else { return Ok(()) };
            match s(p, "champ") {
                "nom" => a.nom = valeur,
                "quantite" => {
                    let unitaire = a.prix_unitaire();
                    a.quantite = quantite(&valeur);
                    a.prix = unitaire.map(|u| arrondi(u * a.quantite as f64, 2)).or(a.prix); // même prix unitaire, nouveau total
                }
                "unitaire" => a.prix = lire_saisie(&valeur).map(|u| arrondi(u * a.quantite as f64, 2)),
                "prix" => a.prix = lire_saisie(&valeur),
                "achat" => a.date_achat = date_saisie(&valeur)?,
                "reception" => (a.date_reception, a.reception_a_confirmer) = (date_saisie(&valeur)?, false),
                _ => (a.categorie_id, a.categorie_suggeree) = (io(p, "valeur"), String::new()),
            }
        }
        "fusionner" => {
            if choisies.len() < 2 {
                return Err(Erreur::refus(tr!("Choisissez au moins deux lignes (Ctrl + clic) pour les fusionner.")));
            }
            let doc = choisies[0].0;
            if choisies.iter().any(|c| c.0 != doc) {
                return Err(Erreur::refus(tr!("Ces lignes viennent de documents différents : on ne peut fusionner que des lignes d'un même document.")));
            }
            let articles = &mut v.documents[doc].articles;
            let r = choisies[1..].iter().fold(articles[choisies[0].1].clone(), |x, c| decoupage::fusionner(&x, &articles[c.1]));
            articles[choisies[0].1] = r;
            choisies[1..].iter().rev().for_each(|c| { articles.remove(c.1); });
        }
        "separer" => {
            let Some((doc, a)) = choisies.first().copied().filter(|c| choisies.len() == 1 && v.documents[c.0].articles[c.1].quantite > 1) else {
                return Err(Erreur::refus(tr!("Choisissez une ligne dont la quantité est supérieure à 1.")));
            };
            let articles = &mut v.documents[doc].articles;
            let morceaux = decoupage::separer(&articles[a]);
            articles.splice(a..=a, morceaux);
        }
        "ajouter" => {
            let doc = choisies.first().map_or_else(|| v.documents.iter().position(|d| !d.avoir()).unwrap_or(0), |c| c.0);
            let modele = v.documents[doc].articles.first().cloned().unwrap_or_default();
            v.documents[doc].articles.push(Article { date_achat: modele.date_achat, date_reception: modele.date_reception, reception_a_confirmer: modele.reception_a_confirmer, ..Default::default() });
        }
        "retirer" => {
            if choisies.is_empty() {
                return Err(Erreur::refus(tr!("Choisissez la ou les lignes à retirer.")));
            }
            choisies.iter().rev().for_each(|(d, a)| { v.documents[*d].articles.remove(*a); });
        }
        _ => {}
    }
    Ok(())
}

// ── Relecture d'une capture dont le compte ne tombe pas juste ──

fn a_relire(v: &Session) -> bool {
    v.documents.iter().any(|d| d.justificatif() && !d.coherent())
}
fn appliquer(v: &mut Session, relectures: &[(resume_commande::Montants, &str)]) {
    v.documents.iter_mut().filter(|d| d.justificatif() && !d.coherent()).for_each(|d| resume_commande::reconcilier(d, relectures));
}
/// À l'ouverture, en fond : noms des articles et vendeur relus sans la photo ; si le compte ne tombe pas juste, montants relus en
/// plus grand, puis par l'IA locale ; enfin catégories proposées par l'IA. Rien n'est jamais décoché, tout reste modifiable.
fn relire(numero: i64, partagee: Partagee) {
    let montrer = move |v: &Partagee, texte: String| {
        v.lock().relecture = texte;
        evenements::envoyer("decoupage", numero.into());
    };
    std::thread::spawn(move || {
        let jour = aujourd_hui();
        let (fichiers, texte, capture, montants) = {
            let v = partagee.lock();
            if v.reanalyse.is_some() {
                return;
            }
            (std::iter::once(v.chemin.clone()).chain(v.joints.clone()).collect::<Vec<_>>(), v.lu.texte.clone(), v.lu.methode == "ocr" && v.documents.iter().any(Document::justificatif), a_relire(&v))
        };
        let encore_la = || OUVERTES.lock().contains_key(&numero);
        if capture {
            if montants {
                montrer(&partagee, tr!("Relecture agrandie des montants en cours…"));
            }
            let relues: Vec<Relecture> = fichiers.iter().map(|f| lecture::relire_capture(f, montants, 3)).collect();
            let zooms: Vec<String> = relues.iter().flat_map(|r| r.montants.clone()).collect();
            {
                let mut v = partagee.lock();
                for d in v.documents.iter_mut().filter(|d| d.justificatif()) {
                    relues.iter().for_each(|r| resume_commande::appliquer_relecture(d, &r.articles));
                    d.relectures = zooms.clone();
                }
                v.vendeur = v.documents.iter().find(|d| d.justificatif()).map_or(String::new(), |d| d.extraction.magasin.clone());
                appliquer(&mut v, &zooms.iter().map(|t| (resume_commande::montants(&resume_commande::lire(t, jour)), "zoom")).collect::<Vec<_>>());
            }
            let reglages = client::Reglages::lire(&base());
            if a_relire(&partagee.lock()) && encore_la() && client::active(&reglages, "factures") && !client::en_cours() {
                montrer(&partagee, tr!("L'IA locale relit la capture…"));
                let tout = std::iter::once(texte.as_str()).chain(zooms.iter().map(String::as_str)).collect::<Vec<_>>().join(&decoupage::SEPARATEUR.to_string());
                let lu = client::lancer(reglages, "factures", &tr!("L'IA locale relit les montants de la capture…"), |c| {
                    let images: Vec<Vec<u8>> = fichiers.iter().flat_map(|f| lecture::images_pour_ia(f, 1, 1400.0)).collect();
                    ia::resume_commande::lire(c, &images, &tout, jour)
                }).ok().and_then(|r| r.0);
                if let Some(r) = lu {
                    appliquer(&mut partagee.lock(), &[(resume_commande::montants(&r), "ia")]);
                }
            }
            montrer(&partagee, String::new());
        }
        // Articles sans catégorie : l'IA locale en propose une, en orange.
        let sans: Vec<String> = partagee.lock().documents.iter().filter(|d| !d.avoir()).flat_map(|d| &d.articles).filter(|a| a.categorie_id.is_none() && !a.nom.trim().is_empty()).map(|a| a.nom.clone()).collect();
        let (reglages, categories) = { let db = base(); (client::Reglages::lire(&db), db.categories().unwrap_or_default()) };
        if sans.is_empty() || !encore_la() || client::en_cours() || !client::active(&reglages, "fiches") {
            return;
        }
        let categories: Vec<(i64, String)> = categories.iter().map(|c| (i(c, "id"), s(c, "nom").to_string())).collect();
        let r = client::lancer(reglages, "fiches", &tr!("L'IA locale suggère les catégories…"), |c| sans.iter().map(|n| ia::enrichissement::proposer(c, n, &categories)).collect::<R<Vec<_>>>());
        for (nom, l) in sans.iter().zip(r.unwrap_or_default()) {
            if let Some(id) = l.iter().find(|x| x.champ == "categorie_id").and_then(|x| x.valeur.as_i64()) {
                partagee.lock().documents.iter_mut().flat_map(|d| &mut d.articles).filter(|a| a.categorie_id.is_none() && a.nom == *nom).for_each(|a| (a.categorie_id, a.categorie_suggeree) = (Some(id), "IA".into()));
            }
        }
        montrer(&partagee, String::new());
    });
}

fn valider_decoupage(v: &mut Session, p: &Value) -> R<Value> {
    let mut documents: Vec<Document> = v.documents.iter().zip(&v.coches).filter(|x| *x.1).map(|x| x.0.clone()).collect();
    if documents.is_empty() {
        return Err(Erreur::refus(tr!("Aucun document coché : rien à enregistrer (« Ignorer ce fichier » pour quitter).")));
    }
    if documents.iter().flat_map(|d| &d.articles).any(|a| a.illisible && a.nom.trim().is_empty()) {
        return Err(Erreur::refus(tr!("Un nom d'article est illisible sur la capture : saisissez-le dans la case en orange (double-clic), ou retirez la ligne.")));
    }
    for d in &mut documents {
        d.articles.retain(|a| !a.nom.trim().is_empty());
        d.corrections.clear(); // vous avez vu les montants corrigés et validé : ils sont confirmés
    }
    if documents.iter().filter(|d| !d.avoir()).all(|d| d.articles.is_empty()) {
        return Err(Erreur::refus(tr!("Aucun article à enregistrer.")));
    }
    let accords = i(p, "accords");
    let incoherents: Vec<String> = documents.iter().filter(|d| !d.coherent()).map(Document::libelle).collect();
    if !incoherents.is_empty() && accords & 1 == 0 {
        let mut q = question(tr!("Total qui ne tombe pas juste"), tr!("Pour ") + &incoherents.join(", ") + &tr!(", les articles + port − remise ne font pas le total de la facture. Les montants enregistrés seront ceux du tableau. Enregistrer quand même ?"));
        q["accord"] = 1.into();
        return Ok(q);
    }
    let doublons: Vec<&str> = v.doublons.iter().zip(&v.coches).filter(|x| *x.1 && !x.0.is_empty()).map(|x| x.0.as_str()).collect();
    if !doublons.is_empty() && accords & 2 == 0 {
        let mut q = question(tr!("Doublon"), tr!("Déjà importé : ") + &doublons.join(" ; ") + &tr!(". L'enregistrer quand même ?"));
        q["accord"] = 2.into();
        return Ok(q);
    }
    let c = &p["commun"];
    let mut commun = Commun { magasin: texte_de(c, "magasin"), moyen_paiement: origine(&texte_de(c, "paiement")), en_ligne: b(c, "en_ligne"), occasion: b(c, "occasion"), numero_suivi: texte_de(c, "suivi"), suivre_colis: b(c, "suivre"), ..Default::default() };
    if let Some(e) = v.documents.iter().map(|d| &d.extraction).find(|e| e.magasin == commun.magasin) {
        (commun.adresse, commun.telephone, commun.email, commun.site) = (e.adresse.clone(), e.telephone.clone(), e.email.clone(), e.site.clone());
    }
    let resume = Analyse { documents: documents.clone(), texte: String::new() }.resume();
    let db = ouverte()?;
    if let Some((facture, achat)) = v.reanalyse {
        let id = commandes::reanalyser(&db, facture, Some(achat), &documents, &commun)?;
        message(&tr!("Facture ré-analysée : {0}.", resume), "ok", 12000, json!([[actuelle().defaire, "annuler_reanalyse", id]]));
    } else {
        let r = commandes::enregistrer_documents(&db, Some(&v.chemin), &documents, &commun, &Options { pieces: &v.joints, ..Default::default() })?;
        let nombre = r.achat_ids.len() as i64;
        traitement::apres_creation(&db, r.achat_ids, &documents[0].extraction.carte, None);
        let mut texte = format!("{} ({resume})", pluriel_m(nombre, "achat créé", "achats créés"));
        if !r.avoirs_non_rattaches.is_empty() {
            texte += &tr!(" ; avoir non rattaché : {0}", r.avoirs_non_rattaches.join(", "));
        }
        message(&(texte + "."), "ok", 0, Value::Null);
    }
    terminee(&db, v)?;
    Ok(json!({"fini": true}))
}
/// Statut d'un fichier dans le résumé après plusieurs factures.
pub fn statut(t: &str) -> String {
    majuscule(&donnee(t))
}
