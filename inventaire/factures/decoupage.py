"""Découpage d'un fichier de facture : combien de factures (et d'avoirs) il contient, et quels articles.

Un même PDF peut contenir plusieurs factures (commande Amazon livrée en plusieurs envois, facture + avoir) ;
une facture peut s'étendre sur plusieurs pages, et une page peut porter plusieurs factures. Ce sont des
règles, pas de l'IA :

1. Les pages sont retrouvées grâce au séparateur posé par la lecture (lecture.SEPARATEUR_PAGES).
2. Un nouveau document commence à chaque NOUVEAU numéro de facture ou d'avoir. Le même numéro repris en
   haut de la page suivante (« Facture n° X, suite ») continue le document en cours. La coupure remonte
   jusqu'au début de la page, ou juste après la fin du document précédent sur la même page (ligne « Total »,
   « Mode de paiement »...), pour que le nom du magasin reste avec sa facture.
3. Chaque document est lu par l'extraction habituelle (extraction.py). On y ajoute : nature (facture ou
   avoir), frais de port, remise, date de commande et date de livraison, prix unitaire de chaque article.
4. Ce qui manque à un document mais figure dans un autre du même fichier (magasin, numéro de commande unique)
   est repris de celui-ci.
5. Contrôle : somme des articles + port − remise = total du document, à quelques centimes près.

Fonctions pures : rien n'est lu sur le disque ni écrit dans la base.
"""

from __future__ import annotations

import difflib
import hashlib
import re
from dataclasses import dataclass, field
from datetime import date, timedelta

from ..outils import euro, pluriel, sans_accents, trouver_dates
from .extraction import (_RE_COMMANDE, _RE_FACTURE, _NUM, Extraction, _montants, _numero, extraire, frais_de_port,
                         normaliser)
from ..langues import tr

SEPARATEUR = "\f"
# Version 1.9.2 : le total doit tomber juste AU CENTIME (aucun ✓ pour 1 ou 2 centimes d'écart). Seul l'arrondi de
# répartition du port et de la remise entre les articles est toléré (la dernière ligne absorbe les centimes).
TOLERANCE = 0.005

_RE_AVOIR = [re.compile(motif, re.I) for motif in (
    rf"(?:facture d'avoir|avoir|note de cr[ée]dit|credit note)\s*(?:n\s?[°ºo*']\.?|no\.?|num[ée]ro|number|#)\s*"
    rf"[:#]?\s*{_NUM}",
    rf"^\W*(?:facture d'avoir|avoir|note de cr[ée]dit|credit note)\s*[:#]?\s*{_NUM}",
)]
_MOTS_AVOIR = re.compile(r"\b(?:facture d'avoir|avoir n|avoir\s*:|note de credit|credit note|^\W*avoir\b)")
_FIN_DOCUMENT = re.compile(r"^\W*(?:total|net a payer|montant (?:total|paye|rembourse|de l'avoir)|mode de paiement|"
                           r"moyen de paiement|paiement|reglement|paye |merci|page \d)")
_MOTS_REMISE = re.compile(r"\b(?:remise|reduction|rabais|code promo|promotion|bon de reduction|coupon|discount)\b")
_DATE_COMMANDE = re.compile(r"date de (?:la )?commande|commande(?: passee)? le|command[ée]e? le|commande du|order date|"
                            r"date d'achat")
_DATE_LIVRAISON = re.compile(r"date de (?:la )?livraison|livr[ée]e? le|livraison le|delivered|date d'expedition|"
                             r"expedi[ée]e? le|date de l'envoi|envoye le")


@dataclass
class Article:
    nom: str
    quantite: int = 1
    prix: float | None = None                 # prix total de la ligne, tel qu'écrit sur la facture
    date_achat: str | None = None              # AAAA-MM-JJ
    date_reception: str | None = None
    reception_a_confirmer: bool = False
    categorie_id: int | None = None
    illisible: bool = False                    # nom illisible sur la capture : laissé vide, à saisir (en orange)
    categorie_suggeree: str = ""               # catégorie proposée (règles ou IA locale), à valider

    @property
    def prix_unitaire(self) -> float | None:
        return None if self.prix is None else round(self.prix / max(1, self.quantite), 2)


