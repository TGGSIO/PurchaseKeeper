"""Règles de calcul : délai de retour, garanties, valeur de revente, répétitions.

Fonctions pures (aucun accès à la base), faciles à tester.
Ce sont des rappels indicatifs, pas des conseils juridiques.
"""

from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date, timedelta
from functools import lru_cache

from . import langues
from .outils import date_fr, en_date, pluriel
from .langues import tr

JOURS_RETRACTATION = 14
ALERTES_RETOUR = (7, 3, 1)        # jours avant la fin du délai de retour
ALERTES_GARANTIE = (60, 30, 7)    # jours avant la fin de la garantie
SEUIL_GARANTIE_ORANGE = 90


def ajouter_mois(d: date, mois: int) -> date:
    """Ajoute des mois en restant dans le mois d'arrivée (31 janvier + 1 mois = 28 ou 29 février).
    Une durée absurde (faute de frappe) s'arrête à la dernière date possible, sans erreur."""
    annees, m = divmod(d.month - 1 + mois, 12)
    annee, mois_final = d.year + annees, m + 1
    if annee > date.max.year:
        return date.max
    if annee < date.min.year:
        return date.min
    jour = min(d.day, calendar.monthrange(annee, mois_final)[1])
    return date(annee, mois_final, jour)


def duree_humaine(debut: date, fin: date) -> str:
    """« 1 an 3 mois », « 2 mois 5 jours », « 12 jours »."""
    if fin < debut:
        debut, fin = fin, debut
    mois_total = (fin.year - debut.year) * 12 + fin.month - debut.month
    if fin.day < debut.day:
        mois_total -= 1
    jours = (fin - ajouter_mois(debut, mois_total)).days
    ans, mois = divmod(mois_total, 12)
    morceaux = []
    if ans:
        morceaux.append(pluriel(ans, "an"))
    if mois:
        morceaux.append(tr("{0} mois", mois))
    if not ans and (jours or not mois):
        morceaux.append(pluriel(jours, "jour"))
    return " ".join(morceaux)


# --- Retours ------------------------------------------------------------------------------

@dataclass
class InfoRetour:
    applicable: bool          # achat à distance : le droit de rétractation existe
    fin: date | None          # dernier jour pour se rétracter
    jours_restants: int | None
    niveau: str               # aucun, attente, ok, orange, rouge, depasse
    texte: str

    @property
    def ouvert(self) -> bool:
        return self.jours_restants is not None and self.jours_restants >= 0


def fin_retractation(date_reception) -> date | None:
    """Dernier jour du délai : 14 jours à partir de la RÉCEPTION (le jour de réception ne compte pas)."""
    reception = en_date(date_reception)
    return reception + timedelta(days=JOURS_RETRACTATION) if reception else None


def info_retour(en_ligne: bool, date_reception, aujourd_hui: date | None = None) -> InfoRetour:
    aujourd_hui = aujourd_hui or date.today()
    if not en_ligne:
        return InfoRetour(False, None, None, "aucun",
                          tr("Achat en magasin : pas de droit de rétractation légal"))
    fin = fin_retractation(date_reception)
    if fin is None:
        return InfoRetour(True, None, None, "attente",
                          tr("Pas encore reçu : le délai de 14 jours n'a pas commencé"))
    jours = (fin - aujourd_hui).days
    if jours < 0:
        return InfoRetour(True, fin, jours, "depasse", tr("Délai dépassé"))
    if jours == 0:
        return InfoRetour(True, fin, jours, "rouge", tr("Dernier jour pour le retour !"))
    if jours <= 3:
        return InfoRetour(True, fin, jours, "rouge", tr("Plus que {0} !", pluriel(jours, 'jour')))
    if jours <= 7:
        return InfoRetour(True, fin, jours, "orange", tr("Plus que {0} jours !", jours))
    return InfoRetour(True, fin, jours, "ok", tr("Retour possible encore {0} jours", jours))


# --- Garanties ----------------------------------------------------------------------------

@dataclass(frozen=True)
class InfoGarantie:
    debut: date | None
    fin_legale: date | None
    fin_commerciale: date | None
    fin: date | None          # la plus tardive des deux
    jours_restants: int | None
    niveau: str               # inconnue, ok, orange, rouge
    texte: str

    @property
    def active(self) -> bool:
        return self.jours_restants is not None and self.jours_restants >= 0


def info_garantie(date_achat, date_reception, occasion: bool, mois_commerciale: int | None = None,
                  aujourd_hui: date | None = None) -> InfoGarantie:
    """Garantie légale de conformité : 2 ans (neuf) ou 1 an (occasion) à partir de la réception.

    Sans date de réception, on part de la date d'achat. La garantie commerciale éventuelle
    s'ajoute à part ; la date retenue est la plus tardive des deux.
    """
    return _info_garantie(date_achat, date_reception, bool(occasion), mois_commerciale, aujourd_hui or date.today(),
                          langues.langue)


