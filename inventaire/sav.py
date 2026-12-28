"""Dossiers SAV et fiche « Si ça tombe en panne »."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from . import achats
from .base import Base, maintenant, tout_ou_rien
from .outils import date_fr
from .langues import donnee, tr

STATUTS = ["ouvert", "envoyé", "en réparation", "remplacé", "remboursé", "clos"]
STATUTS_TERMINES = ("remplacé", "remboursé", "clos")


def _historique(db: Base, dossier_id: int, texte: str) -> None:
    db.inserer("sav_historique", {"dossier_id": dossier_id, "date": maintenant(), "texte": texte})


@tout_ou_rien
def creer(db: Base, achat_id: int, date_panne: str | None, description: str) -> int:
    dossier_id = db.inserer("sav_dossiers", {
        "achat_id": achat_id, "date_panne": date_panne, "description": description.strip(),
        "statut": "ouvert", "cree_le": maintenant()})
    _historique(db, dossier_id, tr("Dossier ouvert"))
    return dossier_id


@tout_ou_rien
def modifier(db: Base, dossier_id: int, donnees: dict) -> None:
    """Met à jour le dossier ; un changement de statut est noté dans l'historique."""
    avant = db.lire("sav_dossiers", dossier_id)
    permis = {c: v for c, v in donnees.items()
              if c in ("date_panne", "description", "date_envoi", "numero_dossier", "statut")}
    db.modifier("sav_dossiers", dossier_id, permis)
    if "statut" in permis and permis["statut"] != avant["statut"]:
        _historique(db, dossier_id, tr("Statut : {0} → {1}", donnee(avant['statut']), donnee(permis['statut'])))
        etat = {"ouvert": "en panne", "envoyé": "en réparation", "en réparation": "en réparation",
                "remplacé": "en service"}.get(permis["statut"])
        if etat:
            db.modifier("achats", avant["achat_id"], {"etat": etat, "modifie_le": maintenant()})


def ajouter_note(db: Base, dossier_id: int, texte: str) -> None:
    if texte.strip():
        _historique(db, dossier_id, texte.strip())


@tout_ou_rien
def ajouter_piece(db: Base, dossier_id: int, source: Path) -> int:
    relatif = achats.copier_fichier(source, "pieces", f"sav{dossier_id}")
    _historique(db, dossier_id, tr("Pièce jointe ajoutée : {0}", Path(source).name))
    return db.inserer("sav_pieces", {"dossier_id": dossier_id, "fichier": relatif,
                                     "nom_original": Path(source).name})


@tout_ou_rien
def supprimer_piece(db: Base, piece_id: int) -> None:
    piece = db.lire("sav_pieces", piece_id)
    if piece:
        achats._effacer(piece["fichier"])
        _historique(db, piece["dossier_id"], tr("Pièce jointe retirée : {0}",
                                                piece['nom_original'] or piece['fichier']))
        db.supprimer("sav_pieces", piece_id)


@tout_ou_rien
def supprimer(db: Base, dossier_id: int) -> None:
    for piece in db.tous("SELECT fichier FROM sav_pieces WHERE dossier_id = ?", (dossier_id,)):
        achats._effacer(piece["fichier"])
    db.supprimer("sav_dossiers", dossier_id)


def lister(db: Base, termines: bool | None = None) -> list:
    sql = ("SELECT d.*, a.nom AS objet, m.nom AS magasin FROM sav_dossiers d "
           "JOIN achats a ON a.id = d.achat_id LEFT JOIN magasins m ON m.id = a.magasin_id ")
    marques = ", ".join("?" for _ in STATUTS_TERMINES)
    if termines is True:
        sql += f"WHERE d.statut IN ({marques}) "
    elif termines is False:
        sql += f"WHERE d.statut NOT IN ({marques}) "
    params = STATUTS_TERMINES if termines is not None else ()
    return db.tous(sql + "ORDER BY d.id DESC", params)


def historique(db: Base, dossier_id: int) -> list:
    return db.tous("SELECT * FROM sav_historique WHERE dossier_id = ? ORDER BY id", (dossier_id,))


def pieces(db: Base, dossier_id: int) -> list:
    return db.tous("SELECT * FROM sav_pieces WHERE dossier_id = ? ORDER BY id", (dossier_id,))


def phrase_facture(jointe: bool = False) -> str:
    """Dans le message au magasin : la facture est disponible, ou jointe quand il part avec le dossier PDF."""
    return tr("La facture est jointe. Merci de m'indiquer la marche à suivre.") if jointe else \
        tr("Je tiens la facture à votre disposition. Merci de m'indiquer la marche à suivre.")


def avant_la_panne() -> str:
    return tr("Il présente le défaut suivant :")


def panne_a_decrire() -> str:
    """Dans le message au magasin : la ligne à remplacer par la panne."""
    return tr("[décrivez ici la panne et depuis quand elle est apparue]")


def fiche_panne(db: Base, achat_id: int, aujourd_hui: date | None = None) -> dict:
    """Tout ce qu'il faut sous la main quand un objet tombe en panne, avec un message SAV prêt à copier."""
    achat = achats.lire(db, achat_id)
    garantie = achats.garantie(achat, aujourd_hui)
    magasin = db.lire("magasins", achat["magasin_id"]) if achat["magasin_id"] else None
    factures = achats.factures_liees(db, achat_id)
    numero_facture = next((f["numero_facture"] for f in factures if f["numero_facture"]), "")

    designation = achat["nom"]
    precision = " ".join(x for x in (achat["marque"], achat["modele"]) if x)
    if precision and precision.lower() not in designation.lower():
        designation += f" ({precision})"
    details = [tr("- Article : {0}", designation)]
    if achat["numero_serie"]:
        details.append(tr("- Numéro de série : {0}", achat['numero_serie']))
    if achat["numero_commande"]:
        details.append(tr("- Numéro de commande : {0}", achat['numero_commande']))
    if numero_facture:
        details.append(tr("- Numéro de facture : {0}", numero_facture))
    if achat["date_achat"]:
        details.append(tr("- Date d'achat : {0}", date_fr(achat['date_achat'])))
    if achat["date_reception"]:
        details.append(tr("- Date de réception : {0}", date_fr(achat['date_reception'])))

    reference = tr(" (commande n° {0})", achat['numero_commande']) if achat["numero_commande"] else ""
    if garantie.active:
        objet = tr("Demande de prise en charge sous garantie - {0}{1}", achat['nom'], reference)
        demande = (
            tr("Cet article est couvert par la garantie jusqu'au {0}. Au titre de la garantie légale de "
               "conformité (articles L. 217-3 et suivants du Code de la consommation), je vous demande sa "
               "réparation ou son remplacement.", date_fr(garantie.fin)))
    else:
        objet = tr("Demande de réparation - {0}{1}", achat['nom'], reference)
        demande = (tr("La garantie étant terminée, pouvez-vous m'indiquer les possibilités de réparation "
                   "et m'adresser un devis ?"))
    message = "\n".join([
        tr("Objet : {0}", objet), "", tr("Bonjour,"), "",
        tr("J'ai acheté chez vous l'article suivant :"), *details, "",
        avant_la_panne(), panne_a_decrire(), "",
        demande, "",
        phrase_facture(), "",
        tr("Cordialement,"),
    ])
    return {"achat": achat, "garantie": garantie, "magasin": magasin, "factures": factures, "message": message}
