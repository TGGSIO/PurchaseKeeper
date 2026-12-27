"""Résumés de commande des marketplaces (AliExpress, Temu…) : capture d'écran ou PDF, sans vraie facture.

Ce n'est pas une facture TVA mais un JUSTIFICATIF D'ACHAT. Une commande est souvent répartie sur plusieurs
captures (le résumé des montants sur l'une, le numéro de commande, le paiement et l'article sur une autre) :
elles sont regroupées grâce au numéro de commande, et leurs informations fusionnées.

Ici, des règles sur le texte reconnu (OCR) ; l'IA locale lit en plus les images (ia/resume_commande.py), et le
code vérifie ses valeurs. Le résultat devient un `Document` de nature « justificatif », enregistré comme une
facture : un achat par article, rabais réparti, total contrôlé (articles + port − rabais = total payé).

Montants mal lus (version 1.9.1) : quand sous-total − rabais + port ≠ total, `reconcilier` essaie dans l'ordre
les relectures (zone des montants agrandie par l'OCR, puis lecture de l'image par l'IA), puis les chiffres que
l'OCR confond souvent (1/7, 3/8, 5/6, 0/8), puis le rabais déduit du sous-total et du total payé quand ceux-ci
sont confirmés par le prix de l'article. Une valeur corrigée ainsi est « à confirmer » ; rien n'est inventé
quand plusieurs corrections sont possibles.
Fonctions pures : rien n'est lu sur le disque ni écrit dans la base.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from itertools import combinations, product

from ..outils import euro, sans_accents, trouver_dates
from .decoupage import Article, Document
from .extraction import Extraction, _montants, _paiement, normaliser
from ..langues import minuscules, tr

LIBELLE = tr("Justificatif d'achat (pas une facture TVA)")
SITES = {"AliExpress": "fr.aliexpress.com", "Temu": "www.temu.com", "Shein": "fr.shein.com", "Wish": "www.wish.com",
         "Joom": "www.joom.com"}

_MARQUEURS = re.compile(r"r[ée]sum[ée] de (?:la )?commande|d[ée]tails? de (?:la )?commande|informations? (?:de|sur) "
                        r"(?:la )?commande|commande pass[ée]e le|n[°o] de commande|order summary|order details|"
                        r"total pay[ée]|sous-total|id de (?:la )?commande|temps de (?:la )?commande")
_RE_NUMERO = [re.compile(m, re.I) for m in (
    r"(?:n[°o]|num[ée]ro|id)\s*(?:de\s*)?(?:la\s*)?commande\s*[:#]?\s*(\d{12,20})",
    r"commande\s*(?:n[°o]|#|id)?\s*[:#]?\s*(\d{12,20})",
    r"order\s*(?:id|number|no\.?|#)\s*[:#]?\s*(\d{12,20})",
    r"(?<!\d)(\d{15,17})(?!\d)",
)]
_RE_PRIX_QTE = re.compile(r"^(?P<avant>.*?)(?:€\s*)?(?P<prix>\d{1,5}(?:[ .]\d{3})*[,.]\d{2})\s*€?\s*[xX×]\s*"
                          r"(?P<qte>\d{1,3})\s*$")
_RE_QTE_PRIX = re.compile(r"^(?P<avant>.*?)[xX×]\s*(?P<qte>\d{1,3})\s+(?:€\s*)?(?P<prix>\d{1,5}(?:[ .]\d{3})*[,.]\d{2})"
                          r"\s*€?\s*$")
_RE_VARIANTE = re.compile(r"^\W*(?:couleur|taille|coloris|modele|style|quantite|specification|type|version|"
                          r"option|color|size)\s*:", re.I)
_RE_VENDEUR = [re.compile(m, re.I) for m in (
    r"^\W*(?:vendeur|boutique|magasin|store|vendu par|sold by)\s*:\s*(?P<nom>.{3,60}?)\s*[>›]?\s*$",
    r"^\W*(?P<nom>.{3,60}?)\s*[>›]\s*$",
    r"^\W*(?P<nom>(?:boutique|magasin)\s.{3,55}|.{3,55}\s(?:store|shop|official store|boutique))\s*$",
)]
_HORS_ARTICLE = re.compile(r"sous-total|total|rabais|remise|reduction|coupon|code promo|economi|frais|livraison|"
                           r"expedition|paiement|pay[ée]|commande|taxe|tva")
_RE_LIVRAISON = re.compile(r"livr[ée]e? (?:le|sur)|date de livraison|colis livr|re[çc]ue? (?:le|sur)|delivered|"
                           r"livraison (?:effectuee|confirmee)")
# « Temps de commande : 6 janv. 2026 » et « Payé sur 6 janv. 2026 » : libellés des captures AliExpress.
_RE_DATE_COMMANDE = re.compile(r"commande pass[ée]e le|date de (?:la )?commande|command[ée]e? le|order date|"
                               r"passee le|date de paiement|pay[ée]e? (?:le|sur)|temps de (?:la )?commande|"
                               r"heure de (?:la )?commande|commande effectuee|order (?:time|placed)")
# Titres de rubrique à ne jamais prendre pour le nom d'un article.
_RE_TITRE = re.compile(r"^\W*(?:d[ée]tails? (?:de l'|des |du )?(?:articles?|produits?|commande)|articles?|produits?|"
                       r"item details?|items?)\s*:?\s*$")


@dataclass
class ArticleResume:
    nom: str
    quantite: int = 1
    prix_unitaire: float | None = None
    illisible: bool = False

    @property
    def prix(self) -> float | None:
        return None if self.prix_unitaire is None else round(self.prix_unitaire * self.quantite, 2)


@dataclass
class Resume:
    marketplace: str = ""
    numero: str = ""
    date_commande: date | None = None
    date_livraison: date | None = None
    vendeur: str = ""
    articles: list[ArticleResume] = field(default_factory=list)
    sous_total: float | None = None
    rabais: float | None = None
    port: float | None = None
    total: float | None = None
    paiement: str = ""
    texte: str = ""

    @property
    def coherent(self) -> bool:
        if self.total is None or not self.articles or any(a.prix is None for a in self.articles):
            return False
        somme = sum(a.prix for a in self.articles)
        return abs(somme + (self.port or 0) - (self.rabais or 0) - self.total) <= 0.05

    def manques(self) -> list[str]:
        noms = {"numero": tr("numéro de commande"), "date_commande": tr("date de commande"), "vendeur": "vendeur",
                "articles": "article(s)", "total": tr("total payé")}
        return [texte for cle, texte in noms.items() if not getattr(self, cle)]


def est_resume(texte: str) -> bool:
    """Résumé de commande de marketplace (et pas une facture) : mots d'un récapitulatif de commande, aucun
    numéro de facture, aucune mention « facture »."""
    n = sans_accents(texte or "")
    if re.search(r"\bfacture\b|\binvoice\b|\bavoir\b", n):
        return False
    marques = len(set(m.group(0) for m in _MARQUEURS.finditer(n)))
    return marques >= 2 or (marques >= 1 and bool(re.search(r"aliexpress|temu|shein|\bwish\b|\bjoom\b", n)))


def marketplace(texte: str, numero: str = "") -> str:
    """AliExpress, Temu… : nommée sur la capture, ou reconnue au format du numéro de commande."""
    n = sans_accents(texte or "")
    nom = next((nom for nom in SITES if sans_accents(nom) in n), "")
    if not nom and re.fullmatch(r"(?:30|80|81|82|83|84)\d{13,15}", numero or ""):
        nom = "AliExpress"                                # format des numéros de commande AliExpress
    return nom


def _valeur_apres(lignes: list[str], motif: re.Pattern) -> float | None:
    """Montant (en positif) de la première ligne où apparaît le mot-clé ; « Gratuit » vaut 0."""
    for i, ligne in enumerate(lignes):
        n = sans_accents(ligne)
        if not motif.search(n):
            continue
        valeurs = [abs(m.valeur) for m in _montants(ligne) if not m.pourcent]
        if not valeurs and re.search(r"gratuit|offert|free", n):
            return 0.0
        if not valeurs and i + 1 < len(lignes) and not re.search(r"[a-z]{4,}", sans_accents(lignes[i + 1])):
            valeurs = [abs(m.valeur) for m in _montants(lignes[i + 1]) if not m.pourcent]
        if valeurs:
            return round(valeurs[-1], 2)
    return None


def _date(lignes: list[str], motif: re.Pattern, aujourd_hui: date) -> date | None:
    for i, ligne in enumerate(lignes):
        if motif.search(sans_accents(ligne)):
            dates = [d for _, d in trouver_dates(ligne) if d <= aujourd_hui + timedelta(days=3)]
            if not dates and i + 1 < len(lignes):
                dates = [d for _, d in trouver_dates(lignes[i + 1])]
            if dates:
                return dates[0]
    return None


def _articles(lignes: list[str]) -> list[ArticleResume]:
    """« Nom de l'article » (une à trois lignes, variantes ignorées) puis « 68,39 € x1 », ou tout sur une ligne."""
    articles = []
    for i, ligne in enumerate(lignes):
        m = _RE_PRIX_QTE.match(ligne.strip()) or _RE_QTE_PRIX.match(ligne.strip())
        if not m:
            continue
        prix = float(re.sub(r"[ .](?=\d{3})", "", m.group("prix")).replace(",", "."))
        nom = m.group("avant").strip(" -:·|")
        # Devant le prix, seulement quelques lettres (bruit de la photo de l'article) : le nom est au-dessus.
        if len(re.findall(r"[A-Za-zÀ-ÿ]", nom)) < 8 or not re.search(r"[A-Za-zÀ-ÿ]{4}", nom):
            morceaux = []
            for j in range(i - 1, max(-1, i - 6), -1):
                dessus = lignes[j].strip()
                n = sans_accents(dessus)
                if _RE_VARIANTE.match(n):
                    continue
                if (not dessus or _montants(dessus) or _HORS_ARTICLE.search(n) or any(v.match(dessus) for v in _RE_VENDEUR)
                        or _MARQUEURS.search(n) or _RE_TITRE.match(n) or len(morceaux) >= 3):
                    break
                morceaux.insert(0, dessus)
            # La 1re ligne est le nom ; les suivantes (variante, en gris) ne sont gardées que si elles sont nettes.
            nom = " ".join(morceaux[:1] + [l for l in morceaux[1:] if ligne_propre(l)])
        # « 37,07€ x2 » est bien un article, même si son nom est illisible : gardé, nom vide (à saisir).
        propre = nettoyer_nom(nom)
        articles.append(ArticleResume(propre[:300], int(m.group("qte")), prix, illisible=not propre))
    return articles


