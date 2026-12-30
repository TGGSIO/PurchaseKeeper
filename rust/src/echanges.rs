//! Import CSV des achats, export annuel (CSV et Excel), sauvegarde et restauration.

use crate::base::{self, Base};
use crate::erreur::{Erreur, Genre, R};
use crate::json::*;
use crate::outils::*;
use crate::securite::{self, Coffre};
use crate::{achats, chemins, excel, i18n, stats, tr};
use std::collections::HashMap;
use std::io::{Cursor, Read, Seek, Write};
use std::path::{Path, PathBuf};
use std::sync::OnceLock;
use zip::write::SimpleFileOptions;

// ── Import CSV ──────────────────────────────────────────────────────────────

/// champ de l'achat -> en-têtes de colonnes acceptés (comparés sans accents ni ponctuation), en français et en anglais, puis en
/// espagnol, en allemand et en italien : un export fait dans une langue se relit dans une autre.
const COLONNES: [(&str, &str, &str); 19] = [
    ("nom", "nom objet article designation produit libelle name item titre description", "nombre objeto articulo producto gegenstand artikel bezeichnung produkt nome oggetto articolo descrizione prodotto"),
    ("categorie", "categorie category type", "categoria kategorie"),
    ("marque", "marque brand fabricant", "marca marke"),
    ("modele", "modele model reference ref", "modelo modell modello"),
    ("numero_serie", "numerodeserie numeroserie nserie ndeserie serie serial serialnumber sn", "seriennummer numerodiserie"),
    ("date_achat", "datedachat dateachat date achetele purchasedate boughton datecommande datedecommande", "fechadecompra fecha kaufdatum datum datadiacquisto data"),
    ("date_reception", "datedereception datereception reception recule datedelivraison datelivraison livraison", "fechaderecepcion fechadeentrega erhaltenam lieferdatum datadiricezione datadiconsegna"),
    ("prix_ttc", "prixttc prix montant montantttc total totalttc price priceinclvat cout prixdachat", "precioconiva precio importe preisinklmwst preis betrag prezzoivainclusa prezzo importo"),
    ("tva", "tva montanttva vat", "iva mwst"),
    ("magasin", "magasin vendeur boutique enseigne store shop marchand site", "tienda handler negozio"),
    ("numero_commande", "numerodecommande numerocommande ncommande ndecommande commande order ordernumber orderno", "ndepedido nodepedido numerodepedido bestellnr bestellnummer ndordine numerodordine"),
    ("moyen_paiement", "moyendepaiement paiement payment paymentmethod modedepaiement", "formadepago zahlungsart metododipagamento"),
    ("en_ligne", "enligne achatenligne online internet adistance", "enlinea"),
    ("occasion", "occasion neufouoccasion neufoccasion condition", "usado gebraucht usato"),
    ("garantie_commerciale_mois", "garantiecommerciale garantiecommercialemois garantiemois garantie extensiondegarantie", "garantiacomercial garantia handlergarantie garanziacommerciale garanzia"),
    ("lieu_stockage", "lieudestockage lieustockage lieu emplacement stockage piece rangement", "lugar aufbewahrungsort dovesitrova"),
    ("etat", "etat statut status state", "estado zustand stato"),
    ("notes", "notes note commentaire commentaires remarque remarques", "notas notizen"),
    ("lien", "lien url lienproduit manuel", "enlace link"),
];
const EXPORT: [(&str, &str); 12] = [("date_achat", "Date d'achat"), ("nom", "Nom"), ("categorie", "Catégorie"), ("marque", "Marque"), ("modele", "Modèle"), ("magasin", "Magasin"), ("prix_ttc", "Prix TTC"),
    ("tva", "TVA"), ("moyen_paiement", "Moyen de paiement"), ("numero_commande", "N° de commande"), ("en_ligne", "En ligne"), ("etat", "État")];
const OUI: [&str; 11] = ["oui", "o", "yes", "y", "si", "s", "ja", "j", "1", "true", "vrai"];

