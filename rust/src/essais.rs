//! Compare la version Rust à l'appli habituelle : `essais/attendus/*.json` est écrit par `essais/attendus.py`.
use crate::json::*;
use crate::*;
use parking_lot::Mutex;
use std::sync::atomic::Ordering::SeqCst;

fn attendus(nom: &str) -> Value {
    serde_json::from_slice(&std::fs::read(format!("{}/essais/attendus/{nom}.json", env!("CARGO_MANIFEST_DIR"))).unwrap()).unwrap()
}
/// Les essais qui changent la langue ou le dossier passent l'un après l'autre.
pub static SEUL: parking_lot::Mutex<()> = parking_lot::Mutex::new(());
fn egal(quoi: &str, a: Value, b: &Value, fautes: &mut Vec<String>) {
    if a != *b { fautes.push(format!("{quoi}\n   rust   {a}\n   python {b}")); }
}
fn bilan(f: Vec<String>, sur: usize) { assert!(f.is_empty(), "{} écarts sur {sur} :\n{}", f.len(), f.iter().take(25).cloned().collect::<Vec<_>>().join("\n")); println!("{sur} comparaisons identiques"); }

#[test]
fn textes_dates_montants() {
    let _g = SEUL.lock(); let a = attendus("outils"); let (mut f, mut n) = (vec![], 0);
    for (code, cas) in a.as_object().unwrap() {
        i18n::choisir(code);
        for c in cas.as_array().unwrap() {
            n += 1; let (quoi, x, y) = (c[0].as_str().unwrap(), &c[1], &c[2]); let t = x.as_str().unwrap_or("");
            let r = match quoi {
                "euro" => json!(outils::euro(x.as_f64())), "euro0" => json!(outils::euro_d(x.as_f64(), false)), "pourcent" => json!(outils::pourcent(x.as_f64())),
                "decimal" => json!(outils::decimal(x.as_f64())), "g" => json!(outils::decimal_g(x.as_f64())), "sans_accents" => json!(outils::sans_accents(t)),
                "lire_montant" => json!(outils::lire_montant(t)), "lire_saisie" => json!(outils::lire_saisie(t)), "nom" => json!(outils::nom_fichier_sur(t, 80)),
                "dates" => json!(outils::trouver_dates(t).iter().map(|d| outils::iso(d.1)).collect::<Vec<_>>()), "longue" => json!(outils::date_longue(outils::en_date(t))),
                "compter" => json!(outils::pluriel(x[0].as_i64().unwrap(), x[1].as_str().unwrap())),
                "tr" => json!(i18n::traduire(x[0].as_str().unwrap(), &x.as_array().unwrap()[1..].iter().map(|v| v.as_str().map_or_else(|| v.to_string(), str::to_string)).collect::<Vec<_>>())),
                "suite" => json!([i18n::suite(t), i18n::minuscules(t), i18n::majuscule(t)]), "partout" => json!(i18n::origine_partout(t)),
                "solidite" => { let s = securite::solidite(t); json!([s.0, s.1]) }
                "garantie" => { let d = |i: usize| outils::en_date(x[i].as_str().unwrap_or("")); let g = regles::garantie(d(0), d(1), x[2] == true, x[3].as_i64(), d(4).unwrap()); json!([g.fin.map(outils::iso), g.jours_restants, g.niveau, g.texte]) }
                "revente" => json!(regles::valeur_revente(x[0].as_f64(), outils::en_date(x[1].as_str().unwrap()), x[2].as_f64().unwrap(), x[3] == true, outils::en_date("2026-12-30").unwrap())),
                _ => panic!("{quoi}"),
            };
            egal(&format!("{code} {quoi}({x})"), r, y, &mut f);
        }
    }
    i18n::choisir("fr"); bilan(f, n);
}

