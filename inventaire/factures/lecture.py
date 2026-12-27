"""Lecture du texte d'un fichier de facture (PDF, JPG, PNG), entièrement hors ligne.

- PDF avec du texte : lu directement (PyMuPDF), en reconstituant les lignes des tableaux ;
- image ou PDF scanné : reconnaissance de caractères (OCR) avec Tesseract en français.
  Tesseract est intégré à l'appli (bibliothèque tesserocr + données « fra »). Si cette
  bibliothèque manque, on utilise un tesseract.exe installé sur le PC s'il y en a un.

Rien n'est envoyé sur Internet.
"""

from __future__ import annotations

import ctypes
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from ..paresseux import pymupdf

from .. import chemins
from ..langues import tr

EXTENSIONS = (".pdf", ".jpg", ".jpeg", ".png")
PAGES_MAX = 20           # une commande livrée en plusieurs envois peut faire plusieurs factures dans un seul PDF
SEPARATEUR_PAGES = "\n\f\n"   # entre deux pages du texte lu : le découpage retrouve ainsi les pages (decoupage.py)
MIN_CARACTERES = 40      # en dessous, on considère que la page PDF est un scan sans texte
LANGUE = "fra"


@dataclass
class Lecture:
    texte: str
    methode: str        # « texte » (PDF lu directement), « ocr », ou « aucune »
    pages: int
    avertissement: str = ""


# --- Texte direct des PDF -----------------------------------------------------------------

def texte_page(page) -> str:
    """Texte d'une page PDF, ligne par ligne comme à l'œil.

    PyMuPDF rend chaque cellule d'un tableau sur sa propre ligne ; ici on regroupe les mots
    qui sont à la même hauteur, et on met plusieurs espaces entre deux colonnes éloignées.
    """
    mots = page.get_text("words")
    if not mots:
        return ""
    mots.sort(key=lambda m: ((m[1] + m[3]) / 2, m[0]))
    lignes: list[dict] = []
    for m in mots:
        centre, hauteur = (m[1] + m[3]) / 2, max(1.0, m[3] - m[1])
        for ligne in reversed(lignes[-5:]):
            if abs(ligne["y"] - centre) <= 0.45 * min(ligne["h"], hauteur):
                ligne["mots"].append(m)
                break
        else:
            lignes.append({"y": centre, "h": hauteur, "mots": [m]})
    sortie = []
    for ligne in lignes:
        en_ordre = sorted(ligne["mots"], key=lambda m: m[0])
        largeurs = [(m[2] - m[0]) / max(1, len(m[4])) for m in en_ordre]
        caractere = sum(largeurs) / len(largeurs)
        texte, precedent = "", None
        for m in en_ordre:
            if precedent is not None:
                texte += "   " if m[0] - precedent[2] > 2.5 * caractere else " "
            texte += m[4]
            precedent = m
        sortie.append(texte)
    return "\n".join(sortie)


# --- OCR ----------------------------------------------------------------------------------

def _chemin_court(chemin: str) -> str:
    """Chemin Windows « 8.3 » sans accents (Tesseract n'ouvre pas les chemins accentués)."""
    try:
        tampon = ctypes.create_unicode_buffer(1024)
        if ctypes.windll.kernel32.GetShortPathNameW(chemin, tampon, 1024):
            return tampon.value
    except (AttributeError, OSError):
        pass
    return chemin


def dossier_tessdata() -> str | None:
    """Dossier des données de langue livrées avec l'appli, sous une forme lisible par Tesseract."""
    dossier = chemins.ressource("ressources/tessdata")
    if not (dossier / f"{LANGUE}.traineddata").is_file():
        return None
    chemin = str(dossier)
    if not chemin.isascii():
        chemin = _chemin_court(chemin)
    if not chemin.isascii():
        # Dernier recours : copie dans un dossier temporaire au nom simple.
        cible = Path(tempfile.gettempdir()) / "inventaire_tessdata"
        cible.mkdir(exist_ok=True)
        if not (cible / f"{LANGUE}.traineddata").is_file():
            shutil.copy2(dossier / f"{LANGUE}.traineddata", cible)
        chemin = _chemin_court(str(cible))
    return chemin


def trouver_tesseract_exe() -> str | None:
    """tesseract.exe installé sur le PC (solution de secours)."""
    trouve = shutil.which("tesseract")
    if trouve:
        return trouve
    for racine in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)"),
                   os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs")):
        if racine:
            candidat = Path(racine) / "Tesseract-OCR" / "tesseract.exe"
            if candidat.is_file():
                return str(candidat)
    return None


