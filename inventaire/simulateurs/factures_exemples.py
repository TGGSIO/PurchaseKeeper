"""Factures d'exemple FICTIVES de la version 1.7 (plusieurs articles, plusieurs factures dans un même fichier).

Servent aux tests, à l'essai automatique du .exe, et à l'outil `outils/creer_factures_exemple.py` qui en
fabrique de vrais PDF à glisser dans l'appli. Toutes les données sont inventées.
« \\f » sépare deux pages, comme dans le texte rendu par la lecture d'un PDF de plusieurs pages.
"""

from __future__ import annotations

from pathlib import Path

AMAZON_TROIS_ARTICLES = """\
amazon.fr   Facture
Payé   Numéro de la facture FR5B8C1D2EFGH
Vendu par Amazon EU S.à r.l., succursale française   Date de la facture/Date de la livraison 08.10.2026
67 Boulevard du Général Leclerc, Clichy, 92110, France   Numéro de la commande 402-7654321-1234567
TVA FR12487773327   Date de la commande 06.10.2026
Adresse de facturation   Adresse de livraison
Jean Dupont   Jean Dupont
Description   Qté   Prix unitaire (hors TVA)   % TVA   Prix unitaire (TTC)   Prix total (TTC)
Samsung SSD interne 990 PRO 2 To   1   124,99 €   20%   149,99 €   149,99 €
Logitech Clavier K380 Bluetooth   1   33,32 €   20%   39,98 €   39,98 €
Anker Chargeur USB-C 65 W   1   29,16 €   20%   34,99 €   34,99 €
Frais d'expédition   0,00 €   0,00 €   0,00 €
Total à payer   224,96 €
Mode de paiement : Visa se terminant par 1234
"""


def _facture_amazon(numero: str, livraison: str, lignes: str, total: str) -> str:
    return f"""\
amazon.fr   Facture
Payé   Numéro de la facture {numero}
Vendu par Amazon EU S.à r.l., succursale française   Date de la facture/Date de la livraison {livraison}
67 Boulevard du Général Leclerc, Clichy, 92110, France   Numéro de la commande 171-2223334-4455566
TVA FR12487773327   Date de la commande 02.11.2026
Description   Qté   Prix unitaire (hors TVA)   % TVA   Prix unitaire (TTC)   Prix total (TTC)
{lignes}
Total à payer   {total}
Mode de paiement : Visa se terminant par 1234
"""


_ENVOI_1 = _facture_amazon("FR1ENVOI0001A", "04.11.2026",
                           "Bosch Perceuse visseuse sans fil 18 V   1   99,99 €   20%   119,99 €   119,99 €\n"
                           "Bosch Coffret de 30 embouts   1   16,66 €   20%   19,99 €   19,99 €", "139,98 €")
_ENVOI_2 = _facture_amazon("FR1ENVOI0002B", "12.11.2026",
                           "Makita Batterie 18 V 5 Ah   1   58,33 €   20%   69,99 €   69,99 €", "69,99 €")

# Une commande livrée en deux envois : deux factures, une par page (envoi différé).
AMAZON_DEUX_ENVOIS = _ENVOI_1 + "\f\n" + _ENVOI_2
# Les deux mêmes factures imprimées l'une sous l'autre sur une seule page.
AMAZON_DEUX_SUR_UNE_PAGE = _ENVOI_1 + _ENVOI_2

# Facture de 3 articles puis, page suivante, un avoir pour l'article renvoyé (retour partiel).
BOULANGER_AVEC_AVOIR = """\
BOULANGER
Boulanger SA - avenue de la Motte 59810 Lesquin
Service client : 03 20 49 47 00 - www.boulanger.com
FACTURE N° FB2026-118822
Date de facture : 02/09/2026
N° de commande : BL-55120944
Désignation   Qté   Prix TTC
Casque Sony WH-CH720N noir   1   99,99 €
Enceinte JBL Flip 6 bleue   1   129,99 €
Câble audio jack 1,5 m   1   9,99 €
TOTAL TTC   239,97 €
Paiement par carte bancaire
\f
BOULANGER
AVOIR N° AV2026-004471
Date de l'avoir : 20/09/2026
Facture d'origine : FB2026-118822
N° de commande : BL-55120944
Motif : retour sous 14 jours
Désignation   Qté   Montant TTC
Enceinte JBL Flip 6 bleue   1   -129,99 €
Total remboursé   -129,99 €
Remboursement sur carte bancaire
"""

# Frais de port et remise (code promo) : 274,99 + 4,99 − 10,00 = 269,98.
CDISCOUNT_PORT_REMISE = """\
Cdiscount   FACTURE
1 rue du Prêche 33000 Bordeaux   Facture n° : CD2026-7781234
Date de facturation : 15/07/2026
N° commande : 2607151234ABC
Désignation   Qté   Prix unitaire   Total
Aspirateur balai Rowenta X-Force   1   249,99   249,99
Filtre de rechange Rowenta   2   12,50   25,00
Sous-total   274,99
Frais de port   4,99
Remise code promo ETE10   -10,00
Total TTC   269,98 €
Payé par carte bancaire
"""

