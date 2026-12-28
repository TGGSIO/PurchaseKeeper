"""Deux PDF prêts à envoyer : l'inventaire pour l'assurance, et la demande au magasin quand un objet tombe en panne.

1. `preparer` et `preparer_panne` lisent la base (fil principal) ;
2. `assurance` et `panne` dessinent le PDF, sans toucher à la base : à lancer en tâche de fond ;
3. `ecrire` l'enregistre à l'endroit choisi.
Les pages sont dessinées avec Qt ; les factures d'origine y sont recopiées telles quelles avec PyMuPDF.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass, field
from datetime import date
from itertools import groupby
from pathlib import Path

from PySide6.QtCore import QBuffer, QByteArray, QDate, QIODevice, QLocale, QMarginsF, QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QImage, QImageReader, QPageSize, QPainter, QPainterPath,
                           QPdfWriter, QPen, QTextLayout, QTextOption)

from . import achats, chemins, langues, mac, sav, securite
from .langues import donnee, tr
from .outils import date_fr, euro, sans_accents
from .paresseux import pymupdf

LARGEUR, HAUTEUR, MARGE = 595.0, 842.0, 48.0          # A4 et sa marge, en points
UTILE = LARGEUR - 2 * MARGE
BAS = HAUTEUR - 54                                    # rien plus bas, sauf le numéro de page
HAUT_FACTURE = 74.0
NOIR, GRIS, TRAIT, BLEU = "#1d1d1f", "#5f5f65", "#d9d9de", "#0066cc"
RESOLUTION = 1200
MOT_DE_PASSE_MAXI = 40                                # limite de la bibliothèque qui protège le PDF


# --- Ce qui est lu dans la base --------------------------------------------------------------------

@dataclass
class Facture:
    ident: int
    chemin: Path
    detail: str
    numero: str
    objets: list[str] = field(default_factory=list)


@dataclass
class Objet:
    nom: str
    categorie: str
    prix: float | None
    details: list[tuple[str, str]]
    photo: Path | None = None
    factures: list[int] = field(default_factory=list)          # celles recopiées dans le dossier
    mention: str = ""                                          # sinon, ce qui est écrit à la ligne « Facture »


@dataclass
class Contenu:
    objets: list[Objet]
    factures: dict[int, Facture]


@dataclass
class Panne:
    titre: str
    objet: Objet
    message: str
    nom: str
    factures: dict[int, Facture]


@dataclass
class Resultat:
    octets: bytes
    pages: int
    illisibles: int                                            # factures qui n'ont pas pu être recopiées


def _photo(db, achat_id: int) -> Path | None:
    for photo in achats.photos(db, achat_id):
        chemin = chemins.absolu(photo["fichier"])
        if chemin and chemin.is_file():
            return chemin
    return None


def _factures(db, achat_id: int) -> list:
    """Factures liées dont le fichier est là."""
    return [f for f in achats.factures_liees(db, achat_id)
            if f["fichier"] and (c := chemins.absolu(f["fichier"])) and c.is_file()]


def manques(db, liste) -> dict[str, list]:
    """Achats sans facture, sans photo ou sans numéro de série : ce qu'il vaut mieux compléter avant un sinistre."""
    return {"facture": [a for a in liste if not _factures(db, a["id"])],
            "photo": [a for a in liste if _photo(db, a["id"]) is None],
            "serie": [a for a in liste if not (a["numero_serie"] or "").strip()]}


def _joindre(db, achat, factures: dict[int, Facture]) -> list[int]:
    idents = []
    for f in _factures(db, achat["id"]):
        detail = ", ".join(x for x in (f["magasin"], date_fr(f["date_facture"]) if f["date_facture"] else "",
                                       f["numero_facture"]) if x)
        connue = factures.setdefault(f["id"], Facture(f["id"], chemins.absolu(f["fichier"]), detail,
                                                      f["numero_facture"] or ""))
        connue.objets.append(achat["nom"])
        idents.append(f["id"])
    return idents