def etat_ocr() -> tuple[bool, str]:
    """(disponible, explication) pour l'affichage dans les Paramètres et la page Factures."""
    if dossier_tessdata() is None:
        return False, tr("Données de langue française introuvables (fra.traineddata).")
    try:
        import tesserocr
        return True, tr("Tesseract {0} intégré, français, hors ligne.", tesserocr.tesseract_version().split()[1])
    except Exception:  # noqa: BLE001 - bibliothèque absente ou DLL impossible à charger
        pass
    exe = trouver_tesseract_exe()
    if exe:
        return True, tr("Tesseract installé sur ce PC ({0}), français, hors ligne.", exe)
    return False, (tr("Tesseract n'est pas disponible : les images et PDF scannés ne peuvent pas être lus. "
                   "Installez-le avec la commande « winget install UB-Mannheim.TesseractOCR » puis relancez l'appli."))


class _Ocr:
    """Moteur OCR ouvert le temps de lire un fichier."""

    def __init__(self):
        self._api = None
        self._exe = None
        self._tessdata = dossier_tessdata()
        if self._tessdata is None:
            raise RuntimeError(etat_ocr()[1])
        try:
            import tesserocr
            self._api = tesserocr.PyTessBaseAPI(path=self._tessdata, lang=LANGUE, psm=tesserocr.PSM.SINGLE_BLOCK)
        except Exception:  # noqa: BLE001
            self._exe = trouver_tesseract_exe()
            if not self._exe:
                raise RuntimeError(etat_ocr()[1]) from None

    def lire(self, image: pymupdf.Pixmap) -> tuple[str, int | None]:
        """Texte d'une image en niveaux de gris, et confiance moyenne de 0 à 100 (None si inconnue)."""
        if self._api is not None:
            self._api.SetImageBytes(image.samples, image.width, image.height, image.n, image.stride)
            self._api.SetSourceResolution(300)
            texte = self._api.GetUTF8Text()
            return texte, self._api.MeanTextConf()
        from .. import securite
        with tempfile.TemporaryDirectory(dir=securite.dossier_temporaire()) as dossier:
            fichier = Path(dossier) / "page.png"            # effacée aussitôt lue
            image.save(str(fichier))
            sortie = subprocess.run(
                [self._exe, str(fichier), "stdout", "-l", LANGUE, "--psm", "6", "--tessdata-dir", self._tessdata],
                capture_output=True, timeout=120, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            return sortie.stdout.decode("utf-8", errors="replace"), None

    def fermer(self) -> None:
        if self._api is not None:
            self._api.End()
            self._api = None


CONFIANCE_DOUTEUSE = 60   # en dessous, la page est peut-être de travers : on essaie de la tourner
CONFIANCE_SUFFISANTE = 75


def _zoom(page, est_pdf: bool) -> float:
    if est_pdf:
        zoom = 300 / 72
    else:
        # Une image a déjà ses pixels : on agrandit les petites, on réduit les très grandes.
        zoom = min(3.0, max(1.0, 2200 / max(1.0, page.rect.width)))
    plus_grand = max(page.rect.width, page.rect.height) * zoom
    if plus_grand > 4200:
        zoom *= 4200 / plus_grand
    return zoom


def _image_grise(page, est_pdf: bool, angle: int = 0) -> pymupdf.Pixmap:
    """Rendu d'une page pour l'OCR : niveaux de gris, environ 300 points par pouce, tournée si demandé."""
    zoom = _zoom(page, est_pdf)
    matrice = pymupdf.Matrix(zoom, zoom).prerotate(angle)
    return page.get_pixmap(matrix=matrice, colorspace=pymupdf.csGRAY, alpha=False)


def _ocr_page(ocr: "_Ocr", page, est_pdf: bool) -> str:
    """OCR d'une page. Une photo prise de travers (quart ou demi-tour) est remise à l'endroit :
    si le texte lu est peu fiable, on essaie les trois autres sens et on garde le meilleur."""
    texte, confiance = ocr.lire(_image_grise(page, est_pdf))
    if confiance is None or confiance >= CONFIANCE_DOUTEUSE:
        return texte
    for angle in (90, 270, 180):
        autre, confiance_autre = ocr.lire(_image_grise(page, est_pdf, angle))
        if confiance_autre is not None and confiance_autre > confiance:
            texte, confiance = autre, confiance_autre
            if confiance >= CONFIANCE_SUFFISANTE:
                break
    return texte


# --- Lecture d'un fichier -----------------------------------------------------------------

def ouvrir_document(chemin: Path | str):
    """Ouvre un PDF ou une image, déchiffré en mémoire s'il est chiffré (rien de lisible n'est écrit sur le disque)."""
    from .. import securite
    chemin = Path(chemin)
    if not securite.est_chiffre(chemin):
        return pymupdf.open(str(chemin))
    type_ = chemin.suffix.lower().lstrip(".") or "pdf"
    return pymupdf.open(stream=securite.lire_octets(chemin), filetype="jpg" if type_ == "jpeg" else type_)


def lire_fichier(chemin: Path | str) -> Lecture:
    """Lit le texte d'une facture. Ne lève pas d'erreur : le problème éventuel est dans `avertissement`."""
    chemin = Path(chemin)
    if chemin.suffix.lower() not in EXTENSIONS:
        return Lecture("", "aucune", 0, tr("Type de fichier non pris en charge ({0}). Formats acceptés : "
                                           "PDF, JPG, PNG.", chemin.suffix))
    try:
        document = ouvrir_document(chemin)
    except Exception as exc:  # noqa: BLE001 - fichier abîmé, protégé...
        return Lecture("", "aucune", 0, tr("Fichier illisible : {0}", exc))
    with document:
        if document.needs_pass:
            return Lecture("", "aucune", 0, tr("Ce PDF est protégé par un mot de passe."))
        est_pdf = document.is_pdf
        nombre = min(document.page_count, PAGES_MAX)
        morceaux, methodes, avertissement = [], set(), ""
        ocr = None
        try:
            for numero in range(nombre):
                try:
                    page = document[numero]
                    texte = ""
                    if est_pdf:
                        try:
                            page.remove_rotation()
                        except Exception:  # noqa: BLE001
                            pass
                        texte = texte_page(page)
                    if sum(c.isalnum() for c in texte) >= MIN_CARACTERES:
                        methodes.add("texte")
                    else:
                        if ocr is None:
                            try:
                                ocr = _Ocr()
                            except RuntimeError as exc:
                                avertissement = str(exc)
                                break
                        texte = _ocr_page(ocr, page, est_pdf)
                        methodes.add("ocr")
                except Exception as exc:  # noqa: BLE001 - page abîmée (téléchargement coupé) : on lit les autres
                    texte, avertissement = "", tr("Fichier illisible : {0}", exc)
                morceaux.append(texte.strip())
        finally:
            if ocr is not None:
                ocr.fermer()
        if document.page_count > PAGES_MAX:
            avertissement = (avertissement + tr(" Seules les {0} premières pages ont été lues.", PAGES_MAX)).strip()
    texte = SEPARATEUR_PAGES.join(morceaux) if any(morceaux) else ""     # pages vides gardées : numéros exacts
    if not texte.strip() and not avertissement:
        avertissement = tr("Aucun texte n'a pu être lu sur ce document.")
    methode = "ocr" if "ocr" in methodes else ("texte" if "texte" in methodes else "aucune")
    return Lecture(texte, methode, nombre, avertissement)


def nombre_pages(chemin: Path | str) -> int:
    try:
        with ouvrir_document(chemin) as document:
            return document.page_count
    except Exception:  # noqa: BLE001
        return 0


def images_pour_ia(chemin: Path | str, pages: int = 2, largeur: int = 1400) -> list[bytes]:
    """Pages du document en PNG, pour un modèle d'IA locale qui sait lire les images (ticket froissé...)."""
    images = []
    try:
        with ouvrir_document(chemin) as document:
            for numero in range(min(pages, document.page_count)):
                p = document[numero]
                zoom = min(4.0, largeur / max(1.0, p.rect.width))
                images.append(p.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False).tobytes("png"))
    except Exception:  # noqa: BLE001 - fichier illisible : aucune image
        return []
    return images


