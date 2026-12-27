"""« Je glisse une facture et l'appli fait tout toute seule. »

Après lecture, des contrôles simples (sans IA) décident :
- tout est vert (magasin trouvé, date valide, total = somme des lignes, chaque chiffre retrouvé dans la
  facture, pas de doublon) : l'appli crée elle-même l'achat, le magasin, les articles, le colis éventuel
  et copie la facture ; la création est notée dans l'historique pour pouvoir être annulée ;
- sinon : rien n'est enregistré, la facture va dans la file « À vérifier ».
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

from .. import achats, chemins, suggestions
from ..base import Base, maintenant, tout_ou_rien
from ..ia import controles
from ..outils import euro, pluriel
from . import commandes, enregistrement
from .decoupage import Document
from .enregistrement import LigneSaisie, Saisie
from .extraction import Extraction, frais_de_port, extraire
from .lecture import Lecture
from ..langues import tr

# Contrôles (clé, libellé) dans l'ordre d'affichage.
CONTROLES = {
    "lecture": tr("Texte lu"),
    "magasin": tr("Magasin"),
    "date": tr("Date"),
    "articles": tr("Articles"),
    "total": tr("Total cohérent avec les lignes"),
    "chiffres": tr("Chiffres retrouvés dans la facture"),
    "doublon": tr("Pas de doublon"),
}


@dataclass
class Evaluation:
    controles: list[tuple[str, bool, str]] = field(default_factory=list)   # (clé, réussi ?, explication)

    @property
    def vert(self) -> bool:
        return bool(self.controles) and all(ok for _, ok, _ in self.controles)

    @property
    def raisons(self) -> list[tuple[str, str]]:
        return [(cle, texte) for cle, ok, texte in self.controles if not ok]

    @property
    def douteux(self) -> set[str]:
        return {cle for cle, ok, _ in self.controles if not ok}


def evaluer(db: Base, lu: Lecture, extraction: Extraction, empreinte: str,
            aujourd_hui: date | None = None) -> Evaluation:
    """Tous les contrôles d'une facture lue. Fonction sans effet sur la base."""
    aujourd_hui = aujourd_hui or date.today()
    e, texte = extraction, extraction.texte or ""
    resultat = Evaluation()
    ajouter = resultat.controles.append

    lisible = lu.methode != "aucune" and sum(c.isalnum() for c in texte) >= 40
    ajouter(("lecture", lisible, "" if lisible else (lu.avertissement or tr("aucun texte lisible"))))

    coordonnees = any((e.adresse, e.telephone, e.email, e.site))
    magasin_ok = bool(e.magasin.strip()) and (e.magasin_connu or coordonnees)
    ajouter(("magasin", magasin_ok, "" if magasin_ok else
             (tr("magasin introuvable") if not e.magasin.strip() else tr("magasin « {0} » incertain (inconnu, sans "
                                                                     "coordonnées)", e.magasin))))

    if e.date is None:
        ajouter(("date", False, tr("date introuvable")))
    elif e.date.year < 2000 or e.date > aujourd_hui + timedelta(days=3):
        ajouter(("date", False, tr("date {0} peu plausible", f"{e.date:%d/%m/%Y}")))
    else:
        ajouter(("date", True, ""))

    montants = [l.prix for l in e.lignes if l.prix is not None]
    ajouter(("articles", bool(e.lignes) and len(montants) == len(e.lignes),
             "" if e.lignes and len(montants) == len(e.lignes) else tr("articles introuvables ou sans prix")))

    if e.total is None:
        ajouter(("total", False, tr("total introuvable")))
    elif not montants:
        ajouter(("total", False, tr("impossible de comparer le total à des lignes")))
    else:
        problemes = controles.controler_total(montants, e.total, port=frais_de_port(texte))
        ajouter(("total", not problemes, problemes[0] if problemes else ""))

    absents = [euro(n) for n in ([e.total] if e.total is not None else []) + montants
               if not controles.nombre_present(n, texte)]
    ajouter(("chiffres", not absents, "" if not absents else tr("non retrouvés dans le texte : ") + ", ".join(absents)))

    doublons = enregistrement.chercher_doublons(db, e.numero_facture, e.total,
                                                e.date.isoformat() if e.date else None, empreinte)
    ajouter(("doublon", not doublons, " ; ".join(doublons)))
    return resultat


