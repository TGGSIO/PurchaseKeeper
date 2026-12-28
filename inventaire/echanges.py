"""Import CSV des achats, export annuel (CSV et Excel), sauvegarde et restauration ZIP."""

from __future__ import annotations

import csv
import io
import json
import os
import sqlite3
import tempfile
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from functools import lru_cache
from pathlib import Path

from . import achats, chemins, langues, securite, stats
from .base import ETATS, Base, copier_base, tout_ou_rien
from .outils import MOIS, date_fr, decimal, lire_date, lire_montant, sans_accents
from .langues import donnee, origine_partout, tr

# --- Import CSV ---------------------------------------------------------------------------

# champ de l'achat -> en-têtes de colonnes acceptés (comparés sans accents ni ponctuation)
_COLONNES = {
    "nom": ("nom", "objet", "article", "designation", "produit", "libelle", "name", "item", "titre", "description"),
    "categorie": ("categorie", "category", "type"),
    "marque": ("marque", "brand", "fabricant"),
    "modele": ("modele", "model", "reference", "ref"),
    "numero_serie": ("numerodeserie", "numeroserie", "nserie", "ndeserie", "serie", "serial", "serialnumber", "sn"),
    "date_achat": ("datedachat", "dateachat", "date", "achetele", "purchasedate", "boughton", "datecommande", "datedecommande"),
    "date_reception": ("datedereception", "datereception", "reception", "recule", "datedelivraison",
                       "datelivraison", "livraison"),
    "prix_ttc": ("prixttc", "prix", "montant", "montantttc", "total", "totalttc", "price", "priceinclvat", "cout", "prixdachat"),
    "tva": ("tva", "montanttva", "vat"),
    "magasin": ("magasin", "vendeur", "boutique", "enseigne", "store", "shop", "marchand", "site"),
    "numero_commande": ("numerodecommande", "numerocommande", "ncommande", "ndecommande", "commande", "order", "ordernumber", "orderno"),
    "moyen_paiement": ("moyendepaiement", "paiement", "payment", "paymentmethod", "modedepaiement"),
    "en_ligne": ("enligne", "achatenligne", "online", "internet", "adistance"),
    "occasion": ("occasion", "neufouoccasion", "neufoccasion", "condition"),
    "garantie_commerciale_mois": ("garantiecommerciale", "garantiecommercialemois", "garantiemois", "garantie",
                                  "extensiondegarantie"),
    "lieu_stockage": ("lieudestockage", "lieustockage", "lieu", "emplacement", "stockage", "piece", "rangement"),
    "etat": ("etat", "statut", "status", "state"),
    "notes": ("notes", "note", "commentaire", "commentaires", "remarque", "remarques"),
    "lien": ("lien", "url", "lienproduit", "manuel"),
}
# Les mêmes colonnes en espagnol, en allemand et en italien : un export fait dans une langue se relit dans une autre.
for _champ, _entetes in {
    "nom": ("nombre", "objeto", "articulo", "producto", "gegenstand", "artikel", "bezeichnung", "produkt", "nome",
            "oggetto", "articolo", "descrizione", "prodotto"),
    "categorie": ("categoria", "kategorie"),
    "marque": ("marca", "marke"),
    "modele": ("modelo", "modell", "modello"),
    "numero_serie": ("numerodeserie", "seriennummer", "numerodiserie"),
    "date_achat": ("fechadecompra", "fecha", "kaufdatum", "datum", "datadiacquisto", "data"),
    "date_reception": ("fechaderecepcion", "fechadeentrega", "erhaltenam", "lieferdatum", "datadiricezione",
                       "datadiconsegna"),
    "prix_ttc": ("precioconiva", "precio", "importe", "preisinklmwst", "preis", "betrag", "prezzoivainclusa", "prezzo",
                 "importo"),
    "tva": ("iva", "mwst"),
    "magasin": ("tienda", "handler", "negozio"),
    "numero_commande": ("ndepedido", "nodepedido", "numerodepedido", "bestellnr", "bestellnummer", "ndordine", "numerodordine"),
    "moyen_paiement": ("formadepago", "zahlungsart", "metododipagamento"),
    "en_ligne": ("enlinea",),
    "occasion": ("usado", "gebraucht", "usato"),
    "garantie_commerciale_mois": ("garantiacomercial", "garantia", "handlergarantie", "garanziacommerciale", "garanzia"),
    "lieu_stockage": ("lugar", "aufbewahrungsort", "dovesitrova"),
    "etat": ("estado", "zustand", "stato"),
    "notes": ("notas", "notizen", "note"),
    "lien": ("enlace", "link"),
}.items():
    _COLONNES[_champ] += tuple(e for e in _entetes if e not in _COLONNES[_champ])