# --- Relecture d'une capture de résumé de commande : montants agrandis, noms sans la photo -----------

_LIBELLES_MONTANTS = ("sous-total", "subtotal", "rabais", "remise", "reduction", "coupon", "frais", "livraison",
                      "expedition", "shipping", "total")
_CONTRASTE = bytes(max(0, min(255, round((v - 70) * 255 / 130))) for v in range(256))   # gris foncés → noir
_RE_PRIX = re.compile(r"\d[,.]\d{2}")
_RE_PRIX_QTE = re.compile(r"[xX×]\s?\d{1,3}$")


@dataclass
class Relecture:
    montants: list[str]          # une lecture des montants par réglage (« Sous-total : 27,59€ / Tous les rabais : … »)
    articles: str = ""           # noms des articles relus sans la photo du produit, puis « 37,07€ x2 »


def relire_montants(chemin: Path | str, pages: int = 3) -> list[str]:
    return relire_capture(chemin, pages=pages).montants


def relire_capture(chemin: Path | str, montants: bool = True, pages: int = 3) -> Relecture:
    """Relit une capture de résumé de commande, sans rien écrire sur le disque :
    - si `montants` : la zone des montants agrandie (×2 à ×4), contraste renforcé, chiffre par chiffre (un rabais
      écrit en rouge, un port de quelques centimes sont souvent mal lus) ;
    - les noms des articles : seulement la colonne à droite de la photo du produit (les lettres parasites viennent
      de la photo).
    Relecture vide si Tesseract intégré manque ou si le fichier est illisible."""
    vide = Relecture([])
    tessdata = dossier_tessdata()
    if tessdata is None:
        return vide
    try:
        import tesserocr
        from ..outils import sans_accents
        lignes_api = tesserocr.PyTessBaseAPI(path=tessdata, lang=LANGUE, psm=tesserocr.PSM.SINGLE_BLOCK)
        chiffres_api = tesserocr.PyTessBaseAPI(path=tessdata, lang=LANGUE, psm=tesserocr.PSM.SINGLE_LINE)
    except Exception:  # noqa: BLE001 - pas de tesserocr : pas de relecture
        return vide
    chiffres_api.SetVariable("tessedit_char_whitelist", "0123456789,.€-")
    lectures: dict[tuple, list[str]] = {}
    articles: list[str] = []
    try:
        with ouvrir_document(chemin) as document:
            for numero in range(min(pages, document.page_count)):
                page = document[numero]
                zoom = _zoom(page, document.is_pdf)
                image = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), colorspace=pymupdf.csGRAY, alpha=False)
                lignes_api.SetImageBytes(image.samples, image.width, image.height, image.n, image.stride)
                lignes_api.Recognize()
                lignes = _lignes_ocr(lignes_api, tesserocr)
                if montants:
                    for libelle, (x0, y0, y1) in _lignes_de_montant(lignes, sans_accents):
                        _relire_montant(page, zoom, libelle, (x0, y0, y1), chiffres_api, lectures)
                articles += _relire_articles(page, zoom, lignes, lignes_api, sans_accents)
    except Exception:  # noqa: BLE001 - fichier illisible : pas de relecture
        return vide
    finally:
        lignes_api.End()
        chiffres_api.End()
    return Relecture(["\n".join(l) for l in lectures.values()], "\n".join(articles))


