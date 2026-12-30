//! Deux PDF prêts à envoyer : l'inventaire pour l'assurance, et la demande au magasin quand un objet tombe en panne.
//!
//! 1. `preparer` et `preparer_panne` lisent la base ;
//! 2. `web/dossier.html` met en page, dans une fenêtre invisible, et Windows en fait un PDF (écritures arabe, indienne,
//!    asiatiques comprises) ;
//! 3. `assembler` y recopie les factures d'origine telles quelles et protège le fichier.

use crate::base::Base;
use crate::erreur::{Erreur, Genre, R};
use crate::i18n::donnee;
use crate::json::*;
use crate::outils::*;
use crate::pdf::{Cadre, Document};
use crate::{achats, chemins, sav, securite, tr};
use std::path::{Path, PathBuf};

pub const MOT_DE_PASSE_MAXI: usize = 40;

fn present(v: &Value) -> Option<PathBuf> {
    chemins::absolu(s(v, "fichier")).filter(|c| c.is_file())
}
fn photo(db: &Base, achat: i64) -> R<Option<PathBuf>> {
    Ok(achats::photos(db, achat)?.iter().find_map(present))
}
/// Factures liées dont le fichier est là.
fn factures(db: &Base, achat: i64) -> R<Vec<(Value, PathBuf)>> {
    Ok(achats::factures_liees(db, achat)?.into_iter().filter_map(|f| present(&f).map(|c| (f, c))).collect())
}
/// Pour chaque achat : a-t-il sa facture, une photo, un numéro de série ?
pub fn presents(db: &Base, achat: &Value) -> R<Value> {
    let ident = i(achat, "id");
    Ok(json!({"facture": !factures(db, ident)?.is_empty(), "photo": photo(db, ident)?.is_some(), "serie": !s(achat, "numero_serie").trim().is_empty()}))
}

/// Ce que la page met en forme, avec à part les images et les factures (lues seulement au moment de s'en servir).
#[derive(Default)]
pub struct Contenu {
    pub page: Value,
    pub photos: Vec<PathBuf>,
    factures: Vec<(i64, PathBuf, Value)>,
}
impl Contenu {
    fn photo(&mut self, chemin: Option<PathBuf>) -> Value {
        chemin.map_or(Value::Null, |c| { self.photos.push(c); (self.photos.len() - 1).into() })
    }
    /// Une facture commune à plusieurs objets n'est qu'une fois dans le dossier.
    fn joindre(&mut self, db: &Base, achat: &Value) -> R<Vec<usize>> {
        let mut rangs = vec![];
        for (f, chemin) in factures(db, i(achat, "id"))? {
            let ident = i(&f, "id");
            let rang = self.factures.iter().position(|x| x.0 == ident).unwrap_or_else(|| {
                let detail = [s(&f, "magasin").to_string(), date_ou_vide(s(&f, "date_facture")), s(&f, "numero_facture").into()].into_iter().filter(|x| !x.is_empty()).collect::<Vec<_>>().join(", ");
                self.factures.push((ident, chemin, json!({"detail": detail, "objets": []})));
                self.factures.len() - 1
            });
            self.factures[rang].2["objets"].as_array_mut().unwrap().push(achat["nom"].clone());
            rangs.push(rang);
        }
        Ok(rangs)
    }
}
fn ensemble(parties: &[&str], lien: &str) -> String {
    parties.iter().filter(|x| !x.is_empty()).copied().collect::<Vec<_>>().join(lien)
}

