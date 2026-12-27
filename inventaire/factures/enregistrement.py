"""Enregistrement d'une facture vérifiée : copie du fichier, magasin, achats, colis.

Rien n'est écrit dans la base avant l'appel à `enregistrer`, c'est-à-dire avant que
l'utilisateur ait validé l'écran de vérification.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from .. import achats, colis
from ..base import Base, maintenant, tout_ou_rien
from ..outils import date_fr, euro
from ..langues import tr


def empreinte(chemin: Path | str) -> str:
    """Empreinte du fichier : deux fichiers identiques ont la même."""
    from .. import securite
    with achats.fichier_lisible(chemin):
        if securite.est_chiffre(chemin):             # facture déjà rangée (chiffrée) : empreinte du contenu
            return hashlib.sha256(securite.lire_octets(chemin)).hexdigest()
        with open(chemin, "rb") as f:
            return hashlib.file_digest(f, "sha256").hexdigest()


def chercher_doublons(db: Base, numero_facture: str = "", total: float | None = None,
                      date_iso: str | None = None, empreinte_fichier: str = "") -> list[str]:
    """Messages d'avertissement si la facture semble déjà enregistrée (liste vide sinon)."""
    messages, vues = [], set()

    def ajouter(ligne, raison: str) -> None:
        if ligne["id"] in vues:
            return
        vues.add(ligne["id"])
        description = " · ".join(x for x in (
            ligne["magasin"] or tr("magasin inconnu"), date_fr(ligne["date_facture"]),
            euro(ligne["total_ttc"]) if ligne["total_ttc"] is not None else "") if x)
        messages.append(f"{raison} : {description}")

    requete = ("SELECT f.id, f.date_facture, f.total_ttc, m.nom AS magasin FROM factures f "
               "LEFT JOIN magasins m ON m.id = f.magasin_id WHERE ")
    if empreinte_fichier:
        for l in db.tous(requete + "f.empreinte = ?", (empreinte_fichier,)):
            ajouter(l, tr("Ce fichier a déjà été enregistré"))
    numero = (numero_facture or "").strip()
    if numero:
        for l in db.tous(requete + "f.numero_facture = ? COLLATE NOCASE", (numero,)):
            ajouter(l, tr("Une facture porte déjà le numéro {0}", numero))
    if total is not None and date_iso:
        for l in db.tous(requete + "f.date_facture = ? AND ABS(f.total_ttc - ?) < 0.005", (date_iso, total)):
            ajouter(l, tr("Une facture du même montant et de la même date existe déjà"))
    return messages


@dataclass
class LigneSaisie:
    nom: str
    quantite: int = 1
    prix: float | None = None
    categorie_id: int | None = None


@dataclass
class Saisie:
    """Ce que l'utilisateur a validé sur l'écran de vérification."""
    fichier: Path | None
    magasin: str = ""
    adresse: str = ""
    telephone: str = ""
    email: str = ""
    site: str = ""
    date: str | None = None            # AAAA-MM-JJ
    numero_facture: str = ""
    numero_commande: str = ""
    total: float | None = None
    tva: float | None = None
    moyen_paiement: str = ""
    numero_suivi: str = ""
    en_ligne: bool = False
    occasion: bool = False
    categorie_id: int | None = None
    lignes: list[LigneSaisie] = field(default_factory=list)
    un_achat_par_ligne: bool = True
    nom_achat: str = ""                # nom de l'achat unique
    suivre_colis: bool = True
    texte: str = ""


@dataclass
class Resultat:
    facture_id: int
    achat_ids: list[int]
    magasin_id: int | None
    colis_id: int | None
    colis_cree: bool = False          # faux : ce colis était déjà suivi avant (il survit à une annulation)