def preparer(db, liste, photos: bool = True, factures: bool = True) -> Contenu:
    jointes: dict[int, Facture] = {}
    objets = []
    for a in sorted(liste, key=lambda a: (not a["categorie"], sans_accents(donnee(a["categorie"])).lower(),
                                          -(a["prix_ttc"] or 0), a["nom"])):
        details = []
        if a["date_achat"] or a["magasin"]:
            details.append((tr("Acheté le") if a["date_achat"] else tr("Magasin"), ", ".join(
                x for x in (date_fr(a["date_achat"]) if a["date_achat"] else "", a["magasin"]) if x)))
        if (a["quantite"] or 1) > 1:
            details.append((tr("Quantité"), str(a["quantite"])))
        for libelle, valeur in ((tr("Marque et modèle"), " ".join(x for x in (a["marque"], a["modele"]) if x)),
                                (tr("Numéro de série"), a["numero_serie"]), (tr("Rangé dans"), a["lieu_stockage"])):
            if valeur and valeur.strip():
                details.append((libelle, valeur.strip()))
        objet = Objet(a["nom"], donnee(a["categorie"]) or tr("Sans catégorie"), a["prix_ttc"], details,
                      _photo(db, a["id"]) if photos else None)
        if factures:
            objet.factures = _joindre(db, a, jointes)
        else:
            objet.mention = ", ".join(f["numero_facture"] or tr("oui") for f in _factures(db, a["id"]))
        objets.append(objet)
    # Les factures suivent l'ordre des objets ; une facture commune à plusieurs objets n'y est qu'une fois.
    return Contenu(objets, jointes)


def preparer_panne(db, achat_id: int, message: str, nom: str = "") -> Panne:
    fiche = sav.fiche_panne(db, achat_id)
    a, garantie, magasin = fiche["achat"], fiche["garantie"], fiche["magasin"]
    if garantie.fin is None:
        etat = tr("date inconnue")
    elif garantie.active:
        etat = tr("jusqu'au {0}", date_fr(garantie.fin))
    else:
        etat = tr("terminée le {0}", date_fr(garantie.fin))
    details = [(tr("Garantie"), etat)]
    for libelle, valeur in ((tr("Acheté le"), date_fr(a["date_achat"]) if a["date_achat"] else ""),
                            (tr("Numéro de série"), a["numero_serie"]), (tr("Numéro de commande"), a["numero_commande"]),
                            (tr("Magasin"), ", ".join(magasin[c] for c in ("nom", "telephone", "email") if magasin[c])
                             if magasin else "")):
        if valeur:
            details.append((libelle, valeur))
    factures: dict[int, Facture] = {}
    objet = Objet(a["nom"], "", None, details, _photo(db, achat_id), _joindre(db, a, factures))
    if factures:                                               # elle est dans le PDF : on le dit
        message = message.replace(sav.phrase_facture(), sav.phrase_facture(jointe=True))
    titre = tr("Demande de prise en charge sous garantie") if garantie.active else tr("Demande de réparation")
    return Panne(titre, objet, message.strip(), nom.strip(), factures)


# --- Les factures d'origine ------------------------------------------------------------------------