# --- Noms des articles : lettres parasites venues de la photo du produit ---------------------

_PARASITES = re.compile(r"[<>@«»“”‘’;|_~^=*#{}\[\]\\¤§°¨`©®]")


def nettoyer_nom(nom: str) -> str:
    """Retire les morceaux parasites (« _ -<<S », « ÿ@ », lettres isolées, petits mots collés devant le nom) ;
    '' si ce qui reste n'est pas lisible : mieux vaut un champ vide à compléter qu'un nom faux."""
    mots = []
    for mot in re.sub(r"\s+,", ",", nom or "").split():
        mot = mot.strip("'\"")
        if mot in ("-", "–", "/", "+", "&"):                     # ponctuation entre deux mots : gardée
            mots.append(mot)
            continue
        if not re.search(r"[A-Za-zÀ-ÿ0-9]", mot) or _PARASITES.search(mot):
            continue
        if len(mot) == 1 and not re.fullmatch(r"[A-Z0-9&+à]", mot):         # caractère isolé (« Î », « v », « ; »)
            continue
        mots.append(mot)
    debut = 0                                    # « vos VEVOR… », « sos ve re Big Save… » : bruit en tête
    while debut < len(mots) and re.fullmatch(r"[a-zà-ÿ]{1,3},?", mots[debut]):
        debut += 1
    if 0 < debut < len(mots) and re.match(r"[A-ZÀ-Ý0-9]", mots[debut]):
        mots = mots[debut:]
    texte = " ".join(mots).strip(" -,.")
    lisibles = [m for m in mots if len(re.findall(r"[A-Za-zÀ-ÿ]", m)) >= 3]
    return texte if len(lisibles) >= 2 or (lisibles and len(texte) >= 6) else ""


