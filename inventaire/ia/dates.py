"""Dates relatives (« hier », « vendredi », « dans 3 jours », « en octobre ») converties par le CODE.

Le modèle se contente de recopier l'expression telle qu'elle est écrite dans la phrase ; c'est ce
module qui calcule la date, et l'écran l'affiche en clair (« vendredi 20 novembre 2026 ») pour
que l'utilisateur confirme avant toute création.
"""

from __future__ import annotations

import calendar
import re
from dataclasses import dataclass
from datetime import date, timedelta

from ..outils import JOURS, MOIS, date_longue, lire_date, sans_accents
from ..regles import ajouter_mois

_JOURS = {sans_accents(j): i for i, j in enumerate(JOURS)}
_MOIS = {sans_accents(m): i + 1 for i, m in enumerate(MOIS)}
_MOIS.update({"janv": 1, "fev": 2, "fevr": 2, "avr": 4, "juil": 7, "sept": 9, "oct": 10, "nov": 11, "dec": 12})
_NOMBRES = {"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "huit": 8,
            "neuf": 9, "dix": 10, "onze": 11, "douze": 12, "quinze": 15, "vingt": 20, "trente": 30}


@dataclass
class Jour:
    date: date
    libelle: str          # « vendredi 20 novembre 2026 »
    explication: str = "" # « la veille de vendredi 20 novembre 2026 »


@dataclass
class Periode:
    debut: date           # inclus
    fin: date             # exclu
    libelle: str

    @property
    def dernier_jour(self) -> date:
        return self.fin - timedelta(days=1)


def _propre(expression: str) -> str:
    t = sans_accents(expression or "").replace("’", "'").replace("-", " ")
    return re.sub(r"\s+", " ", t).strip(" .,;:!?")


def _nombre(mot: str) -> int | None:
    if mot.isdigit():
        return int(mot)
    return _NOMBRES.get(mot)


def jour(expression: str, aujourd_hui: date, sens: str = "futur") -> Jour | None:
    """Date d'une expression. `sens` : « futur » (rappel) ou « passe » (achat déjà fait). None si incomprise."""
    t = _propre(expression)
    if not t:
        return None
    veille = False
    m = re.match(r"^(?:au plus tard |juste )?avant (?:le |la |l')?(.+)$", t)
    if m:
        veille, t = True, m.group(1)
    trouve = _jour(t, aujourd_hui, sens)
    if trouve is None:
        return None
    if veille:
        return Jour(trouve - timedelta(days=1), date_longue(trouve - timedelta(days=1)),
                    f"la veille de {date_longue(trouve)}")
    return Jour(trouve, date_longue(trouve))