@dataclass
class Document:
    """Une facture ou un avoir trouvé dans le fichier."""
    nature: str                                # « facture », « avoir » ou « justificatif » (résumé de commande)
    pages: list[int]                           # numéros de page (à partir de 1)
    texte: str
    extraction: Extraction
    articles: list[Article] = field(default_factory=list)
    port: float | None = None
    remise: float | None = None
    date_commande: date | None = None
    date_livraison: date | None = None
    origine: str = "règles"                    # « règles » ou « IA » (corrigé par l'IA locale)
    sous_total: float | None = None            # résumé de commande : « Sous-total » écrit (prix des articles)
    # Montants mal lus puis corrigés automatiquement, « à confirmer » : {champ: (lu, corrigé, comment)}
    corrections: dict = field(default_factory=dict)
    possibles: list = field(default_factory=list)   # plusieurs corrections possibles : aucune n'est appliquée
    relectures: list = field(default_factory=list)  # textes relus en plus grand (contrôle des chiffres)
    confirmations: dict = field(default_factory=dict)   # montant → comment il a été retrouvé (« relecture agrandie »)

    def note_corrections(self) -> str:
        """« Rabais corrigé automatiquement : lu 2,11 €, retenu 2,71 € (chiffres souvent confondus) — à confirmer »."""
        from .resume_commande import note_corrections
        return note_corrections(self.corrections)

    @property
    def numero(self) -> str:
        return self.extraction.numero_facture

    @property
    def total(self) -> float | None:
        return self.extraction.total

    @property
    def somme(self) -> float:
        return round(sum(a.prix or 0 for a in self.articles), 2)

    @property
    def attendu(self) -> float:
        """Ce que les lignes donnent : articles + port − remise."""
        return round(self.somme + (self.port or 0) - (self.remise or 0), 2)

    @property
    def ecart(self) -> float | None:
        return None if self.total is None else round(self.total - self.attendu, 2)

    @property
    def coherent(self) -> bool:
        return (bool(self.articles) and self.total is not None and all(a.prix is not None for a in self.articles)
                and abs(self.ecart) <= TOLERANCE)

    def libelle(self) -> str:
        pages = tr("page {0}", self.pages[0]) if len(self.pages) == 1 else tr("pages {0} à {1}", self.pages[0],
                                                                        self.pages[-1])
        if self.nature == "justificatif":
            pages = tr("capture") if len(self.pages) == 1 else tr("{0} captures", len(self.pages))
            return (tr("Justificatif d'achat (pas une facture TVA) · commande {0} · {1}",
                       self.extraction.numero_commande or tr('(sans numéro)'), pages))
        nom = tr("Avoir") if self.nature == "avoir" else tr("Facture")
        return f"{nom} {self.numero or tr('(sans numéro)')} · {pages}"

    def explication_total(self) -> str:
        """« 3 articles 120,00 € + port 4,99 € − remise 10,00 € = 114,99 € » et le verdict."""
        justificatif = self.nature == "justificatif"
        texte = f"{pluriel(len(self.articles), 'article')} {euro(self.somme)}"
        if len(self.articles) == 1 and self.articles[0].quantite > 1 and self.articles[0].prix is not None:
            a = self.articles[0]                       # « (2 × 37,07 €) » : quantité × prix unitaire vérifiable
            texte += f" ({a.quantite} × {euro(a.prix_unitaire)})"
        if self.port:
            texte += tr(" + port {0}", euro(self.port))
        if self.remise:
            texte += f" − {tr('rabais') if justificatif else tr('remise')} {euro(self.remise)}"
        texte += f" = {euro(self.attendu)}"
        quoi = tr("total payé") if justificatif else tr("total de la facture")
        if self.total is None:
            return texte + tr(" ; {0} introuvable", quoi)
        if self.coherent:                              # mêmes valeurs que les champs affichés, au centime près
            return texte + f" = {quoi} {euro(self.total)} ✓"
        return texte + tr(", mais le {0} est {1} (écart {2})", quoi, euro(self.total), euro(self.ecart))