fn cle(entete: &str) -> String {
    sans_accents(entete).chars().filter(|c| c.is_alphanumeric()).collect()
}
/// Les en-têtes reconnus, avec ceux de nos propres exports dans chacune des langues de l'appli.
fn entetes() -> &'static HashMap<String, &'static str> {
    static E: OnceLock<HashMap<String, &'static str>> = OnceLock::new();
    E.get_or_init(|| {
        let mut m: HashMap<String, &'static str> = EXPORT.iter().flat_map(|(champ, t)| i18n::partout(t).into_iter().map(|t| (cle(&t), *champ))).collect();
        for (champ, a, b) in COLONNES {
            m.extend(a.split(' ').chain(b.split(' ')).map(|e| (e.to_string(), champ)));
        }
        m
    })
}
#[derive(Default, Debug, serde::Serialize)]
pub struct RapportImport {
    pub importes: usize,
    pub ignores: usize,
    pub colonnes_reconnues: Vec<String>,
    pub colonnes_ignorees: Vec<String>,
    pub erreurs: Vec<String>,
}
/// Texte d'un fichier écrit en UTF-8, sinon dans le jeu de caractères de Windows, sinon en latin-1.
fn decoder(o: &[u8]) -> String {
    if let Ok(t) = std::str::from_utf8(o) {
        return t.trim_start_matches('\u{feff}').into();
    }
    const HAUT: &str = "€\0‚ƒ„…†‡ˆ‰Š‹Œ\0Ž\0\0‘’“”•–—˜™š›œ\0žŸ";
    let windows = !o.iter().any(|b| [0x81, 0x8d, 0x8f, 0x90, 0x9d].contains(b));
    o.iter().map(|b| if windows && (0x80..0xa0).contains(b) { HAUT.chars().nth(*b as usize - 0x80).unwrap() } else { *b as char }).collect()
}
/// Lignes d'un CSV, quel que soit le séparateur (; , tabulation |) ; une note entre guillemets peut tenir sur plusieurs lignes.
fn lire_csv(o: &[u8]) -> Vec<Vec<String>> {
    let texte = decoder(o);
    let premiere = if texte.trim().is_empty() { "" } else { lignes(&texte).first().copied().unwrap_or("") };
    let separateur = [';', ',', '\t', '|'].into_iter().rev().max_by_key(|s| premiere.matches(*s).count()).unwrap_or(';');
    let (mut sortie, mut ligne, mut champ) = (vec![], vec![], String::new());
    let (mut entre, mut commence) = (false, false); // entre guillemets ; quelque chose a été lu dans ce champ
    let mut c = texte.chars().peekable();
    while let Some(x) = c.next() {
        match x {
            '"' if entre => if c.peek() == Some(&'"') { champ.push('"'); c.next(); } else { entre = false },
            _ if entre => champ.push(x),
            '"' if !commence => (entre, commence) = (true, true),
            '\n' | '\r' => {
                ligne.push(std::mem::take(&mut champ));
                sortie.push(std::mem::take(&mut ligne));
                commence = false;
            }
            _ if x == separateur => { ligne.push(std::mem::take(&mut champ)); commence = false; }
            _ => { champ.push(x); commence = true; }
        }
    }
    ligne.push(champ);
    sortie.push(ligne);
    sortie.retain(|l: &Vec<String>| l.iter().any(|c| !c.trim().is_empty()));
    sortie
}
fn dit_oui(t: &str) -> bool {
    let s = sans_accents(t);
    s == "x" || OUI.contains(&s.as_str()) || i18n::origine_partout(t) == "oui"
}
/// Importe des achats depuis un CSV. Les catégories et magasins manquants sont créés.
pub fn importer_achats(db: &Base, chemin: &Path) -> R<RapportImport> {
    let mut lignes = lire_csv(&std::fs::read(chemin)?);
    let mut r = RapportImport::default();
    if lignes.is_empty() {
        r.erreurs.push(tr!("Le fichier est vide."));
        return Ok(r);
    }
    let mut champs: Vec<Option<&str>> = vec![];
    for e in lignes.remove(0) {
        let e = e.trim().to_string();
        let champ = entetes().get(&cle(&e)).copied().filter(|c| !champs.contains(&Some(c))); // deux colonnes pour le même champ : la première
        champs.push(champ);
        if champ.is_some() { &mut r.colonnes_reconnues } else { &mut r.colonnes_ignorees }.push(e);
    }
    if !champs.contains(&Some("nom")) {
        r.erreurs.push(tr!("Aucune colonne « Nom » (ou Objet, Article, Désignation, Produit) n'a été trouvée."));
        return Ok(r);
    }
    db.ensemble(|| {
        for (i, ligne) in lignes.iter().enumerate() {
            let numero = i + 2;
            let lu = |c: &str| champs.iter().position(|x| *x == Some(c)).and_then(|i| ligne.get(i)).map_or("", |t| t.trim());
            if lu("nom").is_empty() {
                r.ignores += 1;
                r.erreurs.push(tr!("Ligne {0} : nom manquant, ligne ignorée.", numero));
                continue;
            }
            let mut a = Map::new();
            a.insert("nom".into(), lu("nom").into());
            for c in ["marque", "modele", "numero_serie", "numero_commande", "moyen_paiement", "lieu_stockage", "notes", "lien"] {
                if !lu(c).is_empty() {
                    a.insert(c.into(), if c == "moyen_paiement" { i18n::origine_partout(lu(c)) } else { lu(c).replace("\r\n", "\n") }.into());
                }
            }
            for c in ["date_achat", "date_reception"].into_iter().filter(|c| !lu(c).is_empty()) {
                match lire_date(lu(c)) {
                    Some(d) => { a.insert(c.into(), iso(d).into()); }
                    None => r.erreurs.push(tr!("Ligne {0} : date illisible « {1} ».", numero, lu(c))),
                }
            }
            for c in ["prix_ttc", "tva"].into_iter().filter(|c| !lu(c).is_empty()) {
                match lire_montant(lu(c)) {
                    Some(m) => { a.insert(c.into(), m.into()); }
                    None => r.erreurs.push(tr!("Ligne {0} : montant illisible « {1} ».", numero, lu(c))),
                }
            }
            let g = lu("garantie_commerciale_mois");
            if !g.is_empty() {
                match lire_montant(g).filter(|m| (0.0..=1200.0).contains(m)) { // 100 ans au plus
                    Some(m) => { a.insert("garantie_commerciale_mois".into(), json!(Some(m as i64).filter(|m| *m > 0))); }
                    None => r.erreurs.push(tr!("Ligne {0} : montant illisible « {1} ».", numero, g)),
                }
            }
            if !lu("en_ligne").is_empty() {
                a.insert("en_ligne".into(), dit_oui(lu("en_ligne")).into());
            }
            if !lu("occasion").is_empty() {
                let v = sans_accents(lu("occasion"));
                a.insert("occasion".into(), (dit_oui(lu("occasion")) || ["occas", "used", "recond", "second", "usad", "usat", "gebrauch"].iter().any(|d| v.starts_with(d))).into());
            }
            if !lu("etat").is_empty() {
                let v = sans_accents(&i18n::origine_partout(lu("etat")));
                a.insert("etat".into(), (*base::ETATS.iter().find(|e| sans_accents(e) == v).unwrap_or(&"en service")).into());
            }
            if !lu("categorie").is_empty() {
                a.insert("categorie_id".into(), json!(db.id_categorie(&i18n::origine_partout(lu("categorie")), true)?));
            }
            if !lu("magasin").is_empty() {
                a.insert("magasin_id".into(), json!(db.id_magasin(lu("magasin"), true)?));
            }
            achats::enregistrer(db, &Value::Object(a), None)?;
            r.importes += 1;
        }
        Ok(())
    })?;
    Ok(r)
}