#[test]
fn coffre_de_l_appli_habituelle() {
    let a = attendus("coffre"); let d = std::path::PathBuf::from(s(&a, "dossier")); let c = securite::deverrouiller(&d, s(&a, "mdp")).unwrap();
    assert_eq!(securite::deverrouiller_secours(&d, s(&a, "secours")).unwrap().cle_brute(), c.cle_brute());
    assert_eq!(c.fichiers().dechiffrer(&std::fs::read(d.join("piece.bin")).unwrap(), securite::MAGIC).unwrap(), b"bonjour \x00 facture");
    assert_eq!(c.fichiers().dechiffrer_texte(s(&a, "texte")).unwrap(), "é € texte"); assert_eq!(c.chiffreur("ia").empreinte("abc"), s(&a, "empreinte"));
    let cx = base::Base::fermee(&d.join("inventaire.db")); let c = std::sync::Arc::new(c); cx.ouvrir(Some(c.clone())).unwrap();
    assert_eq!(cx.nombre("SELECT COUNT(*) FROM achats", &[]).unwrap(), 2); assert_eq!(cx.valeur("SELECT nom FROM achats WHERE id=1", &[]).unwrap(), "Écran 27″");
    let schema = |b: &base::Base| b.tous("SELECT type, name, sql FROM sqlite_master ORDER BY name", &[]).unwrap(); assert_eq!(json!(schema(&cx)), a["schema"]);
    let neuf = std::env::temp_dir().join(format!("pk_neuf_{}", std::process::id())); std::fs::create_dir_all(&neuf).unwrap();
    let b = base::Base::fermee(&neuf.join("inventaire.db")); b.ouvrir(Some(c.clone())).unwrap(); assert_eq!(json!(schema(&b)), a["schema"]);
    assert!(b.ensemble(|| { b.inserer("achats", &json!({"nom": "x"}))?; Err::<(), _>(erreur::Erreur::refus("non")) }).is_err()); assert_eq!(b.nombre("SELECT COUNT(*) FROM achats", &[]).unwrap(), 0);
    b.inserer("achats", &json!({"nom": "Souris", "prix_ttc": 12.5})).unwrap(); b.fermer().unwrap(); assert!(securite::est_chiffre(&b.chemin)); assert!(base::verifier_sauvegarde(&b.chemin, &c));
    let e = securite::deverrouiller(&d, "mauvais mot").err().unwrap(); assert_eq!(e.genre, erreur::Genre::MotDePasse(0));
    // et dans l'autre sens : un coffre et une base faits par la version Rust, relus ensuite par l'appli habituelle
    let (config, cle, secours) = securite::preparer("Un mot de passe rust").unwrap(); let r = d.join("rust"); std::fs::create_dir_all(&r).unwrap(); let _ = std::fs::remove_file(r.join("inventaire.db"));
    securite::ecrire_config(&r, &config).unwrap(); let c = std::sync::Arc::new(securite::Coffre::new(cle)); let b = base::Base::fermee(&r.join("inventaire.db")); b.ouvrir(Some(c.clone())).unwrap();
    b.inserer("achats", &json!({"nom": "Fait en Rust é"})).unwrap(); std::fs::write(r.join("piece.bin"), c.fichiers().chiffrer(b"piece rust", securite::MAGIC)).unwrap(); std::fs::write(r.join("secours.txt"), secours).unwrap(); b.fermer().unwrap();
}

#[test]
fn lecture_des_fichiers() {
    use factures::lecture::*; let a = attendus("lecture"); let cas = a.as_array().unwrap(); let f = Mutex::new(vec![]); let rang = std::sync::atomic::AtomicUsize::new(0);
    std::thread::scope(|t| for _ in 0..4 { t.spawn(|| while let Some(c) = cas.get(rang.fetch_add(1, SeqCst)) {
        let p = std::path::PathBuf::from(s(c, "fichier")); let l = lire_fichier(&p); let mut g = vec![]; let nom = chemins::nom(&p);
        egal(&format!("{nom} texte"), json!(l.texte), &c["texte"], &mut g); egal(&format!("{nom} methode"), json!([l.methode, l.pages, l.avertissement.is_empty()]), &c["infos"], &mut g); if !g.is_empty() { g.push(l.avertissement.clone()); }
        if !c["relecture"].is_null() { let r = relire_capture(&p, true, 3); egal(&format!("{nom} montants"), json!(r.montants), &c["relecture"][0], &mut g); egal(&format!("{nom} articles"), json!(r.articles), &c["relecture"][1], &mut g); }
        f.lock().extend(g);
    }); });
    bilan(f.into_inner(), cas.len());
}