@dataclass
class Analyse:
    documents: list[Document] = field(default_factory=list)
    texte: str = ""

    @property
    def factures(self) -> list[Document]:
        """Documents qui créent des achats : factures et justificatifs d'achat (pas les avoirs)."""
        return [d for d in self.documents if d.nature != "avoir"]

    @property
    def avoirs(self) -> list[Document]:
        return [d for d in self.documents if d.nature == "avoir"]

    @property
    def nombre_articles(self) -> int:
        return sum(len(d.articles) for d in self.factures)

    @property
    def multiple(self) -> bool:
        """Plus d'une facture, ou un avoir : l'écran de découpage remplace l'écran de vérification simple."""
        return len(self.documents) > 1 or bool(self.avoirs) or any(d.nature == "justificatif" for d in self.documents)

    def commandes(self) -> dict[str, list[Document]]:
        """Documents regroupés par numéro de commande (ceux sans numéro forment chacun leur groupe)."""
        groupes: dict[str, list[Document]] = {}
        for i, d in enumerate(self.documents):
            groupes.setdefault(d.extraction.numero_commande or f"#{i}", []).append(d)
        return groupes

    def resume(self) -> str:
        justificatifs = sum(1 for d in self.documents if d.nature == "justificatif")
        morceaux = [pluriel(len(self.factures) - justificatifs, "facture")] if len(self.factures) > justificatifs else []
        if justificatifs:
            morceaux.append(pluriel(justificatifs, "justificatif d'achat", "justificatifs d'achat"))
        if self.avoirs:
            morceaux.append(pluriel(len(self.avoirs), "avoir"))
        morceaux.append(pluriel(self.nombre_articles, "article"))
        commandes = {d.extraction.numero_commande for d in self.documents if d.extraction.numero_commande}
        if commandes:
            morceaux.append(pluriel(len(commandes), "commande"))
        return ", ".join(morceaux)


# --- Pages et lignes ----------------------------------------------------------------------

def _lignes_par_page(texte: str) -> list[tuple[int, str]]:
    """(numéro de page, ligne) de tout le texte, lignes vides retirées."""
    resultat = []
    for numero, page in enumerate((texte or "").split(SEPARATEUR), start=1):
        for ligne in normaliser(page).splitlines():
            if ligne.strip():
                resultat.append((numero, ligne))
    return resultat


def _numero_document(ligne: str) -> tuple[str, str] | None:
    """(nature, numéro) si la ligne porte un numéro de facture ou d'avoir."""
    n = sans_accents(ligne)
    if _MOTS_AVOIR.search(n):
        numero = _numero(ligne, _RE_AVOIR)
        if numero:
            return "avoir", numero
    numero = _numero(ligne, _RE_FACTURE)
    return ("facture", numero) if numero else None


def _debuts(lignes: list[tuple[int, str]]) -> list[int]:
    """Indices des lignes où commence un nouveau document."""
    debuts, numeros_vus = [0], []
    courant = None
    for i, (_, ligne) in enumerate(lignes):
        trouve = _numero_document(ligne)
        if trouve is None:
            continue
        numero = trouve[1].upper()
        if courant is None:
            courant = numero
            numeros_vus.append(numero)
            continue
        if numero == courant or numero in numeros_vus:
            continue                                   # même facture (en-tête répété, rappel du numéro)
        debuts.append(_remonter(lignes, i, debuts[-1]))
        courant = numero
        numeros_vus.append(numero)
    return sorted(set(debuts))


def _remonter(lignes: list[tuple[int, str]], i: int, debut_precedent: int) -> int:
    """Début réel du document dont l'en-tête est à la ligne i : début de sa page, ou juste après la fin du
    document précédent sur la même page."""
    page = lignes[i][0]
    j = i
    while j > debut_precedent + 1 and lignes[j - 1][0] == page:
        if _FIN_DOCUMENT.search(sans_accents(lignes[j - 1][1])):
            return j                                  # juste après la fin du document précédent
        j -= 1
    if lignes[j - 1][0] != page:
        return j                                      # en-tête en haut de page : la coupure est la page
    return i


# --- Montants complémentaires -------------------------------------------------------------

def remise(texte: str) -> float | None:
    """Remises lues sur le document (montant positif), ou None."""
    somme = 0.0
    for ligne in normaliser(texte).splitlines():
        n = sans_accents(ligne)
        if not _MOTS_REMISE.search(n) or re.search(r"\bdont\b|sans remise", n):
            continue
        valeurs = [abs(m.valeur) for m in _montants(ligne) if not m.pourcent and m.valeur != 0]
        if not valeurs:
            continue
        if re.search(r"total (?:des )?remises?|remises? totales?", n):
            return round(valeurs[-1], 2)
        somme += valeurs[-1]
    return round(somme, 2) or None