def evaluer_document(db: Base, lu: Lecture, doc: Document, empreinte: str, aujourd_hui: date | None = None,
                     sauf: tuple[int, ...] = ()) -> Evaluation:
    """Contrôles d'UN document d'un fichier (version 1.7 : un fichier peut en contenir plusieurs).
    Total : articles + port − remise = total du document. Fonction sans effet sur la base."""
    aujourd_hui = aujourd_hui or date.today()
    e, texte = doc.extraction, doc.texte
    resultat = Evaluation()
    ajouter = resultat.controles.append
    lisible = lu.methode != "aucune" and sum(c.isalnum() for c in texte) >= 40
    ajouter(("lecture", lisible, "" if lisible else (lu.avertissement or tr("aucun texte lisible"))))
    coordonnees = any((e.adresse, e.telephone, e.email, e.site))
    magasin_ok = bool(e.magasin.strip()) and (e.magasin_connu or coordonnees)
    ajouter(("magasin", magasin_ok, "" if magasin_ok else
             (tr("magasin introuvable") if not e.magasin.strip() else tr("magasin « {0} » incertain", e.magasin))))
    if e.date is None:
        ajouter(("date", False, tr("date introuvable")))
    elif e.date.year < 2000 or e.date > aujourd_hui + timedelta(days=3):
        ajouter(("date", False, tr("date {0} peu plausible", f"{e.date:%d/%m/%Y}")))
    else:
        ajouter(("date", True, ""))
    if doc.nature == "justificatif":
        # Résumé de commande : sans numéro de commande, impossible de regrouper les captures ni d'éviter un doublon.
        numero = doc.extraction.numero_commande
        ajouter(("commande", bool(numero), "" if numero else
                 tr("numéro de commande introuvable : glissez aussi la capture qui le montre")))
    complets = bool(doc.articles) and all(a.prix is not None for a in doc.articles)
    ajouter(("articles", complets, "" if complets else tr("articles introuvables ou sans prix")))
    illisibles = [a for a in doc.articles if a.illisible and not a.nom.strip()]
    ajouter(("nom", not illisibles, "" if not illisibles else
             tr("nom d'article illisible sur la capture : à saisir (champ en orange)")))
    if doc.coherent:
        ajouter(("total", True, ""))
    else:
        from .resume_commande import note_possibles
        ajouter(("total", False, note_possibles(doc.possibles) if doc.possibles else doc.explication_total()))
    # Une correction de montant UNIQUE n'empêche pas la création : l'achat garde le marqueur « à confirmer ».
    absents = chiffres_absents(doc)
    ajouter(("chiffres", not absents, "" if not absents else
             tr("non retrouvés dans le texte, même relu en plus grand : ") + ", ".join(euro(n) for n in absents)))
    raison = ""
    if empreinte and not sauf and db.valeur("SELECT id FROM factures WHERE empreinte = ?", (empreinte,)) is not None:
        raison = tr("ce fichier a déjà été importé")
    raison = raison or commandes.doublon(db, doc, sauf)
    ajouter(("doublon", not raison, raison))
    return resultat


def chiffres_absents(doc: Document) -> list[float]:
    """Montants du document introuvables sur le document lu. Chaque montant retrouvé note dans
    `doc.confirmations` comment il l'a été : lu tel quel, quantité × prix unitaire, relecture agrandie."""
    corriges = {round(c[1], 2) for c in doc.corrections.values()}
    nombres = [n for n in [doc.total, doc.port, doc.remise] if n]
    lignes = [a for a in doc.articles if a.prix]
    absents = []
    for n in nombres + [a.prix for a in lignes]:
        if round(n, 2) in corriges:
            doc.confirmations[euro(n)] = tr("corrigé automatiquement, à confirmer")
        elif controles.nombre_present(n, doc.texte):
            doc.confirmations[euro(n)] = tr("lu sur le document")
        elif any(a.prix == n and a.quantite > 1 and controles.nombre_present(a.prix_unitaire, doc.texte) for a in lignes):
            a = next(a for a in lignes if a.prix == n)
            doc.confirmations[euro(n)] = tr("{0} × {1} lus sur le document", a.quantite, euro(a.prix_unitaire))
        elif any(controles.nombre_present(n, t) for t in doc.relectures):
            doc.confirmations[euro(n)] = tr("confirmé par la relecture agrandie")
        else:
            absents.append(n)
    return absents