#[test]
fn extraction_et_decoupage() {
    use factures::{decoupage as dc, resume_commande as rc}; let a = attendus("extraction"); let cas = a.as_array().unwrap(); let jour = outils::en_date("2026-12-30").unwrap();
    let f = Mutex::new(vec![]); let place = std::sync::atomic::AtomicUsize::new(0); let d = |x: Option<chrono::NaiveDate>| json!(x.map(outils::iso));
    std::thread::scope(|t| for _ in 0..8 { t.spawn(|| while let Some(c) = cas.get(place.fetch_add(1, SeqCst)) {
        let x = c[0].as_str().unwrap(); let r = dc::decouper(x, jour); let mut g = vec![]; let docs = c[1].as_array().unwrap(); let nom = |q: &str| format!("{q} dans {:?}", outils::debut(x, 150));
        egal(&nom("nombre"), json!(r.documents.len()), &json!(docs.len()), &mut g);
        for (r, p) in r.documents.iter().zip(docs) {
            let e = &r.extraction; let v = json!([r.nature, r.pages, r.texte, [e.magasin, e.magasin_connu, e.adresse, e.telephone, e.email, e.site, d(e.date), e.numero_facture, e.numero_commande, e.lignes.iter().map(|l| json!([l.nom, l.quantite, l.prix])).collect::<Vec<_>>(),
                e.total, e.tva, e.moyen_paiement, e.carte, e.numero_suivi, e.en_ligne], r.articles.iter().map(|a| json!([a.nom, a.quantite, a.prix, a.prix_unitaire(), a.date_achat, a.date_reception, a.reception_a_confirmer, a.illisible])).collect::<Vec<_>>(),
                r.port, r.remise, d(r.date_commande), d(r.date_livraison), r.sous_total, r.corrections.iter().map(|c| json!([c.champ, c.lu, c.retenu, c.origine])).collect::<Vec<_>>(), r.possibles,
                r.libelle(), r.explication_total(), r.note_corrections(), rc::note_possibles(&r.possibles), dc::signature(r), dc::repartir(&r.articles, r.port, r.remise)]);
            for (i, (a, b)) in v.as_array().unwrap().iter().zip(p.as_array().unwrap()).enumerate() { if i == 3 { for (j, (a, b)) in a.as_array().unwrap().iter().zip(b.as_array().unwrap()).enumerate() { egal(&nom(&format!("champ {j}")), a.clone(), b, &mut g); } } else { egal(&nom(&format!("document {i}")), a.clone(), b, &mut g); } }
        }
        egal(&nom("resume"), json!([r.resume(), r.multiple()]), &json!([c[2], c[3]]), &mut g); let r = rc::lire(x, jour);
        egal(&nom("commande"), json!([rc::est_resume(x), r.marketplace, r.numero, d(r.date_commande), d(r.date_livraison), r.vendeur, r.articles.iter().map(|x| json!([x.nom, x.quantite, x.prix_unitaire, x.illisible])).collect::<Vec<_>>(), r.sous_total, r.rabais, r.port, r.total, r.paiement]), &c[4], &mut g);
        egal(&nom("categories"), json!(outils::lignes(x).iter().map(|l| suggestions::categorie_probable(l)).collect::<Vec<_>>()), &c[5], &mut g); f.lock().extend(g);
    }); });
    bilan(f.into_inner(), cas.len());
}