pub fn preparer(db: &Base, mut liste: Vec<Value>, avec_photos: bool, avec_factures: bool, identite: &str) -> R<Contenu> {
    let mut c = Contenu::default();
    liste.sort_by_cached_key(|a| (s(a, "categorie").is_empty(), sans_accents(&donnee(s(a, "categorie"))).to_lowercase(), -(n(a, "prix_ttc") * 100.0).round() as i64, s(a, "nom").to_string()));
    let mut objets = vec![];
    for a in &liste {
        let mut details: Vec<(String, String)> = vec![];
        let achete = date_ou_vide(s(a, "date_achat"));
        if !achete.is_empty() || !s(a, "magasin").is_empty() {
            details.push((if achete.is_empty() { tr!("Magasin") } else { tr!("Acheté le") }, ensemble(&[&achete, s(a, "magasin")], ", ")));
        }
        if i(a, "quantite") > 1 {
            details.push((tr!("Quantité"), i(a, "quantite").to_string()));
        }
        for (libelle, valeur) in [(tr!("Marque et modèle"), ensemble(&[s(a, "marque"), s(a, "modele")], " ")), (tr!("Numéro de série"), s(a, "numero_serie").into()), (tr!("Rangé dans"), s(a, "lieu_stockage").into())] {
            if !valeur.trim().is_empty() {
                details.push((libelle, valeur.trim().into()));
            }
        }
        let categorie = if s(a, "categorie").is_empty() { tr!("Sans catégorie") } else { donnee(s(a, "categorie")) };
        let (jointes, mention) = if avec_factures { (c.joindre(db, a)?, String::new()) } else {
            (vec![], factures(db, i(a, "id"))?.iter().map(|(f, _)| if s(f, "numero_facture").is_empty() { tr!("oui") } else { s(f, "numero_facture").into() }).collect::<Vec<_>>().join(", "))
        };
        let photo = c.photo(if avec_photos { photo(db, i(a, "id"))? } else { None });
        objets.push(json!({"nom": a["nom"], "categorie": categorie, "prix": n(a, "prix_ttc"), "prix_texte": euro(f(a, "prix_ttc")), "details": details, "photo": photo, "factures": jointes, "mention": mention}));
    }
    let mut categories = std::collections::BTreeMap::<String, f64>::new();
    objets.iter().for_each(|o| *categories.entry(s(o, "categorie").into()).or_default() += n(o, "prix"));
    let categories: serde_json::Map<_, _> = categories.into_iter().map(|(nom, x)| (nom, euro(x).into())).collect();
    c.page = json!({"genre": "assurance", "titre": tr!("Inventaire de mes biens"), "identite": identite.trim(), "total": euro(objets.iter().map(|o| n(o, "prix")).sum::<f64>()), "categories": categories, "objets": objets});
    Ok(c)
}
pub fn preparer_panne(db: &Base, achat: i64, message: &str, nom: &str) -> R<Contenu> {
    let fiche = sav::fiche_panne(db, achat, aujourd_hui())?;
    let (a, g, m) = (&fiche.achat, &fiche.garantie, &fiche.magasin);
    let mut c = Contenu::default();
    let etat = match g.fin {
        None => tr!("date inconnue"),
        Some(_) if g.active() => tr!("jusqu'au {0}", date_fr(g.fin)),
        Some(_) => tr!("terminée le {0}", date_fr(g.fin)),
    };
    let mut details = vec![(tr!("Garantie"), etat)];
    for (libelle, valeur) in [(tr!("Acheté le"), date_ou_vide(s(a, "date_achat"))), (tr!("Numéro de série"), s(a, "numero_serie").into()), (tr!("Numéro de commande"), s(a, "numero_commande").into()),
        (tr!("Magasin"), ensemble(&[s(m, "nom"), s(m, "telephone"), s(m, "email")], ", "))] {
        if !valeur.is_empty() {
            details.push((libelle, valeur));
        }
    }
    let photo = c.photo(photo(db, achat)?);
    let jointes = c.joindre(db, a)?;
    // La facture est dans le PDF : on le dit.
    let message = if jointes.is_empty() { message.to_string() } else { message.replace(&sav::phrase_facture(false), &sav::phrase_facture(true)) };
    let titre = if g.active() { tr!("Demande de prise en charge sous garantie") } else { tr!("Demande de réparation") };
    c.page = json!({"genre": "panne", "titre": titre, "nom": nom.trim(), "message": message.trim(), "objets": [{"nom": a["nom"], "details": details, "photo": photo, "factures": jointes}]});
    Ok(c)
}

/// Image remise à l'endroit (photo prise téléphone couché), réduite, sur fond blanc, en JPEG.
pub fn image_droite(octets: &[u8], cote: u32) -> Option<(Vec<u8>, u32, u32)> {
    use image::{DynamicImage, ImageDecoder, ImageReader};
    let mut d = ImageReader::new(std::io::Cursor::new(octets)).with_guessed_format().ok()?.into_decoder().ok()?;
    let sens = d.orientation().ok()?;
    let mut im = DynamicImage::from_decoder(d).ok()?;
    im.apply_orientation(sens);
    if im.width().max(im.height()) > cote {
        im = im.resize(cote, cote, image::imageops::FilterType::CatmullRom);
    }
    if im.color().has_alpha() {
        let mut fond = image::RgbaImage::from_pixel(im.width(), im.height(), image::Rgba([255; 4]));
        image::imageops::overlay(&mut fond, &im.to_rgba8(), 0, 0);
        im = fond.into();
    }
    let im = im.to_rgb8();
    let mut o = vec![];
    image::codecs::jpeg::JpegEncoder::new_with_quality(&mut o, 88).encode_image(&im).ok()?;
    Some((o, im.width(), im.height()))
}
/// Une facture à recopier : un PDF (toutes ses pages) ou une image.
enum Source { Pdf(Document), Image(Vec<u8>) }
pub struct Pieces(Vec<Option<Source>>);