@tout_ou_rien
def creer_documents(db: Base, chemin: Path, documents: list[Document], nom_fichier: str = "",
                    ignores: list[str] | None = None, pieces_jointes: list[Path] | None = None) -> dict:
    """Crée tout à partir des documents verts d'un fichier (doublons déjà écartés) et note la création dans
    l'historique, pour pouvoir l'annuler en un clic. Renvoie la création."""
    e = documents[0].extraction
    magasin_existait = bool(e.magasin.strip()) and db.id_magasin(e.magasin, creer=False) is not None
    for doc in documents:
        for a in doc.articles:
            a.categorie_id = a.categorie_id or db.id_categorie(suggestions.categorie_probable(a.nom), creer=False)
    commun = commandes.Commun(magasin=e.magasin, adresse=e.adresse, telephone=e.telephone, email=e.email,
                              site=e.site, moyen_paiement=e.moyen_paiement, en_ligne=e.en_ligne,
                              numero_suivi=next((d.extraction.numero_suivi for d in documents
                                                 if d.extraction.numero_suivi), ""))
    r = commandes.enregistrer_documents(db, Path(chemin), documents, commun, nom_fichier or Path(chemin).name,
                                        pieces_jointes=pieces_jointes)
    factures = [d for d in documents if d.nature != "avoir"]
    total = sum(d.total or 0 for d in factures) - sum(d.total or 0 for d in documents if d.nature == "avoir")
    resume = f"{e.magasin}, {euro(total)}"
    if any(d.nature == "justificatif" for d in documents):
        resume += tr(" (justificatif d'achat)")
    if len(documents) > 1:
        resume += f" ({pluriel(len(factures), 'facture')}"
        avoirs = len(documents) - len(factures)
        resume += (f", {pluriel(avoirs, 'avoir')}" if avoirs else "") + f", {pluriel(len(r.achat_ids), 'article')})"
    if ignores:
        resume += f" — {pluriel(len(ignores), 'doublon ignoré', 'doublons ignorés')}"
    ident = db.inserer("creations_auto", {
        "date": maintenant(), "fichier": nom_fichier or Path(chemin).name, "facture_id": r.facture_id,
        "achats": json.dumps(r.achat_ids), "colis_id": r.colis_id if r.colis_cree else None, "magasin_id": r.magasin_id,
        "magasin_cree": 0 if magasin_existait else 1, "resume": resume, "statut": "créé",
        "factures": json.dumps(r.facture_ids), "commandes": json.dumps(r.commandes_creees),
        "retours": json.dumps({str(k): v for k, v in r.retours.items()}, ensure_ascii=False)})
    return {"id": ident, "resume": resume, "achat_ids": r.achat_ids, "facture_id": r.facture_id,
            "facture_ids": r.facture_ids, "colis_id": r.colis_id, "commande_ids": r.commande_ids,
            "avoirs_non_rattaches": r.avoirs_non_rattaches}


def saisie_automatique(db: Base, chemin: Path, extraction: Extraction) -> Saisie:
    """Ce que l'écran de vérification aurait proposé, validé tel quel : un achat par ligne, catégories
    devinées, frais de port répartis sur les articles, colis suivi s'il y a un numéro."""
    e = extraction
    lignes = [LigneSaisie(l.nom, l.quantite, l.prix,
                          db.id_categorie(suggestions.categorie_probable(l.nom), creer=False)) for l in e.lignes]
    somme = sum(l.prix or 0 for l in lignes)
    if e.total is not None and somme > 0 and abs(e.total - somme) >= 0.01:
        reste = e.total                                   # port ou remise réparti selon les prix
        for l in lignes[:-1]:
            l.prix = round((l.prix or 0) * e.total / somme, 2)
            reste -= l.prix
        lignes[-1].prix = round(reste, 2)
    return Saisie(
        fichier=Path(chemin), magasin=e.magasin, adresse=e.adresse, telephone=e.telephone, email=e.email,
        site=e.site, date=e.date.isoformat() if e.date else None, numero_facture=e.numero_facture,
        numero_commande=e.numero_commande, total=e.total, tva=e.tva, moyen_paiement=e.moyen_paiement,
        numero_suivi=e.numero_suivi, en_ligne=e.en_ligne, lignes=lignes, un_achat_par_ligne=True,
        suivre_colis=True, texte=e.texte)


@tout_ou_rien
def creer(db: Base, chemin: Path, extraction: Extraction, nom_fichier: str = "") -> dict:
    """Crée tout à partir d'une facture verte et note la création dans l'historique. Renvoie la création."""
    magasin_existait = bool(extraction.magasin.strip()) and db.id_magasin(extraction.magasin, creer=False) is not None
    resultat = enregistrement.enregistrer(db, saisie_automatique(db, chemin, extraction))
    resume = f"{extraction.magasin}, {euro(extraction.total)}"
    ident = db.inserer("creations_auto", {
        "date": maintenant(), "fichier": nom_fichier or Path(chemin).name, "facture_id": resultat.facture_id,
        "achats": json.dumps(resultat.achat_ids),
        "colis_id": resultat.colis_id if resultat.colis_cree else None, "magasin_id": resultat.magasin_id,
        "magasin_cree": 0 if magasin_existait else 1, "resume": resume, "statut": "créé"})
    return {"id": ident, "resume": resume, "achat_ids": resultat.achat_ids, "facture_id": resultat.facture_id,
            "colis_id": resultat.colis_id}


