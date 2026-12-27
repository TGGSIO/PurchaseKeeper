"""Achats : liste filtrée, ajout, duplication, suppression, photos, valeur de revente."""

from __future__ import annotations

import errno
from contextlib import contextmanager
from datetime import date
from pathlib import Path

from . import chemins, corbeille, regles, securite
from .base import ETATS_POSSEDES, Base, maintenant, tout_ou_rien
from .outils import nom_fichier_sur, sans_accents
from .langues import donnee, tr

# Champs modifiables d'un achat (dans l'ordre du formulaire).
CHAMPS = [
    "nom", "categorie_id", "marque", "modele", "numero_serie", "date_achat", "date_reception",
    "prix_ttc", "tva", "magasin_id", "numero_commande", "moyen_paiement", "en_ligne", "occasion",
    "garantie_commerciale_mois", "lieu_stockage", "etat", "notes", "lien", "valeur_manuelle",
    "etat_physique", "pret_a", "pret_retour", "reception_a_confirmer", "quantite", "champs_supposes",
    "titre_facture", "commande_id", "prix_unitaire", "part_frais", "lot",
    "valeur_manuelle_type", "valeur_manuelle_date", "valeur_manuelle_note", "montants_a_confirmer",
]


def supposes(achat) -> set[str]:
    """Champs remplis par une supposition (IA ou réglage par défaut), pas lus sur la facture."""
    texte = achat["champs_supposes"] if "champs_supposes" in achat.keys() else ""
    return {c for c in (texte or "").split(",") if c}


def definir_supposes(db: Base, achat_id: int, champs: set[str]) -> None:
    db.modifier("achats", achat_id, {"champs_supposes": ",".join(sorted(champs))})

MOYENS_PAIEMENT = ["Carte bancaire", "PayPal", "Virement", "Espèces", "Chèque", "Apple Pay", "Google Pay",
                   "Paiement en plusieurs fois", "Carte cadeau", "Paiement à la livraison", "Autre"]

# Chaque achat est lu avec sa catégorie, son magasin, l'estimation en ligne RETENUE (colonnes est_*, celle
# que j'ai choisi d'utiliser) et la dernière estimation calculée (colonnes prop_*, une simple proposition).
_SELECT = """
SELECT a.*, c.nom AS categorie, c.depreciation AS depreciation, m.nom AS magasin,
       e.valeur AS est_valeur, e.bas AS est_bas, e.haut AS est_haut, e.date AS est_date,
       e.confiance AS est_confiance, e.nb_annonces AS est_annonces, e.nb_sources AS est_sources,
       e.fiabilite AS est_fiabilite,
       p.id AS prop_id, p.valeur AS prop_valeur, p.bas AS prop_bas, p.haut AS prop_haut, p.date AS prop_date,
       p.fiabilite AS prop_fiabilite, p.raison AS prop_raison, p.nb_annonces AS prop_prix,
       p.nb_sources AS prop_sources
FROM achats a
LEFT JOIN categories c ON c.id = a.categorie_id
LEFT JOIN magasins m ON m.id = a.magasin_id
LEFT JOIN estimations e ON e.id = a.estimation_retenue
LEFT JOIN estimations p ON p.id = (SELECT MAX(e2.id) FROM estimations e2 WHERE e2.achat_id = a.id)
"""


def lister(db: Base, recherche: str = "", categorie_id: int | None = None, magasin_id: int | None = None,
           annee: int | None = None, etat: str | None = None, occasion: bool | None = None,
           projet_id: int | str | None = None) -> list:
    """Achats correspondant aux filtres. La recherche ignore les accents et la casse ; « projet:Clio » dans la
    recherche ne garde que les achats des projets dont le nom contient « Clio » (« projet:sans » : sans projet).
    `projet_id` : un projet, ou « sans » pour les achats sans projet."""
    from . import projets                                  # import ici : projets utilise ce module
    recherche, filtre_projet = projets.extraire_filtre(recherche)
    conditions, params = [], []
    if projet_id == "sans":
        conditions.append("a.id NOT IN (SELECT achat_id FROM achat_projets)")
    elif projet_id:
        conditions.append("a.id IN (SELECT achat_id FROM achat_projets WHERE projet_id = ?)")
        params.append(projet_id)
    if categorie_id:
        conditions.append("a.categorie_id = ?")
        params.append(categorie_id)
    if magasin_id:
        conditions.append("a.magasin_id = ?")
        params.append(magasin_id)
    if annee:
        conditions.append("substr(a.date_achat, 1, 4) = ?")
        params.append(str(annee))
    if etat:
        conditions.append("a.etat = ?")
        params.append(etat)
    if occasion is not None:
        conditions.append("a.occasion = ?")
        params.append(1 if occasion else 0)
    mots = sans_accents(recherche).split()
    if mots:
        trouves = ",".join(str(i) for i in _contenant(db, mots))
        conditions.append(f"a.id IN ({trouves})")
    sql = _SELECT + (" WHERE " + " AND ".join(conditions) if conditions else "")
    sql += " ORDER BY COALESCE(a.date_achat, '') DESC, a.id DESC"
    lignes = db.tous(sql, params)
    if filtre_projet:
        ids = projets.achats_correspondants(db, filtre_projet)
        lignes = [a for a in lignes if a["id"] in ids]
    return lignes