def ligne_propre(ligne: str) -> bool:
    """Variante (ligne grise sous le nom) lue nettement : chaque mot ressemble à un mot ou à une référence."""
    mots = re.sub(r"\s+,", ",", ligne or "").split()
    return bool(mots) and all(re.fullmatch(r"[A-Za-z0-9(][A-Za-z0-9À-ÿ,.+\-/()&%':]*", m)
                              and not (len(m) <= 2 and re.search(r"[À-ÿ]", m)) for m in mots)


def noms_relus(texte: str) -> list[ArticleResume]:
    """Articles relus sans la photo (lecture.relire_capture : « nom », « variante », « 37,07€ x2 »)."""
    return _articles([l for l in (texte or "").splitlines() if l.strip()])


def appliquer_relecture(doc: Document, texte_articles: str) -> None:
    """Noms des articles et vendeur relus sans la photo du produit ni le logo de la boutique : ils remplacent
    ceux de la lecture complète. Le vendeur garde le nom exact écrit sur la capture."""
    if not texte_articles:
        return
    lignes = [l for l in texte_articles.splitlines() if l.strip()]
    remplacer_noms(doc, _articles(lignes))
    vendeur = _vendeur(lignes)
    if vendeur:
        marketplace_ = re.search(r"\(([^()]+)\)$", doc.extraction.magasin or "")
        suffixe = marketplace_.group(1) if marketplace_ and marketplace_.group(1) in SITES else (
            next((m for m, site in SITES.items() if site == doc.extraction.site), ""))
        doc.extraction.magasin = f"{vendeur} ({suffixe})" if suffixe else vendeur
        doc.extraction.magasin_connu = True