def historique(db: Base, nombre: int = 100) -> list:
    return db.tous("SELECT * FROM creations_auto ORDER BY id DESC LIMIT ?", (nombre,))


def creation_de_l_achat(db: Base, achat_id: int):
    """Création automatique encore active qui a produit cet achat (pour « Annuler » depuis sa fiche)."""
    for c in db.tous("SELECT * FROM creations_auto WHERE statut = 'créé' ORDER BY id DESC"):
        if achat_id in json.loads(c["achats"] or "[]"):
            return c
    return None


@tout_ou_rien
def annuler(db: Base, creation_id: int) -> bool:
    """Défait une création automatique : achats, facture (et son fichier), colis, magasin s'il avait été
    créé pour l'occasion et ne sert plus. La ligne d'historique est gardée, marquée « annulé »."""
    c = db.lire("creations_auto", creation_id)
    if c is None or c["statut"] != "créé":
        return False
    if c["colis_id"]:
        db.supprimer("colis", c["colis_id"])
    factures = json.loads(c["factures"] or "[]") if "factures" in c.keys() else []
    if not factures and c["facture_id"]:
        factures = [c["facture_id"]]
    commandes.annuler_resultat(
        db, factures, json.loads(c["achats"] or "[]"),
        json.loads(c["commandes"] or "[]") if "commandes" in c.keys() else [],
        json.loads(c["retours"] or "{}") if "retours" in c.keys() else {})
    if c["magasin_cree"] and c["magasin_id"]:
        utilise = db.valeur("SELECT (SELECT COUNT(*) FROM achats WHERE magasin_id = ?) + "
                            "(SELECT COUNT(*) FROM factures WHERE magasin_id = ?)", (c["magasin_id"], c["magasin_id"]), 0)
        if not utilise:
            db.supprimer("magasins", c["magasin_id"])
    db.modifier("creations_auto", creation_id, {"statut": "annulé", "annule_le": maintenant()})
    return True


# --- File « À vérifier » ------------------------------------------------------------------

@tout_ou_rien
def mettre_en_attente(db: Base, chemin: Path, lu: Lecture, empreinte: str, raisons: list[tuple[str, str]],
                      nom_original: str = "", joints: list[Path] | None = None) -> int:
    """Garde une copie du fichier et ce qui a été lu, pour vérifier plus tard (même après redémarrage)."""
    existante = db.valeur("SELECT id FROM factures_attente WHERE empreinte = ?", (empreinte,))
    if existante is not None:
        db.modifier("factures_attente", existante, {"raisons": json.dumps(raisons, ensure_ascii=False)})
        return existante
    relatif = achats.copier_fichier(Path(chemin), "attente", "attente")
    copies = [achats.copier_fichier(Path(j), "attente", "attente") for j in joints or []]
    return db.inserer("factures_attente", {
        "fichiers_joints": json.dumps(copies) if copies else None,
        "fichier": relatif, "nom_original": nom_original or Path(chemin).name, "empreinte": empreinte,
        "texte": lu.texte, "methode": lu.methode, "pages": lu.pages, "avertissement": lu.avertissement,
        "raisons": json.dumps(raisons, ensure_ascii=False), "ajoute_le": maintenant()})


def en_attente(db: Base) -> list:
    return db.tous("SELECT * FROM factures_attente ORDER BY id")


def nombre_en_attente(db: Base) -> int:
    return db.valeur("SELECT COUNT(*) FROM factures_attente", defaut=0)


def relire_attente(attente) -> tuple[Path, Lecture, Extraction, str, list[tuple[str, str]]]:
    """(chemin, lecture, extraction, empreinte, raisons) d'une facture en attente, sans refaire l'OCR."""
    lu = Lecture(attente["texte"] or "", attente["methode"] or "aucune", attente["pages"] or 1,
                 attente["avertissement"] or "")
    return (chemins.absolu(attente["fichier"]), lu, extraire(lu.texte), attente["empreinte"] or "",
            [tuple(r) for r in json.loads(attente["raisons"] or "[]")])


def joints_attente(attente) -> list[Path]:
    """Autres captures d'une même commande gardées avec une facture en attente."""
    return [chemins.absolu(r) for r in json.loads(attente["fichiers_joints"] or "[]")] \
        if "fichiers_joints" in attente.keys() else []


@tout_ou_rien
def retirer_attente(db: Base, attente_id: int) -> None:
    attente = db.lire("factures_attente", attente_id)
    if attente:
        achats._effacer(attente["fichier"])
        for relatif in json.loads(attente["fichiers_joints"] or "[]"):
            achats._effacer(relatif)
        db.supprimer("factures_attente", attente_id)


def mode_automatique(db: Base) -> bool:
    """Réglage « Mode automatique » des Paramètres (activé par défaut)."""
    return db.param_oui("factures_auto", True)