class _Piece:
    """Une facture à recopier : un PDF (toutes ses pages) ou une image."""

    def __init__(self, facture: Facture):
        self.facture, self.pdf, self.jpeg = facture, None, b""
        self.tailles: list[tuple[float, float]] = []           # une par page ; vide : fichier illisible
        try:
            donnees = securite.lire_octets(facture.chemin)
            if b"%PDF" in donnees[:1024]:
                self._ouvrir_pdf(donnees)
            else:
                image = _image(donnees, 1800)
                tampon = QBuffer()
                if not image.isNull() and tampon.open(QIODevice.OpenModeFlag.WriteOnly) and image.save(tampon, "JPEG", 86):
                    self.jpeg, self.tailles = tampon.data().data(), [(image.width(), image.height())]
        except securite.Verrouille:
            raise                                              # l'appli vient de se verrouiller : on arrête tout
        except Exception:  # noqa: BLE001 - facture abîmée : le dossier se fait quand même, et le dit
            self.tailles = []

    def _ouvrir_pdf(self, donnees: bytes) -> None:
        pdf = pymupdf.open(stream=donnees, filetype="pdf")
        if pdf.needs_pass:
            return
        try:
            pdf.bake()                                         # tampons et champs remplis : dessinés dans la page
        except Exception:  # noqa: BLE001 - sans eux, la facture reste lisible
            pass
        self.tailles = [(p.rect.width, p.rect.height) for p in pdf]
        self.pdf = pdf

    @property
    def pages(self) -> int:
        return max(1, len(self.tailles))                       # illisible : une page qui le dit

    def cadre(self, numero: int) -> QRectF | None:
        if not self.tailles:
            return None
        l, h = self.tailles[numero]
        echelle = min(UTILE / max(1, l), (BAS + 6 - HAUT_FACTURE) / max(1, h))
        return QRectF((LARGEUR - l * echelle) / 2, HAUT_FACTURE, l * echelle, h * echelle)

    def recopier(self, page, numero: int) -> None:
        c = self.cadre(numero)
        if c is None:
            return
        zone = pymupdf.Rect(c.x(), c.y(), c.right(), c.bottom())
        if self.pdf is None:
            page.insert_image(zone, stream=self.jpeg)
            return
        source = self.pdf[numero]
        angle = source.rotation                                # page « tournée » : PyMuPDF l'oublierait
        try:
            source.set_rotation(0)
            page.show_pdf_page(zone, self.pdf, numero, keep_proportion=False, rotate=-angle)
        except Exception:  # noqa: BLE001 - page que PyMuPDF ne sait pas recopier : on la photographie
            source.set_rotation(angle)
            page.insert_image(zone, stream=source.get_pixmap(dpi=170, alpha=False).tobytes("jpeg"))


def _image(donnees: bytes, largeur: int) -> QImage:
    """Image remise à l'endroit (photo prise téléphone couché) et réduite, sur fond blanc."""
    tampon = QBuffer()
    tampon.setData(QByteArray(donnees))
    tampon.open(QIODevice.OpenModeFlag.ReadOnly)
    lecteur = QImageReader(tampon)
    lecteur.setAutoTransform(True)
    lecteur.setDecideFormatFromContent(True)
    image = lecteur.read()
    if image.isNull():
        return image
    if max(image.width(), image.height()) > largeur:
        image = image.scaled(largeur, largeur, Qt.AspectRatioMode.KeepAspectRatio,
                             Qt.TransformationMode.SmoothTransformation)
    if image.hasAlphaChannel():
        fond = QImage(image.size(), QImage.Format.Format_RGB32)
        fond.fill(Qt.GlobalColor.white)
        p = QPainter(fond)
        p.drawImage(0, 0, image)
        p.end()
        return fond
    return image


ENVERS = langues.de_droite_a_gauche()


def _sens(texte: str) -> Qt.LayoutDirection:
    """Un nom latin reste de gauche à droite, même dans un dossier en arabe."""
    return Qt.LayoutDirection.RightToLeft if langues.se_lit_a_l_envers(texte) else Qt.LayoutDirection.LeftToRight


_COUPER = QTextOption()                               # un mot plus long que la ligne est coupé
_COUPER.setWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)


# --- Le dessin -------------------------------------------------------------------------------------

