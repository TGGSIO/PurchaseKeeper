"""Bilan du mois ou de l'année, et conseils d'économies.

Tous les chiffres sont CALCULÉS PAR LE CODE (stats.py, abonnements, valeurs). Le modèle ne fait que
rédiger quelques phrases à partir de ces chiffres ; chaque nombre du texte final est ensuite comparé
aux valeurs calculées. Un nombre inconnu : le texte est redemandé (2 fois au plus), sinon l'appli
n'affiche que le tableau des chiffres.
"""

from __future__ import annotations

import difflib
import json
import re
from dataclasses import dataclass, field
from datetime import date, timedelta

from .. import achats, regles, rappels, stats
from ..outils import MOIS, date_fr, euro, pluriel, sans_accents
from . import controles
from .verification import Erreur, avec_corrections

TACHE_BILAN = "[tache:bilan]"
TACHE_CONSEILS = "[tache:conseils]"


@dataclass
class Chiffre:
    libelle: str
    texte: str                       # valeur mise en forme (« 1 234,56 € », « +12 % »)
    valeur: float | None = None


@dataclass
class Analyse:
    titre: str
    chiffres: list[Chiffre] = field(default_factory=list)       # le tableau, toujours affiché
    conseils: list[dict] = field(default_factory=list)          # conseils détectés par le code
    texte: str = ""                                             # rédaction de l'IA, vérifiée
    par_ia: bool = False
    message: str = ""
    corrections: int = 0
    erreurs: list[str] = field(default_factory=list)


# --- Calculs (fil principal) --------------------------------------------------------------

def bilan(db, annee: int, mois: int | None = None, aujourd_hui: date | None = None) -> Analyse:
    """Chiffres du mois (ou de l'année si `mois` est None), comparés à la période précédente."""
    aujourd_hui = aujourd_hui or date.today()
    if mois:
        debut, fin = stats.bornes_mois(annee, mois)
        pa, pm = stats.mois_precedent(annee, mois)
        debut_prec, fin_prec = stats.bornes_mois(pa, pm)
        nom, nom_prec = f"{MOIS[mois - 1]} {annee}", f"{MOIS[pm - 1]} {pa}"
    else:
        debut, fin = stats.bornes_annee(annee)
        debut_prec, fin_prec = stats.bornes_annee(annee - 1)
        nom, nom_prec = f"l'année {annee}", f"l'année {annee - 1}"
    analyse = Analyse(f"Bilan de {nom}")
    total = stats.total(db, debut, fin)
    precedent = stats.total(db, debut_prec, fin_prec)
    nombre = db.valeur("SELECT COUNT(*) FROM achats WHERE date_achat >= ? AND date_achat < ?", (debut, fin), 0)
    c = analyse.chiffres
    c.append(Chiffre(f"Dépenses de {nom}", euro(total), total))
    c.append(Chiffre("Nombre d'achats", str(nombre), float(nombre)))
    c.append(Chiffre(f"Dépenses de {nom_prec}", euro(precedent), precedent))
    evolution = stats.evolution(total, precedent)
    if evolution is not None:
        c.append(Chiffre("Évolution", f"{evolution:+.0f} %".replace("-", "−"), round(evolution)))
        c.append(Chiffre("Écart", ("+" if total >= precedent else "−") + euro(abs(total - precedent)),
                         round(abs(total - precedent), 2)))
    actuelles = dict(stats.par_categorie(db, debut, fin))
    anciennes = dict(stats.par_categorie(db, debut_prec, fin_prec))
    for nom_cat, montant in list(actuelles.items())[:3]:
        c.append(Chiffre(f"Catégorie {nom_cat}", euro(montant), montant))
    hausses = sorted(((n, m - anciennes.get(n, 0.0)) for n, m in actuelles.items()), key=lambda x: -x[1])
    for nom_cat, hausse in hausses[:2]:
        if hausse >= 1:
            c.append(Chiffre(f"Hausse en {nom_cat}", "+" + euro(hausse), round(hausse, 2)))
    gros = db.tous("SELECT nom, prix_ttc, date_achat FROM achats WHERE date_achat >= ? AND date_achat < ? "
                   "AND prix_ttc IS NOT NULL ORDER BY prix_ttc DESC LIMIT 3", (debut, fin))
    for a in gros:
        c.append(Chiffre(f"Gros achat : {a['nom']}", euro(a["prix_ttc"]), a["prix_ttc"]))
    abonnements = rappels.totaux_abonnements(db, aujourd_hui)
    actifs = _abonnements_actifs(db, aujourd_hui)
    if actifs:
        c.append(Chiffre("Abonnements actifs", str(len(actifs)), float(len(actifs))))
        c.append(Chiffre("Coût des abonnements par mois", euro(abonnements["mensuel"]), abonnements["mensuel"]))
        c.append(Chiffre("Coût des abonnements par an", euro(abonnements["annuel"]), abonnements["annuel"]))
    for conseil in _abonnements_a_surveiller(actifs, aujourd_hui):
        c.append(Chiffre(conseil["titre"], conseil["montant_texte"], conseil["montant"]))
    return analyse