_PAR_ENTETE = {entete: champ for champ, entetes in _COLONNES.items() for entete in entetes}
_EXPORT = {"date_achat": "Date d'achat", "nom": "Nom", "categorie": "Catégorie", "marque": "Marque", "modele": "Modèle",
           "magasin": "Magasin", "prix_ttc": "Prix TTC", "tva": "TVA", "moyen_paiement": "Moyen de paiement",
           "numero_commande": "N° de commande", "en_ligne": "En ligne", "etat": "État"}
_OUI = ("oui", "o", "yes", "y", "si", "s", "ja", "j", "1", "true", "vrai", "x")


def _cle(entete: str) -> str:
    return "".join(c for c in sans_accents(entete) if c.isalnum())


@lru_cache(maxsize=1)
def _entetes() -> dict[str, str]:
    """Les en-têtes reconnus, avec ceux de nos propres exports dans chacune des langues de l'appli."""
    exportes = {_cle(m.TEXTES[texte]): champ for m in langues.modules() for champ, texte in _EXPORT.items()}
    return exportes | _PAR_ENTETE


@dataclass
class RapportImport:
    importes: int = 0
    ignores: int = 0
    colonnes_reconnues: list[str] = field(default_factory=list)
    colonnes_ignorees: list[str] = field(default_factory=list)
    erreurs: list[str] = field(default_factory=list)


def lire_csv(chemin: Path | str) -> tuple[list[str], list[list[str]]]:
    """En-têtes et lignes d'un CSV, quel que soit le séparateur (; , tabulation) et l'encodage."""
    brut = Path(chemin).read_bytes()
    for encodage in ("utf-8-sig", "cp1252"):
        try:
            texte = brut.decode(encodage)
            break
        except UnicodeDecodeError:
            continue
    else:
        texte = brut.decode("latin-1")
    premiere = texte.splitlines()[0] if texte.strip() else ""
    separateur = max((";", ",", "\t", "|"), key=premiere.count)
    # (StringIO, et non splitlines : une note entre guillemets peut tenir sur plusieurs lignes.)
    lignes = [l for l in csv.reader(io.StringIO(texte, newline=""), delimiter=separateur) if any(c.strip() for c in l)]
    if not lignes:
        return [], []
    return [e.strip() for e in lignes[0]], lignes[1:]


def _dit_oui(texte: str) -> bool:
    return sans_accents(texte) in _OUI or origine_partout(texte) == "oui"


