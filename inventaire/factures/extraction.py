"""Extraction des champs d'une facture à partir de son texte.

Ce sont des règles (mots-clés et motifs), pas de l'intelligence artificielle : le résultat
est une PROPOSITION que l'écran de vérification permet de corriger. Fonctions pures, sans
accès au disque ni à la base.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, timedelta

from ..colis import detecter_dans_texte
from ..outils import lire_montant, sans_accents, trouver_dates
from . import magasins_connus


@dataclass
class Ligne:
    nom: str
    quantite: int = 1
    prix: float | None = None  # prix total de la ligne


@dataclass
class Extraction:
    magasin: str = ""
    magasin_connu: bool = False
    adresse: str = ""
    telephone: str = ""
    email: str = ""
    site: str = ""
    date: date | None = None
    numero_facture: str = ""
    numero_commande: str = ""
    lignes: list[Ligne] = field(default_factory=list)
    total: float | None = None
    tva: float | None = None
    moyen_paiement: str = ""
    carte: str = ""                 # « Visa ····1234 » si la facture donne la fin du numéro de carte
    numero_suivi: str = ""
    en_ligne: bool = False
    texte: str = ""


# --- Préparation du texte -----------------------------------------------------------------

def normaliser(texte: str) -> str:
    """Nettoie le texte brut (espaces spéciaux, petites erreurs fréquentes de l'OCR)."""
    t = (texte or "").replace(" ", " ").replace(" ", " ").replace(" ", " ").replace("\t", "  ")
    t = t.replace("’", "'").replace("‘", "'")
    # Tous les tirets (insécable, conditionnel, demi-cadratin...) deviennent un tiret simple.
    t = re.sub("[­‐‑‒–—−]", "-", t)
    # L'OCR écrit souvent « 269, 93 » ou « 269 ,93 » pour 269,93.
    t = re.sub(r"(\d) ?, ?(\d{2})(?!\d)", r"\1,\2", t)
    return "\n".join(l.rstrip() for l in t.splitlines())


# --- Montants -----------------------------------------------------------------------------

_RE_MONTANT = re.compile(
    r"(?<![\w,.])(?P<signe>-\s?)?"
    r"(?P<nombre>\d{1,3}(?:[ .,]\d{3})+[,.]\d{2}|\d+[,.]\d{2})"
    r"(?![\d]|[,.]\d)(?P<suite>\s*%)?",
)
_RE_MILLIERS_ESPACE = re.compile(r"^(\d{1,2}) (\d{3}[,.]\d{2})$")


@dataclass
class _Montant:
    valeur: float
    debut: int
    fin: int
    pourcent: bool = False
    # « 2 249,95 » peut vouloir dire 2 249,95 € ou « quantité 2, prix 249,95 » :
    tete: int | None = None       # le 2
    reste: float | None = None    # le 249,95
    debut_reste: int | None = None


# Un nombre suivi d'une unité fait partie de la désignation (« piles 1,50 V », « câble 1,80 m »), pas du prix.
_RE_UNITE = re.compile(r"\s?(?:v|ah|mah|a|w|kw|wh|mm|cm|m|km|kg|g|mg|l|ml|cl|go|to|mo|gb|tb|mb|hz|ghz|mhz|°c?|\"|"
                       r"po|pouces?|bars?|db|lm|lumens?)(?![\w,.])", re.I)


def _montants(ligne: str) -> list[_Montant]:
    resultat = []
    for m in _RE_MONTANT.finditer(ligne):
        if not m.group("suite") and _RE_UNITE.match(ligne, m.end("nombre")):
            continue
        valeur = lire_montant(m.group("nombre"))
        if valeur is None:
            continue
        if m.group("signe"):
            valeur = -valeur
        montant = _Montant(valeur, m.start(), m.end("nombre"), bool(m.group("suite")))
        ambigu = _RE_MILLIERS_ESPACE.match(m.group("nombre"))
        if ambigu and not m.group("signe"):
            montant.tete = int(ambigu.group(1))
            montant.reste = lire_montant(ambigu.group(2))
            montant.debut_reste = m.start("nombre") + len(ambigu.group(1)) + 1
        resultat.append(montant)
    return resultat


def _proche(a: float, b: float, tolerance: float = 0.015) -> bool:
    return abs(a - b) <= tolerance


_TAUX_TVA = (1.0, 1.2, 1.1, 1.055, 1.021)


def _coherent(quantite: int, unitaire: float, total: float) -> bool:
    """Vrai si total = quantité × prix unitaire, éventuellement à la TVA près."""
    if quantite <= 0 or unitaire <= 0:
        return False
    return any(abs(total - quantite * unitaire * taux) <= max(0.02, total * 0.004) for taux in _TAUX_TVA)


# --- Lignes d'articles --------------------------------------------------------------------

_MOTS_HORS_ARTICLE = re.compile(
    r"\b(?:total|sous[- ]?total|tva|t\.v\.a|taxe|hors taxe|remise|reduction|rabais|code promo|promotion|"
    r"livraison|frais de port|frais d'envoi|frais d'expedition|expedition|montant|net a payer|a payer|"
    r"acompte|solde|paiement|paye|payee|reglement|regle|carte bancaire|carte bleue|carte de credit|"
    r"carte visa|cb|visa|mastercard|rendu|especes|eco[- ]?part(?:icipation)?|dont|capital|siret|siren|rcs|"
    r"iban|bic|base ht|base tva|taux|bon d'achat|avoir|fidelite|cagnotte|date|facture|"
    r"commande|page|client|adresse|echeance|penalite|escompte|subtotal|shipping|vat|tax|amount|payment|"
    r"balance|discount|invoice|order)\b")
_MOTS_ENTETE = re.compile(r"\b(?:designation|description|articles?|produits?|libelle|qte|quantite|"
                          r"prix unitaire|p\.?u\.?|reference|ref\.?|prix|montant)\b")
_MOTS_FIN = re.compile(r"^\W*(?:sous[- ]?total|total|net a payer|montant total|subtotal)\b")
_MOTS_PORT = re.compile(r"\b(?:livraison|frais de port|frais d'envoi|frais d'expedition|expedition|shipping)\b")


def _lire_article(ligne: str, precedente: str = "") -> Ligne | None:
    """Tente de lire « désignation [quantité] [prix unitaire] prix total » sur une ligne."""
    montants = _montants(ligne)
    reels = [m for m in montants if not m.pourcent]
    if not reels or any(m.valeur < 0 for m in reels):
        return None

    # « 2 249,95 249,95 » : le 2 est une quantité, pas un millier. On ne tranche dans ce sens
    # que si un autre montant de la ligne le confirme (2 × 249,95 = 499,90 par exemple).
    for m in reels:
        if m.tete is None:
            continue
        autres = [o.valeur for o in reels if o is not m]
        if any(_coherent(m.tete, m.reste, autre) for autre in autres):
            m.valeur, m.debut = m.reste, m.debut_reste

    # La désignation s'arrête à la première colonne de chiffres (la quantité séparée ci-dessus
    # reste à la fin de la désignation et sera lue juste après).
    description = ligne[:min(m.debut for m in montants)]
    prix = reels[-1].valeur
    quantite = 1

    # Une colonne « référence » (« PB00123456   Écran Dell... », « Chaussures   8501234   1 ») ne fait
    # pas partie du nom.
    colonnes = _segments(description)
    if len(colonnes) >= 2:
        gardees = [c for c in colonnes
                   if not (re.fullmatch(r"[A-Z0-9\-_./]{4,20}", c) and len(re.findall(r"\d", c)) >= 3)]
        if gardees and len(gardees) < len(colonnes):
            description = "   ".join(gardees)

    en_tete = re.match(r"^\s*(\d{1,3})\s*[xX×*]\s+(.+)$", description)                 # « 2 x Piles AA »
    en_queue = re.search(r"(?:\b[xX×]\s?|\bqt[eé]\.?\s*:?\s*|\bquantit[eé]\s*:?\s*)(\d{1,3})\s*$", description)
    avant_prix = re.search(r"\s(\d{1,3})\s*[xX×*]\s*$", description)                   # « Pneu  2 x 34,90  69,80 »
    colonne = re.search(r"^(.*?\S)\s+(\d{1,3})\s*$", description)                      # colonne « Qté »
    if en_tete:
        quantite, description = int(en_tete.group(1)), en_tete.group(2)
    elif en_queue:
        quantite, description = int(en_queue.group(1)), description[:en_queue.start()]
    elif avant_prix:
        quantite, description = int(avant_prix.group(1)), description[:avant_prix.start()]
    elif colonne:
        candidat = int(colonne.group(2))
        valeurs = [m.valeur for m in reels]
        confirme = any(_coherent(candidat, v, prix) for v in valeurs[:-1])
        seul_et_un = candidat == 1 and len(valeurs) == 1 and re.search(r"\s{2,}1\s*$", description)
        if confirme or seul_et_un:
            quantite, description = candidat, colonne.group(1)

    nom = re.sub(r"\s+", " ", description).strip(" -:;|.*_")
    if len(re.findall(r"[A-Za-zÀ-ÿ]", nom)) < 3:
        # Désignation sur la ligne du dessus, chiffres sur celle-ci.
        nom = re.sub(r"\s+", " ", precedente).strip(" -:;|.*_")
        if len(re.findall(r"[A-Za-zÀ-ÿ]", nom)) < 3 or _montants(precedente):
            return None
    if _MOTS_HORS_ARTICLE.search(sans_accents(nom)) or prix <= 0:
        return None
    return Ligne(nom[:LONGUEUR_NOM], max(1, quantite), round(prix, 2))


LONGUEUR_NOM = 300           # une désignation Amazon dépasse souvent 120 caractères : on la garde entière
# Lignes d'information sous un article : jamais la suite de son nom.
_RE_META = re.compile(r"^\W*(?:asin|ean|sku|gtin|upc|isbn|ref(?:erence)?|code|vendu par|expedie par|couleur|taille|"
                      r"coloris|n[°o] de serie|numero de serie|garantie legale|livraison|date)\b")
# Fin de ligne qui annonce une suite (« avec 2 batteries et »).
_RE_LIAISON = re.compile(r"(?:[,+/-]|\b(?:et|avec|de|du|des|pour|sans|en|a|sur|la|le|les|d'|l'))\s*$")


def _suite_possible(ligne: str) -> bool:
    """La ligne peut être un morceau de désignation : du texte, aucun prix, rien d'une ligne de total ou d'info."""
    n = sans_accents(ligne)
    return (len(re.findall(r"[a-z]", n)) >= 3 and not _montants(ligne) and not _MOTS_HORS_ARTICLE.search(n)
            and not _RE_META.search(n) and len(set(_MOTS_ENTETE.findall(n))) < 2 and not _MOTS_FIN.search(n))


def _commence_en_minuscule(texte: str) -> bool:
    lettre = next((c for c in texte.strip() if c.isalpha()), "")
    return lettre.islower()


def _articles(lignes: list[str], total: float | None) -> list[Ligne]:
    normalisees = [sans_accents(l) for l in lignes]
    # L'en-tête du tableau : une ligne sans montant qui contient au moins deux mots de colonnes.
    depart = 0
    for i, n in enumerate(normalisees):
        if len(set(_MOTS_ENTETE.findall(n))) >= 2 and not _montants(lignes[i]):
            depart = i + 1
            break
    for debut in dict.fromkeys((depart, 0)):
        trouves: list[Ligne] = []
        derniere = -2                  # dernière ligne qui appartient à un article (pour les noms sur 2 lignes)
        for i in range(debut, len(lignes)):
            if _MOTS_FIN.search(normalisees[i]) and trouves:
                break
            if _MOTS_HORS_ARTICLE.search(sans_accents(lignes[i][:_fin_description(lignes[i])])):
                continue
            article = _lire_article(lignes[i], lignes[i - 1] if i > 0 else "")
            if article and (total is None or article.prix <= total * 1.001 + 0.01):
                # Désignation commencée sur la ligne du dessus (« Perceuse … chargeur et » / « coffret de transport »)
                dessus = lignes[i - 1].strip() if i > debut else ""
                if (dessus and derniere != i - 1 and _suite_possible(dessus) and article.nom != dessus[:LONGUEUR_NOM]
                        and (_commence_en_minuscule(article.nom) or _RE_LIAISON.search(sans_accents(dessus)))):
                    article.nom = f"{dessus} {article.nom}"[:LONGUEUR_NOM]
                trouves.append(article)
                derniere = i
                continue
            # Suite du nom de l'article précédent, sur la ligne d'après (sauf si c'est le nom de l'article suivant).
            if trouves and derniere == i - 1 and _suite_possible(lignes[i]) and (
                    _commence_en_minuscule(lignes[i]) or _RE_LIAISON.search(sans_accents(trouves[-1].nom))):
                suivante = lignes[i + 1] if i + 1 < len(lignes) else ""
                if not (_lire_article(suivante) is None and _lire_article(suivante, lignes[i]) is not None):
                    trouves[-1].nom = f"{trouves[-1].nom} {lignes[i].strip()}"[:LONGUEUR_NOM]
                    derniere = i
        if trouves:
            return trouves
    return []


def _fin_description(ligne: str) -> int:
    montants = _montants(ligne)
    return min((m.debut for m in montants), default=len(ligne))


# --- Total et TVA -------------------------------------------------------------------------

_MOTS_TOTAL_FORT = re.compile(
    r"total\s*\(?t\.?t\.?c\.?\)?|montant\s*t\.?t\.?c|total a payer|net a payer|montant total|total general|"
    r"total de la commande|total commande|total facture|total de la facture|montant paye|total paye|"
    r"montant du|grand total|order total|total amount|amount paid|total a regler|montant a payer|"
    r"total t\.t\.c|total eur|total en euros|prix total ttc|somme a payer")
_MOTS_TOTAL_FAIBLE = re.compile(r"\btotal\b")
_MOTS_TOTAL_EXCLUS = re.compile(r"total\s*\(?h\.?t|hors taxe|sous[- ]?total|total tva|total t\.v\.a|total remise|"
                                r"total des remises|total articles|total eco|subtotal|total points|total ht")


def _montant_apres(lignes: list[str], i: int, fin_mot: int) -> float | None:
    """Premier montant après le mot-clé sur la ligne, sinon dernier montant de la ligne suivante."""
    apres = [m for m in _montants(lignes[i]) if not m.pourcent and m.debut >= fin_mot]
    if apres:
        # « Total TTC  225,00  44,99  269,99 » (colonnes de chiffres seuls) : la dernière est le TTC.
        # « Total TTC 120,00 dont TVA 20,00 » (autre texte ensuite) : c'est le premier montant.
        que_des_chiffres = not re.search(r"[a-z]{2,}", sans_accents(lignes[i][fin_mot:]).replace("eur", ""))
        return apres[-1].valeur if que_des_chiffres else apres[0].valeur
    for suivante in lignes[i + 1:i + 2]:
        valeurs = [m for m in _montants(suivante) if not m.pourcent]
        if valeurs and not re.search(r"[a-zA-Z]{4,}", suivante):
            return valeurs[-1].valeur
    return None


def _total(lignes: list[str]) -> float | None:
    normalisees = [sans_accents(l) for l in lignes]
    for motif, exclure in ((_MOTS_TOTAL_FORT, False), (_MOTS_TOTAL_FAIBLE, True)):
        candidats = []
        for i, n in enumerate(normalisees):
            for mot in motif.finditer(n):
                if exclure and _MOTS_TOTAL_EXCLUS.search(n[max(0, mot.start() - 5):mot.end() + 12]):
                    continue
                valeur = _montant_apres(lignes, i, mot.end())
                if valeur is not None and valeur > 0:
                    candidats.append(valeur)
        if candidats:
            return round(max(candidats), 2)
    tous = [m.valeur for l in lignes for m in _montants(l) if not m.pourcent and m.valeur > 0]
    return round(max(tous), 2) if tous else None


_MOTS_TVA = re.compile(r"\btva\b|t\.v\.a|\bvat\b|\btaxes?\b")


def _tva(lignes: list[str], total: float | None) -> float | None:
    normalisees = [sans_accents(l) for l in lignes]
    candidats: list[tuple[int, float]] = []  # (priorité, montant)
    for i, n in enumerate(normalisees):
        mot = _MOTS_TVA.search(n)
        if not mot or re.search(r"intracom|n[°o] ?tva|numero de tva|tva non applicable|identifiant tva", n):
            continue
        valeurs = [m.valeur for m in _montants(lignes[i]) if not m.pourcent and m.valeur > 0]
        if not valeurs and i + 1 < len(lignes) and not re.search(r"[a-zA-Z]{4,}", lignes[i + 1]):
            valeurs = [m.valeur for m in _montants(lignes[i + 1]) if not m.pourcent and m.valeur > 0]
        priorite = 0 if re.search(r"total tva|total t\.v\.a|montant tva|dont tva|montant de la tva", n) else 1
        for v in valeurs:
            if total is None or v < total * 0.26:
                candidats.append((priorite, v))
    if not candidats:
        return None
    if total:
        # Un montant qui correspond exactement à un taux de TVA courant est le plus crédible.
        for taux in (20, 10, 5.5, 2.1):
            attendu = total * taux / (100 + taux)
            exacts = [v for _, v in candidats if abs(v - attendu) <= 0.03]
            if exacts:
                return round(exacts[0], 2)
    candidats.sort(key=lambda c: c[0])
    meilleurs = [v for p, v in candidats if p == candidats[0][0]]
    return round(min(meilleurs), 2)


# --- Numéros de facture et de commande ----------------------------------------------------

_NUM = r"([A-Z0-9][A-Z0-9\-_/.]{2,29})"
_N = r"(?:n\s?[°ºo*']\.?|no\.?|num[ée]ro|r[ée]f(?:[ée]rence)?\.?)"
_RE_FACTURE = [re.compile(motif, re.I) for motif in (
    rf"{_N}\s*(?:de\s+)?(?:la\s+)?facture\s*(?:n\s?[°ºo]\.?)?\s*[:#]?\s*{_NUM}",
    rf"facture\s+(?:d'achat\s+|acquitt[ée]e\s+)?(?:n\s?[°ºo*']\.?|no\.?|num[ée]ro|#)\s*[:#]?\s*{_NUM}",
    rf"invoice\s+(?:number|no\.?|n°|#)\s*[:#]?\s*{_NUM}",
    rf"facture\s*[:#]\s*{_NUM}",
    rf"\bfacture\s+{_NUM}",
    rf"ticket\s+(?:n\s?[°ºo]\.?|no\.?|#)\s*[:#]?\s*{_NUM}",
)]
_RE_COMMANDE = [re.compile(motif, re.I) for motif in (
    r"(?<![\d-])(\d{3}-\d{7}-\d{7})(?![\d-])",  # Amazon
    rf"{_N}\s*(?:de\s+)?(?:la\s+)?(?:commande|cde)\s*(?:n\s?[°ºo]\.?)?\s*[:#]?\s*{_NUM}",
    rf"(?:commande|cde)\s+(?:n\s?[°ºo*']\.?|no\.?|num[ée]ro|#)\s*[:#]?\s*{_NUM}",
    rf"order\s+(?:number|no\.?|n°|#|id)\s*[:#]?\s*{_NUM}",
    rf"commande\s*[:#]\s*{_NUM}",
)]


def _numero(texte: str, motifs: list[re.Pattern]) -> str:
    for motif in motifs:
        for m in motif.finditer(texte):
            candidat = m.group(1).strip(".-/_")
            if len(candidat) < 3 or not re.search(r"\d", candidat):
                continue
            if trouver_dates(candidat) and re.fullmatch(r"[\d/.\-]+", candidat):
                continue  # c'est une date, pas un numéro
            return candidat
    return ""


# --- Date ---------------------------------------------------------------------------------

_DATE_FACTURE = re.compile(r"date de (?:la )?factur|date factur|facture du|factur[ée]e? le|date d'emission|"
                           r"emise? le|invoice date|date de vente|date d'achat|date du ticket")
_DATE_COMMANDE = re.compile(r"date de (?:la )?commande|commande du|command[ée]e? le|commande passee|order date|"
                            r"date d'expedition|\bdate\b|\ble \d")
_DATE_EXCLUE = re.compile(r"echeance|livraison prevue|naissance|valable|garanti|retour|avant le|jusqu|"
                          r"retractation|expire")


def _date(lignes: list[str], aujourd_hui: date) -> date | None:
    limite = aujourd_hui + timedelta(days=3)
    par_ligne = []
    for i, ligne in enumerate(lignes):
        valides = [(pos, d) for pos, d in trouver_dates(ligne) if d <= limite]
        par_ligne.append(valides)
    normalisees = [sans_accents(l) for l in lignes]
    for motif in (_DATE_FACTURE, _DATE_COMMANDE):
        for i, n in enumerate(normalisees):
            mot = motif.search(n)
            if not mot or _DATE_EXCLUE.search(n):
                continue
            apres = [d for pos, d in par_ligne[i] if pos >= mot.start()]
            if apres:
                return apres[0]
            if not par_ligne[i] and i + 1 < len(lignes) and par_ligne[i + 1] and motif is _DATE_FACTURE:
                return par_ligne[i + 1][0][1]
    for i, dates in enumerate(par_ligne):
        if dates and not _DATE_EXCLUE.search(normalisees[i]):
            return dates[0][1]
    for dates in par_ligne:
        if dates:
            return dates[0][1]
    return None


# --- Paiement -----------------------------------------------------------------------------

_PAIEMENTS = [
    ("Apple Pay", r"apple\s?pay"),
    ("Google Pay", r"google\s?pay|gpay"),
    ("PayPal", r"paypal"),
    ("Paiement en plusieurs fois", r"\b[234] ?x sans frais|en [234] ?(?:x|fois)\b|\bcb [234] ?x\b|\b[234] ?x cb\b|"
                                   r"plusieurs fois|\boney\b|"
                                   r"\balma\b|klarna|cofidis|\bfloa\b|paiement fractionne"),
    ("Carte cadeau", r"carte[- ]cadeau|cheque[- ]cadeau|bon d'achat|e-carte|gift card"),
    ("Paiement à la livraison", r"paiement a la livraison|contre[- ]remboursement|cash on delivery"),
    ("Carte bancaire", r"carte bancaire|carte bleue|\bcb\b|\bvisa\b|mastercard|master card|american express|"
                       r"\bamex\b|carte de credit|carte de paiement|credit card|paiement par carte|"
                       r"carte se terminant|carte \*+|\bcarte\b ?:|debit card|sans contact"),
    ("Virement", r"virement|bank transfer"),
    ("Espèces", r"especes|\bcash\b|numeraire"),
    ("Chèque", r"\bcheque\b"),
]
_MOTS_PAIEMENT = re.compile(r"paiement|paye|payee|regle|reglement|mode de|moyen de|payment|paid")


_RE_CARTE = re.compile(
    r"\b(visa|mastercard|master card|american express|amex|maestro|cb|carte bancaire|carte)\b[^\n]{0,40}?"
    r"(?:se terminant par|terminant par|finissant par|termine par|ending in|n[°o]|:)?\s*"
    r"(?:[*x•·.\- ]{2,})?(\d{4})\b(?!\s*[/.-]\s*\d)")
_NOMS_CARTES = {"visa": "Visa", "mastercard": "Mastercard", "master card": "Mastercard",
                "american express": "American Express", "amex": "American Express", "maestro": "Maestro",
                "cb": "CB", "carte bancaire": "Carte", "carte": "Carte"}


def _carte(lignes: list[str]) -> str:
    """« Visa ····1234 » quand la facture donne la fin du numéro de carte, sinon chaîne vide."""
    for ligne in lignes:
        n = sans_accents(ligne)
        if not re.search(r"termin|finissant|ending|\*{2,}|x{3,}|•|·{2,}", n):
            continue
        m = _RE_CARTE.search(n)
        if m:
            return f"{_NOMS_CARTES[m.group(1)]} ····{m.group(2)}"
    return ""


def _paiement(lignes: list[str]) -> str:
    normalisees = [sans_accents(l) for l in lignes]
    for zone in ([n for n in normalisees if _MOTS_PAIEMENT.search(n)], normalisees):
        for nom, motif in _PAIEMENTS:
            if any(re.search(motif, n) for n in zone):
                return nom
    return ""


# --- Coordonnées du magasin ---------------------------------------------------------------

_RE_TEL = re.compile(r"(?<![\d+])(?:(?:(?:\+|00)33\s?(?:\(0\)\s?)?[1-9]|0[1-9])(?:[\s.\-]?\d{2}){4}"
                     r"|0\s?[1-9]\d{2}(?:[\s.]\d{3}){2})(?!\d)")  # 01 23 45 67 89 ou 0 825 020 020
_RE_EMAIL = re.compile(r"[\w.+\-]+@[\w\-]+(?:\.[\w\-]+)+")
_RE_SITE = re.compile(r"(?<![@\w])(?:https?://)?(?:www\.)[\w\-]+(?:\.[\w\-]+)+", re.I)
_RE_DOMAINE = re.compile(r"(?<![@\w.])[a-z0-9][a-z0-9\-]{1,30}\.(?:fr|com|net|eu|shop|store|io)\b(?!@)", re.I)
_RE_CP = re.compile(r"(?<![\w\-/])(\d{5})\s+([A-ZÀ-Ý][A-Za-zÀ-ÿ\-' ]{1,40})")
_VOIES = (r"rue|avenue|av|boulevard|bd|chemin|allee|impasse|place|route|quai|cours|zone|za|zi|zac|"
          r"parc|square|passage|lieu-dit|bp|cs|rond-point|voie|esplanade|faubourg")
_RE_RUE = re.compile(rf"\b(?:{_VOIES})\b")
_PAS_UNE_ADRESSE = re.compile(r"commande|facture|\bref\b|reference|numero|n°|siret|siren|\btva\b|client n|total")
_MOTS_CLIENT = re.compile(r"livraison|facturation|client|livre a|destinataire|expedie a|adresse de|envoye a|"
                          r"acheteur|facture a|vendu a|\bm\.|\bmme\b|monsieur|madame")
_MESSAGERIES = ("gmail.", "hotmail.", "yahoo.", "outlook.", "live.", "orange.fr", "free.fr", "wanadoo.", "icloud.",
                "laposte.net", "sfr.fr", "bbox.fr", "neuf.fr", "protonmail.", "proton.me", "msn.", "aol.", "gmx.")
_MOTS_CONTACT = re.compile(r"contact|sav|service|client|support|info|commande|hello|bonjour")


def _telephone(lignes: list[str]) -> str:
    normalisees = [sans_accents(l) for l in lignes]
    for prefere in (True, False):
        for i, ligne in enumerate(lignes):
            if prefere and not re.search(r"\btel\b|telephone|service client|\bsav\b|contact|appel", normalisees[i]):
                continue
            if _MOTS_CLIENT.search(normalisees[i]) and "service client" not in normalisees[i]:
                continue
            m = _RE_TEL.search(ligne)
            if m:
                return re.sub(r"\s+", " ", m.group(0)).strip()
    return ""


def _email(texte: str, nom_magasin: str) -> str:
    adresses = list(dict.fromkeys(_RE_EMAIL.findall(texte)))
    pros = [a for a in adresses if not any(m in a.lower().split("@")[1] for m in _MESSAGERIES)]
    if not pros:
        return ""  # une adresse personnelle est celle du client, pas celle du magasin
    cle = sans_accents(nom_magasin).replace(" ", "")[:6]
    for a in pros:
        if cle and cle in a.lower():
            return a
    for a in pros:
        if _MOTS_CONTACT.search(a.lower()):
            return a
    return pros[0]


def _site(texte: str, email: str, connu) -> str:
    if connu:
        return connu.site
    m = _RE_SITE.search(texte)
    if m:
        return re.sub(r"^https?://", "", m.group(0), flags=re.I).lower()
    m = _RE_DOMAINE.search(texte)
    if m:
        return m.group(0).lower()
    if email:
        return "www." + email.split("@")[1].lower()
    return ""


def _segments(ligne: str) -> list[str]:
    """Découpe une ligne en colonnes (séparées par au moins deux espaces)."""
    return [s.strip() for s in re.split(r"\s{2,}", ligne) if s.strip()]


def _depuis_la_rue(texte: str) -> str:
    """« LDLC - 2 rue des Érables » -> « 2 rue des Érables » (on garde à partir du numéro de rue)."""
    rue = re.search(rf"(?:\d{{1,4}}\s*,?\s*(?:bis|ter)?\s*)?\b(?:{_VOIES})\b", sans_accents(texte))
    return (texte[rue.start():] if rue else texte).strip(" ,-")


def _adresse(lignes: list[str], nom_magasin: str) -> str:
    """Adresse du vendeur. Mieux vaut ne rien proposer que proposer l'adresse du client :
    on ne retient qu'une adresse située en haut du document ou près du nom du vendeur."""
    segments = [_segments(l) for l in lignes]
    normalisees = [sans_accents(l) for l in lignes]
    cle = sans_accents(nom_magasin)
    meilleure, meilleur_score = "", 0.5
    for i, colonnes in enumerate(segments):
        for rang, segment in enumerate(colonnes):
            cp = _RE_CP.search(segment)
            if cp:
                avant = segment[:cp.start()].strip(" ,-")
                if _PAS_UNE_ADRESSE.search(sans_accents(avant)):
                    continue
                ville = re.split(r"\s+(?:tel|telephone|siret|rcs|france|cedex|date|facture)\b", cp.group(2),
                                 flags=re.I)[0].strip()
                fin = f"{cp.group(1)} {ville}"
                if avant and _RE_RUE.search(sans_accents(avant)):
                    adresse = f"{_depuis_la_rue(avant)}, {fin}"
                else:
                    adresse = fin
                    dessus = segments[i - 1] if i > 0 else []
                    candidat = dessus[rang] if rang < len(dessus) else ""
                    if candidat and _RE_RUE.search(sans_accents(candidat)) and re.search(r"\d", candidat):
                        adresse = f"{_depuis_la_rue(candidat)}, {fin}"
            elif _RE_RUE.search(sans_accents(segment)) and re.search(r"(?<![\w\-/])\d{5}(?!\d)", segment):
                # « 67 boulevard du Général Leclerc, Clichy, 92110, France »
                adresse = _depuis_la_rue(segment)
            else:
                continue

            score = -i * 0.05
            if i < 6:
                score += 1.5
            autour = " ".join(normalisees[max(0, i - 4):i + 1])
            if (cle and cle in autour) or re.search(r"siege|siret|rcs", autour):
                score += 2
            # Mots « client », « livraison »... dans la même colonne, juste au-dessus.
            meme_colonne = " ".join(
                sans_accents(segments[j][rang]) for j in range(max(0, i - 3), i + 1) if rang < len(segments[j]))
            if _MOTS_CLIENT.search(meme_colonne):
                score -= 3
            if "," not in adresse:
                score -= 1  # code postal seul, sans rue
            if score > meilleur_score:
                meilleure, meilleur_score = adresse, score
    return re.sub(r"\s+", " ", meilleure)


_FORMES = re.compile(r"\b(?:sas|sarl|sasu|eurl|s\.a\.s\.?|s\.a\.r\.l\.?|s\.a\.|sa|snc|gmbh|ltd|limited|inc|bv|srl)\b", re.I)
_PAS_UN_NOM = re.compile(r"^(?:facture|ticket|recu|invoice|bon de|duplicata|page|date|commande|client|"
                         r"merci|bienvenue|original|copie)\b")


def _nom_inconnu(lignes: list[str]) -> str:
    """Nom du vendeur quand ce n'est pas un grand magasin : raison sociale, sinon première ligne."""
    haut = [s for l in lignes[:15] for s in _segments(l)[:1]]
    for segment in haut:
        m = _FORMES.search(segment)
        if m and len(segment) < 80:
            nom = re.split(r"\bau capital\b|,|\s-\s", segment, flags=re.I)[0].strip()
            if len(nom) >= 3:
                return _joli(nom)
    for segment in haut:
        n = sans_accents(segment)
        if (len(re.findall(r"[a-z]", n)) >= 3 and not _PAS_UN_NOM.search(n) and not trouver_dates(segment)
                and not _montants(segment) and not _RE_CP.search(segment) and len(segment) <= 50):
            return _joli(segment)
    return ""


def _joli(nom: str) -> str:
    nom = nom.strip(" -:;|.*_")
    return nom.title() if nom.isupper() and len(nom) > 4 else nom


_MOTS_DISTANCE = re.compile(r"livraison|expedi|colis|suivi|commande n|commande passee|transporteur|"
                            r"adresse de facturation|order")
_MOTS_CAISSE = re.compile(r"ticket de caisse|caisse n|caissier|hote de caisse|hotesse|a bientot dans|"
                          r"rendu monnaie|especes")


# --- Assemblage ---------------------------------------------------------------------------

def extraire(texte: str, aujourd_hui: date | None = None) -> Extraction:
    """Lit tous les champs d'une facture. Les champs non trouvés restent vides."""
    aujourd_hui = aujourd_hui or date.today()
    propre = normaliser(texte)
    lignes = [l for l in propre.splitlines() if l.strip()]
    normalise = sans_accents(propre)
    resultat = Extraction(texte=propre)
    if not lignes:
        return resultat

    connu = magasins_connus.reconnaitre(normalise)
    if connu:
        resultat.magasin, resultat.magasin_connu = connu.nom, True
    else:
        resultat.magasin = _nom_inconnu(lignes)

    resultat.date = _date(lignes, aujourd_hui)
    resultat.numero_facture = _numero(propre, _RE_FACTURE)
    resultat.numero_commande = _numero(propre, _RE_COMMANDE)
    resultat.total = _total(lignes)
    resultat.tva = _tva(lignes, resultat.total)
    resultat.lignes = _articles(lignes, resultat.total)
    resultat.moyen_paiement = _paiement(lignes)
    resultat.carte = _carte(lignes)
    if resultat.carte and not resultat.moyen_paiement:
        resultat.moyen_paiement = "Carte bancaire"
    resultat.numero_suivi = detecter_dans_texte(propre)
    resultat.telephone = _telephone(lignes)
    resultat.email = _email(propre, resultat.magasin)
    resultat.site = _site(propre, resultat.email, connu)
    resultat.adresse = _adresse(lignes, resultat.magasin)

    if _MOTS_CAISSE.search(normalise):
        resultat.en_ligne = False
    elif connu and connu.en_ligne:
        resultat.en_ligne = True
    else:
        # Un numéro de commande ou de suivi indique presque toujours un achat à distance.
        resultat.en_ligne = bool(_MOTS_DISTANCE.search(normalise) or resultat.numero_suivi
                                 or resultat.numero_commande)
    return resultat


def frais_de_port(texte: str) -> float | None:
    """Frais de livraison lus sur la facture (sert à expliquer l'écart entre les lignes et le total)."""
    for ligne in normaliser(texte).splitlines():
        if _MOTS_PORT.search(sans_accents(ligne)):
            valeurs = [m.valeur for m in _montants(ligne) if not m.pourcent and m.valeur > 0]
            if valeurs:
                return valeurs[-1]
    return None