def _abonnements_actifs(db, aujourd_hui: date) -> list:
    return [a for a in db.tous("SELECT * FROM abonnements ORDER BY nom")
            if not a["date_resiliation"] or a["date_resiliation"] >= aujourd_hui.isoformat()]


def _semblables(a: str, b: str) -> bool:
    x, y = sans_accents(a), sans_accents(b)
    mots_x = {m for m in re.findall(r"[a-z0-9]+", x) if len(m) >= 4}
    mots_y = {m for m in re.findall(r"[a-z0-9]+", y) if len(m) >= 4}
    return bool(mots_x & mots_y) or difflib.SequenceMatcher(None, x, y).ratio() >= 0.75


def _abonnements_a_surveiller(actifs: list, aujourd_hui: date) -> list[dict]:
    """Abonnements en double, ou annuels qui se renouvellent dans moins de 30 jours (souvent oubliés)."""
    conseils = []
    for i, a in enumerate(actifs):
        for b in actifs[i + 1:]:
            if _semblables(a["nom"], b["nom"]):
                cout = round(min(regles.cout_mensuel(a["montant"], a["frequence"]),
                                 regles.cout_mensuel(b["montant"], b["frequence"])) * 12, 2)
                conseils.append({"titre": f"Abonnements en double ? {a['nom']} et {b['nom']}",
                                 "detail": f"Deux abonnements semblables : en garder un seul économiserait environ "
                                           f"{euro(cout)} par an.", "montant": cout, "montant_texte": euro(cout)})
    for a in actifs:
        prochaine = a["prochaine_date"]
        if a["frequence"] == "annuel" and prochaine and aujourd_hui.isoformat() <= prochaine <= \
                (aujourd_hui + timedelta(days=30)).isoformat():
            conseils.append({"titre": f"Renouvellement annuel de {a['nom']} le {date_fr(prochaine)}",
                             "detail": f"{euro(a['montant'])} seront prélevés : le garder ?", "montant": a["montant"],
                             "montant_texte": euro(a["montant"])})
    return conseils


def conseils(db, aujourd_hui: date | None = None) -> Analyse:
    """Conseils d'économies détectés par le code : de simples suggestions."""
    aujourd_hui = aujourd_hui or date.today()
    analyse = Analyse("Conseils d'économies")
    actifs = _abonnements_actifs(db, aujourd_hui)
    analyse.conseils.extend(_abonnements_a_surveiller(actifs, aujourd_hui))
    seuil = db.param_nombre("seuil_revente", 30)
    for a in achats.possedes(db):
        if a["etat"] != "stocké":
            continue
        valeur = achats.valeur_estimee(db, a, aujourd_hui)
        if valeur >= seuil:
            analyse.conseils.append({
                "titre": f"À revendre ? {a['nom']}",
                "detail": f"Rangé sans servir (état « stocké ») ; il vaut encore environ {euro(valeur)}.",
                "montant": round(valeur, 2), "montant_texte": euro(valeur), "achat_id": a["id"]})
    abonnements = rappels.totaux_abonnements(db, aujourd_hui)
    if actifs:
        analyse.chiffres.append(Chiffre("Abonnements actifs", str(len(actifs)), float(len(actifs))))
        analyse.chiffres.append(Chiffre("Coût des abonnements par an", euro(abonnements["annuel"]), abonnements["annuel"]))
    for conseil in analyse.conseils:
        analyse.chiffres.append(Chiffre(conseil["titre"], conseil["montant_texte"], conseil["montant"]))
    a_revendre = [x for x in analyse.conseils if "achat_id" in x]
    if a_revendre:
        total = round(sum(x["montant"] for x in a_revendre), 2)
        analyse.chiffres.append(Chiffre("Valeur des objets rangés à revendre", euro(total), total))
        analyse.chiffres.append(Chiffre("Objets rangés à revendre", str(len(a_revendre)), float(len(a_revendre))))
    if not analyse.conseils:
        analyse.message = "Aucune piste d'économie évidente pour l'instant."
    return analyse