@tout_ou_rien
def importer_achats(db: Base, chemin: Path | str) -> RapportImport:
    """Importe des achats depuis un CSV. Les catégories et magasins manquants sont créés."""
    rapport = RapportImport()
    entetes, lignes = lire_csv(chemin)
    if not entetes:
        rapport.erreurs.append(tr("Le fichier est vide."))
        return rapport
    champs: list[str | None] = []
    for entete in entetes:
        champ = _entetes().get(_cle(entete))
        if champ in champs:
            champ = None  # deux colonnes pour le même champ : on garde la première
        champs.append(champ)
        (rapport.colonnes_reconnues if champ else rapport.colonnes_ignorees).append(entete)
    if "nom" not in champs:
        rapport.erreurs.append(tr("Aucune colonne « Nom » (ou Objet, Article, Désignation, Produit) n'a été trouvée."))
        return rapport

    etats = {sans_accents(e): e for e in ETATS}
    for numero, ligne in enumerate(lignes, start=2):
        brut = {champ: (ligne[i].strip() if i < len(ligne) else "") for i, champ in enumerate(champs) if champ}
        if not brut.get("nom"):
            rapport.ignores += 1
            rapport.erreurs.append(tr("Ligne {0} : nom manquant, ligne ignorée.", numero))
            continue
        achat: dict = {"nom": brut["nom"]}
        for champ in ("marque", "modele", "numero_serie", "numero_commande", "moyen_paiement",
                      "lieu_stockage", "notes", "lien"):
            if brut.get(champ):
                achat[champ] = origine_partout(brut[champ]) if champ == "moyen_paiement" \
                    else brut[champ].replace("\r\n", "\n")
        for champ in ("date_achat", "date_reception"):
            if brut.get(champ):
                d = lire_date(brut[champ])
                if d:
                    achat[champ] = d.isoformat()
                else:
                    rapport.erreurs.append(tr("Ligne {0} : date illisible « {1} ».", numero, brut[champ]))
        for champ in ("prix_ttc", "tva"):
            if brut.get(champ):
                montant = lire_montant(brut[champ])
                if montant is None:
                    rapport.erreurs.append(tr("Ligne {0} : montant illisible « {1} ».", numero, brut[champ]))
                else:
                    achat[champ] = montant
        if brut.get("garantie_commerciale_mois"):
            mois = lire_montant(brut["garantie_commerciale_mois"])
            if mois is not None and 0 <= mois <= 1200:                 # 100 ans au plus
                achat["garantie_commerciale_mois"] = int(mois) or None
            else:
                rapport.erreurs.append(tr("Ligne {0} : montant illisible « {1} ».", numero,
                                          brut["garantie_commerciale_mois"]))
        if brut.get("en_ligne"):
            achat["en_ligne"] = _dit_oui(brut["en_ligne"])
        if brut.get("occasion"):
            valeur = sans_accents(brut["occasion"])
            achat["occasion"] = _dit_oui(brut["occasion"]) or valeur.startswith(("occas", "used", "recond", "second", "usad", "usat", "gebrauch"))
        if brut.get("etat"):
            achat["etat"] = etats.get(sans_accents(origine_partout(brut["etat"])), "en service")
        if brut.get("categorie"):
            achat["categorie_id"] = db.id_categorie(origine_partout(brut["categorie"]))
        if brut.get("magasin"):
            achat["magasin_id"] = db.id_magasin(brut["magasin"])
        achats.enregistrer(db, achat)
        rapport.importes += 1
    return rapport


# --- Export annuel ------------------------------------------------------------------------

ENTETES_EXPORT = [tr("Date d'achat"), tr("Nom"), tr("Catégorie"), tr("Marque"), tr("Modèle"), tr("Magasin"), tr("Prix TTC"), tr("TVA"),
                  tr("Remboursé"), tr("Dépense nette"), tr("Moyen de paiement"), tr("N° de commande"), tr("En ligne"), tr("État")]


def lignes_export(db: Base, annee: int) -> list[list]:
    """Achats de l'année, une ligne par achat, avec des nombres (pas du texte) pour les montants."""
    debut, fin = stats.bornes_annee(annee)
    resultat = []
    for a in db.tous(
            "SELECT a.*, c.nom AS categorie, m.nom AS magasin FROM achats a "
            "LEFT JOIN categories c ON c.id = a.categorie_id LEFT JOIN magasins m ON m.id = a.magasin_id "
            "WHERE a.date_achat >= ? AND a.date_achat < ? ORDER BY a.date_achat, a.id", (debut, fin)):
        prix = a["prix_ttc"] or 0
        rembourse = (a["retour_montant"] if a["retour_montant"] is not None else prix) \
            if a["retour_statut"] == "rembourse" else 0
        resultat.append([
            date_fr(a["date_achat"]), a["nom"], donnee(a["categorie"]), a["marque"] or "", a["modele"] or "",
            a["magasin"] or "", a["prix_ttc"], a["tva"], rembourse, round(prix - rembourse, 2),
            donnee(a["moyen_paiement"]), a["numero_commande"] or "",
            donnee("oui" if a["en_ligne"] else "non"), donnee(a["etat"])])
    return resultat