# Une seule facture sur deux pages (le numéro est repris en haut de la page 2).
MATERIEL_DEUX_PAGES = """\
Materiel.net
FACTURE N° MN-883421
Date de facture : 03/03/2026
Commande n° 7745123
Page 1/2
Désignation   Qté   Prix TTC
Carte graphique MSI GeForce RTX 4070   1   599,90
Alimentation Corsair RM750e   1   109,90
\f
Materiel.net
FACTURE N° MN-883421 (suite)
Page 2/2
Boîtier Fractal Design North   1   139,90
Pâte thermique Arctic MX-6   1   7,99
TOTAL TTC   857,69 €
Paiement : carte bancaire
"""

# Un même article en quantité 3.
LEROY_QUANTITE_TROIS = """\
LEROY MERLIN
Leroy Merlin France - rue Chanzy 59260 Lezennes
FACTURE N° LM-2026-55821
Date : 21/05/2026
Désignation   Qté   P.U. TTC   Total TTC
Ampoule LED Philips E27 806 lm   3   6,90   20,70
Rallonge électrique 5 m   1   12,90   12,90
Total TTC   33,60 €
Paiement carte bancaire
"""

# (nom du fichier, texte) : les cas à essayer, dans l'ordre conseillé.
EXEMPLES = [
    ("1_amazon_3_articles.pdf", AMAZON_TROIS_ARTICLES),
    ("2_amazon_2_factures_envois_differes.pdf", AMAZON_DEUX_ENVOIS),
    ("3_boulanger_facture_et_avoir.pdf", BOULANGER_AVEC_AVOIR),
    ("4_cdiscount_port_et_remise.pdf", CDISCOUNT_PORT_REMISE),
    ("5_materiel_net_2_pages.pdf", MATERIEL_DEUX_PAGES),
    ("6_amazon_3_articles_IMPORTEE_UNE_2E_FOIS.pdf", AMAZON_TROIS_ARTICLES),
    ("7_leroy_merlin_quantite_3.pdf", LEROY_QUANTITE_TROIS),
]

# Résumé de commande AliExpress (pas de facture) réparti sur DEUX captures d'écran, comme sur le téléphone :
# la 1re montre le vendeur, l'article et les montants ; la 2e le numéro de commande, la date et le paiement.
CAPTURE_ALIEXPRESS_RESUME = """\
Détails de la commande
Commande terminée
Boutique Lutin blocs jouets >
Voiture RC7 briques
Couleur : rouge
68,39€ x1
Résumé de la commande
Sous-total 68,39€
Rabais -10,56€
Frais d'expédition 0,00€
Total 57,83€
"""
CAPTURE_ALIEXPRESS_PAIEMENT = """\
Informations sur la commande
N° de commande : 3012345678901234
Commande passée le : 14 nov. 2024
Moyen de paiement : Apple Pay
Voiture RC7 briques
68,39€ x1
Total payé 57,83€
"""

EXEMPLES_CAPTURES = [
    ("8a_aliexpress_capture_resume.png", CAPTURE_ALIEXPRESS_RESUME),
    ("8b_aliexpress_capture_paiement.png", CAPTURE_ALIEXPRESS_PAIEMENT),
]

ARIAL = (r"C:\Windows\Fonts\arial.ttf", "/System/Library/Fonts/Supplemental/Arial.ttf")      # Windows, Mac
POLICE = next((p for p in ARIAL if Path(p).is_file()), ARIAL[0])


def capture_png(chemin: Path, texte: str) -> Path:
    """Fausse capture d'écran de téléphone (fond blanc, gros caractères), en PNG, pour la lecture par OCR."""
    import pymupdf
    document = pymupdf.open()
    page = document.new_page(width=390, height=60 + 30 * len(texte.splitlines()))
    disponible = Path(POLICE).is_file()
    options = {"fontname": "arial", "fontfile": POLICE} if disponible else {"fontname": "helv"}
    y = 40
    for ligne in texte.strip("\n").splitlines():
        page.insert_text((20, y), ligne, fontsize=15, **options)
        y += 30
    page.get_pixmap(dpi=220).save(str(chemin))
    document.close()
    return Path(chemin)


def pdf_depuis_texte(chemin: Path, texte: str) -> Path:
    """Vrai PDF : une page par morceau séparé par « \\f », les colonnes (3 espaces) posées en tableau."""
    import pymupdf
    document = pymupdf.open()
    disponible = Path(POLICE).is_file()
    police = pymupdf.Font(fontfile=POLICE) if disponible else pymupdf.Font("helv")
    options = {"fontname": "arial", "fontfile": POLICE} if disponible else {"fontname": "helv"}
    for morceau in texte.split("\f"):
        page = document.new_page()
        y = 50
        for ligne in morceau.strip("\n").splitlines():
            x = 36
            for cellule in [c for c in ligne.split("   ") if c.strip()]:
                page.insert_text((x, y), cellule.strip(), fontsize=9, **options)
                x += police.text_length(cellule.strip(), 9) + 24
            y += 14
    document.save(str(chemin))
    document.close()
    return Path(chemin)


def creer_tous(dossier: Path) -> list[Path]:
    """Fabrique les 7 PDF d'exemple dans `dossier`."""
    dossier.mkdir(parents=True, exist_ok=True)
    return ([pdf_depuis_texte(dossier / nom, texte) for nom, texte in EXEMPLES]
            + [capture_png(dossier / nom, texte) for nom, texte in EXEMPLES_CAPTURES])