def _relire_montant(page, zoom: float, libelle: str, boite: tuple, api, lectures: dict) -> None:
    x0, y0, y1 = boite
    zone = pymupdf.Rect(x0 / zoom - 3, y0 / zoom - 3, page.rect.width, y1 / zoom + 3)
    base = min(1.0, 500 / max(1.0, page.rect.width))      # grandes captures : moins d'agrandissement
    for facteur in (2, 3, 4):
        for mode in ("gris", "couleur"):
            matrice = pymupdf.Matrix(facteur * base, facteur * base)
            if mode == "gris":
                p = page.get_pixmap(matrix=matrice, clip=zone, colorspace=pymupdf.csGRAY, alpha=False)
                octets, pas = p.samples, p.stride
            else:                    # le canal le plus sombre : un texte rouge devient noir
                p = page.get_pixmap(matrix=matrice, clip=zone, colorspace=pymupdf.csRGB, alpha=False)
                s = p.samples
                octets = bytes(map(min, s[0::3], s[1::3], s[2::3])).translate(_CONTRASTE)
                pas = p.width
            api.SetImageBytes(octets, p.width, p.height, 1, pas)
            api.SetSourceResolution(300)
            lectures.setdefault((facteur, mode), []).append(f"{libelle} {api.GetUTF8Text().strip()}")