def exporter_csv(db: Base, annee: int, chemin: Path | str, mot_de_passe: str | None = None) -> int:
    """CSV lisible par Excel en français (séparateur ; et virgule décimale). Renvoie le nombre d'achats.

    Avec `mot_de_passe` : `chemin` est un ZIP protégé (AES-256) contenant le CSV."""
    lignes = lignes_export(db, annee)

    def texte(valeur) -> str:
        if valeur is None:
            return ""
        if isinstance(valeur, float):
            return decimal(valeur)
        return str(valeur)

    tampon = io.StringIO(newline="")
    sortie = csv.writer(tampon, delimiter=";" if langues.formats()[1] == "," else ",")
    sortie.writerow(ENTETES_EXPORT)
    for ligne in lignes:
        sortie.writerow([texte(v) for v in ligne])
    contenu = tampon.getvalue().encode("utf-8-sig")
    if mot_de_passe:
        # Export protégé : le CSV est rangé dans un ZIP chiffré en AES-256 (s'ouvre avec 7-Zip, WinRAR...).
        import pyzipper
        with pyzipper.AESZipFile(chemin, "w", compression=pyzipper.ZIP_DEFLATED, encryption=pyzipper.WZ_AES) as z:
            z.setpassword(mot_de_passe.encode("utf-8"))
            z.writestr(f"depenses_{annee}.csv", contenu)
    else:
        Path(chemin).write_bytes(contenu)
    return len(lignes)


def exporter_excel(db: Base, annee: int, chemin: Path | str, mot_de_passe: str | None = None) -> int:
    """Classeur Excel : achats, totaux par mois, par catégorie et par magasin.

    Avec `mot_de_passe` : classeur protégé par Excel lui-même (il demande le mot de passe à l'ouverture)."""
    from openpyxl import Workbook
    from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
    from openpyxl.styles import Font
    from openpyxl.utils import get_column_letter

    lignes = lignes_export(db, annee)
    classeur = Workbook()
    gras = Font(bold=True)
    format_euro = '#,##0.00 "€"'

    def feuille(titre: str, entetes: list[str], contenu: list[list], colonnes_euro: tuple[int, ...]):
        f = classeur.create_sheet(titre)
        f.append(entetes)
        for cellule in f[1]:
            cellule.font = gras
        for ligne in contenu:
            f.append([ILLEGAL_CHARACTERS_RE.sub("", v) if isinstance(v, str) else v for v in ligne])
            for cellule in f[f.max_row]:
                if cellule.data_type == "f":                # un nom qui commence par « = » reste du texte
                    cellule.data_type = "s"
        for colonne in colonnes_euro:
            for rangee in f.iter_rows(min_row=2, min_col=colonne, max_col=colonne):
                rangee[0].number_format = format_euro
        for i, entete in enumerate(entetes, start=1):
            largeur = max([len(str(entete))] + [len(str(l[i - 1])) for l in contenu if l[i - 1] is not None])
            f.column_dimensions[get_column_letter(i)].width = min(60, largeur + 3)
        f.freeze_panes = "A2"
        return f

    classeur.remove(classeur.active)
    feuille(tr("Achats {0}", annee), ENTETES_EXPORT, lignes, (7, 8, 9, 10))
    mois = stats.par_mois(db, annee)
    feuille(tr("Par mois"), [tr("Mois"), tr("Dépenses")],
            [[MOIS[i].capitalize(), mois[i]] for i in range(12)] + [[tr("Total"), round(sum(mois), 2)]], (2,))
    debut, fin = stats.bornes_annee(annee)
    feuille(tr("Par catégorie"), [tr("Catégorie"), tr("Dépenses")], [[donnee(nom), somme] for nom, somme in stats.par_categorie(db, debut, fin)], (2,))
    feuille(tr("Par magasin"), [tr("Magasin"), tr("Dépenses")], [[donnee(nom), somme] for nom, somme in stats.par_magasin(db, debut, fin)], (2,))
    if not mot_de_passe:
        classeur.save(str(chemin))
        return len(lignes)
    from msoffcrypto.format.ooxml import OOXMLFile
    clair, protege = io.BytesIO(), io.BytesIO()
    classeur.save(clair)                       # en mémoire seulement : le classeur en clair ne touche pas le disque
    clair.seek(0)
    OOXMLFile(clair).encrypt(mot_de_passe, protege)
    Path(chemin).write_bytes(protege.getvalue())
    return len(lignes)