@lru_cache(maxsize=16384)
def _info_garantie(date_achat, date_reception, occasion: bool, mois_commerciale: int | None, aujourd_hui: date,
                   _langue: str) -> InfoGarantie:
    """Une page demande la même garantie plusieurs fois (texte, couleur, tri) : elle n'est calculée qu'une fois."""
    debut = en_date(date_reception) or en_date(date_achat)
    if debut is None:
        return InfoGarantie(None, None, None, None, None, "inconnue", tr("Date d'achat inconnue"))
    fin_legale = ajouter_mois(debut, 12 if occasion else 24)
    fin_commerciale = ajouter_mois(debut, int(mois_commerciale)) if mois_commerciale else None
    fin = max(fin_legale, fin_commerciale) if fin_commerciale else fin_legale
    jours = (fin - aujourd_hui).days
    if jours < 0:
        return InfoGarantie(debut, fin_legale, fin_commerciale, fin, jours, "rouge",
                            tr("Garantie expirée depuis le {0}", date_fr(fin)))
    reste = tr("dernier jour") if jours == 0 else tr("il reste {0}", duree_humaine(aujourd_hui, fin))
    niveau = "orange" if jours < SEUIL_GARANTIE_ORANGE else "ok"
    return InfoGarantie(debut, fin_legale, fin_commerciale, fin, jours, niveau,
                        tr("Garantie jusqu'au {0} ({1})", date_fr(fin), reste))


def oublier() -> None:
    """Appli verrouillée : plus aucune date en mémoire."""
    _info_garantie.cache_clear()


# --- Revente ------------------------------------------------------------------------------

def valeur_revente(prix: float | None, date_achat, taux_annuel: float, occasion: bool = False,
                   decote_initiale: float = 10.0, plancher: float = 5.0,
                   aujourd_hui: date | None = None) -> float:
    """Valeur de revente estimée.

    - un objet neuf perd `decote_initiale` % dès qu'il est déballé ;
    - puis `taux_annuel` % de sa valeur chaque année (dégressif : la perte ralentit avec le temps) ;
    - la valeur ne descend jamais sous `plancher` % du prix d'achat ;
    - un taux de 100 % veut dire « ne se revend pas » (abonnements).
    """
    if not prix or prix <= 0 or taux_annuel >= 100:
        return 0.0
    aujourd_hui = aujourd_hui or date.today()
    achat = en_date(date_achat)
    age = max(0, (aujourd_hui - achat).days) / 365.25 if achat else 0.0
    valeur = prix * (1 - max(0.0, taux_annuel) / 100) ** age
    if not occasion:
        valeur *= 1 - decote_initiale / 100
    return round(max(valeur, prix * plancher / 100), 2)


def vieillir_estimation(valeur: float, date_estimation, taux_annuel: float,
                        aujourd_hui: date | None = None) -> float:
    """Une estimation en ligne ancienne continue de baisser au rythme de sa catégorie."""
    aujourd_hui = aujourd_hui or date.today()
    quand = en_date((date_estimation or "")[:10])
    age = max(0, (aujourd_hui - quand).days) / 365.25 if quand else 0.0
    if taux_annuel >= 100:
        return round(valeur, 2)
    return round(valeur * (1 - max(0.0, taux_annuel) / 100) ** age, 2)


def resultat_vente(prix_achat: float | None, prix_vente: float | None, frais: float | None) -> float:
    """Gain (positif) ou perte (négatif) réels après une vente."""
    return round((prix_vente or 0) - (frais or 0) - (prix_achat or 0), 2)


# --- Répétitions --------------------------------------------------------------------------

REPETITIONS = {"aucune": tr("Aucune"), "semaine": tr("Chaque semaine"), "mois": tr("Chaque mois"), "an": tr("Chaque année")}
FREQUENCES = {"hebdomadaire": tr("Chaque semaine"), "mensuel": tr("Chaque mois"),
              "trimestriel": tr("Tous les 3 mois"), "annuel": tr("Chaque année")}


def occurrence_suivante(d: date, repetition: str) -> date | None:
    """Date suivante d'un rappel ou d'un abonnement. None s'il ne se répète pas."""
    if repetition in ("semaine", "hebdomadaire"):
        return d + timedelta(days=7)
    if repetition in ("mois", "mensuel"):
        return ajouter_mois(d, 1)
    if repetition == "trimestriel":
        return ajouter_mois(d, 3)
    if repetition in ("an", "annuel"):
        return ajouter_mois(d, 12)
    return None


def occurrences(depart: date, repetition: str, debut: date, fin: date, limite: date | None = None) -> list[date]:
    """Toutes les dates d'une répétition comprises entre `debut` et `fin` (inclus)."""
    pas_mois = {"mois": 1, "mensuel": 1, "trimestriel": 3, "an": 12, "annuel": 12}.get(repetition)
    hebdo = repetition in ("semaine", "hebdomadaire")
    resultat = []
    for k in range(5000):
        # On repart toujours de la date de départ : un rappel du 31 reste au 31 quand le mois le permet.
        if k == 0:
            d = depart
        elif hebdo:
            d = depart + timedelta(days=7 * k)
        elif pas_mois:
            d = ajouter_mois(depart, pas_mois * k)
        else:
            break
        if d > fin or (limite and d > limite):
            break
        if d >= debut:
            resultat.append(d)
    return resultat


def cout_mensuel(montant: float, frequence: str) -> float:
    """Ramène un abonnement à son coût par mois."""
    facteur = {"hebdomadaire": 52 / 12, "mensuel": 1, "trimestriel": 1 / 3, "annuel": 1 / 12}
    return (montant or 0) * facteur.get(frequence, 1)
