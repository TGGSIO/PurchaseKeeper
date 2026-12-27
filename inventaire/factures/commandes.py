"""Commandes : plusieurs factures (et avoirs) et leurs articles, regroupés sous un même numéro de commande.

- `doublon` : un document déjà importé (même numéro de facture, ou même contenu) n'est jamais recréé.
- `enregistrer_documents` : crée en une fois, à partir des documents validés d'un fichier, les factures, la
  commande (ou rattache à la commande existante du même magasin et du même numéro), un achat par article
  (quantité, prix unitaire, prix total, ses propres dates) et applique les avoirs aux articles remboursés.
  Le port et la remise sont répartis sur les articles au prorata de leur prix (la part de chacun est gardée
  dans `part_frais`) : la somme des achats est toujours égale à ce qui a été payé.
- `reanalyser` / `annuler_reanalyse` : redécoupe une facture déjà importée, en réutilisant les anciens achats
  (photos, documents, SAV restent attachés), et peut tout remettre comme avant.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from .. import achats, colis
from ..base import Base, maintenant, tout_ou_rien
from ..outils import date_fr, euro
from . import enregistrement
from .decoupage import Document, correspondance, repartir, signature
from ..langues import tr

# Champs d'un achat qui viennent de la facture : les seuls réécrits quand on ré-analyse un ancien achat.
CHAMPS_FACTURE = ("nom", "titre_facture", "quantite", "prix_unitaire", "prix_ttc", "part_frais", "tva", "date_achat",
                  "date_reception", "reception_a_confirmer", "commande_id", "numero_commande", "magasin_id")
CHAMPS_RETOUR = ("retour_statut", "retour_montant", "retour_date_remboursement", "notes")


@dataclass
class Commun:
    """Ce qui est commun à tous les documents du fichier (vérifié sur l'écran de découpage)."""
    magasin: str = ""
    adresse: str = ""
    telephone: str = ""
    email: str = ""
    site: str = ""
    moyen_paiement: str = ""
    en_ligne: bool = False
    occasion: bool = False
    numero_suivi: str = ""
    suivre_colis: bool = True


@dataclass
class Resultat:
    facture_ids: list[int] = field(default_factory=list)
    achat_ids: list[int] = field(default_factory=list)              # achats créés
    achats_reutilises: list[int] = field(default_factory=list)      # anciens achats réécrits (ré-analyse)
    commandes_creees: list[int] = field(default_factory=list)
    commande_ids: list[int] = field(default_factory=list)
    retours: dict[int, dict] = field(default_factory=dict)          # achat -> valeurs d'avant l'avoir
    avoirs_non_rattaches: list[str] = field(default_factory=list)
    magasin_id: int | None = None
    colis_id: int | None = None
    colis_cree: bool = False          # faux : ce colis était déjà suivi avant (il survit à une annulation)

    @property
    def facture_id(self) -> int | None:
        return self.facture_ids[0] if self.facture_ids else None

    @property
    def tous_les_achats(self) -> list[int]:
        return self.achats_reutilises + self.achat_ids


# --- Doublons -----------------------------------------------------------------------------

def doublon(db: Base, doc: Document, sauf: tuple[int, ...] = ()) -> str:
    """Explication si ce document est déjà dans la base (même numéro, ou mêmes articles et total), sinon ''.
    `sauf` : factures à ne pas compter (celle qu'on est en train de ré-analyser)."""
    exclues = f" AND f.id NOT IN ({', '.join(str(int(i)) for i in sauf)})" if sauf else ""
    requete = ("SELECT f.id, f.date_facture, f.numero_facture, f.cree_le, m.nom AS magasin FROM factures f "
               "LEFT JOIN magasins m ON m.id = f.magasin_id WHERE ")
    nom = tr("L'avoir") if doc.nature == "avoir" else tr("La facture")
    if doc.nature == "justificatif":
        # Résumé de commande (sans numéro de facture) : anti-doublon par le numéro de commande.
        numero = doc.extraction.numero_commande
        ligne = db.un(requete + "f.numero_commande = ? COLLATE NOCASE" + exclues, (numero,)) if numero else None
        return tr("La commande {0} est déjà importée (le {1})", numero, date_fr((ligne['cree_le'] or '')[:10])) if ligne else ""
    if doc.numero:
        ligne = db.un(requete + "f.numero_facture = ? COLLATE NOCASE AND COALESCE(f.nature, 'facture') = ?" + exclues,
                      (doc.numero, doc.nature))
        if ligne:
            return tr("{0} {1} est déjà importée (le {2})", nom, doc.numero, date_fr((ligne['cree_le'] or '')[:10]))
    ligne = db.un(requete + "f.signature = ?" + exclues, (signature(doc),))
    if ligne and doc.numero and ligne["numero_facture"] and doc.numero.upper() != ligne["numero_facture"].upper():
        ligne = None                                  # deux numéros différents : deux factures différentes
    if ligne:
        return (tr("{0} {1} a les mêmes articles et le même total qu'une facture déjà importée le {2}", nom,
                   doc.numero or '', date_fr((ligne['cree_le'] or '')[:10]))).replace("  ", " ")
    return ""


# --- Commandes ----------------------------------------------------------------------------

def commande_pour(db: Base, magasin_id: int | None, numero: str, date_commande: str | None) -> tuple[int, bool]:
    """(identifiant, créée ?) : la commande existante de ce magasin et de ce numéro, sinon une nouvelle."""
    numero = (numero or "").strip()
    if numero:
        existante = db.un("SELECT id, date_commande FROM commandes WHERE numero = ? COLLATE NOCASE AND "
                          "(magasin_id IS ? OR magasin_id IS NULL OR ? IS NULL) ORDER BY id LIMIT 1",
                          (numero, magasin_id, magasin_id))
        if existante:
            if date_commande and not existante["date_commande"]:
                db.modifier("commandes", existante["id"], {"date_commande": date_commande})
            return existante["id"], False
    ident = db.inserer("commandes", {"magasin_id": magasin_id, "numero": numero, "date_commande": date_commande,
                                     "cree_le": maintenant()})
    return ident, True


def supprimer_si_vide(db: Base, commande_id: int) -> None:
    utilisee = db.valeur("SELECT (SELECT COUNT(*) FROM achats WHERE commande_id = ?) + "
                         "(SELECT COUNT(*) FROM factures WHERE commande_id = ?)", (commande_id, commande_id), 0)
    if not utilisee:
        db.supprimer("commandes", commande_id)


# --- Enregistrement -----------------------------------------------------------------------

def _pages(doc: Document) -> str:
    return str(doc.pages[0]) if len(doc.pages) == 1 else f"{doc.pages[0]}-{doc.pages[-1]}"


def _donnees_achat(doc: Document, article, part: float, tva: float | None, commande_id: int | None,
                   magasin_id: int | None, commun: Commun) -> dict:
    prix = None if article.prix is None else round(article.prix + part, 2)
    nom = f"{article.quantite} × {article.nom}" if article.quantite > 1 else article.nom
    return {
        "nom": nom, "titre_facture": article.nom, "quantite": article.quantite,
        "prix_unitaire": article.prix_unitaire, "prix_ttc": prix, "part_frais": part or None, "tva": tva,
        "date_achat": article.date_achat, "date_reception": article.date_reception,
        "reception_a_confirmer": 1 if article.reception_a_confirmer else 0,
        "commande_id": commande_id, "numero_commande": doc.extraction.numero_commande.strip(),
        "magasin_id": magasin_id, "categorie_id": article.categorie_id,
        # Montant corrigé automatiquement (capture mal lue) : marqué « à confirmer » sur la fiche.
        "montants_a_confirmer": doc.note_corrections() or None,
    }


@tout_ou_rien
def enregistrer_documents(db: Base, chemin: Path | None, documents: list[Document], commun: Commun,
                          nom_original: str = "", fichier_existant: str | None = None,
                          facture_existante: int | None = None, paires: dict[int, int] | None = None,
                          pieces_jointes: list[Path] | None = None) -> Resultat:
    """Enregistre les documents VALIDÉS d'un fichier (sans les doublons, déjà écartés par l'appelant).

    `fichier_existant` / `facture_existante` / `paires` servent à la ré-analyse : le fichier déjà rangé est
    gardé, l'ancienne facture devient la première, et chaque article apparié à un ancien achat
    (`paires[id(article)]`) réécrit cet achat plutôt que d'en créer un nouveau.
    `pieces_jointes` : autres captures d'une même commande, gardées et liées aux achats créés.
    """
    r = Resultat()
    if commun.magasin.strip():
        r.magasin_id = db.completer_magasin(commun.magasin, adresse=commun.adresse, telephone=commun.telephone,
                                            email=commun.email, site=commun.site)
    empreinte = enregistrement.empreinte(chemin) if chemin and fichier_existant is None else None
    paires = paires or {}
    commandes: dict[str, int] = {}
    crees_ici: list[tuple[int, str]] = []          # (achat, désignation) : pour rattacher les avoirs du fichier

    ordre = [d for d in documents if d.nature != "avoir"] + [d for d in documents if d.nature == "avoir"]
    for doc in ordre:
        e = doc.extraction
        numero_commande = e.numero_commande.strip()
        commande_id = None
        if numero_commande or len(doc.articles) > 1 or len(ordre) > 1:
            cle = numero_commande.upper() or f"#{id(doc)}"
            if cle not in commandes:
                date_commande = (doc.date_commande or e.date)
                commandes[cle], cree = commande_pour(db, r.magasin_id, numero_commande,
                                                     date_commande.isoformat() if date_commande else None)
                if cree:
                    r.commandes_creees.append(commandes[cle])
                r.commande_ids.append(commandes[cle])
            commande_id = commandes[cle]

        valeurs_facture = {
            "nom_original": nom_original or (achats.nom_d_origine(chemin) if chemin else None), "magasin_id": r.magasin_id,
            "date_facture": e.date.isoformat() if e.date else None, "numero_facture": e.numero_facture.strip(),
            "numero_commande": numero_commande, "total_ttc": e.total, "tva": e.tva,
            "moyen_paiement": commun.moyen_paiement, "numero_suivi": colis.nettoyer_numero(commun.numero_suivi),
            "texte": doc.texte, "commande_id": commande_id, "nature": doc.nature, "frais_port": doc.port,
            "remise": doc.remise, "pages": _pages(doc), "signature": signature(doc)}
        if facture_existante is not None and not r.facture_ids:
            db.modifier("factures", facture_existante, valeurs_facture)
            facture_id = facture_existante
        else:
            facture_id = db.inserer("factures", {**valeurs_facture, "empreinte": empreinte, "cree_le": maintenant(),
                                                 "fichier": fichier_existant})
        r.facture_ids.append(facture_id)

        if doc.nature != "avoir":                     # facture ou justificatif d'achat : un achat par article
            parts = repartir(doc.articles, doc.port, doc.remise)
            somme = sum(a.prix or 0 for a in doc.articles)
            for article, part in zip(doc.articles, parts):
                tva = round(e.tva * (article.prix or 0) / somme, 2) if e.tva and somme > 0 else None
                donnees = _donnees_achat(doc, article, part, tva, commande_id, r.magasin_id, commun)
                ancien = paires.get(id(article))
                if ancien is not None:
                    achats.enregistrer(db, {c: donnees[c] for c in CHAMPS_FACTURE if c in donnees}, ancien)
                    r.achats_reutilises.append(ancien)
                    achat_id = ancien
                else:
                    achat_id = achats.enregistrer(db, {
                        **donnees, "moyen_paiement": commun.moyen_paiement, "en_ligne": commun.en_ligne,
                        "occasion": commun.occasion, "etat": "en service"})
                    r.achat_ids.append(achat_id)
                crees_ici.append((achat_id, article.nom))
                db.executer("INSERT OR IGNORE INTO achat_factures (achat_id, facture_id) VALUES (?, ?)",
                            (achat_id, facture_id))
        else:
            _appliquer_avoir(db, doc, facture_id, commande_id, crees_ici, r)

    if r.facture_ids and chemin and fichier_existant is None:
        annee = (documents[0].extraction.date.isoformat() if documents[0].extraction.date else maintenant())[:4]
        relatif = achats.copier_fichier(chemin, f"factures/{annee}", f"{r.facture_ids[0]:05d}")
        for facture_id in r.facture_ids:              # un seul fichier rangé, partagé par ses factures
            db.modifier("factures", facture_id, {"fichier": relatif})

    for piece in pieces_jointes or []:               # captures en plus : pièces jointes des achats
        _joindre(db, Path(piece), documents[0], r)

    numero = colis.nettoyer_numero(commun.numero_suivi)
    premiers = r.tous_les_achats
    if commun.suivre_colis and numero and premiers:
        try:
            r.colis_id = colis.ajouter(db, numero, db.lire("achats", premiers[0])["nom"][:60], premiers[0])
            r.colis_cree = True
        except colis.ColisExistant:
            existant = db.un("SELECT id, achat_id FROM colis WHERE numero_suivi = ?", (numero,))
            r.colis_id = existant["id"]
            if not existant["achat_id"]:
                db.modifier("colis", r.colis_id, {"achat_id": premiers[0]})
        except colis.NumeroInvalide:
            r.colis_id = None
    return r


def _joindre(db: Base, piece: Path, doc: Document, r: Resultat) -> None:
    """Une capture de plus d'une commande déjà enregistrée : copiée (chiffrée si la sécurité est active) et liée à
    tous les achats de la commande, comme un justificatif sans montant (il ne compte pas dans le total)."""
    e = doc.extraction
    ident = db.inserer("factures", {
        "nom_original": achats.nom_d_origine(piece), "empreinte": enregistrement.empreinte(piece), "magasin_id": r.magasin_id,
        "date_facture": e.date.isoformat() if e.date else None, "numero_commande": e.numero_commande,
        "commande_id": r.commande_ids[0] if r.commande_ids else None, "nature": "justificatif",
        "cree_le": maintenant()})
    annee = (e.date.isoformat() if e.date else maintenant())[:4]
    db.modifier("factures", ident, {"fichier": achats.copier_fichier(piece, f"factures/{annee}", f"{ident:05d}")})
    for achat_id in r.tous_les_achats:
        db.executer("INSERT OR IGNORE INTO achat_factures (achat_id, facture_id) VALUES (?, ?)", (achat_id, ident))
    r.facture_ids.append(ident)


@tout_ou_rien
def completer_commande(db: Base, doc: Document, piece: Path) -> str | None:
    """Capture glissée plus tard pour une commande déjà importée (même numéro) : elle est gardée comme pièce
    jointe et complète ce qui manquait (paiement, date de livraison). Rien n'est créé en double. Renvoie ce qui
    a été fait, ou None si la commande n'existe pas encore."""
    numero = doc.extraction.numero_commande
    commande = db.un("SELECT * FROM commandes WHERE numero = ? COLLATE NOCASE ORDER BY id LIMIT 1",
                     (numero,)) if numero else None
    if commande is None:
        return None
    lignes = db.tous("SELECT * FROM achats WHERE commande_id = ?", (commande["id"],))
    r = Resultat(magasin_id=commande["magasin_id"], commande_ids=[commande["id"]],
                 achats_reutilises=[a["id"] for a in lignes])
    _joindre(db, piece, doc, r)
    faits = set()
    for a in lignes:
        maj = {}
        if not (a["moyen_paiement"] or "").strip() and doc.extraction.moyen_paiement:
            maj["moyen_paiement"] = doc.extraction.moyen_paiement
            faits.add(tr("moyen de paiement"))
        if doc.date_livraison and a["reception_a_confirmer"]:
            maj.update(date_reception=doc.date_livraison.isoformat(), reception_a_confirmer=0)
            faits.add(tr("date de livraison"))
        if maj:
            db.modifier("achats", a["id"], {**maj, "modifie_le": maintenant()})
    texte = tr("capture ajoutée à la commande {0}", numero)
    return texte + (tr(" ({0} complété{1})", ', '.join(sorted(faits)), 's' if len(faits) > 1 else '') if faits else "")


def _choisir_ancien(db: Base, anciens: list[int], nom: str) -> int | None:
    """Ré-analyse : l'ancien achat qui correspond à cet article (par son nom), retiré de la liste."""
    if not anciens:
        return None
    candidats = []
    for ident in anciens:
        a = db.lire("achats", ident)
        if a is not None:
            candidats.append((ident, a["titre_facture"] or a["nom"]))
    choisi = correspondance(nom, candidats)
    if choisi is not None:
        anciens.remove(choisi)
    return choisi


def _appliquer_avoir(db: Base, doc: Document, facture_id: int, commande_id: int | None,
                     crees_ici: list[tuple[int, str]], r: Resultat) -> None:
    """Un avoir rembourse des articles : on les retrouve (même commande, ou ce fichier) et on note le retour."""
    candidats = list(crees_ici)
    if commande_id is not None:
        connus = {i for i, _ in candidats}
        candidats += [(a["id"], a["titre_facture"] or a["nom"])
                      for a in db.tous("SELECT id, nom, titre_facture FROM achats WHERE commande_id = ?", (commande_id,))
                      if a["id"] not in connus]
    quand = doc.extraction.date.isoformat() if doc.extraction.date else None
    for article in doc.articles:
        cible = correspondance(article.nom, candidats)
        if cible is None:
            r.avoirs_non_rattaches.append(article.nom)
            continue
        achat = db.lire("achats", cible)
        r.retours.setdefault(cible, {c: achat[c] for c in CHAMPS_RETOUR})
        rembourse = round((achat["retour_montant"] or 0) + (article.prix or 0), 2)
        maj = {"retour_montant": rembourse, "retour_date_remboursement": quand}
        if article.quantite >= (achat["quantite"] or 1):
            maj["retour_statut"] = "rembourse"
        else:
            maj["notes"] = ((achat["notes"] or "") + tr("\nRemboursement partiel : {0} sur {1} ({2}, avoir "
                                                        "{3}).", article.quantite, achat['quantite'],
                                                        euro(article.prix), doc.numero)).strip()
        db.modifier("achats", cible, {**maj, "modifie_le": maintenant()})    # champs du retour : hors formulaire
        db.executer("INSERT OR IGNORE INTO achat_factures (achat_id, facture_id) VALUES (?, ?)", (cible, facture_id))


def annuler_resultat(db: Base, facture_ids: list[int], achat_ids: list[int], commandes_creees: list[int],
                     retours: dict) -> None:
    """Défait un enregistrement : achats créés, avoirs appliqués, factures, commandes créées pour l'occasion."""
    for achat_id in achat_ids:
        if db.lire("achats", achat_id):
            achats.supprimer(db, achat_id)
    for achat_id, valeurs in retours.items():
        if db.lire("achats", int(achat_id)):
            db.modifier("achats", int(achat_id), valeurs)
    for facture_id in facture_ids:
        if db.lire("factures", facture_id):
            enregistrement.supprimer_facture(db, facture_id)
    for commande_id in commandes_creees:
        supprimer_si_vide(db, commande_id)


# --- Ré-analyse d'une facture déjà importée ------------------------------------------------

def _dependances(db: Base, achat_id: int) -> int:
    return db.valeur("SELECT (SELECT COUNT(*) FROM photos WHERE achat_id = ?) + "
                     "(SELECT COUNT(*) FROM documents WHERE achat_id = ?) + "
                     "(SELECT COUNT(*) FROM sav_dossiers WHERE achat_id = ?) + "
                     "(SELECT COUNT(*) FROM colis WHERE achat_id = ?)", (achat_id,) * 4, 0)


@tout_ou_rien
def reanalyser(db: Base, facture_id: int, achat_id: int | None, documents: list[Document], commun: Commun) -> int:
    """Remplace le découpage d'une facture déjà importée. Renvoie l'identifiant de la ré-analyse (pour annuler).

    Les anciens achats de cette facture sont réutilisés en priorité (même nom, sinon dans l'ordre des prix) :
    leurs photos, documents, SAV et colis restent attachés. Un ancien achat en trop est supprimé s'il n'a
    rien d'attaché, sinon il est gardé tel quel. Tout est noté pour pouvoir revenir en arrière."""
    facture = db.lire("factures", facture_id)
    anciens = [a for a in db.tous("SELECT a.* FROM achats a JOIN achat_factures af ON af.achat_id = a.id "
                                  "WHERE af.facture_id = ? ORDER BY a.prix_ttc DESC, a.id", (facture_id,))]
    liens = [tuple(l) for l in db.tous("SELECT achat_id, facture_id FROM achat_factures WHERE facture_id = ?",
                                       (facture_id,))]
    avant = {"facture": dict(facture), "achats": {a["id"]: dict(a) for a in anciens}, "liens": liens}
    ids_anciens = [a["id"] for a in anciens]

    # D'abord par le nom ; ce qui reste est apparié dans l'ordre des prix (le plus cher avec le plus cher).
    restants = list(ids_anciens)
    articles = [a for d in documents if d.nature != "avoir" for a in d.articles]
    paires_nom = {id(a): ident for a in articles
                  if (ident := _choisir_ancien(db, restants, a.nom)) is not None}
    non_apparies = sorted((a for a in articles if id(a) not in paires_nom), key=lambda a: -(a.prix or 0))
    for article, ident in zip(non_apparies, list(restants)):
        paires_nom[id(article)] = ident
        restants.remove(ident)
    ordre_reutilisation = [paires_nom[id(a)] for a in articles if id(a) in paires_nom]

    db.executer("DELETE FROM achat_factures WHERE facture_id = ?", (facture_id,))
    resultat = enregistrer_documents(db, None, documents, commun, facture["nom_original"] or "",
                                     fichier_existant=facture["fichier"], facture_existante=facture_id,
                                     paires=paires_nom)
    supprimes, gardes = [], []
    for ident in restants:
        if _dependances(db, ident):
            gardes.append(ident)
            db.executer("INSERT OR IGNORE INTO achat_factures (achat_id, facture_id) VALUES (?, ?)", (ident, facture_id))
        else:
            achats.supprimer(db, ident)
            supprimes.append(ident)
    apres = {"factures_creees": [f for f in resultat.facture_ids if f != facture_id],
             "achats_crees": resultat.achat_ids, "achats_reutilises": ordre_reutilisation,
             "achats_supprimes": supprimes, "achats_gardes": gardes,
             "commandes_creees": resultat.commandes_creees, "retours": resultat.retours}
    return db.inserer("reanalyses", {"date": maintenant(), "facture_id": facture_id, "achat_id": achat_id,
                                     "avant": json.dumps(avant, ensure_ascii=False, default=str),
                                     "apres": json.dumps(apres, ensure_ascii=False), "statut": "fait"})


def reanalyse_active(db: Base, achat_id: int):
    """Dernière ré-analyse encore annulable qui concerne cet achat (lancée depuis lui, ou qui l'a créé)."""
    for r in db.tous("SELECT * FROM reanalyses WHERE statut = 'fait' ORDER BY id DESC"):
        apres = json.loads(r["apres"] or "{}")
        if r["achat_id"] == achat_id or achat_id in apres.get("achats_crees", []) \
                or achat_id in apres.get("achats_reutilises", []):
            return r
    return None


@tout_ou_rien
def annuler_reanalyse(db: Base, reanalyse_id: int) -> bool:
    """Remet la facture et ses achats exactement comme avant la ré-analyse."""
    r = db.lire("reanalyses", reanalyse_id)
    if r is None or r["statut"] != "fait":
        return False
    avant, apres = json.loads(r["avant"]), json.loads(r["apres"])
    annuler_resultat(db, apres["factures_creees"], apres["achats_crees"], [], apres.get("retours", {}))
    colonnes_achats = {c["name"] for c in db.tous("PRAGMA table_info(achats)")}
    for ident, ligne in avant["achats"].items():
        valeurs = {c: v for c, v in ligne.items() if c in colonnes_achats and c != "id"}
        if db.lire("achats", int(ident)):
            db.modifier("achats", int(ident), valeurs)
        else:
            db.inserer("achats", {"id": int(ident), **valeurs})
    facture = avant["facture"]
    db.modifier("factures", r["facture_id"], {c: v for c, v in facture.items() if c != "id"})
    db.executer("DELETE FROM achat_factures WHERE facture_id = ?", (r["facture_id"],))
    for achat_id, facture_id in avant["liens"]:
        db.executer("INSERT OR IGNORE INTO achat_factures (achat_id, facture_id) VALUES (?, ?)", (achat_id, facture_id))
    for commande_id in apres.get("commandes_creees", []):
        supprimer_si_vide(db, commande_id)
    db.modifier("reanalyses", reanalyse_id, {"statut": "annulé", "annule_le": maintenant()})
    return True


# --- Lecture pour l'affichage --------------------------------------------------------------

def lister(db: Base, seulement: int | None = None) -> list[dict]:
    """Commandes avec leurs factures, avoirs et articles, et le total payé (factures − avoirs).
    `seulement` : une seule commande, sans lire toutes les autres."""
    resultat = []
    for c in db.tous("SELECT c.*, m.nom AS magasin FROM commandes c LEFT JOIN magasins m ON m.id = c.magasin_id "
                     "WHERE (? IS NULL OR c.id = ?) ORDER BY COALESCE(c.date_commande, '') DESC, c.id DESC",
                     (seulement, seulement)):
        factures = db.tous("SELECT * FROM factures WHERE commande_id = ? ORDER BY COALESCE(date_facture, ''), id",
                           (c["id"],))
        articles = db.tous("SELECT * FROM achats WHERE commande_id = ? ORDER BY COALESCE(date_reception, ''), id",
                           (c["id"],))
        if not factures and not articles:
            continue
        total = sum((f["total_ttc"] or 0) * (-1 if f["nature"] == "avoir" else 1) for f in factures)
        resultat.append({"commande": c, "factures": factures, "articles": articles, "total": round(total, 2),
                         "port": round(sum(f["frais_port"] or 0 for f in factures if f["nature"] != "avoir"), 2),
                         "remise": round(sum(f["remise"] or 0 for f in factures if f["nature"] != "avoir"), 2)})
    return resultat


def de_l_achat(db: Base, achat_id: int) -> dict | None:
    """La commande d'un achat, pour l'afficher dans sa fiche."""
    achat = db.lire("achats", achat_id)
    if achat is None or not achat["commande_id"]:
        return None
    return next(iter(lister(db, achat["commande_id"])), None)