# --- Sauvegarde complète ------------------------------------------------------------------

DOSSIERS_SAUVEGARDES = ("factures", "photos", "pieces", chemins.ATTENTE)

# Sauvegarde complète CHIFFRÉE (sécurité active) :
#   MAGIC_SAUVEGARDE + longueur de l'en-tête (4 octets) + en-tête JSON (les deux « enveloppes » de la clé :
#   mot de passe et clé de secours, comme securite.json) + archive ZIP chiffrée (format IDE1).
# Dans l'archive chiffrée, les fichiers sont en clair : ils ne sont donc lisibles qu'après déchiffrement de
# l'ensemble, et la restauration les rechiffre avec la clé de l'installation actuelle.
MAGIC_SAUVEGARDE = b"IDZ1"
_ENVELOPPES = ("parametres", "sel_mot_de_passe", "cle_par_mot_de_passe", "sel_secours", "cle_par_secours")


class SauvegardeInvalide(Exception):
    pass


class SecretRequis(Exception):
    """Sauvegarde chiffrée : il faut le mot de passe ou la clé de secours en vigueur au moment de la sauvegarde."""


def est_sauvegarde_chiffree(source: Path | str) -> bool:
    try:
        with open(source, "rb") as f:
            return f.read(4) == MAGIC_SAUVEGARDE
    except OSError:
        return False


def _contenu(fichier: Path) -> bytes | None:
    """Un seul fichier abîmé ne doit pas empêcher de sauvegarder tout le reste : il est gardé tel quel."""
    try:
        return securite.lire_octets(fichier)
    except securite.FichierAbime:
        return fichier.read_bytes()
    except FileNotFoundError:
        return None                               # retiré pendant la sauvegarde