def _date_apres(lignes: list[str], motif: re.Pattern, aujourd_hui: date) -> date | None:
    limite = aujourd_hui + timedelta(days=3)
    for i, ligne in enumerate(lignes):
        n = sans_accents(ligne)
        mot = motif.search(n)
        if not mot:
            continue
        dates = [d for pos, d in trouver_dates(ligne) if pos >= mot.start() and d <= limite]
        if not dates and i + 1 < len(lignes):
            dates = [d for _, d in trouver_dates(lignes[i + 1]) if d <= limite]
        if dates:
            return dates[0]
    return None


def _sans_signes(texte: str) -> str:
    """Avoir : les montants sont souvent écrits en négatif ; on les lit en positif."""
    return re.sub(r"(?<![\w\-])-\s?(?=\d)", "", texte)


# --- Assemblage ---------------------------------------------------------------------------

def _document(lignes: list[tuple[int, str]], aujourd_hui: date) -> Document:
    texte = "\n".join(l for _, l in lignes)
    debut = sans_accents("\n".join(l for _, l in lignes[:8]))
    nature = "avoir" if _MOTS_AVOIR.search(debut) or re.search(r"(?m)^\W*avoir\b", debut) else "facture"
    lu = extraire(_sans_signes(texte) if nature == "avoir" else texte, aujourd_hui)
    if nature == "avoir":
        numero = _numero(texte, _RE_AVOIR)
        if numero:
            lu.numero_facture = numero
    simples = [l for _, l in lignes]
    doc = Document(nature, sorted({p for p, _ in lignes}), texte, lu)
    doc.port = frais_de_port(texte)
    doc.remise = remise(texte)
    doc.date_commande = _date_apres(simples, _DATE_COMMANDE, aujourd_hui)
    doc.date_livraison = _date_apres(simples, _DATE_LIVRAISON, aujourd_hui)
    for ligne in lu.lignes:
        doc.articles.append(Article(ligne.nom, max(1, ligne.quantite), ligne.prix))
    return doc


def _dater(doc: Document) -> None:
    """Dates propres à chaque article : achat = date de commande (sinon de la facture), réception = date de
    livraison écrite (sinon celle de la facture, « à confirmer » pour un achat à distance)."""
    facture = doc.extraction.date
    achat = doc.date_commande or facture
    reception = doc.date_livraison or facture
    for a in doc.articles:
        a.date_achat = achat.isoformat() if achat else None
        a.date_reception = reception.isoformat() if reception else None
        a.reception_a_confirmer = bool(doc.extraction.en_ligne and not doc.date_livraison and reception)


def decouper(texte: str, aujourd_hui: date | None = None) -> Analyse:
    """Sépare les factures et avoirs d'un texte lu, et les articles de chacun."""
    aujourd_hui = aujourd_hui or date.today()
    from . import resume_commande                      # import ici : ce module utilise celui-ci
    if resume_commande.est_resume(texte or ""):
        # Une capture par page : chaque information est prise là où elle se trouve (articles comptés une fois).
        resume = resume_commande.fusionner([resume_commande.lire(page, aujourd_hui)
                                            for page in (texte or "").split(SEPARATEUR) if page.strip()])
        doc = resume_commande.vers_document(resume)
        resume_commande.reconcilier(doc)                # montant mal lu : chiffres confondus, rabais déduit
        return Analyse([doc], texte or "")
    lignes = _lignes_par_page(texte)
    analyse = Analyse(texte=texte or "")
    if not lignes:
        return analyse
    debuts = _debuts(lignes) + [len(lignes)]
    for a, b in zip(debuts, debuts[1:]):
        if b > a:
            analyse.documents.append(_document(lignes[a:b], aujourd_hui))
    _completer(analyse)
    for doc in analyse.documents:
        _dater(doc)
    return analyse