class _Feuille:
    """Un PDF A4 où l'on écrit en points. `total` à None : on mesure et on compte les pages, sans rien dessiner."""

    def __init__(self, titre: str, total: int | None, images: dict):
        self.titre, self.total, self.images = titre, total, images
        self.tampon = QBuffer()
        self.tampon.open(QIODevice.OpenModeFlag.WriteOnly)
        self.pdf = QPdfWriter(self.tampon)
        self.pdf.setTitle(titre)
        self.pdf.setCreator("PurchaseKeeper")
        self.pdf.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
        self.pdf.setPageMargins(QMarginsF(0, 0, 0, 0))
        self.pdf.setResolution(RESOLUTION)
        self.e = RESOLUTION / 72
        self.numero, self.y = 1, MARGE
        self.places: list[tuple[int, _Piece, int]] = []        # (page, facture, page de la facture)
        self.p = QPainter(self.pdf) if total is not None else None
        if self.p is not None:
            self.p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
            self._pied()

    def rect(self, x: float, y: float, l: float, h: float) -> QRectF:
        return QRectF(x * self.e, y * self.e, l * self.e, h * self.e)

    @staticmethod
    def fonte(taille: float, poids: int = 400) -> QFont:
        familles = langues.polices()               # l'outil PDF confond les graisses d'une même police : une par graisse
        f = QFont([f"{nom} {poids}" for nom in familles if poids > 400 and nom.startswith("Inter")] + familles)
        if mac.ICI and not familles[0].startswith("Inter"):      # la police de macOS est variable elle aussi
            f.setFamilies(["Helvetica Neue", *familles])
            poids = 700 if poids >= 600 else poids               # elle n'a pas de demi-gras
        f.setPointSizeF(taille)
        if langues.langue not in ("hi", "bn", "ta"):    # la police indienne de Windows a ce défaut : jamais de gras
            f.setWeight(QFont.Weight(poids))
        f.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        f.setFeature(QFont.Tag("calt"), 0)         # sinon les tirets des numéros de série se copient mal depuis le PDF
        return f

    def largeur(self, texte: str, taille: float, poids: int = 400) -> float:
        return QFontMetricsF(self.fonte(taille, poids), self.pdf).horizontalAdvance(texte) / self.e

    def texte(self, texte: str, x: float, y: float, l: float, taille: float = 10, poids: int = 400,
              couleur: str = NOIR, droite: bool = False, une_ligne: bool = False) -> float:
        """Écrit à partir du haut `y`, en allant à la ligne si besoin. Renvoie le bas du texte."""
        fonte = self.fonte(taille, poids)
        mesure = QFontMetricsF(fonte, self.pdf)
        if une_ligne:
            texte = mesure.elidedText(texte, Qt.TextElideMode.ElideRight, l * self.e)
        trop_long = not une_ligne and any(mesure.horizontalAdvance(mot) > l * self.e for mot in texte.split())
        if ENVERS:                                 # arabe, persan, ourdou : la page est retournée, pas les textes
            x, droite = LARGEUR - x - l, not droite
        options = (Qt.TextFlag.TextWrapAnywhere if trop_long else Qt.TextFlag.TextWordWrap).value | (
            Qt.AlignmentFlag.AlignRight if droite else Qt.AlignmentFlag.AlignLeft).value | (
            Qt.AlignmentFlag.AlignAbsolute.value)
        cadre = self.rect(x, y, l, 5000)
        if self.p is not None:
            self.p.setLayoutDirection(_sens(texte))
            self.p.setFont(fonte)
            self.p.setPen(QColor(couleur))
            self.p.drawText(cadre, options, texte)
        return y + mesure.boundingRect(cadre, options, texte).height() / self.e

    def paragraphe(self, texte: str, taille: float = 10.5, poids: int = 400) -> None:
        """Texte libre, écrit ligne par ligne à partir de `self.y` : il passe sur la page suivante s'il le faut."""
        fonte = self.fonte(taille, poids)
        vide = QFontMetricsF(fonte, self.pdf).lineSpacing() / self.e
        for bout in texte.split("\n"):
            if not bout.strip():
                self.y += vide
                continue
            mise = QTextLayout(bout, fonte, self.pdf)
            option = QTextOption(_COUPER)
            option.setTextDirection(_sens(bout))
            option.setAlignment((Qt.AlignmentFlag.AlignRight if ENVERS else Qt.AlignmentFlag.AlignLeft)
                                | Qt.AlignmentFlag.AlignAbsolute)
            mise.setTextOption(option)
            mise.beginLayout()
            lignes = []
            while (ligne := mise.createLine()).isValid():
                ligne.setLineWidth(UTILE * self.e)
                lignes.append(ligne)
            mise.endLayout()
            for ligne in lignes:
                h = ligne.height() / self.e
                if self.y + h > BAS:
                    self.page()
                if self.p is not None:
                    self.p.setPen(QColor(NOIR))
                    ligne.draw(self.p, QPointF(MARGE * self.e, self.y * self.e))
                self.y += h

    def trait(self, y: float, couleur: str = TRAIT, epaisseur: float = .6) -> None:
        if self.p is not None:
            self.p.fillRect(self.rect(MARGE, y, UTILE, epaisseur), QColor(couleur))

    def photo(self, chemin: Path, x: float, y: float, l: float, h: float) -> None:
        """La photo remplit le cadre, sans être déformée."""
        if self.p is None:
            return
        if ENVERS:
            x = LARGEUR - x - l
        image = self.images[chemin]
        k = max(l / image.width(), h / image.height())
        source = QRectF((image.width() - l / k) / 2, (image.height() - h / k) / 2, l / k, h / k)
        forme = QPainterPath()
        forme.addRoundedRect(self.rect(x, y, l, h), 5 * self.e, 5 * self.e)
        self.p.save()
        self.p.setClipPath(forme)
        self.p.drawImage(self.rect(x, y, l, h), image, source)
        self.p.restore()

    def a_photo(self, chemin: Path | None) -> bool:
        """Lue une seule fois, et seulement si elle est lisible."""
        if chemin is None:
            return False
        if chemin not in self.images:
            try:
                self.images[chemin] = _image(securite.lire_octets(chemin), 720)
            except securite.Verrouille:
                raise
            except Exception:  # noqa: BLE001 - photo abîmée : l'objet est montré sans elle
                self.images[chemin] = QImage()
        return not self.images[chemin].isNull()

    def _pied(self) -> None:
        self.texte(self.titre, MARGE, HAUTEUR - 34, 380, 7.5, couleur=GRIS, une_ligne=True)
        self.texte(tr("Page {0} sur {1}", self.numero, self.total), LARGEUR - MARGE - 110, HAUTEUR - 34, 110, 7.5,
                   couleur=GRIS, droite=True)

    def page(self, titre: str = "") -> None:
        self.numero += 1
        if self.p is not None:
            self.pdf.newPage()
            self._pied()
        self.y = self.texte(titre, MARGE, MARGE, UTILE, 16, 700) + 20 if titre else MARGE

    def factures(self, pieces: list[_Piece]) -> dict[int, int]:
        """Une page par page de facture. Renvoie la page où commence chacune."""
        debuts = {}
        for piece in pieces:
            debuts[piece.facture.ident] = self.numero + 1
            for n in range(piece.pages):
                self.page()
                self.places.append((self.numero, piece, n))
                self.texte(tr("Facture : {0}", ", ".join(piece.facture.objets)), MARGE, 34, UTILE, 12, 600, une_ligne=True)
                detail = piece.facture.detail
                if piece.pages > 1:
                    detail += (", " if detail else "") + tr("Page {0} sur {1}", n + 1, piece.pages)
                self.texte(detail, MARGE, 52, UTILE, 9, couleur=GRIS, une_ligne=True)
                cadre = piece.cadre(n)
                if cadre is None:
                    self.texte(tr("Ce fichier n'a pas pu être lu."), MARGE, HAUT_FACTURE + 10, UTILE, 10.5)
                elif self.p is not None:
                    self.p.setPen(QPen(QColor(TRAIT), .6 * self.e))
                    self.p.setBrush(Qt.BrushStyle.NoBrush)
                    self.p.drawRect(self.rect(cadre.x(), cadre.y(), cadre.width(), cadre.height()))
        return debuts

    def finir(self) -> bytes:
        self.p.end()
        self.tampon.close()
        return self.tampon.data().data()