def sauvegarde_zip(cible: Path | str, db: Base | None = None, base: bytes | None = None, coffre_=None) -> Path:
    """Sauvegarde complète : base de données, factures, photos et pièces jointes.

    Chiffrée si la sécurité est active ; sinon archive ZIP ordinaire (comme avant la version 1.6).
    `base` et `coffre_` : base et clé déjà prises, pour travailler hors du fil principal.
    """
    cible = Path(cible)
    donnees = chemins.dossier_donnees()
    c = coffre_ or securite.coffre()
    if c is None and securite.configure(donnees):
        raise securite.Verrouille                 # jamais de sauvegarde en clair d'une appli protégée
    if c is None:
        with tempfile.TemporaryDirectory() as tmp:
            copie = Path(tmp) / chemins.NOM_BASE
            copier_base(chemins.chemin_base(), copie)
            provisoire = cible.with_name(cible.name + ".ecriture")     # ratée, elle n'abîme pas la précédente
            try:
                with zipfile.ZipFile(provisoire, "w", zipfile.ZIP_DEFLATED) as archive:
                    archive.write(copie, chemins.NOM_BASE)
                    for nom in DOSSIERS_SAUVEGARDES:
                        for fichier in sorted((donnees / nom).rglob("*")):
                            if fichier.is_file():
                                archive.write(fichier, fichier.relative_to(donnees).as_posix())
                chemins.patienter(lambda: os.replace(provisoire, cible))
            finally:
                provisoire.unlink(missing_ok=True)
        return cible

    # Tout est assemblé en mémoire : rien de déchiffré n'est écrit sur le disque.
    if base is not None:
        pass
    elif db is not None and db.ouverte:
        db.sauver()
        base = db.cx.serialize()
    else:
        base = securite.dechiffrer_base(chemins.chemin_base().read_bytes(), c)
    memoire = io.BytesIO()
    with zipfile.ZipFile(memoire, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(chemins.NOM_BASE, base)
        for nom in DOSSIERS_SAUVEGARDES:
            for fichier in sorted((donnees / nom).rglob("*")):
                if fichier.is_file() and not fichier.name.endswith(".ecriture"):
                    contenu = _contenu(fichier)
                    if contenu is not None:
                        archive.writestr(fichier.relative_to(donnees).as_posix(), contenu)
    config = securite.lire_config(donnees)
    entete = json.dumps({"version": 1, **{k: config[k] for k in _ENVELOPPES}}).encode("utf-8")
    contenu = c.chiffreur("sauvegarde").chiffrer(memoire.getvalue(), b"sauvegarde-v1")
    chemins.ecrire_fichier(cible, MAGIC_SAUVEGARDE + len(entete).to_bytes(4, "big") + entete + contenu)
    return cible


def _ouvrir_chiffree(source: Path | str, secret: str | None, coffre_=None) -> zipfile.ZipFile:
    """Archive ZIP (en mémoire) d'une sauvegarde chiffrée. Lève SecretRequis / MotDePasseIncorrect."""
    brut = Path(source).read_bytes()
    try:
        longueur = int.from_bytes(brut[4:8], "big")
        entete = json.loads(brut[8:8 + longueur].decode("utf-8"))
        contenu = brut[8 + longueur:]
    except ValueError:
        raise SauvegardeInvalide(tr("Cette sauvegarde chiffrée est abîmée.")) from None
    if coffre_ is None:
        if not secret:
            raise SecretRequis()
        coffre_ = securite.ouvrir_avec(entete, secret)
    try:
        zip_ = coffre_.chiffreur("sauvegarde").dechiffrer(contenu, b"sauvegarde-v1")
    except Exception:  # noqa: BLE001 - étiquette invalide : fichier modifié ou autre clé
        raise SauvegardeInvalide(tr("Cette sauvegarde chiffrée a été modifiée ou abîmée.")) from None
    return zipfile.ZipFile(io.BytesIO(zip_))


def _base_valide(contenu: bytes) -> None:
    test = sqlite3.connect(":memory:")
    try:
        test.deserialize(contenu)
        test.execute("SELECT COUNT(*) FROM achats").fetchone()
        if test.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise sqlite3.DatabaseError(tr("intégrité"))
    except sqlite3.Error:
        raise SauvegardeInvalide(tr("La base contenue dans l'archive est illisible.")) from None
    finally:
        test.close()


def _extraire(source: Path | str, tmp: Path, secret: str | None = None, coffre_=None) -> None:
    """Extrait une sauvegarde dans un dossier temporaire et vérifie qu'elle est utilisable.

    Si la sécurité est active, tout ce qui est extrait est (re)chiffré avec la clé actuelle."""
    try:
        if est_sauvegarde_chiffree(source):
            archive = _ouvrir_chiffree(source, secret, coffre_)
        else:
            archive = zipfile.ZipFile(source)
        with archive:
            noms = archive.namelist()
            if chemins.NOM_BASE not in noms:
                raise SauvegardeInvalide(tr("Cette archive ne contient pas de base « inventaire.db »."))
            base = archive.read(chemins.NOM_BASE)
            if base.startswith(securite.MAGIC):
                raise SauvegardeInvalide(tr("La base de cette archive est chiffrée avec une autre clé."))
            _base_valide(base)
            actuel = securite.coffre()
            (tmp / chemins.NOM_BASE).write_bytes(
                actuel.chiffreur("base").chiffrer(base, b"base-v1") if actuel is not None else base)
            for nom in noms:
                # Seuls la base et les dossiers connus sont extraits, jamais en dehors du dossier.
                partie = Path(nom)
                if partie.is_absolute() or ".." in partie.parts or nom.endswith("/"):
                    continue
                if partie.parts[0] in DOSSIERS_SAUVEGARDES:
                    contenu = archive.read(nom)
                    if contenu.startswith(securite.MAGIC):              # déjà abîmé à la sauvegarde : remis tel quel
                        (tmp / partie).parent.mkdir(parents=True, exist_ok=True)
                        (tmp / partie).write_bytes(contenu)
                    else:
                        securite.ecrire_octets(tmp / partie, contenu)
    except zipfile.BadZipFile:
        raise SauvegardeInvalide(tr("Ce fichier n'est pas une archive ZIP lisible.")) from None


def controler_sauvegarde(source: Path | str, coffre_=None) -> None:
    """Relit en entier une sauvegarde qu'on vient de faire, en mémoire : rien n'est écrit, même provisoirement."""
    try:
        archive = _ouvrir_chiffree(source, None, coffre_) if est_sauvegarde_chiffree(source) else zipfile.ZipFile(source)
        with archive:
            if archive.testzip() is not None:
                raise SauvegardeInvalide(tr("Ce fichier n'est pas une archive ZIP lisible."))
            _base_valide(archive.read(chemins.NOM_BASE))
    except (zipfile.BadZipFile, KeyError):
        raise SauvegardeInvalide(tr("Ce fichier n'est pas une archive ZIP lisible.")) from None


def verifier_zip(source: Path | str, secret: str | None = None, coffre_=None) -> None:
    """Lève SauvegardeInvalide (ou SecretRequis / MotDePasseIncorrect) si l'archive ne peut pas être restaurée.
    Ne modifie rien. `coffre_` : vérifier une sauvegarde qu'on vient de faire, avec la clé actuelle."""
    with tempfile.TemporaryDirectory() as tmp:
        _extraire(source, Path(tmp), secret, coffre_)


def restaurer_zip(source: Path | str, secret: str | None = None) -> Path:
    """Remplace les données actuelles par celles d'une sauvegarde (ZIP ordinaire ou chiffrée).

    La base doit être FERMÉE avant l'appel. Les données actuelles ne sont pas effacées :
    elles sont déplacées dans un dossier « avant_restauration_... » et son chemin est renvoyé.
    Sauvegarde chiffrée : `secret` est le mot de passe ou la clé de secours en vigueur à la sauvegarde ;
    les données restaurées sont rechiffrées avec la clé actuelle (le mot de passe actuel reste valable).
    """
    donnees = chemins.dossier_donnees()
    with tempfile.TemporaryDirectory(dir=donnees) as tmp:
        tmp = Path(tmp)
        _extraire(source, tmp, secret)

        ancien = donnees / f"avant_restauration_{datetime.now():%Y-%m-%d_%H%M%S}"
        ancien.mkdir()
        # Tout est sur le même disque : chaque remplacement est un simple changement de nom, fait ou pas fait. Si un
        # autre programme bloque un dossier, tout ce qui a déjà bougé revient à sa place.
        bouges: list[tuple[Path, Path]] = []

        def bouger(de: Path, vers: Path) -> None:
            chemins.patienter(lambda: os.rename(de, vers))
            bouges.append((de, vers))

        try:
            for nom in (chemins.NOM_BASE, *DOSSIERS_SAUVEGARDES):
                actuel, extrait = donnees / nom, tmp / nom
                if nom == chemins.ATTENTE and not extrait.exists():
                    continue                      # sauvegarde d'avant la 3.4 : elle ne contenait pas ce dossier
                if actuel.exists():
                    bouger(actuel, ancien / nom)
                if extrait.exists():
                    bouger(extrait, actuel)
        except OSError:
            for de, vers in reversed(bouges):
                chemins.patienter(lambda: os.rename(vers, de))
            ancien.rmdir()
            raise
    chemins.dossier_donnees()                     # recrée les dossiers que la sauvegarde n'avait pas
    return ancien