def remplacer_noms(doc: Document, relus: list[ArticleResume]) -> None:
    """Les noms relus sans la photo remplacent ceux de la lecture complète (même quantité, même prix, ou un seul
    article de part et d'autre). Un nom relu illisible ne remplace rien."""
    for i, a in enumerate(doc.articles):
        relu = next((r for r in relus if r.quantite == a.quantite and r.prix is not None and a.prix is not None
                     and abs(r.prix - a.prix) < 0.005), None)
        if relu is None and len(relus) == len(doc.articles) == 1:
            relu = relus[0]
        if relu is not None and relu.nom:
            a.nom, a.illisible = relu.nom, False


def _vendeur(lignes: list[str]) -> str:
    for motif in _RE_VENDEUR:
        for ligne in lignes:
            m = motif.match(ligne.strip())
            if not m:
                continue
            nom = m.group("nom").strip(" -:·|")
            n = sans_accents(nom)
            if (len(re.findall(r"[a-z]", n)) >= 3 and not _HORS_ARTICLE.search(n) and not _MARQUEURS.search(n)
                    and not re.search(r"aliexpress|temu|shein|voir|details|suivi|aide|contacter", n)
                    and not _montants(nom)):
                return nom
    return ""


def lire(texte: str, aujourd_hui: date | None = None) -> Resume:
    """Lit un résumé de commande (une capture, ou plusieurs séparées par « \\f »)."""
    aujourd_hui = aujourd_hui or date.today()
    propre = normaliser(texte or "")
    lignes = [l for l in propre.splitlines() if l.strip()]
    n = sans_accents(propre)
    r = Resume(texte=texte or "")
    r.numero = next((m.group(1) for motif in _RE_NUMERO for m in [motif.search(propre)] if m), "")
    r.marketplace = marketplace(propre, r.numero)
    r.date_commande = _date(lignes, _RE_DATE_COMMANDE, aujourd_hui)
    r.date_livraison = _date(lignes, _RE_LIVRAISON, aujourd_hui)
    if r.date_commande is None:                         # libellé inconnu : la première date passée hors livraison
        r.date_commande = next((d for l in lignes if not re.search(r"livr|deliver|expedi|recu", sans_accents(l))
                                for _, d in trouver_dates(l) if d <= aujourd_hui + timedelta(days=3)), None)
    r.vendeur = _vendeur(lignes)
    r.articles = _articles(lignes)
    if not r.articles:                                  # résumé présenté en tableau (« Article  Quantité  Prix »)
        from .extraction import _articles as articles_tableau
        r.articles = [ArticleResume(l.nom, l.quantite, round(l.prix / max(1, l.quantite), 2) if l.prix else None)
                      for l in articles_tableau(lignes, None)]
    r.sous_total = _valeur_apres(lignes, re.compile(r"sous-total|subtotal|prix des articles"))
    r.rabais = _somme_rabais(lignes)
    r.port = _valeur_apres(lignes, re.compile(r"frais d'expedition|frais de livraison|expedition|livraison :|shipping"))
    if r.port is None:                                  # « Livraison   1,99 € » (sans deux-points)
        from .extraction import frais_de_port
        r.port = frais_de_port(propre)
    r.total = _valeur_apres(lignes, re.compile(r"total pay[ée]|montant pay[ée]|^\W*total\b(?!.*sous)"))
    r.paiement = _paiement(lignes)
    return r