def _fabriquer(titre: str, dessiner, factures: dict[int, Facture], mot_de_passe: str | None) -> Resultat:
    """Mesure d'abord (nombre de pages, page de chaque facture), dessine ensuite, puis recopie les factures."""
    pieces, images, debuts = [_Piece(f) for f in factures.values()], {}, {}
    for _ in range(4):                             # le numéro d'une page peut, rarement, faire passer un texte à la ligne
        essai = _Feuille(titre, None, images)
        trouves = dessiner(essai, debuts, pieces)
        stable, debuts = trouves == debuts, trouves
        if stable:
            break
    f = _Feuille(titre, essai.numero, images)
    dessiner(f, debuts, pieces)
    document = pymupdf.open(stream=f.finir(), filetype="pdf")
    for page, piece, n in f.places:
        piece.recopier(document[page - 1], n)
    options = {}
    if mot_de_passe:
        secret = mot_de_passe_du_pdf(mot_de_passe)
        options = {"encryption": pymupdf.PDF_ENCRYPT_AES_256, "user_pw": secret, "owner_pw": secret}
    octets = document.tobytes(garbage=3, deflate=True, **options)
    pages = document.page_count
    document.close()
    return Resultat(octets, pages, sum(not p.tailles for p in pieces))


def mot_de_passe_du_pdf(texte: str) -> str:
    """Même écriture des accents que les lecteurs de PDF, sinon « é » serait refusé à l'ouverture."""
    return unicodedata.normalize("NFKC", texte)