const TABLES: [&str; 15] = ["achats", "factures", "achat_factures", "magasins", "commandes", "colis", "creations_auto", "reanalyses", "factures_attente", "photos", "sav_dossiers", "sav_historique", "sav_pieces", "achat_projets", "propositions_projet"];
fn tables(db: &base::Base) -> Value {
    json!(TABLES.iter().map(|t| (t.to_string(), json!(db.tous(&format!("SELECT * FROM {t} ORDER BY rowid"), &[]).unwrap().into_iter().map(|l| {
        let mut l = l.as_object().unwrap().clone(); l.retain(|k, _| !["cree_le", "modifie_le", "annule_le", "ajoute_le", "texte", "avant", "apres"].contains(&k.as_str()) && !(k == "date" && ["creations_auto", "reanalyses", "sav_historique"].contains(t)));
        for k in ["achats", "factures", "commandes", "retours", "raisons", "fichiers_joints"] { if let Some(v) = l.get_mut(k) { if let Some(t) = v.as_str() { *v = serde_json::from_str(t).unwrap(); } } } l }).collect::<Vec<_>>()))).collect::<Map<_, _>>())
}
#[test]
fn base_et_enregistrement() {
    use factures::{automatique as au, commandes as cm, decoupage as dc, enregistrement as en, extraction as ex, lecture::Lecture}; use std::path::{Path, PathBuf};
    let _g = SEUL.lock(); let a = attendus("base"); let d = PathBuf::from(s(&a, "dossier")); let ici = d.join("rust"); let _ = std::fs::remove_dir_all(&ici); std::fs::create_dir_all(&ici).unwrap();
    let avant = std::env::var_os("INVENTAIRE_DOSSIER"); unsafe { std::env::set_var("INVENTAIRE_DOSSIER", &ici); } i18n::choisir("fr");
    let db = &base::Base::fermee(&ici.join("inventaire.db")); db.ouvrir(None).unwrap(); let jour = outils::en_date("2026-12-30").unwrap(); let auj = outils::date_fr(Some(outils::aujourd_hui())); let mut f = vec![];
    for n in ["Ma Clio", "Mon PC", "Cuisine Noël"] { db.inserer("projets", &json!({"nom": n, "description": "", "cree_le": "x"})).unwrap(); }
    let gestes = a["gestes"].as_array().unwrap();
    for g in gestes {
        let (n, x) = (i(g, "n"), &g["geste"]); let t = |k: usize| x[k].as_str().unwrap(); let id = || x[1].as_i64().unwrap(); let faire = || -> erreur::R<Value> { Ok(match t(0) {
            "docs" => { let c = Path::new(t(2)); let e = en::empreinte(c)?; let lu = Lecture { texte: t(1).into(), methode: "texte".into(), pages: 1, ..Default::default() }; let mut ds = dc::decouper(t(1), jour).documents; let nb = ds.len();
                let ev = ds.iter_mut().map(|x| au::evaluer_document(db, &lu, x, &e, jour, None)).collect::<erreur::R<Vec<_>>>()?; let r: Vec<Value> = ds.iter().zip(&ev).map(|(x, v)| { let k: Map<String, Value> = x.confirmations.iter().cloned().map(|(a, b)| (a, json!(b))).collect(); json!([v.0, k]) }).collect();
                let mut nou: Vec<_> = ds.into_iter().zip(&ev).filter(|(x, v)| v.raison("doublon").is_none() && !x.articles.is_empty()).map(|x| x.0).collect(); let ig = nb - nou.len();
                if nou.is_empty() { json!([r, null]) } else { json!([r, au::creer_documents(db, c, &mut nou, "", ig, &[])?]) } }
            "annuler" => json!(au::annuler(db, id())?),
            "reanalyser" => { let ds = dc::decouper(t(2), jour).documents; let e = &ds[0].extraction; json!(cm::reanalyser(db, id(), None, &ds, &cm::Commun { magasin: e.magasin.clone(), site: e.site.clone(), moyen_paiement: "PayPal".into(), numero_suivi: "1Z999AA10123456784".into(), ..Default::default() })?) }
            "annuler_reanalyse" => json!(cm::annuler_reanalyse(db, id())?),
            "completer" => { let mut x = dc::decouper(t(1), jour).documents.remove(0); x.extraction.numero_commande = t(2).into(); x.date_livraison = outils::en_date("2026-01-02"); json!(cm::completer_commande(db, &x, Path::new(t(3)))?) }
            "saisie" => { let e = ex::extraire(t(1), jour); let c = PathBuf::from(t(3)); let mut l: Vec<en::LigneSaisie> = vec![]; for x in &e.lignes { l.push(en::LigneSaisie { nom: x.nom.clone(), quantite: x.quantite, prix: x.prix, categorie_id: db.id_categorie(suggestions::categorie_probable(&x.nom), false)? }); }
                let somme: f64 = l.iter().map(|l| l.prix.unwrap_or(0.0)).sum(); if let Some(t) = e.total.filter(|t| somme > 0.0 && (t - somme).abs() >= 0.01) { let mut reste = t; let k = l.len() - 1; for l in &mut l[..k] { let p = outils::arrondi(l.prix.unwrap_or(0.0) * t / somme, 2); l.prix = Some(p); reste -= p; } l[k].prix = Some(outils::arrondi(reste, 2)); }
                let date = e.date.map(outils::iso); let r = en::enregistrer(db, &en::Saisie { fichier: Some(c.clone()), magasin: e.magasin, adresse: e.adresse, telephone: e.telephone, email: e.email, site: e.site, date: date.clone(), numero_facture: e.numero_facture.clone(), numero_commande: e.numero_commande, total: e.total, tva: e.tva,
                    moyen_paiement: e.moyen_paiement, numero_suivi: e.numero_suivi, en_ligne: e.en_ligne, lignes: l, un_achat_par_ligne: !x[2].as_bool().unwrap(), nom_achat: if n % 3 == 0 { "Mon achat".into() } else { String::new() }, suivre_colis: true, texte: e.texte, ..Default::default() })?;
                json!([r.facture_id, r.achat_ids, r.colis_id, r.colis_cree, en::chercher_doublons(db, &e.numero_facture, e.total, date.as_deref(), &en::empreinte(&c)?)?]) }
            "dupliquer" => json!(achats::dupliquer(db, id())?), "supprimer" => { achats::supprimer(db, id())?; Value::Null } "supprimer_facture" => { en::supprimer_facture(db, id())?; Value::Null }
            "joindre" => { let c = Path::new(t(2)); json!([en::joindre_fichier(db, id(), c)?, achats::ajouter_photo(db, id(), c)?]) }
            "sav" => { let k = sav::creer(db, id(), Some("2026-05-04"), " ne marche plus ")?; sav::modifier(db, k, &json!({"statut": t(2), "numero_dossier": "AB"}))?; sav::ajouter_note(db, k, " vu ")?; let i = sav::ajouter_piece(db, k, Path::new(t(3)))?; if n % 2 == 1 { sav::supprimer_piece(db, i)?; }
                json!([k, sav::lister(db, None)?.len(), sav::lister(db, Some(true))?.len(), sav::lister(db, Some(false))?.len(), sav::fiche_panne(db, id(), jour)?.message]) }
            "attente" => { let c = PathBuf::from(t(2)); let lu = Lecture { texte: t(1).into(), methode: "ocr".into(), pages: 2, avertissement: "flou".into() }; let k = au::mettre_en_attente(db, &c, &lu, &en::empreinte(&c)?, &[("total".into(), "raison é".into())], "", &[c.clone()])?; let r = json!([k, au::nombre_en_attente(db)?]); if n % 2 == 1 { au::retirer_attente(db, k)?; } r }
            "modifier" => { achats::enregistrer(db, &json!({"nom": "Renommé", "occasion": true, "inconnu": 3, "pret_a": "Léa", "etat": "prêté"}), Some(id()))?; if projets::evident(&projets::tous(db)?, "Pneu pour Clio").is_some() { projets::rattacher(db, id(), 1)?; } cm::de_l_achat(db, id())?.map_or(Value::Null, |c| c["total"].clone()) }
            _ => { let an = x[2].as_i64(); let y = an.unwrap_or(2026); let ids = |l: Vec<Value>| l.iter().map(|a| a["id"].clone()).collect::<Vec<_>>();
                json!([ids(achats::lister(db, &achats::Filtres { recherche: t(1).into(), annee: an, ..Default::default() })?), achats::annees(db)?, stats::par_mois(db, y)?, stats::total_annee(db, y)?, stats::par_categorie(db, y)?, stats::par_annee(db)?, ids(achats::possedes(db)?), en::lister(db)?.iter().map(|f| json!([f["id"], f["achats"], f["nb_achats"]])).collect::<Vec<_>>()]) }
        }) };
        let r = faire().unwrap_or_else(|e| json!({"erreur": e.texte.contains("FOREIGN KEY")})); let r: Value = serde_json::from_str(&r.to_string().replace(&auj, "<JOUR>")).unwrap(); let b = serde_json::to_string(x).unwrap();
        egal_n(&format!("{n} {}", outils::debut(&b, 60)), &r, &g["resultat"], &mut f);
        if !g["tables"].is_null() { let t = tables(db); for (k, v) in t.as_object().unwrap() { let p = g["tables"][k].as_array().unwrap(); let v = v.as_array().unwrap(); if v.len() != p.len() { f.push(format!("{n} {k} : {} lignes au lieu de {}", v.len(), p.len())); } for (v, p) in v.iter().zip(p) { egal_n(&format!("{n} {k}"), v, p, &mut f); } } }
        if f.len() > 12 { break; }
    }
    db.fermer().unwrap(); let mut l = vec![]; fn aller(d: &Path, l: &mut Vec<PathBuf>) { for e in std::fs::read_dir(d).unwrap().flatten() { if e.path().is_dir() { aller(&e.path(), l) } else { l.push(e.path()) } } } aller(&ici, &mut l);
    let mut l: Vec<String> = l.iter().map(|x| x.strip_prefix(&ici).unwrap().to_string_lossy().replace('\\', "/")).collect(); l.sort(); if f.is_empty() { egal("fichiers", json!(l), &a["fichiers"], &mut f); }
    match avant { Some(v) => unsafe { std::env::set_var("INVENTAIRE_DOSSIER", v) }, None => unsafe { std::env::remove_var("INVENTAIRE_DOSSIER") } } bilan(f, gestes.len());
}
/// Comme `egal`, mais 12 et 12.0 sont pareils, et l'écart est montré au plus près.
fn egal_n(quoi: &str, a: &Value, b: &Value, f: &mut Vec<String>) {
    match (a, b) {
        (Value::Object(x), Value::Object(y)) => { for k in x.keys().chain(y.keys().filter(|k| !x.contains_key(*k))) { egal_n(&format!("{quoi}.{k}"), x.get(k).unwrap_or(&Value::Null), y.get(k).unwrap_or(&Value::Null), f); } }
        (Value::Array(x), Value::Array(y)) if x.len() == y.len() => for (k, (x, y)) in x.iter().zip(y).enumerate() { egal_n(&format!("{quoi}[{k}]"), x, y, f); },
        (Value::Number(x), Value::Number(y)) if x.as_f64() == y.as_f64() => {}
        _ => egal(quoi, a.clone(), b, f),
    }
}
#[test]
fn controles_des_valeurs() {
    use ia::controles as c; let a = attendus("controles"); let cas = a.as_array().unwrap(); let jour = outils::en_date("2026-12-30").unwrap(); let mut f = vec![];
    for x in cas {
        let e = &x[0]; let t = |i: usize| e[i].as_str().unwrap_or(""); let v = &e[4]; let vt = match v { Value::Null => "None".to_string(), Value::Bool(_) => "True".into(), Value::String(s) => s.clone(), Value::Number(n) => n.to_string(), _ => String::new() }; let vf = if vrai(v) { vt.clone() } else { String::new() };
        let ms: Vec<f64> = e[8].as_array().unwrap().iter().filter_map(Value::as_f64).collect(); let n = |i: usize| e[i].as_f64();
        let r = json!([c::nombres(t(0)), c::lire_nombre(v), c::nombre_present(12.5, t(0)), c::dates_du_texte(t(0)).into_iter().map(outils::iso).collect::<Vec<_>>(), c::controler_date(v, Some(t(0)), jour, 3), c::controler_date(v, None, jour, 3), c::texte_present(t(3), t(0), 0.8), c::texte_present(t(2), t(1), 0.6),
            c::identifiant_present(&vt, t(0)), (["facture", "commande", "suivi", "serie"].map(|k| c::controler_format(k, &vf))), c::localiser(t(2), t(0)), c::localiser(t(3), t(0)), c::localiser(t(1), t(0)), (["nombre", "date", "identifiant", "texte"].map(|k| c::phrase_contient(t(1), v, k))),
            c::controler_ligne(2, n(5), n(6), n(7)), c::controler_total(&ms, n(9), Some(1.5), Some(5.0), None), c::controler_total(&ms, n(9), None, None, Some(2.0)), colis::numero_plausible(&vt), colis::transporteur_probable(&vt)]);
        egal_n(&format!("{:?} {v}", outils::debut(t(0), 50)), &r, &x[1], &mut f);
    }
    bilan(f, cas.len());
}
#[test]
fn ia_avec_un_faux_modele() {
    use ia::{client::*, decoupage, enrichissement as en, factures as fa, resume_commande as ir, verification::*}; use factures::{decoupage as dc, extraction as ex, resume_commande as rc};
    let a = attendus("ia"); let cas = a.as_array().unwrap(); let jour = outils::en_date("2026-12-30").unwrap(); let (f, place) = (Mutex::new(vec![]), std::sync::atomic::AtomicUsize::new(0));
    let d = std::env::temp_dir().join("pk_rust_essais/ia/rust"); let _ = std::fs::remove_dir_all(&d); std::fs::create_dir_all(&d).unwrap(); let db = base::Base::fermee(&d.join("inventaire.db")); db.ouvrir(None).unwrap(); let reglages = Reglages::lire(&db);
    let prop = |p: &Proposition| json!([p.cle, p.libelle, p.valeur, p.position, p.statut, p.raison, p.corrections, p.utilisable(), p.texte_statut()]);
    let res = |r: &Resultat| json!([r.propositions.iter().map(prop).collect::<Vec<_>>(), r.lignes.iter().map(|l| [prop(&l.nom), prop(&l.quantite), prop(&l.montant)]).collect::<Vec<_>>(), r.corrections, r.erreurs, r.message]);
    let j = |x: Option<chrono::NaiveDate>| x.map(outils::iso); let resu = |r: &rc::Resume| json!([r.marketplace, r.numero, j(r.date_commande), j(r.date_livraison), r.vendeur, r.articles.iter().map(|x| json!([x.nom, x.quantite, x.prix_unitaire, x.illisible])).collect::<Vec<_>>(), r.sous_total, r.rabais, r.port, r.total, r.paiement]);
    let categories: Vec<(i64, String)> = ["Informatique", "Téléphonie", "Maison", "Électroménager", "Bricolage"].iter().enumerate().map(|(n, x)| (n as i64 + 1, x.to_string())).collect();
    std::thread::scope(|s| for _ in 0..8 { s.spawn(|| while let Some(x) = cas.get(place.fetch_add(1, SeqCst)) {
        let (genre, t) = (x[0].as_str().unwrap(), x[1].as_str().unwrap_or("")); if genre == "base" { continue; }
        let c = Client::new(reglages.clone(), "factures"); c.scenario.lock().0 = liste_textes(&x[2]).into(); let image = [b"image".to_vec()];
        let r = match genre {
            "texte" => { let doutes = fa::champs_incertains(&ex::extraire(t, jour)); fa::relire_texte(&c, t, jour, &doutes).map(|r| json!([doutes, res(&r)])) }
            "image" => fa::lire_image(&c, &image, t, jour).map(|r| res(&r)),
            "corriger" => decoupage::corriger(&c, &dc::decouper(t, jour).documents[0], jour).map(|(d, e)| json!([d.map(|d| json!([d.articles.iter().map(|a| json!([a.nom, a.quantite, a.prix, a.date_achat, a.date_reception, a.reception_a_confirmer])).collect::<Vec<_>>(), d.port, d.remise, d.total(), d.origine])), e])),
            "resume" => ir::lire(&c, &image, t, jour).map(|(r, e)| json!([r.as_ref().map(resu), e, resu(&ir::completer(&rc::lire(t, jour), r.as_ref()))])),
            "fiche" => en::proposer(&c, t, &categories).map(|p| json!([en::quantite_du_titre(t), p.iter().map(|s| json!([s.champ, s.valeur, s.suppose])).collect::<Vec<_>>()])),
            _ => fa::nettoyer_noms(&c, &liste_textes(&x[1])).map(|r| json!(r)),
        }.unwrap_or_else(|e| json!(e.texte));
        let mut g = vec![]; let nom = format!("{genre} {:?}", outils::debut(t, 60)); egal_n(&nom, &r, &x[4], &mut g);
        let envois: Vec<Value> = c.scenario.lock().1.iter().map(|m| serde_json::from_str(m).unwrap()).collect(); let voulus: Vec<Value> = liste_textes(&x[3]).iter().map(|m| serde_json::from_str(m).unwrap()).collect(); egal_n(&format!("{nom} envoi"), &json!(envois), &json!(voulus), &mut g); f.lock().extend(g);
    }); });
    let mut f = f.into_inner(); let g = cas.last().unwrap(); db.definir_param("paiement_defaut", "Carte bancaire").unwrap();
    for x in g[1].as_array().unwrap() {
        db.definir_param("lots_mode", if x[1] == 1 { "objets" } else { "quantite" }).unwrap(); let i = achats::enregistrer(&db, &x[0], None).unwrap(); en::completer_sans_ia(&db, i, x[2].as_str().unwrap(), None).unwrap();
        let s: Vec<en::Suggestion> = x[3].as_array().unwrap().iter().map(|y| en::Suggestion { champ: ["nom", "marque", "modele", "categorie_id"].into_iter().find(|c| y[0] == *c).unwrap(), valeur: y[1].clone(), suppose: y[2] == true }).collect(); egal_n("nombre", &json!(en::appliquer(&db, i, &s).unwrap()), &x[4], &mut f);
    }
    egal_n("fiches", &json!(sans_dates(db.tous("SELECT * FROM achats ORDER BY id", &[]).unwrap())), &g[4], &mut f); bilan(f, cas.len());
}
fn liste_textes(v: &Value) -> Vec<String> { v.as_array().unwrap().iter().map(|t| t.as_str().unwrap().to_string()).collect() }
fn sans_dates(l: Vec<Value>) -> Vec<Value> { l.into_iter().map(|mut l| { let o = l.as_object_mut().unwrap(); o.shift_remove("cree_le"); o.shift_remove("modifie_le"); l }).collect() }

