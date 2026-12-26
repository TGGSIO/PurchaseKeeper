"""Dossiers SAV et fiche « Si ça tombe en panne »."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from . import achats
from .base import Base, maintenant
from .outils import date_fr

STATUTS = ["ouvert", "envoyé", "en réparation", "remplacé", "remboursé", "clos"]
STATUTS_TERMINES = ("remplacé", "remboursé", "clos")


def _historique(db: Base, dossier_id: int, texte: str) -> None:
    db.inserer("sav_historique", {"dossier_id": dossier_id, "date": maintenant(), "texte": texte})


def creer(db: Base, achat_id: int, date_panne: str | None, description: str) -> int:
    dossier_id = db.inserer("sav_dossiers", {
        "achat_id": achat_id, "date_panne": date_panne, "description": description.strip(),
        "statut": "ouvert", "cree_le": maintenant()})
    _historique(db, dossier_id, "Dossier ouvert")
    return dossier_id


def modifier(db: Base, dossier_id: int, donnees: dict) -> None:
    """Met à jour le dossier ; un changement de statut est noté dans l'historique."""
    avant = db.lire("sav_dossiers", dossier_id)
    permis = {c: v for c, v in donnees.items()
              if c in ("date_panne", "description", "date_envoi", "numero_dossier", "statut")}
    db.modifier("sav_dossiers", dossier_id, permis)
    if "statut" in permis and permis["statut"] != avant["statut"]:
        _historique(db, dossier_id, f"Statut : {avant['statut']} → {permis['statut']}")
        etat = {"ouvert": "en panne", "envoyé": "en réparation", "en réparation": "en réparation",
                "remplacé": "en service"}.get(permis["statut"])
        if etat:
            db.modifier("achats", avant["achat_id"], {"etat": etat, "modifie_le": maintenant()})


def ajouter_note(db: Base, dossier_id: int, texte: str) -> None:
    if texte.strip():
        _historique(db, dossier_id, texte.strip())


def ajouter_piece(db: Base, dossier_id: int, source: Path) -> int:
    relatif = achats.copier_fichier(source, "pieces", f"sav{dossier_id}")
    _historique(db, dossier_id, f"Pièce jointe ajoutée : {Path(source).name}")
    return db.inserer("sav_pieces", {"dossier_id": dossier_id, "fichier": relatif,
                                     "nom_original": Path(source).name})


def supprimer_piece(db: Base, piece_id: int) -> None:
    piece = db.lire("sav_pieces", piece_id)
    if piece:
        achats._effacer(piece["fichier"])
        _historique(db, piece["dossier_id"], f"Pièce jointe retirée : {piece['nom_original'] or piece['fichier']}")
        db.supprimer("sav_pieces", piece_id)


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
    details = [f"- Article : {designation}"]
    if achat["numero_serie"]:
        details.append(f"- Numéro de série : {achat['numero_serie']}")
    if achat["numero_commande"]:
        details.append(f"- Numéro de commande : {achat['numero_commande']}")
    if numero_facture:
        details.append(f"- Numéro de facture : {numero_facture}")
    if achat["date_achat"]:
        details.append(f"- Date d'achat : {date_fr(achat['date_achat'])}")
    if achat["date_reception"]:
        details.append(f"- Date de réception : {date_fr(achat['date_reception'])}")

    reference = f" (commande n° {achat['numero_commande']})" if achat["numero_commande"] else ""
    if garantie.active:
        objet = f"Demande de prise en charge sous garantie - {achat['nom']}{reference}"
        demande = (
            f"Cet article est couvert par la garantie jusqu'au {date_fr(garantie.fin)}. "
            "Au titre de la garantie légale de conformité (articles L. 217-3 et suivants du Code de la "
            "consommation), je vous demande sa réparation ou son remplacement.")
    else:
        objet = f"Demande de réparation - {achat['nom']}{reference}"
        demande = ("La garantie étant terminée, pouvez-vous m'indiquer les possibilités de réparation "
                   "et m'adresser un devis ?")
    message = "\n".join([
        f"Objet : {objet}", "", "Bonjour,", "",
        "J'ai acheté chez vous l'article suivant :", *details, "",
        "Il présente le défaut suivant :", "[décrivez ici la panne et depuis quand elle est apparue]", "",
        demande, "",
        "Je tiens la facture à votre disposition. Merci de m'indiquer la marche à suivre.", "",
        "Cordialement,",
    ])
    return {"achat": achat, "garantie": garantie, "magasin": magasin, "factures": factures, "message": message}