def _completer(analyse: Analyse) -> None:
    """Un document à qui il manque le magasin ou le numéro de commande les reprend d'un autre du même fichier."""
    docs = analyse.documents
    reference = next((d.extraction for d in docs if d.extraction.magasin_connu), None) \
        or next((d.extraction for d in docs if d.extraction.magasin), None)
    commandes = {d.extraction.numero_commande for d in docs if d.extraction.numero_commande}
    unique = next(iter(commandes)) if len(commandes) == 1 else ""
    for d in docs:
        e = d.extraction
        if reference is not None and (not e.magasin or (not e.magasin_connu and reference.magasin_connu)):
            for champ in ("magasin", "magasin_connu", "adresse", "telephone", "email", "site", "en_ligne"):
                setattr(e, champ, getattr(reference, champ))
        if not e.numero_commande and unique:
            e.numero_commande = unique
        if not e.moyen_paiement and reference is not None:
            e.moyen_paiement = reference.moyen_paiement


# --- Opérations du tableau de validation --------------------------------------------------

def fusionner(a: Article, b: Article) -> Article:
    """Deux lignes n'en font qu'une : même article compté deux fois, ou désignation coupée en deux."""
    meme_nom = _proches(a.nom, b.nom)
    nom = a.nom if meme_nom else f"{a.nom} {b.nom}".strip()
    prix = None if a.prix is None and b.prix is None else round((a.prix or 0) + (b.prix or 0), 2)
    quantite = a.quantite + b.quantite if meme_nom else max(a.quantite, b.quantite)
    return Article(nom, quantite, prix, a.date_achat, a.date_reception, a.reception_a_confirmer,
                   a.categorie_id or b.categorie_id)


SEPARATION_MAX = 200         # au-delà, c'est une faute de frappe dans la quantité : des milliers de lignes figeraient l'appli


def separer(a: Article) -> list[Article]:
    """Une ligne de quantité N devient N lignes de quantité 1 au prix unitaire (la dernière absorbe les centimes)."""
    if not 1 < a.quantite <= SEPARATION_MAX:
        return [a]
    unitaire = a.prix_unitaire
    lignes = []
    for n in range(a.quantite):
        prix = unitaire
        if a.prix is not None and n == a.quantite - 1:
            prix = round(a.prix - unitaire * (a.quantite - 1), 2)
        lignes.append(Article(a.nom, 1, prix, a.date_achat, a.date_reception, a.reception_a_confirmer,
                              a.categorie_id))
    return lignes


def repartir(articles: list[Article], port: float | None, remise_: float | None) -> list[float]:
    """Part du port (+) et de la remise (−) de chaque article, au prorata de son prix. La somme des parts est
    exactement port − remise (la dernière ligne absorbe les centimes)."""
    montant = round((port or 0) - (remise_ or 0), 2)
    somme = sum(a.prix or 0 for a in articles)
    if not articles or not montant or somme <= 0:
        return [0.0] * len(articles)
    parts = [round(montant * (a.prix or 0) / somme, 2) for a in articles[:-1]]
    return parts + [round(montant - sum(parts), 2)]


# --- Doublons -----------------------------------------------------------------------------

def _mots(texte: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", sans_accents(texte or "")))


def _proches(a: str, b: str, seuil: float = 0.82) -> bool:
    return difflib.SequenceMatcher(None, _mots(a), _mots(b)).ratio() >= seuil


def signature(doc: Document) -> str:
    """Empreinte du CONTENU (magasin, nature, date, total, articles) : la même facture renvoyée dans un autre
    fichier (nouveau téléchargement, photo...) a la même signature ; le même achat refait un autre jour, non."""
    articles = sorted(f"{_mots(a.nom)[:40]}:{(a.prix or 0):.2f}:{a.quantite}" for a in doc.articles)
    jour = doc.extraction.date.isoformat() if doc.extraction.date else ""
    base = "|".join([_mots(doc.extraction.magasin)[:20], doc.nature, jour, f"{doc.total or 0:.2f}", *articles])
    return hashlib.sha1(base.encode("utf-8")).hexdigest()


def correspondance(nom: str, candidats: list[tuple[int, str]]) -> int | None:
    """Identifiant du candidat dont le nom ressemble le plus à `nom` (article remboursé par un avoir), ou None."""
    meilleur, score = None, 0.0
    cible = _mots(nom)
    for ident, autre in candidats:
        mots = _mots(autre)
        ratio = difflib.SequenceMatcher(None, cible, mots).ratio()
        communs = set(cible.split()) & set(mots.split())
        if len(communs) >= 2:
            ratio = max(ratio, 0.7)
        if ratio > score:
            meilleur, score = ident, ratio
    return meilleur if score >= 0.6 else None