/// Lit les factures et complète `page` avec la taille de chacune de leurs pages (aucune : fichier illisible, le dossier se fait
/// quand même et le dit).
pub fn lire_pieces(c: &mut Contenu) -> R<Pieces> {
    let (mut pieces, mut dites) = (vec![], vec![]);
    for (_, chemin, dit) in &c.factures {
        let octets = match securite::lire_octets(chemin) {
            Err(e) if e.genre == Genre::Verrouille => return Err(e), // l'appli vient de se verrouiller : on arrête tout
            r => r.unwrap_or_default(),
        };
        let mut tailles: Vec<(f64, f64)> = vec![];
        let source = if octets[..octets.len().min(1024)].windows(4).any(|x| x == b"%PDF") {
            Document::ouvrir(octets, "pdf").ok().filter(|d| !d.protege).and_then(|d| {
                let _ = d.cuire(); // sans tampons ni champs, la facture reste lisible
                tailles = (0..d.pages).map(|n| d.taille(n).map(|t| (t.largeur(), t.hauteur()))).collect::<R<_>>().ok()?;
                Some(Source::Pdf(d))
            })
        } else {
            image_droite(&octets, 1800).map(|(o, l, h)| { tailles.push((l as f64, h as f64)); Source::Image(o) })
        };
        let mut dit = dit.clone();
        dit["pages"] = json!(if source.is_some() { tailles } else { vec![] });
        dites.push(dit);
        pieces.push(source);
    }
    c.page["factures"] = dites.into();
    Ok(Pieces(pieces))
}
pub struct Dossier {
    pub octets: Vec<u8>,
    pub pages: usize,
    pub illisibles: usize,
}
/// `places` : ce que la page a réservé, [page du dossier, facture, page de la facture, x, y, largeur, hauteur].
pub fn assembler(base: Vec<u8>, places: &[Value], pieces: &Pieces, mot_de_passe: &str) -> R<Dossier> {
    let d = Document::ouvrir(base, "pdf")?;
    for x in places {
        let v = |k: usize| x[k].as_f64().unwrap_or(0.0);
        let (page, n) = (v(0) as usize, v(2) as usize);
        let zone = Cadre { x0: v(3) as f32, y0: v(4) as f32, x1: (v(3) + v(5)) as f32, y1: (v(4) + v(6)) as f32 };
        match pieces.0.get(v(1) as usize).and_then(Option::as_ref) {
            Some(Source::Image(o)) => d.poser_image(page, o, zone)?,
            // Page que l'on ne sait pas recopier : on la photographie.
            Some(Source::Pdf(s)) => if d.poser_page(page, s, n, zone).is_err() { d.poser_image(page, &s.image(n, 170.0 / 72.0, 0, None, 3)?.png(), zone)? },
            None => {}
        }
    }
    Ok(Dossier { octets: d.ecrire(&mot_de_passe_du_pdf(mot_de_passe))?, pages: d.pages, illisibles: pieces.0.iter().filter(|p| p.is_none()).count() })
}
/// Même écriture des accents que les lecteurs de PDF, sinon « é » serait refusé à l'ouverture.
pub fn mot_de_passe_du_pdf(texte: &str) -> String {
    use unicode_normalization::UnicodeNormalization;
    texte.nfkc().collect()
}
/// En entier ou pas du tout : un ancien fichier du même nom reste intact si l'écriture échoue.
pub fn ecrire(octets: &[u8], chemin: &Path) -> R<()> {
    chemins::ecrire_fichier(chemin, octets).map_err(|e| {
        let _ = std::fs::remove_file(chemins::a_cote(chemin, ".ecriture"));
        Erreur::refus(tr!("Le fichier n'a pas pu être écrit (est-il ouvert dans un autre programme ?)\n{0}", e))
    })
}
/// Les achats du dossier d'assurance : ceux choisis, ou tous.
pub fn choisis(db: &Base, idents: Option<Vec<i64>>) -> R<Vec<Value>> {
    Ok(achats::possedes(db)?.into_iter().filter(|a| idents.as_ref().is_none_or(|l| l.contains(&i(a, "id")))).collect())
}