def _somme_rabais(lignes: list[str]) -> float | None:
    motif = re.compile(r"rabais|remise|reduction|coupon|code promo|economi|promotion|discount")
    total = 0.0
    for ligne in lignes:
        n = sans_accents(ligne)
        if motif.search(n) and not re.search(r"sous-total|total pay", n):
            valeurs = [abs(m.valeur) for m in _montants(ligne) if not m.pourcent and m.valeur]
            if valeurs:
                total += valeurs[-1]
    return round(total, 2) if total else None


# --- Plusieurs captures d'une même commande ------------------------------------------------

def fusionner(resumes: list[Resume]) -> Resume:
    """Une commande vue sur plusieurs captures : chaque information est prise là où elle se trouve. Les
    articles vus sur plusieurs captures ne sont comptés qu'une fois."""
    final = Resume(texte="\f".join(r.texte for r in resumes))
    for r in resumes:
        for champ in ("marketplace", "numero", "date_commande", "date_livraison", "vendeur", "sous_total", "rabais",
                      "port", "total", "paiement"):
            if getattr(final, champ) in (None, "") and getattr(r, champ) not in (None, ""):
                setattr(final, champ, getattr(r, champ))
        for a in r.articles:
            if not any(_meme_article(a, b) for b in final.articles):
                final.articles.append(a)
    return final


def _meme_article(a: ArticleResume, b: ArticleResume) -> bool:
    mots_a = set(re.findall(r"[a-z0-9]{3,}", sans_accents(a.nom)))
    mots_b = set(re.findall(r"[a-z0-9]{3,}", sans_accents(b.nom)))
    communs = len(mots_a & mots_b) / max(1, min(len(mots_a), len(mots_b)))
    return a.prix_unitaire == b.prix_unitaire and a.quantite == b.quantite and communs >= 0.5


def regrouper(resumes: list[Resume]) -> list[list[int]]:
    """Indices des captures regroupées par commande. Une capture sans numéro rejoint la seule commande du lot
    (s'il n'y en a qu'une) ; sinon elle reste seule."""
    groupes: dict[str, list[int]] = {}
    sans_numero = []
    for i, r in enumerate(resumes):
        if r.numero:
            groupes.setdefault(r.numero, []).append(i)
        else:
            sans_numero.append(i)
    if sans_numero and len(groupes) == 1:
        next(iter(groupes.values())).extend(sans_numero)
        sans_numero = []
    return [sorted(g) for g in groupes.values()] + [[i] for i in sans_numero]


# --- Vers un document à enregistrer --------------------------------------------------------

def nom_magasin(r: Resume) -> str:
    """Le vendeur tiers, avec la marketplace entre parenthèses (« Boutique Lutin blocs jouets (AliExpress) »)."""
    if r.vendeur and r.marketplace:
        return f"{r.vendeur} ({r.marketplace})"
    return r.vendeur or r.marketplace


def vers_document(r: Resume) -> Document:
    e = Extraction(magasin=nom_magasin(r), magasin_connu=bool(r.vendeur), site=SITES.get(r.marketplace, ""),
                   date=r.date_commande, numero_commande=r.numero, total=r.total, moyen_paiement=r.paiement,
                   en_ligne=True, texte=r.texte)
    pages = list(range(1, r.texte.count("\f") + 2))
    doc = Document("justificatif", pages, r.texte, e, port=r.port, remise=r.rabais, date_commande=r.date_commande,
                   date_livraison=r.date_livraison, sous_total=r.sous_total)
    for a in r.articles:
        doc.articles.append(Article(a.nom, a.quantite, a.prix, illisible=a.illisible))
    dater(doc)
    return doc


def dater(doc: Document) -> None:
    """Réception = date de livraison écrite ; sinon date de commande, « à confirmer » (délais de 14 jours et de
    garantie comptés à partir d'elle jusqu'à ce que la vraie date soit saisie)."""
    achat = doc.date_commande or doc.extraction.date
    reception = doc.date_livraison or achat
    for a in doc.articles:
        a.date_achat = achat.isoformat() if achat else None
        a.date_reception = reception.isoformat() if reception else None
        a.reception_a_confirmer = doc.date_livraison is None