// ── Export annuel ───────────────────────────────────────────────────────────

enum Case {
    Vide,
    Texte(String),
    Nombre(f64),
    /// zéro sans décimales, comme l'écrit l'appli habituelle quand rien n'a été remboursé
    Zero,
}
impl Case {
    fn texte(&self) -> String {
        match self {
            Case::Vide => String::new(),
            Case::Texte(t) => t.clone(),
            Case::Nombre(x) => decimal(Some(*x)),
            Case::Zero => "0".into(),
        }
    }
    fn largeur(&self) -> usize {
        match self { Case::Texte(t) => longueur(t), Case::Nombre(x) => format!("{x:?}").len(), Case::Zero => 1, Case::Vide => 0 }
    }
}
fn entetes_export() -> Vec<String> {
    vec![tr!("Date d'achat"), tr!("Nom"), tr!("Catégorie"), tr!("Marque"), tr!("Modèle"), tr!("Magasin"), tr!("Prix TTC"), tr!("TVA"), tr!("Remboursé"), tr!("Dépense nette"), tr!("Moyen de paiement"),
        tr!("N° de commande"), tr!("En ligne"), tr!("État")]
}
fn lignes_export(db: &Base, annee: i64) -> R<Vec<Vec<Case>>> {
    let ou_vide = |x: Option<f64>| x.map_or(Case::Vide, Case::Nombre);
    let ou_zero = |x: f64| if x == 0.0 { Case::Zero } else { Case::Nombre(x) };
    Ok(db.tous("SELECT a.*, c.nom AS categorie, m.nom AS magasin FROM achats a LEFT JOIN categories c ON c.id = a.categorie_id LEFT JOIN magasins m ON m.id = a.magasin_id \
        WHERE a.date_achat >= ? AND a.date_achat < ? ORDER BY a.date_achat, a.id", &stats::bornes(annee))?.iter().map(|a| {
        let t = |k: &str| Case::Texte(s(a, k).into());
        let d = |x: &str| Case::Texte(i18n::donnee(x));
        let prix = n(a, "prix_ttc");
        let rendu = if s(a, "retour_statut") == "rembourse" { f(a, "retour_montant").unwrap_or(prix) } else { 0.0 };
        vec![Case::Texte(date_fr_t(s(a, "date_achat"))), t("nom"), d(s(a, "categorie")), t("marque"), t("modele"), t("magasin"), ou_vide(f(a, "prix_ttc")), ou_vide(f(a, "tva")), ou_zero(rendu),
            if prix == 0.0 && rendu == 0.0 { Case::Zero } else { Case::Nombre(arrondi(prix - rendu, 2)) }, d(s(a, "moyen_paiement")), t("numero_commande"), d(if b(a, "en_ligne") { "oui" } else { "non" }), d(s(a, "etat"))]
    }).collect())
}
/// CSV lisible par Excel (séparateur ; et virgule décimale en français). Renvoie le nombre d'achats. Avec un mot de passe : un
/// ZIP protégé (AES-256) contenant le CSV, qui s'ouvre avec 7-Zip, WinRAR…
pub fn exporter_csv(db: &Base, annee: i64, chemin: &Path, mot_de_passe: &str) -> R<usize> {
    let l = lignes_export(db, annee)?;
    let sep = if i18n::formats().1 == "," { ";" } else { "," };
    let champ = |t: String| if t.contains(sep) || t.contains(['"', '\n', '\r']) { format!("\"{}\"", t.replace('"', "\"\"")) } else { t };
    let mut texte = String::from("\u{feff}");
    for ligne in std::iter::once(entetes_export()).chain(l.iter().map(|l| l.iter().map(Case::texte).collect())) {
        texte += &(ligne.into_iter().map(champ).collect::<Vec<_>>().join(sep) + "\r\n");
    }
    let mut contenu = texte.into_bytes();
    if !mot_de_passe.is_empty() {
        let mut z = zip::ZipWriter::new(Cursor::new(vec![]));
        z.start_file(format!("depenses_{annee}.csv"), SimpleFileOptions::default().with_aes_encryption(zip::AesMode::Aes256, mot_de_passe)).map_err(zip_rate)?;
        z.write_all(&contenu)?;
        contenu = z.finish().map_err(zip_rate)?.into_inner();
    }
    chemins::ecrire_fichier(chemin, &contenu)?;
    Ok(l.len())
}
/// Classeur Excel : achats, totaux par mois, par catégorie et par magasin. Avec un mot de passe, Excel le demande à l'ouverture
/// (rien n'est écrit en clair sur le disque).
pub fn exporter_excel(db: &Base, annee: i64, chemin: &Path, mot_de_passe: &str) -> R<usize> {
    use rust_xlsxwriter::{Format, Workbook, XlsxError};
    let rate = |e: XlsxError| Erreur::autre(e.to_string());
    let l = lignes_export(db, annee)?;
    let nombre = l.len();
    let mois = stats::par_mois(db, annee)?;
    let noms = &i18n::actuelle().mois;
    let tableau = |v: Vec<(String, f64)>| v.into_iter().map(|(nom, x)| vec![Case::Texte(i18n::donnee(&nom)), Case::Nombre(x)]).collect::<Vec<_>>();
    let mut par_mois: Vec<Vec<Case>> = (0..12).map(|i| vec![Case::Texte(capitale(&noms[i])), Case::Nombre(mois[i])]).collect();
    par_mois.push(vec![Case::Texte(tr!("Total")), Case::Nombre(arrondi(mois.iter().sum(), 2))]);
    let depenses = tr!("Dépenses");
    let feuilles = [(tr!("Achats {0}", annee), entetes_export(), l, 6..10), (tr!("Par mois"), vec![tr!("Mois"), depenses.clone()], par_mois, 1..2),
        (tr!("Par catégorie"), vec![tr!("Catégorie"), depenses.clone()], tableau(stats::par_categorie(db, annee)?), 1..2),
        (tr!("Par magasin"), vec![tr!("Magasin"), depenses], tableau(stats::par_magasin(db, annee)?), 1..2)];
    let (gras, euros, simple) = (Format::new().set_bold(), Format::new().set_num_format("#,##0.00 \"€\""), Format::new());
    let mut classeur = Workbook::new();
    for (titre, entetes, contenu, en_euros) in feuilles {
        let f = classeur.add_worksheet();
        f.set_name(titre).map_err(rate)?;
        for (c, e) in entetes.iter().enumerate() {
            f.write_string_with_format(0, c as u16, e, &gras).map_err(rate)?;
            let large = contenu.iter().map(|l| l[c].largeur()).chain([longueur(e)]).max().unwrap_or(0);
            f.set_column_width(c as u16, (large + 3).min(60) as f64).map_err(rate)?;
        }
        for (r, ligne) in contenu.iter().enumerate() {
            for (c, case) in ligne.iter().enumerate() {
                let (r, c, format) = (r as u32 + 1, c as u16, if en_euros.contains(&c) { &euros } else { &simple });
                match case {
                    Case::Vide => { f.write_blank(r, c, format).map_err(rate)?; }
                    Case::Texte(t) => { // jamais une formule, même si le nom commence par « = »
                        let t: String = t.chars().filter(|c| !c.is_control() || matches!(c, '\t' | '\n' | '\r' | '\u{7f}'..)).take(32767).collect();
                        f.write_string_with_format(r, c, t, format).map_err(rate)?;
                    }
                    Case::Nombre(x) => { f.write_number_with_format(r, c, *x, format).map_err(rate)?; }
                    Case::Zero => { f.write_number_with_format(r, c, 0, format).map_err(rate)?; }
                }
            }
        }
        f.set_freeze_panes(1, 0).map_err(rate)?;
    }
    let clair = classeur.save_to_buffer().map_err(rate)?;
    chemins::ecrire_fichier(chemin, &if mot_de_passe.is_empty() { clair } else { excel::proteger(&clair, mot_de_passe)? })?;
    Ok(nombre)
}
/// Première lettre en majuscule, le reste en minuscules.
fn capitale(t: &str) -> String {
    let mut c = t.chars();
    c.next().map_or(String::new(), |p| p.to_uppercase().chain(c.as_str().to_lowercase().chars()).collect())
}