def _relire_articles(page, zoom: float, lignes: list, api, sans_accents) -> list[str]:
    """Pour chaque ligne « 37,07€ x2 » : la zone au-dessus, depuis l'abscisse du prix (la colonne du nom, à droite
    de la photo), relue seule. Renvoie « nom », « variante », « 37,07€ x2 » pour chaque article."""
    resultat = []
    haut = 0
    for mots in lignes:
        texte = " ".join(t for t, _ in mots).strip()
        bas_ligne = max(b[3] for _, b in mots)
        if re.search(r"d.tails? de l.article|d.tail de la commande|articles?\s*$", sans_accents(texte)):
            haut = bas_ligne
            continue
        prix = next(((t, b) for t, b in mots if _RE_PRIX.search(t)), None)
        if prix is None or not _RE_PRIX_QTE.search(texte) or not haut:
            continue
        x0, y_prix = prix[1][0], min(b[1] for _, b in mots)
        if y_prix - haut < 10:
            continue
        zone = pymupdf.Rect(x0 / zoom - 2, haut / zoom + 2, page.rect.width, y_prix / zoom)
        p = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), clip=zone, colorspace=pymupdf.csGRAY, alpha=False)
        api.SetImageBytes(p.samples, p.width, p.height, 1, p.stride)
        nom = [l.strip() for l in api.GetUTF8Text().splitlines() if l.strip()]
        quantite = _RE_PRIX_QTE.search(texte).group(0).replace(" ", "")
        resultat += nom[:3] + [f"{prix[0]} {quantite}"]
        haut = bas_ligne
        vendeur = _relire_vendeur(page, zoom, lignes, api, x0, bas_ligne, bas_ligne - y_prix)
        if vendeur:
            resultat.append(f"Vendeur : {vendeur}")
    return resultat


def _relire_vendeur(page, zoom: float, lignes: list, api, x0: int, bas_prix: int, hauteur: int) -> str:
    """La boutique est écrite juste sous la ligne du prix, dans la colonne du nom : relue sans son logo."""
    # Seuls comptent les mots de la colonne (la photo, à gauche, peut être lue sur la même ligne).
    colonne = [[(t, b) for t, b in l if b[0] >= x0 - hauteur] for l in lignes]
    dessous = [l for l in colonne if l and 0 <= min(b[1] for _, b in l) - bas_prix < 3 * hauteur
               and not any(_RE_PRIX.search(t) for t, _ in l)]
    if not dessous:
        return ""
    bas = max(b[3] for _, b in min(dessous, key=lambda l: min(b[1] for _, b in l)))
    zone = pymupdf.Rect(x0 / zoom - 2, bas_prix / zoom + 1, page.rect.width, bas / zoom + 2)
    p = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), clip=zone, colorspace=pymupdf.csGRAY, alpha=False)
    api.SetImageBytes(p.samples, p.width, p.height, 1, p.stride)
    return " ".join(api.GetUTF8Text().split())


def _lignes_ocr(api, tesserocr) -> list[list[tuple[str, tuple]]]:
    """Mots de chaque ligne lue, avec leur cadre (x0, y0, x1, y1)."""
    lignes, mots = [], []
    iterateur = api.GetIterator()
    mot, ligne = tesserocr.RIL.WORD, tesserocr.RIL.TEXTLINE
    while True:
        if iterateur.IsAtBeginningOf(ligne) and mots:
            lignes.append(mots)
            mots = []
        texte, boite = iterateur.GetUTF8Text(mot), iterateur.BoundingBox(mot)
        if texte and boite:
            mots.append((texte, boite))
        if not iterateur.Next(mot):
            break
    if mots:
        lignes.append(mots)
    return lignes


def _lignes_de_montant(lignes: list, sans_accents) -> list[tuple[str, tuple[int, int, int]]]:
    """(libellé, (x du premier chiffre, haut, bas)) des lignes « Sous-total : 27,59 € », « Total : … »."""
    resultat = []
    for mots in lignes:
        libelle = " ".join(t for t, _ in mots if not any(c.isdigit() for c in t))
        boites = [b for t, b in mots if any(c.isdigit() for c in t)]
        montant = any(_RE_PRIX.search(t) for t, _ in mots)
        if boites and montant and any(m in sans_accents(libelle) for m in _LIBELLES_MONTANTS):
            resultat.append((libelle, (min(b[0] for b in boites), min(b[1] for b in boites),
                                       max(b[3] for b in boites))))
    return resultat


def apercu_png(chemin: Path | str, page: int = 0, largeur: int = 1100) -> bytes | None:
    """Image PNG d'une page, pour l'afficher à côté des champs détectés."""
    try:
        with ouvrir_document(chemin) as document:
            p = document[page]
            zoom = min(4.0, largeur / max(1.0, p.rect.width))
            return p.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False).tobytes("png")
    except Exception:  # noqa: BLE001
        return None