def _jour(t: str, aujourd_hui: date, sens: str) -> date | None:
    t = re.sub(r"^(?:le|la|l'|d'ici|pour|a partir de|des|jusqu'a|jusqu'au)\s+", "", t).strip()
    simples = {"aujourd'hui": 0, "aujourd hui": 0, "ce jour": 0, "ce soir": 0, "ce matin": 0, "cet apres midi": 0,
               "demain": 1, "demain matin": 1, "demain soir": 1, "apres demain": 2, "hier": -1, "hier soir": -1,
               "avant hier": -2}
    if t in simples:
        return aujourd_hui + timedelta(days=simples[t])
    m = re.match(r"^dans (\w+) (jours?|semaines?|mois|ans?)$", t)
    if m and _nombre(m.group(1)) is not None:
        return _decaler(aujourd_hui, _nombre(m.group(1)), m.group(2))
    m = re.match(r"^il y a (\w+) (jours?|semaines?|mois|ans?)$", t)
    if m and _nombre(m.group(1)) is not None:
        return _decaler(aujourd_hui, -_nombre(m.group(1)), m.group(2))
    if t in ("semaine prochaine", "la semaine prochaine"):
        return aujourd_hui + timedelta(days=7 - aujourd_hui.weekday())
    if t in ("mois prochain", "le mois prochain"):
        return ajouter_mois(aujourd_hui.replace(day=1), 1)
    if t in ("fin du mois", "la fin du mois", "fin de mois"):
        return aujourd_hui.replace(day=calendar.monthrange(aujourd_hui.year, aujourd_hui.month)[1])
    if t in ("ce week end", "ce weekend", "le week end", "le weekend", "week end", "weekend", "fin de semaine"):
        return aujourd_hui + timedelta(days=(5 - aujourd_hui.weekday()) % 7)
    m = re.match(r"^(?:ce |cette )?(lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)"
                 r"(?: (prochain|qui vient|dernier|passe))?(?: (\d{1,2}))?$", t)
    if m:
        cible = _JOURS[m.group(1)]
        precision = m.group(2) or ""
        if precision in ("dernier", "passe") or (sens == "passe" and not precision):
            ecart = (aujourd_hui.weekday() - cible) % 7 or 7
            resultat = aujourd_hui - timedelta(days=ecart)
        else:
            ecart = (cible - aujourd_hui.weekday()) % 7
            if ecart == 0 and not t.startswith("ce "):
                ecart = 7
            resultat = aujourd_hui + timedelta(days=ecart)
        if m.group(3) and resultat.day != int(m.group(3)):
            return None          # « vendredi 21 » alors que le vendredi qui vient est le 20 : on ne devine pas
        return resultat
    m = re.match(r"^(\d{1,2})(?:er)?(?: ([a-z]+)\.?)?(?: (\d{4}))?$", t)
    if m:
        jour_ = int(m.group(1))
        if m.group(2):
            mois = _MOIS.get(m.group(2))
            if mois is None:
                return None
            annee = int(m.group(3)) if m.group(3) else aujourd_hui.year
            try:
                d = date(annee, mois, jour_)
            except ValueError:
                return None
            if not m.group(3):
                if sens == "futur" and d < aujourd_hui:
                    d = _date_sure(annee + 1, mois, jour_)
                elif sens == "passe" and d > aujourd_hui:
                    d = _date_sure(annee - 1, mois, jour_)
            return d
        # « le 12 » : ce mois-ci, ou le mois suivant / précédent selon le sens
        d = _date_sure(aujourd_hui.year, aujourd_hui.month, jour_)
        if d is None:
            return None
        if sens == "futur" and d < aujourd_hui:
            suivant = ajouter_mois(aujourd_hui.replace(day=1), 1)
            d = _date_sure(suivant.year, suivant.month, jour_)
        elif sens == "passe" and d > aujourd_hui:
            precedent = ajouter_mois(aujourd_hui.replace(day=1), -1)
            d = _date_sure(precedent.year, precedent.month, jour_)
        return d
    m = re.match(r"^(\d{1,2})[/.](\d{1,2})$", t)
    if m:
        d = _date_sure(aujourd_hui.year, int(m.group(2)), int(m.group(1)))
        if d is not None and sens == "futur" and d < aujourd_hui:
            d = _date_sure(aujourd_hui.year + 1, int(m.group(2)), int(m.group(1)))
        elif d is not None and sens == "passe" and d > aujourd_hui:
            d = _date_sure(aujourd_hui.year - 1, int(m.group(2)), int(m.group(1)))
        return d
    if re.fullmatch(r"[\d/.\- ]+", t):
        return lire_date(t)
    return None


def _date_sure(annee: int, mois: int, jour_: int) -> date | None:
    try:
        return date(annee, mois, jour_)
    except ValueError:
        return None


def _decaler(d: date, nombre: int, unite: str) -> date:
    if unite.startswith("jour"):
        return d + timedelta(days=nombre)
    if unite.startswith("semaine"):
        return d + timedelta(weeks=nombre)
    if unite == "mois":
        return ajouter_mois(d, nombre)
    return ajouter_mois(d, 12 * nombre)


def heure(expression: str) -> str | None:
    """« 18h », « 18 h 30 », « 9:15 », « midi » -> « HH:MM ». None si aucune heure."""
    t = sans_accents(expression or "")
    if re.search(r"\bmidi\b", t):
        return "12:00"
    m = re.search(r"\b(\d{1,2})\s?(?:h|:|heures?)\s?(\d{2})?\b", t)
    if not m or int(m.group(1)) > 23 or (m.group(2) and int(m.group(2)) > 59):
        return None
    return f"{int(m.group(1)):02d}:{m.group(2) or '00'}"