# --- Montants mal lus : relectures, chiffres confondus, rabais déduit ------------------------

CHAMPS = ("sous_total", "rabais", "port", "total", "article")
NOMS_CHAMPS = {"sous_total": tr("Sous-total"), "rabais": tr("Rabais"), "port": tr("Frais de port"), "total": tr("Total payé"),
               "article": tr("Prix de l'article")}
ORIGINES = {"zoom": tr("relecture agrandie de la capture"), "ia": tr("lecture de l'image par l'IA"),
            "chiffres": tr("chiffre souvent confondu à la lecture : 1/7, 3/8, 5/6, 0/8, 0/9 ou 0/2"),
            "port": tr("port de quelques centimes, souvent affiché sans être compté dans le total payé"),
            "deduit": tr("déduit du sous-total et du total payé")}
# 0/9 et 0/2 en plus : vus sur de vraies captures AliExpress (« 68,39 € » lu « 68,30 € », port « 0,02 € »).
_CONFUSIONS = {"1": "7", "7": "1", "3": "8", "8": "30", "5": "6", "6": "5", "0": "892", "9": "0", "2": "0"}
PORT_SUSPECT = 0.10        # un port de quelques centimes est suspect : il est relu et essayé à 0,00 € en premier


def variantes(valeur: float) -> set[float]:
    """Montants obtenus en changeant UN chiffre que l'OCR confond souvent (2,11 → 2,71, 2,17, 7,11…)."""
    texte = f"{abs(valeur):.2f}"
    resultats = set()
    for i, chiffre in enumerate(texte):
        for autre in _CONFUSIONS.get(chiffre, ""):
            resultats.add(round(float(texte[:i] + autre + texte[i + 1:]), 2))
    resultats.discard(round(abs(valeur), 2))
    return resultats


def montants(r: Resume | None) -> dict:
    """Montants d'une lecture (règles, relecture agrandie, IA), pour `reconcilier`."""
    if r is None:
        return {}
    prix = [a.prix for a in r.articles]
    article = round(sum(prix), 2) if prix and None not in prix else None
    return {"sous_total": r.sous_total, "rabais": r.rabais, "port": r.port, "total": r.total, "article": article}


def _valeurs(doc: Document) -> dict:
    prix = [a.prix for a in doc.articles]
    return {"sous_total": doc.sous_total, "rabais": doc.remise, "port": doc.port, "total": doc.total,
            "article": round(sum(prix), 2) if prix and None not in prix else None}


def _juste(v: dict) -> bool:
    """Sous-total (ou prix des articles) − rabais + port = total AU CENTIME, et sous-total = prix des articles
    (deux lectures du même nombre)."""
    base = v["sous_total"] if v["sous_total"] is not None else v["article"]
    if base is None or v["total"] is None:
        return False
    if v["sous_total"] is not None and v["article"] is not None and abs(v["sous_total"] - v["article"]) > 0.005:
        return False
    return abs(base - (v["rabais"] or 0) + (v["port"] or 0) - v["total"]) <= 0.005


def _ancres(v: dict) -> set[str]:
    """Montants sûrs, jamais corrigés : sous-total et total payé quand le sous-total est égal au prix de
    l'article (deux lectures indépendantes qui se confirment)."""
    if v["sous_total"] is not None and v["article"] is not None and abs(v["sous_total"] - v["article"]) <= 0.005:
        return {"sous_total", "article", "total"}
    return set()


def _par_relecture(v: dict, autre: dict, ancres: set[str]) -> dict | None:
    """Le moins possible de montants repris d'une relecture pour que le compte tombe juste."""
    ecarts = {c: autre[c] for c in CHAMPS if c not in ancres and autre.get(c) is not None
              and (v[c] is None or abs(autre[c] - v[c]) > 0.005)}
    for k in range(1, len(ecarts) + 1):
        justes = [dict(choix) for choix in combinations(ecarts.items(), k) if _juste({**v, **dict(choix)})]
        if justes:
            return justes[0]
    return None