@tout_ou_rien
def enregistrer(db: Base, saisie: Saisie) -> Resultat:
    magasin_id = None
    if saisie.magasin.strip():
        magasin_id = db.completer_magasin(saisie.magasin, adresse=saisie.adresse, telephone=saisie.telephone,
                                          email=saisie.email, site=saisie.site)

    lignes = [l for l in saisie.lignes if l.nom.strip()]
    # Version 1.7 : les articles d'une même commande restent liés (une commande existante du même numéro est
    # reprise : deuxième facture d'une commande livrée en plusieurs envois).
    from . import commandes, decoupage
    commande_id = None
    numero_commande = saisie.numero_commande.strip()
    if numero_commande or (saisie.un_achat_par_ligne and len(lignes) > 1):
        commande_id, _ = commandes.commande_pour(db, magasin_id, numero_commande, saisie.date)
    contenu = decoupage.Document("facture", [1], saisie.texte, decoupage.Extraction(
        magasin=saisie.magasin, total=saisie.total, numero_facture=saisie.numero_facture.strip(),
        date=date.fromisoformat(saisie.date) if saisie.date else None),
        [decoupage.Article(l.nom.strip(), max(1, l.quantite), l.prix) for l in lignes])

    facture_id = db.inserer("factures", {
        "nom_original": achats.nom_d_origine(saisie.fichier) if saisie.fichier else None,
        "empreinte": empreinte(saisie.fichier) if saisie.fichier else None,
        "magasin_id": magasin_id, "date_facture": saisie.date,
        "numero_facture": saisie.numero_facture.strip(), "numero_commande": numero_commande,
        "total_ttc": saisie.total, "tva": saisie.tva, "moyen_paiement": saisie.moyen_paiement,
        "numero_suivi": colis.nettoyer_numero(saisie.numero_suivi), "texte": saisie.texte,
        "cree_le": maintenant(), "commande_id": commande_id, "nature": "facture",
        "signature": decoupage.signature(contenu)})
    if saisie.fichier:
        annee = (saisie.date or maintenant())[:4]
        relatif = achats.copier_fichier(saisie.fichier, f"factures/{annee}", f"{facture_id:05d}")
        db.modifier("factures", facture_id, {"fichier": relatif})

    commun = {
        "date_achat": saisie.date, "magasin_id": magasin_id, "numero_commande": numero_commande,
        "moyen_paiement": saisie.moyen_paiement, "en_ligne": saisie.en_ligne, "occasion": saisie.occasion,
        "etat": "en service",
        # La réception sert aux délais (retour 14 jours, garantie). Inconnue sur une facture : on prend sa date ;
        # pour un achat à distance c'est une estimation « à confirmer » (la livraison du colis la corrigera).
        "date_reception": saisie.date, "reception_a_confirmer": 1 if saisie.en_ligne and saisie.date else 0,
        "commande_id": commande_id,
    }
    achat_ids = []
    if saisie.un_achat_par_ligne and lignes:
        somme = sum(l.prix or 0 for l in lignes)
        for l in lignes:
            tva = round(saisie.tva * (l.prix or 0) / somme, 2) if saisie.tva and somme > 0 else None
            nom = f"{l.quantite} × {l.nom.strip()}" if l.quantite > 1 else l.nom.strip()
            achat_ids.append(achats.enregistrer(db, {
                **commun, "nom": nom, "prix_ttc": l.prix, "tva": tva, "quantite": max(1, l.quantite),
                "prix_unitaire": round(l.prix / max(1, l.quantite), 2) if l.prix is not None else None,
                "titre_facture": l.nom.strip(), "categorie_id": l.categorie_id or saisie.categorie_id}))
    else:
        nom = saisie.nom_achat.strip() or (lignes[0].nom.strip() if lignes else "") \
            or tr("Achat {0}", saisie.magasin).strip()
        prix = saisie.total if saisie.total is not None else (sum(l.prix or 0 for l in lignes) or None)
        notes = ""
        if len(lignes) > 1:
            notes = tr("Articles de la facture :\n") + "\n".join(
                f"- {l.quantite} × {l.nom.strip()}" + (f" : {euro(l.prix)}" if l.prix is not None else "")
                for l in lignes)
        categorie = saisie.categorie_id or next((l.categorie_id for l in lignes if l.categorie_id), None)
        achat_ids.append(achats.enregistrer(db, {
            **commun, "nom": nom, "prix_ttc": prix, "tva": saisie.tva, "categorie_id": categorie, "notes": notes}))

    for achat_id in achat_ids:
        db.executer("INSERT OR IGNORE INTO achat_factures (achat_id, facture_id) VALUES (?, ?)",
                    (achat_id, facture_id))

    colis_id, colis_cree = None, False
    numero = colis.nettoyer_numero(saisie.numero_suivi)
    if saisie.suivre_colis and numero and achat_ids:
        nom_colis = db.lire("achats", achat_ids[0])["nom"]
        try:
            colis_id = colis.ajouter(db, numero, nom_colis[:60], achat_ids[0])
            colis_cree = True
        except colis.ColisExistant:
            existant = db.un("SELECT id, achat_id FROM colis WHERE numero_suivi = ?", (numero,))
            colis_id = existant["id"]
            if not existant["achat_id"]:
                db.modifier("colis", colis_id, {"achat_id": achat_ids[0]})
        except colis.NumeroInvalide:
            colis_id = None
    return Resultat(facture_id, achat_ids, magasin_id, colis_id, colis_cree)