def periode(expression: str, aujourd_hui: date) -> Periode | None:
    """Période d'une question (« cette année », « en octobre », « le mois dernier », « 2025 »...)."""
    t = _propre(expression)
    t = re.sub(r"^(?:en|au cours de|pendant|sur|durant|depuis|de|du|pour)\s+", "", t).strip()
    t = re.sub(r"^(?:(?:les|le|la)\s+|l')", "", t).strip()
    debut_annee = date(aujourd_hui.year, 1, 1)
    debut_mois = aujourd_hui.replace(day=1)
    lundi = aujourd_hui - timedelta(days=aujourd_hui.weekday())
    demain = aujourd_hui + timedelta(days=1)
    if t in ("aujourd'hui", "aujourd hui", "ce jour"):
        return Periode(aujourd_hui, demain, f"aujourd'hui ({date_longue(aujourd_hui)})")
    if t == "hier":
        hier = aujourd_hui - timedelta(days=1)
        return Periode(hier, aujourd_hui, f"hier ({date_longue(hier)})")
    if t in ("cette semaine", "semaine"):
        return Periode(lundi, lundi + timedelta(days=7), f"la semaine du {date_longue(lundi)}")
    if t in ("semaine derniere", "semaine passee"):
        return Periode(lundi - timedelta(days=7), lundi, f"la semaine du {date_longue(lundi - timedelta(days=7))}")
    if t in ("ce mois", "ce mois ci", "mois en cours", "mois"):
        return Periode(debut_mois, ajouter_mois(debut_mois, 1), f"{MOIS[debut_mois.month - 1]} {debut_mois.year}")
    if t in ("mois dernier", "mois precedent", "mois passe"):
        precedent = ajouter_mois(debut_mois, -1)
        return Periode(precedent, debut_mois, f"{MOIS[precedent.month - 1]} {precedent.year}")
    if t in ("cette annee", "annee", "annee en cours", "debut de l'annee", "debut de annee", "1er janvier"):
        return Periode(debut_annee, date(aujourd_hui.year + 1, 1, 1), f"l'année {aujourd_hui.year}")
    if t in ("annee derniere", "an dernier", "annee passee", "annee precedente"):
        return Periode(date(aujourd_hui.year - 1, 1, 1), debut_annee, f"l'année {aujourd_hui.year - 1}")
    m = re.match(r"^(?:annee )?(\d{4})$", t)
    if m and 2000 <= int(m.group(1)) <= aujourd_hui.year + 1:
        annee = int(m.group(1))
        return Periode(date(annee, 1, 1), date(annee + 1, 1, 1), f"l'année {annee}")
    m = re.match(r"^(?:mois (?:de |d')?)?([a-z]+)\.?(?: (\d{4}))?(?: dernier)?$", t)
    if m and m.group(1) in _MOIS:
        mois = _MOIS[m.group(1)]
        annee = int(m.group(2)) if m.group(2) else aujourd_hui.year
        if not m.group(2) and (mois > aujourd_hui.month or t.endswith("dernier") and mois == aujourd_hui.month):
            annee -= 1          # « en décembre » dit en novembre : décembre de l'an dernier
        debut = date(annee, mois, 1)
        return Periode(debut, ajouter_mois(debut, 1), f"{MOIS[mois - 1]} {annee}")
    m = re.match(r"^(\w+) derniers? (jours|semaines|mois)$", t)
    if m and _nombre(m.group(1)):
        n = _nombre(m.group(1))
        debut = _decaler(demain, -n, m.group(2))
        return Periode(debut, demain, f"les {n} derniers {m.group(2)} (depuis le {date_longue(debut)})")
    m = re.match(r"^(dernier|derniere) (jours?|semaine|mois|annee)$", t)
    if m:
        unite = {"jour": "jours", "jours": "jours", "semaine": "semaines", "mois": "mois", "annee": "ans"}[m.group(2)]
        debut = _decaler(demain, -1, unite)
        return Periode(debut, demain, f"depuis le {date_longue(debut)}")
    return None
