"""Rappels (avec répétition et report), abonnements et calendrier qui regroupe tout."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta

from . import achats, regles
from .base import ETATS_POSSEDES, Base
from .outils import en_date, euro
from .langues import tr

REPORTS = {"1 h": timedelta(hours=1), "Demain": timedelta(days=1), "1 semaine": timedelta(days=7)}
TYPES_LIEN = {"": tr("Aucun"), "achat": tr("Un achat"), "garantie": tr("Une garantie"), "document": tr("Un document (facture)")}

_FORMAT = "%Y-%m-%d %H:%M"


def echeance(rappel) -> datetime:
    """Moment où le rappel doit sonner (en tenant compte d'un éventuel report)."""
    if rappel["reporte_a"]:
        try:
            return datetime.strptime(rappel["reporte_a"], _FORMAT)
        except ValueError:
            pass
    heure = rappel["heure"] or "09:00"
    try:
        return datetime.strptime(f"{rappel['date']} {heure}", _FORMAT)
    except ValueError:
        return datetime.strptime(f"{rappel['date']} 09:00", _FORMAT)


def a_sonner(db: Base, maintenant: datetime | None = None) -> list:
    """Rappels non faits dont l'heure est arrivée."""
    maintenant = maintenant or datetime.now()
    return [r for r in db.tous("SELECT * FROM rappels WHERE fait = 0 ORDER BY date, heure")
            if echeance(r) <= maintenant]


def du_jour(db: Base, jour: date | None = None) -> list:
    """Rappels non faits prévus aujourd'hui ou en retard."""
    jour = jour or date.today()
    fin = datetime.combine(jour, datetime.max.time())
    return [r for r in db.tous("SELECT * FROM rappels WHERE fait = 0 ORDER BY date, heure") if echeance(r) <= fin]


def reporter(db: Base, rappel_id: int, duree: timedelta, maintenant: datetime | None = None) -> datetime:
    """« Reporter » : le rappel sonnera de nouveau dans 1 h, demain ou dans 1 semaine."""
    quand = (maintenant or datetime.now()) + duree
    db.modifier("rappels", rappel_id, {"reporte_a": quand.strftime(_FORMAT)})
    return quand


def marquer_fait(db: Base, rappel_id: int) -> date | None:
    """« Fait » : un rappel répété passe à sa prochaine date, les autres sont terminés.

    Renvoie la prochaine date pour un rappel répété, None sinon.
    """
    rappel = db.lire("rappels", rappel_id)
    if rappel is None:
        return None
    suivante = regles.occurrence_suivante(en_date(rappel["date"]), rappel["repetition"])
    if suivante is None:
        db.modifier("rappels", rappel_id, {"fait": 1, "reporte_a": None})
        return None
    # On saute les occurrences déjà passées (appli fermée pendant longtemps).
    while suivante < date.today():
        suivante = regles.occurrence_suivante(suivante, rappel["repetition"])
    db.modifier("rappels", rappel_id, {"date": suivante.isoformat(), "reporte_a": None})
    return suivante


def libelle_lien(db: Base, rappel) -> str:
    """Texte « lié à ... » d'un rappel."""
    if not rappel["lie_type"] or not rappel["lie_id"]:
        return ""
    if rappel["lie_type"] in ("achat", "garantie"):
        achat = db.lire("achats", rappel["lie_id"])
        if achat is None:
            return ""
        prefixe = tr("Garantie de") if rappel["lie_type"] == "garantie" else tr("Achat :")
        return f"{prefixe} {achat['nom']}"
    facture = db.un("SELECT f.*, m.nom AS magasin FROM factures f LEFT JOIN magasins m ON m.id = f.magasin_id "
                    "WHERE f.id = ?", (rappel["lie_id"],))
    if facture is None:
        return ""
    return tr("Facture {0} {1}", facture['magasin'] or '', facture['numero_facture'] or '').strip()


# --- Abonnements --------------------------------------------------------------------------

def totaux_abonnements(db: Base, jour: date | None = None) -> dict:
    """Coût mensuel et annuel des abonnements encore actifs."""
    jour = jour or date.today()
    mensuel = 0.0
    for a in db.tous("SELECT * FROM abonnements"):
        fin = en_date(a["date_resiliation"])
        if fin and fin < jour:
            continue
        mensuel += regles.cout_mensuel(a["montant"], a["frequence"])
    return {"mensuel": round(mensuel, 2), "annuel": round(mensuel * 12, 2)}


def avancer_abonnements(db: Base, jour: date | None = None) -> None:
    """Fait avancer la « prochaine date » des abonnements dont l'échéance est passée."""
    jour = jour or date.today()
    for a in db.tous("SELECT * FROM abonnements WHERE prochaine_date IS NOT NULL AND prochaine_date != ''"):
        prochaine = en_date(a["prochaine_date"])
        if prochaine is None or prochaine >= jour:
            continue
        fin = en_date(a["date_resiliation"])
        while prochaine < jour:
            suivante = regles.occurrence_suivante(prochaine, a["frequence"])
            if suivante is None:
                break
            prochaine = suivante
        if fin and prochaine > fin:
            continue
        db.modifier("abonnements", a["id"], {"prochaine_date": prochaine.isoformat()})


# --- Calendrier ---------------------------------------------------------------------------

@dataclass
class Evenement:
    jour: date
    type: str     # retour, garantie, colis, abonnement, rappel
    titre: str
    detail: str = ""
    court: str = ""   # texte abrégé pour les petites cases du calendrier (la couleur indique le type)


TYPES_EVENEMENT = {
    "retour": tr("Fin de retour"), "garantie": tr("Fin de garantie"), "colis": tr("Colis"),
    "abonnement": tr("Abonnement"), "rappel": tr("Rappel"), "pret": tr("Objet prêté"),
}


def evenements(db: Base, debut: date, fin: date) -> list[Evenement]:
    """Tout ce qui tombe entre deux dates : fins de retour et de garantie, colis, abonnements, rappels."""
    resultat: list[Evenement] = []
    marques = ", ".join("?" for _ in ETATS_POSSEDES)
    for a in db.tous(f"SELECT * FROM achats WHERE etat IN ({marques})", ETATS_POSSEDES):
        retour = achats.retour(a)
        if retour.fin and debut <= retour.fin <= fin and a["retour_statut"] in ("", "a_renvoyer"):
            resultat.append(Evenement(retour.fin, "retour", tr("Fin du délai de retour : {0}", a['nom']), court=a["nom"]))
        garantie = achats.garantie(a)
        if garantie.fin and debut <= garantie.fin <= fin:
            resultat.append(Evenement(garantie.fin, "garantie", tr("Fin de garantie : {0}", a['nom']), court=a["nom"]))
        retour_pret = en_date(a["pret_retour"])
        if a["etat"] == "prêté" and retour_pret and debut <= retour_pret <= fin:
            a_qui = tr(" (prêté à {0})", a['pret_a']) if a["pret_a"] else ""
            resultat.append(Evenement(retour_pret, "pret", tr("Récupérer : {0}{1}", a['nom'], a_qui), court=a["nom"]))
    for c in db.tous("SELECT * FROM colis WHERE simulation = 0"):
        nom = c["nom"] or c["numero_suivi"]
        if c["statut"] == "delivered":
            jour = en_date((c["statut_date"] or "")[:10])
            if jour and debut <= jour <= fin:
                resultat.append(Evenement(jour, "colis", tr("Colis livré : {0}", nom), court=nom))
        else:
            prevue = en_date((c["livraison_prevue"] or "")[:10])
            if prevue and debut <= prevue <= fin:
                resultat.append(Evenement(prevue, "colis", tr("Livraison prévue : {0}", nom), court=nom))
    for a in db.tous("SELECT * FROM abonnements WHERE prochaine_date IS NOT NULL AND prochaine_date != ''"):
        depart = en_date(a["prochaine_date"])
        if depart is None:
            continue
        limite = en_date(a["date_resiliation"])
        for jour in regles.occurrences(depart, a["frequence"], debut, fin, limite):
            resultat.append(Evenement(jour, "abonnement", f"{a['nom']} : {euro(a['montant'])}"))
        if limite and debut <= limite <= fin:
            resultat.append(Evenement(limite, "abonnement", tr("Résiliation de {0}", a['nom'])))
    for r in db.tous("SELECT * FROM rappels WHERE fait = 0"):
        depart = en_date(r["date"])
        if depart is None:
            continue
        for jour in regles.occurrences(depart, r["repetition"], debut, fin):
            resultat.append(Evenement(jour, "rappel", r["titre"], r["heure"] or ""))
    resultat.sort(key=lambda e: (e.jour, e.type, e.titre))
    return resultat