// ── Sauvegarde complète ─────────────────────────────────────────────────────
//
// MAGIC_SAUVEGARDE + longueur de l'en-tête (4 octets) + en-tête JSON (les deux « enveloppes » de la clé, comme securite.json)
// + archive ZIP chiffrée. Dans l'archive, les fichiers sont en clair : la restauration les rechiffre avec la clé d'ici.
// Même format que l'appli habituelle : une sauvegarde de l'une se restaure dans l'autre.

const DOSSIERS: [&str; 4] = ["factures", "photos", "pieces", chemins::ATTENTE];
const MAGIC_SAUVEGARDE: &[u8] = b"IDZ1";

fn zip_rate(_: zip::result::ZipError) -> Erreur {
    Erreur::refus(tr!("Ce fichier n'est pas une archive ZIP lisible."))
}
pub fn est_chiffree(source: &Path) -> bool {
    let mut o = [0; 4];
    std::fs::File::open(source).and_then(|mut f| f.read_exact(&mut o)).is_ok() && o == *MAGIC_SAUVEGARDE
}
/// Sauvegarde complète et chiffrée : base, factures, photos et pièces jointes. Tout est assemblé en mémoire : rien de déchiffré
/// n'est écrit sur le disque. `octets` vient de `Base::octets`, pris avant, pour travailler dans un autre fil.
pub fn sauvegarder(cible: &Path, octets: &[u8], c: &Coffre) -> R<()> {
    let donnees = chemins::dossier_donnees();
    let mut z = zip::ZipWriter::new(Cursor::new(vec![]));
    let mut ajouter = |nom: String, contenu: &[u8]| -> R<()> {
        z.start_file(nom, SimpleFileOptions::default().large_file(contenu.len() > u32::MAX as usize / 2)).map_err(zip_rate)?;
        Ok(z.write_all(contenu)?)
    };
    ajouter(chemins::NOM_BASE.into(), octets)?;
    for f in DOSSIERS.iter().flat_map(|d| chemins::fichiers(&donnees.join(d))).filter(|f| !chemins::nom(f).ends_with(".ecriture")) {
        let brut = match chemins::patienter(|| std::fs::read(&f)) {
            Err(e) if e.kind() == std::io::ErrorKind::NotFound => continue, // retiré pendant la sauvegarde
            r => r?,
        };
        // Un seul fichier abîmé ne doit pas empêcher de sauvegarder tout le reste : il est gardé tel quel.
        let contenu = if brut.starts_with(securite::MAGIC) { c.fichiers().dechiffrer(&brut, securite::MAGIC).unwrap_or(brut) } else { brut };
        ajouter(f.strip_prefix(&donnees).unwrap_or(&f).to_string_lossy().replace('\\', "/"), &contenu)?;
    }
    let archive = z.finish().map_err(zip_rate)?.into_inner();
    let config = securite::lire_config(&donnees)?;
    let mut entete = json!({"version": 1});
    for k in ["parametres", "sel_mot_de_passe", "cle_par_mot_de_passe", "sel_secours", "cle_par_secours"] {
        entete[k] = config[k].clone();
    }
    let entete = entete.to_string().into_bytes();
    let mut sortie = MAGIC_SAUVEGARDE.to_vec();
    sortie.extend((entete.len() as u32).to_be_bytes());
    sortie.extend(entete);
    sortie.extend(c.chiffreur("sauvegarde").chiffrer(&archive, b"sauvegarde-v1"));
    Ok(chemins::ecrire_fichier(cible, &sortie)?)
}
fn ouvrir_chiffree(source: &Path, secret: &str, c: Option<&Coffre>) -> R<Vec<u8>> {
    let brut = std::fs::read(source)?;
    let abimee = || Erreur::refus(tr!("Cette sauvegarde chiffrée est abîmée."));
    let taille = brut.get(4..8).map(|t| u32::from_be_bytes(t.try_into().unwrap()) as usize).ok_or_else(abimee)?;
    let entete: Value = brut.get(8..8 + taille).and_then(|e| serde_json::from_slice(e).ok()).ok_or_else(abimee)?;
    let ouvert;
    let c = match c {
        Some(c) => c,
        None if secret.is_empty() => return Err(Erreur::new(Genre::SecretRequis, tr!("Restauration impossible : cette sauvegarde est chiffrée, il faut son mot de passe."))),
        None => { ouvert = securite::ouvrir_avec(&entete, secret)?; &ouvert }
    };
    c.chiffreur("sauvegarde").dechiffrer(&brut[8 + taille..], b"sauvegarde-v1").map_err(|_| Erreur::refus(tr!("Cette sauvegarde chiffrée a été modifiée ou abîmée.")))
}
fn lire_un<A: Read + Seek>(z: &mut zip::ZipArchive<A>, rang: usize) -> R<(String, Vec<u8>)> {
    let mut f = z.by_index(rang).map_err(zip_rate)?;
    let (nom, mut o) = (f.name().map_err(zip_rate)?.to_string(), vec![]);
    f.read_to_end(&mut o).map_err(|_| zip_rate(zip::result::ZipError::FileNotFound))?;
    Ok((nom, o))
}
/// Relit toute une sauvegarde : la base doit être saine, chaque fichier intact. `garder` reçoit chaque fichier utile (chemin
/// relatif, contenu en clair) ; la base arrive en premier.
fn parcourir(source: &Path, secret: &str, c: Option<&Coffre>, mut garder: impl FnMut(&Path, &[u8]) -> R<()>) -> R<()> {
    trait Lisible: Read + Seek {}
    impl<T: Read + Seek> Lisible for T {}
    let flux: Box<dyn Lisible> = if est_chiffree(source) { Box::new(Cursor::new(ouvrir_chiffree(source, secret, c)?)) } else { Box::new(std::io::BufReader::new(std::fs::File::open(source)?)) };
    let mut z = zip::ZipArchive::new(flux).map_err(zip_rate)?;
    let rang = z.index_for_name(chemins::NOM_BASE).ok_or_else(|| Erreur::refus(tr!("Cette archive ne contient pas de base « inventaire.db ».")))?;
    let (_, octets) = lire_un(&mut z, rang)?;
    if octets.starts_with(securite::MAGIC) {
        return Err(Erreur::refus(tr!("La base de cette archive est chiffrée avec une autre clé.")));
    }
    if !base::saine(&octets) {
        return Err(Erreur::refus(tr!("La base contenue dans l'archive est illisible.")));
    }
    garder(Path::new(chemins::NOM_BASE), &octets)?;
    for i in (0..z.len()).filter(|i| *i != rang) {
        let (nom, contenu) = lire_un(&mut z, i)?;
        // Seuls les dossiers connus sont extraits, jamais en dehors du dossier.
        let parties: Vec<&str> = nom.split(['/', '\\']).filter(|p| !p.is_empty() && *p != ".").collect();
        if nom.ends_with('/') || nom.starts_with(['/', '\\']) || parties.len() < 2 || !DOSSIERS.contains(&parties[0]) || parties.iter().any(|p| *p == ".." || p.contains(':')) {
            continue;
        }
        garder(&parties.iter().collect::<PathBuf>(), &contenu)?;
    }
    Ok(())
}
/// Une erreur si l'archive ne peut pas être restaurée. Ne modifie rien, n'écrit rien. `c` : la clé en cours, pour relire une
/// sauvegarde qu'on vient de faire.
pub fn verifier(source: &Path, secret: &str, c: Option<&Coffre>) -> R<()> {
    parcourir(source, secret, c, |_, _| Ok(()))
}
/// Remplace les données actuelles par celles d'une sauvegarde. La base doit être FERMÉE avant l'appel, la clé encore là. Les
/// données actuelles ne sont pas effacées : elles sont déplacées dans « avant_restauration_... », dont le chemin est renvoyé.
/// Les données restaurées sont rechiffrées avec la clé d'ici : le mot de passe actuel reste valable.
pub fn restaurer(source: &Path, secret: &str) -> R<PathBuf> {
    let donnees = chemins::dossier_donnees();
    let quand = chrono::Local::now().format("%Y-%m-%d_%H%M%S");
    let tmp = donnees.join(format!("restauration_en_cours_{quand}"));
    std::fs::create_dir(&tmp)?;
    let r = remettre(source, secret, &donnees, &tmp, &donnees.join(format!("avant_restauration_{quand}")));
    let _ = std::fs::remove_dir_all(&tmp);
    chemins::dossier_donnees(); // recrée les dossiers que la sauvegarde n'avait pas
    r
}
fn remettre(source: &Path, secret: &str, donnees: &Path, tmp: &Path, ancien: &Path) -> R<PathBuf> {
    let actuel = securite::coffre();
    parcourir(source, secret, None, |nom, contenu| {
        let cible = tmp.join(nom);
        if nom == Path::new(chemins::NOM_BASE) {
            return Ok(std::fs::write(cible, match &actuel { Some(c) => c.chiffreur("base").chiffrer(contenu, b"base-v1"), None => contenu.to_vec() })?);
        }
        if contenu.starts_with(securite::MAGIC) { // déjà abîmé à la sauvegarde : remis tel quel
            std::fs::create_dir_all(cible.parent().unwrap_or(tmp))?;
            return Ok(std::fs::write(cible, contenu)?);
        }
        securite::ecrire_octets(&cible, contenu)
    })?;
    std::fs::create_dir(ancien)?;
    // Tout est sur le même disque : chaque remplacement est un simple changement de nom, fait ou pas fait. Si un autre
    // programme bloque un dossier, tout ce qui a déjà bougé revient à sa place.
    let mut bouges: Vec<(PathBuf, PathBuf)> = vec![];
    let mut tout = || -> std::io::Result<()> {
        for nom in std::iter::once(chemins::NOM_BASE).chain(DOSSIERS) {
            let (ici, extrait) = (donnees.join(nom), tmp.join(nom));
            if nom == chemins::ATTENTE && !extrait.exists() {
                continue; // sauvegarde d'avant la 3.4 : elle ne contenait pas ce dossier
            }
            for (de, vers) in [(ici.clone(), ancien.join(nom)), (extrait, ici)] {
                if de.exists() {
                    chemins::patienter(|| std::fs::rename(&de, &vers))?;
                    bouges.push((de, vers));
                }
            }
        }
        Ok(())
    };
    if let Err(e) = tout() {
        for (de, vers) in bouges.iter().rev() {
            chemins::patienter(|| std::fs::rename(vers, de))?;
        }
        std::fs::remove_dir(ancien)?;
        return Err(e.into());
    }
    Ok(ancien.into())
}