#[test]
fn echanges_sauvegardes_alertes() {
    use std::path::PathBuf; let _g = SEUL.lock(); let a = attendus("echanges"); let racine = PathBuf::from(s(&a, "dossier")); let d = racine.join("rust"); let _ = std::fs::remove_dir_all(&d); std::fs::create_dir_all(&d).unwrap(); let mut f = vec![]; i18n::choisir("fr");
    let avant = std::env::var_os("INVENTAIRE_DOSSIER"); let ici = |d: &std::path::Path| unsafe { std::env::set_var("INVENTAIRE_DOSSIER", d) }; ici(&d);
    let (config, cle, _) = securite::preparer("Un mot de passe rust").unwrap(); securite::ecrire_config(&d, &config).unwrap(); let c = std::sync::Arc::new(securite::Coffre::new(cle)); securite::activer(Some(c.clone())); let db = base::Base::fermee(&d.join("inventaire.db")); db.ouvrir(Some(c.clone())).unwrap();
    for nom in liste_textes(&a["fichiers"]) { egal_n(&nom, &json!(echanges::importer_achats(&db, &racine.join(&nom)).unwrap()), &a["rapports"][&nom], &mut f); }
    let dump = |b: &base::Base| json!(sans_dates(b.tous("SELECT a.*, c.nom AS cat, m.nom AS mag FROM achats a LEFT JOIN categories c ON c.id = a.categorie_id LEFT JOIN magasins m ON m.id = a.magasin_id ORDER BY a.id", &[]).unwrap())); egal_n("achats", &dump(&db), &a["achats"], &mut f);
    for r in a["retours"].as_array().unwrap() { db.modifier("achats", r[0].as_i64().unwrap(), &json!({"retour_statut": "rembourse", "retour_montant": r[1]})).unwrap(); }
    for (nom, v) in a["exports"].as_object().unwrap() { let (code, an) = nom.split_once('_').unwrap(); i18n::choisir(code); let an = an.parse().unwrap(); let p = racine.join(format!("r_{nom}")); let n = echanges::exporter_csv(&db, an, &p, "").unwrap(); egal(nom, json!([n, std::fs::read_to_string(&p).unwrap()]), v, &mut f); echanges::exporter_excel(&db, an, &racine.join(format!("r_{nom}.xlsx")), "").unwrap(); }
    i18n::choisir("fr"); echanges::exporter_csv(&db, 2026, &racine.join("r_protege.zip"), "motdepasse é").unwrap(); echanges::exporter_excel(&db, 2026, &racine.join("r_protege.xlsx"), "motdepasse é").unwrap();
    // chacune relit les sauvegardes de l'autre
    securite::ecrire_octets(&d.join("factures/ici.pdf"), b"ici").unwrap(); let o = db.octets().unwrap(); echanges::sauvegarder(&racine.join("rust.zip"), &o, &c).unwrap(); echanges::verifier(&racine.join("rust.zip"), "", Some(&c)).unwrap(); let compte = dump(&db);
    let refus = |nom: &str, secret: &str| echanges::verifier(&racine.join(nom), secret, None).unwrap_err(); let mdp = s(&a, "mdp");
    assert_eq!(refus("python.zip", "").genre, erreur::Genre::SecretRequis); assert!(matches!(refus("python.zip", "faux mot de passe").genre, erreur::Genre::MotDePasse(_))); for x in ["faux.zip", "sans_base.zip", "modifiee.zip", "coupee.zip"] { assert_eq!(refus(x, mdp).genre, erreur::Genre::Refus, "{x}"); }
    db.fermer().unwrap(); let ancien = echanges::restaurer(&racine.join("python.zip"), mdp).unwrap(); assert!(ancien.join("factures/ici.pdf").is_file() && !d.join("factures/ici.pdf").exists());
    db.ouvrir(Some(c.clone())).unwrap(); assert_eq!(dump(&db), compte); assert!(securite::est_chiffre(&d.join("factures/Facture é.pdf"))); assert_eq!(securite::lire_octets(&d.join("factures/Facture é.pdf")).unwrap(), b"contenu"); assert_eq!(securite::lire_octets(&d.join("photos/1/p.jpg")).unwrap(), b"photo"); assert_eq!(std::fs::read(d.join("factures/abime.pdf")).unwrap(), b"IDE1pas bon");
    db.fermer().unwrap(); std::thread::sleep(std::time::Duration::from_millis(1100)); echanges::restaurer(&racine.join("ancienne.zip"), "").unwrap(); assert_eq!(securite::lire_octets(&d.join("factures/a.pdf")).unwrap(), b"ancien"); assert!(!racine.join("dehors.txt").exists() && !d.join("autre").exists() && !d.join("dehors.txt").exists());
    assert!(!chemins::motif(&d, "restauration_en_cours", "").iter().any(|x| x.exists()));
    // copie sur un autre disque
    let disque = racine.join("disque"); let _ = std::fs::remove_dir_all(&disque); std::fs::create_dir_all(&disque).unwrap(); for n in 10..22 { std::fs::write(disque.join(format!("PurchaseKeeper_2026-01-{n}.zip")), "x").unwrap(); } std::fs::write(disque.join("PurchaseKeeper_perso.zip"), "x").unwrap();
    copie_disque::definir(Some(&disque)).unwrap(); assert_eq!(copie_disque::trouver(), Some(disque.clone())); assert!(copie_disque::meme_disque(&disque)); let t = chrono::Local::now().naive_local(); assert!(copie_disque::a_faire(t)); let x = copie_disque::sauvegarder(&disque, &o, &c).unwrap(); echanges::verifier(&x, "", Some(&c)).unwrap();
    assert_eq!(chemins::motif(&disque, "", "").len(), 9); assert!(disque.join("PurchaseKeeper_perso.zip").exists() && disque.join("PurchaseKeeper_2026-01-21.zip").exists()); copie_disque::noter_reussie(t).unwrap(); let j = |n| t + chrono::Duration::days(n); assert!(!copie_disque::a_faire(j(6)) && copie_disque::a_faire(j(7)) && copie_disque::a_faire(j(-1)) && !copie_disque::en_retard(j(20)) && copie_disque::en_retard(j(22)));
    chemins::regler("copie_volume", json!(1)).unwrap(); assert_eq!(copie_disque::trouver(), None); copie_disque::definir(None).unwrap(); assert!(copie_disque::choisi().is_none());
    // alertes de garantie
    let e = racine.join("alertes_rust"); let _ = std::fs::remove_dir_all(&e); std::fs::create_dir_all(&e).unwrap(); ici(&e); use alerte_garantie as al; let dates = |v: &Value| liste_textes(v).iter().map(|t| outils::en_date(t).unwrap()).collect::<Vec<_>>(); let suite = a["alertes"].as_array().unwrap();
    for (n, x) in suite.iter().enumerate() {
        let g = &x[0]; let jour = || outils::en_date(g[1].as_str().unwrap()).unwrap();
        let r = match g[0].as_str().unwrap() { "delai" => { al::definir_delai(g[1].as_i64().unwrap(), &dates(&g[2])).unwrap(); json!(al::delai()) } "fins" => { al::noter_fins(&dates(&g[1])).unwrap(); Value::Null } "prevenir" => json!(al::a_prevenir(jour(), g[2] == true).into_iter().map(outils::iso).collect::<Vec<_>>()),
            "faites" => { al::noter_faites(&dates(&g[3]), jour(), g[2] == true).unwrap(); Value::Null } _ => json!(al::texte(&dates(&g[2]), jour())) };
        egal_n(&format!("alerte {n} {g}"), &r, &x[1], &mut f); egal_n(&format!("config {n} {g}"), &Value::Object(chemins::lire_config()), &x[2], &mut f);
    }
    securite::activer(None); match avant { Some(v) => unsafe { std::env::set_var("INVENTAIRE_DOSSIER", v) }, None => unsafe { std::env::remove_var("INVENTAIRE_DOSSIER") } } bilan(f, a["fichiers"].as_array().unwrap().len() + a["exports"].as_object().unwrap().len() + suite.len());
}