def _candidats(v: dict, champ: str) -> list[tuple[float, str]]:
    """Valeurs à essayer pour un montant : port de quelques centimes à 0,00 € d'abord, puis chiffres confondus."""
    valeurs = [(x, "chiffres") for x in sorted(variantes(v[champ]))]
    if champ == "port" and 0 < (v["port"] or 0) < PORT_SUSPECT:
        valeurs = [(0.0, "port")] + [(x, o) for x, o in valeurs if x != 0.0]
    return valeurs


def _par_confusions(v: dict, ancres: set[str], article_modifiable: bool) -> tuple[list[dict], str]:
    """Toutes les façons de tomber juste en changeant un montant (sinon deux) : ([solution], comment) quand il n'y
    en a qu'UNE, (plusieurs solutions, "") quand on ne peut pas choisir, ([], "") quand il n'y en a aucune."""
    champs = [c for c in CHAMPS if v[c] is not None and c not in ancres and (c != "article" or article_modifiable)]
    for k in (1, 2):
        solutions, origines = [], []
        for choix in combinations(champs, k):
            for valeurs in product(*(_candidats(v, c) for c in choix)):
                essai = {c: x for c, (x, _) in zip(choix, valeurs)}
                if _juste({**v, **essai}) and essai not in solutions:
                    solutions.append(essai)
                    origines.append("port" if any(o == "port" for _, o in valeurs) else "chiffres")
        if solutions:
            return solutions, origines[0] if len(solutions) == 1 else ""
    return [], ""


def reconcilier(doc: Document, relectures: list[tuple[dict, str]] | None = None) -> dict:
    """Corrige les montants d'un justificatif dont le compte ne tombe pas juste : relectures dans l'ordre
    (« zoom » puis « ia »), chiffres confondus (port de quelques centimes en premier), puis rabais déduit du
    sous-total et du total payé quand ils sont confirmés par le prix de l'article. Une correction n'est faite que
    si elle est la SEULE possible ; elle est notée dans `doc.corrections` (« à confirmer ») et renvoyée. Quand
    plusieurs corrections sont possibles, rien n'est changé : elles sont gardées dans `doc.possibles`."""
    v = _valeurs(doc)
    if doc.nature != "justificatif" or doc.coherent:
        return {}
    ancres = _ancres(v)
    trouve, origine = None, ""
    for autre, cle in relectures or []:
        trouve = _par_relecture(v, autre, ancres) if autre else None
        if trouve:
            origine = cle
            break
    if trouve is None:
        solutions, origine = _par_confusions(v, ancres, len(doc.articles) == 1)
        if len(solutions) > 1:
            doc.possibles = solutions
            return {}
        trouve = solutions[0] if solutions else None
    if trouve is None and ancres and v["total"] is not None:
        rabais = round(v["sous_total"] + (v["port"] or 0) - v["total"], 2)
        if 0 < rabais < v["sous_total"]:
            trouve, origine = {"rabais": rabais}, "deduit"
    if not trouve:
        return {}
    faites = {}
    for champ, valeur in trouve.items():
        faites[champ] = (v[champ], valeur, origine)
        if champ == "rabais":
            doc.remise = valeur or None
        elif champ == "port":
            doc.port = valeur
        elif champ == "total":
            doc.extraction.total = valeur
        elif champ == "sous_total":
            doc.sous_total = valeur
        else:                                        # un seul article : son prix (quantité gardée)
            doc.articles[0].prix = valeur
    doc.corrections.update(faites)
    doc.possibles = []
    return faites


def note_possibles(possibles: list[dict]) -> str:
    """« Plusieurs corrections possibles : port 0,00 € ou rabais 12,34 € »."""
    textes = [tr(" et ").join(f"{minuscules(NOMS_CHAMPS.get(c, c))} {euro(x)}" for c, x in s.items()) for s in possibles[:4]]
    return tr("Plusieurs corrections possibles (") + tr(" ou ").join(textes) + tr(") : choisissez la bonne en modifiant le montant")


def note_corrections(corrections: dict) -> str:
    morceaux = []
    for champ, (lu, retenu, origine) in corrections.items():
        avant = tr("lu {0}", euro(lu)) if lu is not None else tr("non lu")
        morceaux.append(tr("{0} corrigé automatiquement : {1}, retenu {2} ({3})", NOMS_CHAMPS.get(champ, champ),
                           avant, euro(retenu), ORIGINES.get(origine, origine)))
    return " ; ".join(morceaux) + (tr(" — à confirmer") if morceaux else "")