def _contenant(db: Base, mots: list[str]) -> list[int]:
    """Achats dont un des textes contient chacun des mots (sans accents ni majuscules)."""
    trouves = []
    for ident, texte, categorie, etat in db.cx.execute(
            "SELECT a.id, IFNULL(a.nom,'')||' '||IFNULL(a.marque,'')||' '||IFNULL(a.modele,'')||' '||"
            "IFNULL(a.numero_serie,'')||' '||IFNULL(c.nom,'')||' '||IFNULL(m.nom,'')||' '||"
            "IFNULL(a.numero_commande,'')||' '||IFNULL(a.lieu_stockage,'')||' '||IFNULL(a.notes,'')||' '||"
            "IFNULL(a.etat,''), c.nom, a.etat FROM achats a LEFT JOIN categories c ON c.id = a.categorie_id "
            "LEFT JOIN magasins m ON m.id = a.magasin_id"):
        texte = sans_accents(f"{texte} {donnee(categorie)} {donnee(etat)}")
        if all(mot in texte for mot in mots):
            trouves.append(ident)
    return trouves


def lire(db: Base, achat_id: int):
    return db.un(_SELECT + " WHERE a.id = ?", (achat_id,))


def annees(db: Base) -> list[int]:
    lignes = db.tous("SELECT DISTINCT substr(date_achat, 1, 4) AS an FROM achats "
                     "WHERE date_achat IS NOT NULL AND date_achat != '' ORDER BY an DESC")
    return [int(l["an"]) for l in lignes if (l["an"] or "").isdigit()]


def enregistrer(db: Base, donnees: dict, achat_id: int | None = None) -> int:
    """Crée ou modifie un achat. Seuls les champs connus sont pris en compte."""
    propres = {c: donnees[c] for c in CHAMPS if c in donnees}
    for champ in ("en_ligne", "occasion"):
        if champ in propres:
            propres[champ] = 1 if propres[champ] else 0
    propres["modifie_le"] = maintenant()
    if achat_id is None:
        propres.setdefault("nom", tr("Sans nom"))
        propres["cree_le"] = propres["modifie_le"]
        return db.inserer("achats", propres)
    db.modifier("achats", achat_id, propres)
    return achat_id


@tout_ou_rien
def dupliquer(db: Base, achat_id: int) -> int:
    """Copie un achat (sans numéro de série, photos, factures, retour ni vente)."""
    source = db.lire("achats", achat_id)
    copie = {c: source[c] for c in CHAMPS if c not in ("numero_serie", "valeur_manuelle", "pret_a", "pret_retour",
                                                       "commande_id", "part_frais", "valeur_manuelle_type",
                                                       "valeur_manuelle_date", "valeur_manuelle_note")}
    copie["nom"] = tr("{0} (copie)", source['nom'])
    if copie["etat"] in ("vendu", "donné", "prêté"):
        copie["etat"] = "en service"
    return enregistrer(db, copie)


@tout_ou_rien
def supprimer(db: Base, achat_id: int) -> None:
    """Supprime l'achat et ses photos. Les factures restent dans la section Factures."""
    for photo in db.tous("SELECT fichier FROM photos WHERE achat_id = ?", (achat_id,)):
        _effacer(photo["fichier"])
    for piece in db.tous("SELECT p.fichier FROM sav_pieces p JOIN sav_dossiers d ON d.id = p.dossier_id "
                         "WHERE d.achat_id = ?", (achat_id,)):
        _effacer(piece["fichier"])
    for document in db.tous("SELECT fichier FROM documents WHERE achat_id = ?", (achat_id,)):
        _effacer(document["fichier"])
    db.supprimer("achats", achat_id)