def aujourd_hui_en_lettres() -> str:
    jour = date.today()
    texte = QLocale(langues.region()).toString(QDate(jour.year, jour.month, jour.day), QLocale.FormatType.LongFormat)
    return "".join(str(int(c)) if c.isdigit() else c for c in texte)          # mêmes chiffres que le reste du dossier


# --- Dossier pour l'assurance ----------------------------------------------------------------------

L_PHOTO, H_PHOTO = 112.0, 84.0


def _resume(f: _Feuille, contenu: Contenu, titre: str, identite: str) -> None:
    objets, total = contenu.objets, sum(o.prix or 0 for o in contenu.objets)
    y = f.texte(titre, MARGE, 64, UTILE, 26, 700)
    y = f.texte(tr("Établi le {0}", aujourd_hui_en_lettres()), MARGE, y + 4, UTILE, 11, couleur=GRIS)
    if identite:
        y = f.texte(identite, MARGE, y + 2, UTILE, 11, couleur=GRIS)
    y += 30
    f.texte(euro(total), MARGE, y, 250, 28, 700, une_ligne=True)
    for i, (nombre, mot) in enumerate(((len(objets), tr("objets")),
                                       (sum(f.a_photo(o.photo) for o in objets), tr("avec photo")),
                                       (sum(bool(o.factures or o.mention) for o in objets), tr("avec facture")))):
        f.texte(str(nombre), 306 + i * 82, y + 10, 80, 18, 600)
        f.texte(mot, 306 + i * 82, y + 40, 80, 10, couleur=GRIS)
    f.y = f.texte(tr("Total des prix payés, TTC"), MARGE, y + 40, 250, 10, couleur=GRIS) + 32

    def ligne(nom, nombre, prix, taille=10.5, poids=400, couleur=NOIR):
        bas = f.texte(nom, MARGE, f.y, 280, taille, poids, couleur)
        f.texte(nombre, 340, f.y, 70, taille, poids, couleur, droite=True)
        f.texte(prix, 420, f.y, LARGEUR - MARGE - 420, taille, poids, couleur, droite=True)
        return bas
    f.y = ligne(tr("Catégorie"), tr("Objets"), tr("Prix payé"), 9, couleur=GRIS) + 6
    groupes = [(nom, list(g)) for nom, g in groupby(objets, lambda o: o.categorie)]
    for nom, g in sorted(groupes, key=lambda x: -sum(o.prix or 0 for o in x[1])):
        if f.y + 30 > BAS:
            f.page()
        f.trait(f.y)
        f.y += 7
        f.y = ligne(nom, str(len(g)), euro(sum(o.prix or 0 for o in g))) + 6
    if f.y + 70 > BAS:
        f.page()
    f.trait(f.y, NOIR, .9)
    f.y += 8
    f.y = ligne(tr("Total"), str(len(objets)), euro(total), poids=600) + 18
    f.texte(tr("Les prix sont ceux payés à l'achat. L'assureur applique ses propres règles pour calculer un "
               "remboursement."), MARGE, f.y, UTILE, 9, couleur=GRIS)


def _fiche(f: _Feuille, o: Objet, debuts: dict[int, int]) -> None:
    """Un objet, à partir de `f.y`."""
    photo = f.a_photo(o.photo)
    droite, haut = LARGEUR - MARGE - (L_PHOTO + 16 if photo else 0), f.y
    prix = euro(o.prix)
    l_prix = f.largeur(prix, 11, 600) + 4
    y = f.texte(o.nom, MARGE, haut, droite - MARGE - l_prix - 12, 11, 600) + 5
    f.texte(prix, droite - l_prix, haut, l_prix, 11, 600, droite=True)
    if o.factures:
        facture = ", ".join(tr("page {0}", n) for n in sorted(debuts.get(i, 0) for i in o.factures))
    else:
        facture = o.mention or tr("aucune")
    for libelle, valeur in (*o.details, (tr("Facture"), facture)):
        bas = f.texte(libelle, MARGE, y, 112, 9, couleur=GRIS)
        y = max(bas, f.texte(valeur, MARGE + 118, y, droite - MARGE - 118, 9)) + 1.5
    if photo:
        f.photo(o.photo, LARGEUR - MARGE - L_PHOTO, haut, L_PHOTO, H_PHOTO)
        y = max(y, haut + H_PHOTO)
    f.y = y