@tout_ou_rien
def joindre_fichier(db: Base, achat_id: int, fichier: Path | str) -> int:
    """Facture ajoutée depuis la fiche d'un achat : le fichier est copié dans le dossier de l'appli et lié
    à l'achat (sans lecture automatique : celle-ci se fait depuis la page Factures). Renvoie son identifiant.
    Un fichier déjà enregistré n'est pas copié une seconde fois : la facture existante est liée."""
    fichier = Path(fichier)
    signature = empreinte(fichier)
    existante = db.valeur("SELECT id FROM factures WHERE empreinte = ?", (signature,))
    if existante is None:
        achat = db.lire("achats", achat_id)
        existante = db.inserer("factures", {
            "nom_original": fichier.name, "empreinte": signature, "magasin_id": achat["magasin_id"],
            "date_facture": achat["date_achat"], "numero_commande": achat["numero_commande"],
            "total_ttc": achat["prix_ttc"], "cree_le": maintenant()})
        annee = (achat["date_achat"] or maintenant())[:4]
        relatif = achats.copier_fichier(fichier, f"factures/{annee}", f"{existante:05d}")
        db.modifier("factures", existante, {"fichier": relatif})
    db.executer("INSERT OR IGNORE INTO achat_factures (achat_id, facture_id) VALUES (?, ?)", (achat_id, existante))
    return existante


@tout_ou_rien
def supprimer_facture(db: Base, facture_id: int) -> None:
    """Supprime la facture et son fichier. Les achats liés sont conservés. Un fichier qui contient aussi
    d'autres factures (plusieurs factures dans un même PDF) est gardé tant qu'une d'elles existe."""
    facture = db.lire("factures", facture_id)
    if facture is None:
        return
    partage = facture["fichier"] and db.valeur("SELECT COUNT(*) FROM factures WHERE fichier = ? AND id != ?",
                                               (facture["fichier"], facture_id), 0)
    if not partage:
        achats._effacer(facture["fichier"])
    db.supprimer("factures", facture_id)


def lister(db: Base) -> list:
    return db.tous(
        "SELECT f.*, m.nom AS magasin, "
        "(SELECT GROUP_CONCAT(a.nom, ' · ') FROM achats a JOIN achat_factures af ON af.achat_id = a.id "
        " WHERE af.facture_id = f.id) AS achats, "
        "(SELECT COUNT(*) FROM achat_factures af WHERE af.facture_id = f.id) AS nb_achats "
        "FROM factures f LEFT JOIN magasins m ON m.id = f.magasin_id "
        "ORDER BY COALESCE(f.date_facture, '') DESC, f.id DESC")