def _effacer(relatif: str | None) -> None:
    chemin = chemins.absolu(relatif)
    if chemin and chemin.is_file():
        corbeille.effacer(chemin)          # mis de côté pendant une suppression annulable


class CopieImpossible(OSError):
    """Un fichier choisi ne peut pas être lu ou rangé : le texte est prêt à être montré."""


@contextmanager
def fichier_lisible(source: Path | str):
    """Traduit une erreur de disque en une phrase simple (clé USB retirée, disque plein...)."""
    try:
        yield
    except CopieImpossible:
        raise
    except OSError as exc:
        if isinstance(exc, FileNotFoundError):
            raison = tr("fichier introuvable")
        elif exc.errno == errno.ENOSPC:
            raison = tr("il n'y a plus de place sur le disque")
        elif isinstance(exc, PermissionError):
            raison = tr("accès refusé")
        else:
            raison = exc.strerror or type(exc).__name__
        raise CopieImpossible(tr("« {0} » n'a pas pu être lu ou copié ({1}). Rien n'a été enregistré.",
                                 Path(source).name, raison)) from exc


def nom_d_origine(chemin: Path | str) -> str:
    """Nom du fichier tel que l'utilisateur l'a déposé, même après un passage par la file « À vérifier »."""
    chemin = Path(chemin)
    return chemin.name.removeprefix("attente_") if chemin.parent == chemins.dossier_donnees() / chemins.ATTENTE \
        else chemin.name


# --- fichiers liés ------------------------------------------------------------------------

def copier_fichier(source: Path, sous_dossier: str, prefixe: str) -> str:
    """Copie un fichier dans le dossier des données et renvoie son chemin relatif."""
    source = Path(source)
    dossier = chemins.dossier_donnees() / sous_dossier
    with fichier_lisible(source):
        dossier.mkdir(parents=True, exist_ok=True)
    nom = nom_fichier_sur(f"{prefixe}_{nom_d_origine(source)}")
    cible = dossier / nom
    numero = 1
    while cible.exists():
        cible = dossier / f"{Path(nom).stem}_{numero}{Path(nom).suffix}"
        numero += 1
    with fichier_lisible(source):
        securite.copier(source, cible)      # chiffré si la sécurité est active (déchiffré à la lecture s'il l'était)
    corbeille.copie(cible)                  # retiré si la suite de l'enregistrement échoue
    return cible.relative_to(chemins.dossier_donnees()).as_posix()


@tout_ou_rien
def ajouter_photo(db: Base, achat_id: int, source: Path) -> int:
    relatif = copier_fichier(source, "photos", f"achat{achat_id}")
    return db.inserer("photos", {"achat_id": achat_id, "fichier": relatif})


@tout_ou_rien
def supprimer_photo(db: Base, photo_id: int) -> None:
    photo = db.lire("photos", photo_id)
    if photo:
        _effacer(photo["fichier"])
        db.supprimer("photos", photo_id)


def photos(db: Base, achat_id: int) -> list:
    return db.tous("SELECT * FROM photos WHERE achat_id = ? ORDER BY id", (achat_id,))


def factures_liees(db: Base, achat_id: int) -> list:
    return db.tous("SELECT f.*, m.nom AS magasin FROM factures f "
                   "JOIN achat_factures af ON af.facture_id = f.id "
                   "LEFT JOIN magasins m ON m.id = f.magasin_id "
                   "WHERE af.achat_id = ? ORDER BY f.id", (achat_id,))


# --- garantie et revente ------------------------------------------------------------------

def garantie(achat, aujourd_hui: date | None = None) -> regles.InfoGarantie:
    return regles.info_garantie(achat["date_achat"], achat["date_reception"], bool(achat["occasion"]),
                                achat["garantie_commerciale_mois"], aujourd_hui)


def retour(achat, aujourd_hui: date | None = None) -> regles.InfoRetour:
    return regles.info_retour(bool(achat["en_ligne"]), achat["date_reception"], aujourd_hui)


def origine_valeur(achat) -> str:
    """D'où vient la valeur affichée : « manuelle », « en ligne » ou « calcul » (repli par dégressivité)."""
    if achat["valeur_manuelle"] is not None:
        return "manuelle"
    if "est_valeur" in achat.keys() and achat["est_valeur"] is not None:
        return "en ligne"
    return "calcul"