def _hauteur(f: _Feuille, o: Objet, debuts) -> float:
    """La place que prendra un objet, mesurée sans rien dessiner."""
    peintre, y, f.p = f.p, f.y, None
    try:
        _fiche(f, o, debuts)
        return f.y - y
    finally:
        f.p, f.y = peintre, y


def assurance(contenu: Contenu, identite: str = "", mot_de_passe: str | None = None) -> Resultat:
    titre = tr("Inventaire de mes biens")

    def dessiner(f: _Feuille, debuts, pieces):
        _resume(f, contenu, titre, identite.strip())
        f.page(tr("Objets"))
        neuve, avant = True, None
        for o in contenu.objets:
            entete = 24 if o.categorie != avant else 0
            if not neuve and f.y + entete + _hauteur(f, o, debuts) > BAS:
                f.page(tr("Objets"))
                neuve = True
            if o.categorie != avant or neuve:
                f.y = f.texte(o.categorie, MARGE, f.y, UTILE, 11, 600, BLEU) + 8
            else:
                f.trait(f.y - 11)
            _fiche(f, o, debuts)
            f.y += 22
            neuve, avant = False, o.categorie
        return f.factures(pieces)
    return _fabriquer(titre, dessiner, contenu.factures, mot_de_passe)


# --- Dossier de panne ------------------------------------------------------------------------------

def panne(p: Panne) -> Resultat:
    def dessiner(f: _Feuille, debuts, pieces):
        o = p.objet
        y = f.texte(p.titre, MARGE, 60, UTILE, 20, 700)
        jour = aujourd_hui_en_lettres()
        haut = f.texte(jour[:1].upper() + jour[1:] + (f", {p.nom}" if p.nom else ""), MARGE, y + 3, UTILE, 10.5,
                       couleur=GRIS) + 22
        photo = f.a_photo(o.photo)
        x = MARGE + 170 if photo else MARGE
        if photo:
            f.photo(o.photo, MARGE, haut, 150, 112)
        y = f.texte(o.nom, x, haut - 2, LARGEUR - MARGE - x, 13, 600) + 6
        pages = [(tr("Facture"), ", ".join(tr("page {0}", n) for n in sorted(debuts.get(i, 0) for i in o.factures)))] if o.factures else []
        for libelle, valeur in (*o.details, *pages):
            bas = f.texte(libelle, x, y, 104, 9.5, couleur=GRIS)
            y = max(bas, f.texte(valeur, x + 110, y, LARGEUR - MARGE - x - 110, 9.5)) + 3
        y = max(y, haut + 112 if photo else 0) + 18
        f.trait(y)
        f.y = y + 18
        objet, saut, corps = p.message.partition("\n\n")
        if saut and "\n" not in objet:                         # la ligne « Objet : ... » en gras
            f.paragraphe(objet, poids=600)
            f.y += 12
        else:
            corps = p.message
        f.paragraphe(corps.strip("\n"))
        if p.nom and not p.message.rstrip().endswith(p.nom):
            f.paragraphe(p.nom)
        return f.factures(pieces)
    return _fabriquer(p.titre, dessiner, p.factures, None)


def ecrire(resultat: Resultat, chemin: Path) -> None:
    """En entier ou pas du tout : un ancien fichier du même nom reste intact si l'écriture échoue."""
    chemin = Path(chemin)
    provisoire = chemin.with_name(chemin.name + ".ecriture")
    try:
        chemins.ecrire_fichier(chemin, resultat.octets, provisoire)
    except OSError as exc:
        try:
            provisoire.unlink(missing_ok=True)                  # rien de lisible ne reste à côté
        except OSError:
            pass
        raise achats.CopieImpossible(tr("Le fichier n'a pas pu être écrit (est-il ouvert dans un autre programme ?)\n{0}",
                                        exc.strerror or type(exc).__name__)) from exc