# --- Rédaction vérifiée (hors du fil principal) -------------------------------------------

SYSTEME = (
    "Tu rédiges en français, en quelques phrases simples et sans jargon, le commentaire d'un tableau de chiffres "
    "sur des dépenses personnelles. Tu n'utilises QUE les chiffres du tableau, recopiés exactement comme ils sont "
    "écrits ; tu ne fais aucun calcul et n'écris aucun autre nombre. Les conseils sont des suggestions, jamais des "
    "ordres. Réponds uniquement en JSON : {\"texte\": \"...\"}.")


def nombres_autorises(analyse: Analyse) -> tuple[list[float], list[date]]:
    nombres, jours = [], []
    for c in analyse.chiffres:
        if c.valeur is not None:
            nombres.append(float(c.valeur))
        nombres.extend(controles.nombres(c.texte))
        nombres.extend(controles.nombres(c.libelle))
        jours.extend(controles.dates_du_texte(c.libelle))
    for conseil in analyse.conseils:
        nombres.extend(controles.nombres(conseil.get("detail", "")))
    titre = re.search(r"\b(\d{4})\b", analyse.titre)
    if titre:
        nombres.append(float(titre.group(1)))
    return nombres, jours


def verifier(donnees: dict, analyse: Analyse) -> tuple[str | None, list[Erreur]]:
    if not isinstance(donnees, dict) or not isinstance(donnees.get("texte"), str) or not donnees["texte"].strip():
        return None, [Erreur("texte", "réponds avec {\"texte\": \"...\"}")]
    texte = donnees["texte"].strip()
    nombres, jours = nombres_autorises(analyse)
    inconnus = controles.nombres_inconnus(texte, nombres, jours)
    if inconnus:
        return texte, [Erreur("texte", f"ces nombres ne sont pas dans le tableau : {', '.join(inconnus[:8])}. "
                                       "N'écris que les chiffres du tableau, recopiés tels quels.")]
    return texte, []


def rediger(client, analyse: Analyse, corrections: int = 2, tache: str = TACHE_BILAN) -> Analyse:
    tableau = "\n".join(f"- {c.libelle} : {c.texte}" for c in analyse.chiffres)
    consigne = ("Fais le bilan en 3 à 5 phrases : ce qui a augmenté ou baissé, les gros achats, les abonnements à "
                "surveiller." if tache == TACHE_BILAN else
                "Présente ces pistes d'économies en 2 à 5 phrases, comme des suggestions bienveillantes.")
    if analyse.conseils:
        tableau += "\nPistes détectées :\n" + "\n".join(f"- {x['titre']} : {x['detail']}" for x in analyse.conseils)
    messages = [{"role": "system", "content": SYSTEME},
                {"role": "user", "content": f"{tache}\n{analyse.titre}\n{consigne}\nTableau :\n{tableau}\n"
                                            f"Format : {json.dumps({'texte': '...'}, ensure_ascii=False)}"}]
    texte, essais, _, erreurs = avec_corrections(client, messages, lambda d: verifier(d, analyse), corrections)
    analyse.corrections = essais - 1
    if texte and not erreurs:
        analyse.texte, analyse.par_ia = texte, True
        analyse.message = ("Texte rédigé par l'IA locale ; chaque nombre a été vérifié contre les chiffres calculés "
                           "par l'appli.")
    else:
        analyse.texte, analyse.par_ia = "", False
        analyse.erreurs = [e.message for e in erreurs]
        analyse.message = (f"Le texte de l'IA contenait des nombres non vérifiables après {pluriel(essais, 'essai')} : "
                           "seul le tableau des chiffres calculés est affiché.")
    return analyse