def valeur_calculee(db: Base, achat, aujourd_hui: date | None = None) -> float:
    """Valeur de repli : prix d'achat diminué chaque année selon la catégorie."""
    taux = achat["depreciation"] if achat["depreciation"] is not None else 15
    return regles.valeur_revente(
        achat["prix_ttc"], achat["date_achat"], taux, bool(achat["occasion"]),
        decote_initiale=db.param_nombre("decote_initiale", 10),
        plancher=db.param_nombre("valeur_plancher", 5),
        aujourd_hui=aujourd_hui)


def valeur_estimee(db: Base, achat, aujourd_hui: date | None = None) -> float:
    """Valeur de revente, dans cet ordre de préférence :

    1. le prix réel saisi à la main (offre reçue, valeur fixée…) : jamais remplacé par l'appli ;
    2. l'estimation en ligne que j'ai choisi d'utiliser (« Utiliser cette estimation »), qui continue
       de baisser doucement avec le temps (dégressivité de la catégorie) tant qu'elle n'est pas refaite ;
    3. à défaut, le calcul par dégressivité à partir du prix d'achat.
    Une estimation en ligne seulement proposée (colonnes prop_*) ne change jamais la valeur.
    """
    origine = origine_valeur(achat)
    if origine == "manuelle":
        return float(achat["valeur_manuelle"])
    if origine == "en ligne":
        taux = achat["depreciation"] if achat["depreciation"] is not None else 15
        # L'estimation en ligne est le prix d'UNE pièce : × la quantité achetée.
        quantite = max(1, achat["quantite"] or 1) if "quantite" in achat.keys() else 1
        return regles.vieillir_estimation(achat["est_valeur"] * quantite, achat["est_date"], taux, aujourd_hui)
    return valeur_calculee(db, achat, aujourd_hui)


def noter_valeur(db: Base, achat_id: int, valeur: float, origine: str, quand: str | None = None) -> None:
    """Ajoute un point à l'historique de valeur de l'objet."""
    db.inserer("valeurs_historique", {"achat_id": achat_id, "date": quand or maintenant(),
                                      "valeur": round(valeur, 2), "origine": origine})


def historique_valeur(db: Base, achat_id: int) -> list:
    return db.tous("SELECT * FROM valeurs_historique WHERE achat_id = ? ORDER BY date, id", (achat_id,))


TYPES_PRIX_REEL = ["Offre reçue", "Prix de vente constaté", "Valeur fixée à la main", "Autre"]


@tout_ou_rien
def definir_valeur_manuelle(db: Base, achat_id: int, valeur: float | None, type_prix: str = "Valeur fixée à la main",
                            quand: str | None = None, note: str = "") -> None:
    """Prix réel ou valeur verrouillée à la main (None : retour à l'estimation automatique).

    Il devient prioritaire sur tout le reste et sert de référence au contrôle des estimations en ligne.
    """
    db.modifier("achats", achat_id, {
        "valeur_manuelle": valeur, "modifie_le": maintenant(),
        "valeur_manuelle_type": type_prix if valeur is not None else None,
        "valeur_manuelle_date": (quand or date.today().isoformat()) if valeur is not None else None,
        "valeur_manuelle_note": (note or None) if valeur is not None else None})
    if valeur is not None:
        noter_valeur(db, achat_id, valeur, "manuelle")


def possedes(db: Base) -> list:
    """Objets encore à moi (ni vendus, ni donnés, ni renvoyés et remboursés)."""
    marques = ", ".join("?" for _ in ETATS_POSSEDES)
    return db.tous(_SELECT + f" WHERE a.etat IN ({marques}) AND a.retour_statut NOT IN "
                   "('renvoye', 'remboursement_attendu', 'rembourse') "
                   "ORDER BY a.prix_ttc DESC", ETATS_POSSEDES)


def marquer_vendu(db: Base, achat_id: int, prix: float, date_vente: str, plateforme: str, frais: float) -> float:
    achat = db.lire("achats", achat_id)
    db.modifier("achats", achat_id, {
        "etat": "vendu", "vente_prix": prix, "vente_date": date_vente,
        "vente_plateforme": plateforme, "vente_frais": frais, "modifie_le": maintenant()})
    return regles.resultat_vente(achat["prix_ttc"], prix, frais)


def annuler_vente(db: Base, achat_id: int) -> None:
    db.modifier("achats", achat_id, {
        "etat": "en service", "vente_prix": None, "vente_date": None,
        "vente_plateforme": None, "vente_frais": None, "modifie_le": maintenant()})
