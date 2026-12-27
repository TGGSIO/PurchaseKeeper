"""Projets : regrouper des achats (« Mon PC », « Ma Clio », « Serveur maison »…) et voir ce que chacun coûte.

Montant d'un achat (son coût réel) : prix payé, moins ce qui a été remboursé (retour) ou est attendu en
remboursement, moins ce que la revente a rapporté (prix de vente − frais). Un remboursement, un retour ou une
revente met donc le total du projet à jour tout seul.

Un achat (= un article : une commande de plusieurs articles en donne plusieurs) peut être dans plusieurs
projets. Pour chaque lien on peut fixer un MONTANT ou un POURCENTAGE ; ce qui reste est partagé à parts égales
entre les liens sans réglage. Ainsi rien n'est compté deux fois : la somme des parts ne dépasse jamais le
montant de l'achat, et ce qui n'est attribué à aucun projet compte dans « Sans projet ».

Fonctions sans interface ; rien n'est envoyé hors du PC.
"""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

from . import achats
from .base import Base, maintenant, tout_ou_rien
from .outils import date_fr, euro, sans_accents

COULEURS = [("#4F8EF7", "Bleu"), ("#2FB67C", "Vert"), ("#F2A33A", "Orange"), ("#E5534B", "Rouge"),
            ("#9B6CF2", "Violet"), ("#E86FB0", "Rose"), ("#20B5C8", "Turquoise"), ("#8A8F98", "Gris")]
ICONES = ["📁", "🖥️", "🚗", "🏠", "🎁", "🔧", "🎮", "📷", "🎵", "🚲", "🌱", "🐾", "👶", "✈️", "🍳", "📚"]
SANS_PROJET = "Sans projet"
SEUILS_ALERTE = (80, 100)


class ProjetExistant(Exception):
    """Un autre projet porte déjà ce nom."""


# --- Projets -------------------------------------------------------------------------------

def creer(db: Base, nom: str, couleur: str = COULEURS[0][0], icone: str = ICONES[0], description: str = "",
          budget: float | None = None, debut: str | None = None, fin: str | None = None) -> int:
    nom = nom.strip()
    if not nom:
        raise ValueError("Le projet doit avoir un nom.")
    if db.valeur("SELECT id FROM projets WHERE nom = ? COLLATE NOCASE", (nom,)) is not None:
        raise ProjetExistant(f"Un projet « {nom} » existe déjà.")
    return db.inserer("projets", {"nom": nom, "couleur": couleur, "icone": icone, "description": description.strip(),
                                  "budget": budget if budget else None, "debut": debut, "fin": fin,
                                  "cree_le": maintenant()})


def modifier(db: Base, projet_id: int, **valeurs) -> None:
    if "nom" in valeurs:
        nom = (valeurs["nom"] or "").strip()
        if not nom:
            raise ValueError("Le projet doit avoir un nom.")
        autre = db.valeur("SELECT id FROM projets WHERE nom = ? COLLATE NOCASE AND id != ?", (nom, projet_id))
        if autre is not None:
            raise ProjetExistant(f"Un projet « {nom} » existe déjà.")
        valeurs["nom"] = nom
    if "budget" in valeurs and not valeurs["budget"]:
        valeurs["budget"] = None
    db.modifier("projets", projet_id, valeurs)


def renommer(db: Base, projet_id: int, nom: str) -> None:
    modifier(db, projet_id, nom=nom)


def archiver(db: Base, projet_id: int, archive: bool = True) -> None:
    db.modifier("projets", projet_id, {"archive": 1 if archive else 0})


def supprimer(db: Base, projet_id: int) -> None:
    """Supprime le projet et ses liens ; les achats et les souhaits eux-mêmes sont gardés (« Sans projet »)."""
    db.supprimer("projets", projet_id)


def lire(db: Base, projet_id: int):
    return db.lire("projets", projet_id)


def tous(db: Base, archives: bool = False) -> list:
    return db.tous("SELECT * FROM projets " + ("" if archives else "WHERE archive = 0 ")
                   + "ORDER BY archive, nom COLLATE NOCASE")


def chercher(db: Base, texte: str) -> list:
    """Projets dont le nom contient `texte` (sans tenir compte des accents ni des majuscules)."""
    cle = sans_accents(texte).strip()
    return [p for p in tous(db, archives=True) if cle and cle in sans_accents(p["nom"])]


# --- Liens achat <-> projet -----------------------------------------------------------------

@tout_ou_rien
def rattacher(db: Base, achat_ids, projet_id: int, automatique: bool = False) -> int:
    """Ajoute des achats à un projet (ceux déjà dedans ne changent pas). Renvoie le nombre ajouté."""
    ajoutes = 0
    for achat_id in achat_ids:
        if db.un("SELECT 1 FROM achat_projets WHERE achat_id = ? AND projet_id = ?", (achat_id, projet_id)):
            continue
        db.inserer("achat_projets", {"achat_id": achat_id, "projet_id": projet_id, "automatique": 1 if automatique else 0})
        db.executer("DELETE FROM propositions_projet WHERE achat_id = ? AND projet_id = ?", (achat_id, projet_id))
        ajoutes += 1
    return ajoutes


def detacher(db: Base, achat_id: int, projet_id: int) -> None:
    db.executer("DELETE FROM achat_projets WHERE achat_id = ? AND projet_id = ?", (achat_id, projet_id))


def definir_part(db: Base, achat_id: int, projet_id: int, pourcentage: float | None = None,
                 montant: float | None = None) -> None:
    """Répartition d'un achat partagé : un montant OU un pourcentage (rien = part égale de ce qui reste)."""
    db.executer("UPDATE achat_projets SET part = ?, montant = ? WHERE achat_id = ? AND projet_id = ?",
                (None if montant is not None else pourcentage, montant, achat_id, projet_id))


@dataclass
class Lien:
    projet_id: int
    pourcentage: float | None = None
    montant: float | None = None


@tout_ou_rien
def definir_liens(db: Base, achat_id: int, liens: list[Lien]) -> None:
    """Remplace tous les projets d'un achat (fiche de l'achat)."""
    db.executer("DELETE FROM achat_projets WHERE achat_id = ?", (achat_id,))
    for lien in liens:
        db.inserer("achat_projets", {"achat_id": achat_id, "projet_id": lien.projet_id,
                                     "part": None if lien.montant is not None else lien.pourcentage,
                                     "montant": lien.montant})


def liens(db: Base, achat_id: int) -> list:
    return db.tous("SELECT ap.*, p.nom, p.couleur, p.icone FROM achat_projets ap JOIN projets p ON p.id = ap.projet_id "
                   "WHERE ap.achat_id = ? ORDER BY p.nom COLLATE NOCASE", (achat_id,))


def noms_des_achats(db: Base) -> dict[int, str]:
    """{achat: « Mon PC, Ma Clio »} pour la colonne « Projets » de la liste des achats."""
    resultat: dict[int, list[str]] = {}
    for l in db.tous("SELECT ap.achat_id, p.nom FROM achat_projets ap JOIN projets p ON p.id = ap.projet_id "
                     "ORDER BY p.nom COLLATE NOCASE"):
        resultat.setdefault(l["achat_id"], []).append(l["nom"])
    return {k: ", ".join(v) for k, v in resultat.items()}


# --- Montants --------------------------------------------------------------------------------

def montant_net(achat) -> float:
    """Ce que l'achat a coûté au final : prix − remboursement (ou remboursement attendu) − revente nette."""
    prix = achat["prix_ttc"] or 0.0
    if achat["retour_statut"] in ("rembourse", "renvoye", "remboursement_attendu"):
        prix -= achat["retour_montant"] if achat["retour_montant"] is not None else prix
    if achat["etat"] == "vendu" and achat["vente_prix"] is not None:
        prix -= (achat["vente_prix"] or 0) - (achat["vente_frais"] or 0)
    return round(prix, 2)


def repartir(net: float, liens_achat: list) -> dict[int, float]:
    """{projet: part du montant}. Montants fixes d'abord, puis pourcentages, puis le reste à parts égales.
    La somme ne dépasse jamais le montant de l'achat (rien n'est compté deux fois)."""
    parts: dict[int, float] = {}
    reste = net
    for l in liens_achat:
        if l["montant"] is not None:
            valeur = min(l["montant"], reste) if net >= 0 else l["montant"]
            parts[l["projet_id"]] = round(valeur, 2)
            reste -= valeur
    for l in liens_achat:
        if l["montant"] is None and l["part"] is not None:
            valeur = min(net * l["part"] / 100, reste) if net >= 0 else net * l["part"] / 100
            parts[l["projet_id"]] = round(valeur, 2)
            reste -= valeur
    libres = [l for l in liens_achat if l["montant"] is None and l["part"] is None]
    if libres:
        chacun = reste / len(libres) if reste > 0 or net < 0 else 0.0
        for l in libres:
            parts[l["projet_id"]] = round(chacun, 2)
    return parts


def repartition_valide(net: float, liens_achat: list) -> str:
    """Message si les montants / pourcentages réglés dépassent le montant de l'achat, sinon ''."""
    fixe = sum(l["montant"] or 0 for l in liens_achat if l["montant"] is not None)
    pct = sum(l["part"] or 0 for l in liens_achat if l["montant"] is None and l["part"] is not None)
    if net > 0 and fixe + net * pct / 100 > net + 0.01:
        return (f"La répartition dépasse le montant de l'achat ({euro(net)}) : seule la part disponible est "
                "comptée, rien n'est compté deux fois.")
    return ""


def _achats_et_liens(db: Base, condition: str = "", params=()) -> tuple[list, dict[int, list]]:
    lignes = db.tous("SELECT a.*, c.nom AS categorie, m.nom AS magasin FROM achats a "
                     "LEFT JOIN categories c ON c.id = a.categorie_id LEFT JOIN magasins m ON m.id = a.magasin_id "
                     + (f"WHERE {condition} " if condition else "") + "ORDER BY COALESCE(a.date_achat, ''), a.id",
                     params)
    tous_liens: dict[int, list] = {}
    for l in db.tous("SELECT * FROM achat_projets"):
        tous_liens.setdefault(l["achat_id"], []).append(l)
    return lignes, tous_liens


def achats_du_projet(db: Base, projet_id: int) -> list[dict]:
    """Achats du projet, triés par date, avec la part comptée dans ce projet."""
    resultat = []
    lignes, tous_liens = _achats_et_liens(
        db, "a.id IN (SELECT achat_id FROM achat_projets WHERE projet_id = ?)", (projet_id,))
    for a in lignes:
        net = montant_net(a)
        liens_achat = tous_liens.get(a["id"], [])
        part = repartir(net, liens_achat).get(projet_id, 0.0)
        lien = next(l for l in liens_achat if l["projet_id"] == projet_id)
        resultat.append({"achat": a, "net": net, "part": part, "partage": len(liens_achat) > 1,
                         "pourcentage": lien["part"], "montant": lien["montant"], "automatique": lien["automatique"]})
    return resultat


def bilan(db: Base, projet_id: int, aujourd_hui: date | None = None) -> dict:
    """Total dépensé, nombre d'achats, budget, pourcentage, niveau (ok / alerte / depasse), reste à acheter."""
    projet = lire(db, projet_id)
    lignes = achats_du_projet(db, projet_id)
    total = round(sum(l["part"] for l in lignes), 2)
    prevu = round(sum(s["prix"] or 0 for s in souhaits(db, projet_id)), 2)
    budget = projet["budget"] or 0
    pct = round(total / budget * 100, 1) if budget else None
    niveau = "ok" if not budget else ("depasse" if total > budget + 0.004 else "alerte" if pct >= 80 else "ok")
    return {"projet": projet, "total": total, "nombre": len(lignes), "budget": budget or None, "pct": pct,
            "niveau": niveau, "prevu": prevu, "reste_budget": round(budget - total - prevu, 2) if budget else None,
            "lignes": lignes}


def lister(db: Base, archives: bool = False) -> list[dict]:
    return [bilan(db, p["id"]) for p in tous(db, archives)]


def par_categorie(db: Base, projet_id: int) -> list[tuple[str, float]]:
    totaux: dict[str, float] = {}
    for l in achats_du_projet(db, projet_id):
        cle = l["achat"]["categorie"] or "Sans catégorie"
        totaux[cle] = round(totaux.get(cle, 0) + l["part"], 2)
    return sorted(((k, v) for k, v in totaux.items() if v), key=lambda x: (-x[1], x[0]))


def cumul_par_mois(db: Base, projet_id: int) -> list[tuple[str, float]]:
    """[(« 2026-03 », total cumulé à la fin de ce mois)], pour la courbe des dépenses dans le temps."""
    par_mois: dict[str, float] = {}
    for l in achats_du_projet(db, projet_id):
        mois = (l["achat"]["date_achat"] or "")[:7]
        if mois:
            par_mois[mois] = par_mois.get(mois, 0) + l["part"]
    cumul, resultat = 0.0, []
    for mois in sorted(par_mois):
        cumul += par_mois[mois]
        resultat.append((mois, round(cumul, 2)))
    return resultat


def garanties_bientot(db: Base, projet_id: int, jours: int = 60, aujourd_hui: date | None = None) -> list[dict]:
    """Garanties encore actives qui se terminent dans les `jours` prochains jours."""
    aujourd_hui = aujourd_hui or date.today()
    resultat = []
    for l in achats_du_projet(db, projet_id):
        g = achats.garantie(l["achat"], aujourd_hui)
        if g.active and g.fin is not None and g.fin <= aujourd_hui + timedelta(days=jours):
            resultat.append({"achat": l["achat"], "fin": g.fin, "jours": g.jours_restants})
    return sorted(resultat, key=lambda x: x["fin"])


def a_recevoir(db: Base, projet_id: int) -> list:
    """Achats du projet dont un colis est encore en route."""
    return db.tous("SELECT c.*, a.nom AS achat_nom, a.id AS achat_id FROM colis c JOIN achats a ON a.id = c.achat_id "
                   "WHERE c.termine = 0 AND c.simulation = 0 AND a.id IN "
                   "(SELECT achat_id FROM achat_projets WHERE projet_id = ?) ORDER BY c.livraison_prevue", (projet_id,))


# --- Reste à acheter (liste de souhaits) ------------------------------------------------------

def souhaits(db: Base, projet_id: int) -> list:
    """Souhaits rattachés, avec le prix prévu (prix actuel, sinon prix visé)."""
    return db.tous("SELECT s.*, COALESCE(s.prix_actuel, s.prix_cible) AS prix FROM souhaits s "
                   "JOIN souhait_projets sp ON sp.souhait_id = s.id WHERE sp.projet_id = ? ORDER BY s.priorite, s.nom",
                   (projet_id,))


def rattacher_souhait(db: Base, souhait_id: int, projet_id: int) -> None:
    db.executer("INSERT OR IGNORE INTO souhait_projets (souhait_id, projet_id) VALUES (?, ?)", (souhait_id, projet_id))


def detacher_souhait(db: Base, souhait_id: int, projet_id: int) -> None:
    db.executer("DELETE FROM souhait_projets WHERE souhait_id = ? AND projet_id = ?", (souhait_id, projet_id))


# --- Statistiques par projet ------------------------------------------------------------------

def depenses_par_projet(db: Base, debut: str, fin: str) -> list[tuple[str, float]]:
    """Dépenses de la période réparties par projet ; ce qui n'est dans aucun projet compte dans « Sans projet ».
    La somme est égale au total des dépenses de la période."""
    noms = {p["id"]: p["nom"] for p in tous(db, archives=True)}
    lignes, tous_liens = _achats_et_liens(db, "a.date_achat >= ? AND a.date_achat < ?", (debut, fin))
    totaux: dict[str, float] = {}
    for a in lignes:
        net = montant_net(a)
        parts = repartir(net, tous_liens.get(a["id"], []))
        for projet_id, valeur in parts.items():
            totaux[noms[projet_id]] = totaux.get(noms[projet_id], 0) + valeur
        reste = net - sum(parts.values())
        if abs(reste) >= 0.005:
            totaux[SANS_PROJET] = totaux.get(SANS_PROJET, 0) + reste
    return sorted(((k, round(v, 2)) for k, v in totaux.items() if abs(v) >= 0.005), key=lambda x: (-x[1], x[0]))


def par_mois(db: Base, annee: int, projet_id: int | None) -> list[float]:
    """Les 12 totaux mensuels d'un projet (`projet_id` None : « Sans projet »)."""
    totaux = [0.0] * 12
    lignes, tous_liens = _achats_et_liens(db, "a.date_achat >= ? AND a.date_achat < ?",
                                          (f"{annee}-01-01", f"{annee + 1}-01-01"))
    for a in lignes:
        mois = int(a["date_achat"][5:7]) - 1
        net = montant_net(a)
        parts = repartir(net, tous_liens.get(a["id"], []))
        totaux[mois] += parts.get(projet_id, 0.0) if projet_id is not None else net - sum(parts.values())
    return [round(t, 2) for t in totaux]


# --- Recherche « projet:Clio » ----------------------------------------------------------------

_RE_PROJET = re.compile(r"\bprojet:(\"[^\"]+\"|\S+)", re.I)


def extraire_filtre(recherche: str) -> tuple[str, str | None]:
    """« écran projet:Clio » -> (« écran », « Clio ») ; sans filtre : (recherche, None)."""
    m = _RE_PROJET.search(recherche or "")
    if not m:
        return recherche, None
    reste = (recherche[:m.start()] + recherche[m.end():]).strip()
    return reste, m.group(1).strip('"')


def achats_correspondants(db: Base, nom_projet: str) -> set[int]:
    """Achats d'un projet dont le nom contient `nom_projet` (« sans » : achats sans projet)."""
    if sans_accents(nom_projet) in ("sans", "aucun", "sans projet", "sans-projet"):
        tous_ids = {r["id"] for r in db.tous("SELECT id FROM achats")}
        return tous_ids - {r["achat_id"] for r in db.tous("SELECT DISTINCT achat_id FROM achat_projets")}
    ids = [p["id"] for p in chercher(db, nom_projet)]
    if not ids:
        return set()
    marques = ", ".join("?" for _ in ids)
    return {r["achat_id"] for r in db.tous(f"SELECT achat_id FROM achat_projets WHERE projet_id IN ({marques})", ids)}


# --- Propositions à l'import (règles, puis IA locale) -------------------------------------------

_MOTS_VIDES = {"mon", "ma", "mes", "le", "la", "les", "de", "du", "des", "et", "pour", "projet", "maison", "noel",
               "cadeau", "cadeaux"}


def mots_cles(projet) -> set[str]:
    texte = sans_accents(f"{projet['nom']} {projet['description'] or ''}")
    return {m for m in re.findall(r"[a-z0-9]{3,}", texte) if m not in _MOTS_VIDES}


def projet_evident(db: Base, titre: str) -> tuple[int, str] | None:
    """(projet, raison) si un SEUL projet en cours a un mot distinctif écrit dans la désignation de l'achat
    (« Housse siège Clio 6R » -> « Ma Clio »). Sinon None : rien n'est rattaché tout seul."""
    mots_titre = set(re.findall(r"[a-z0-9]{3,}", sans_accents(titre or "")))
    candidats = []
    for p in tous(db):
        communs = mots_cles(p) & mots_titre
        if communs:
            candidats.append((p["id"], f"« {sorted(communs)[0]} » est écrit dans la désignation"))
    return candidats[0] if len(candidats) == 1 else None


def proposer(db: Base, achat_id: int, projet_id: int, raison: str, origine: str) -> None:
    db.executer("INSERT OR REPLACE INTO propositions_projet (achat_id, projet_id, raison, origine) VALUES (?, ?, ?, ?)",
                (achat_id, projet_id, raison, origine))


def propositions(db: Base, achat_id: int | None = None) -> list:
    sql = ("SELECT pp.*, p.nom AS projet, a.nom AS achat FROM propositions_projet pp "
           "JOIN projets p ON p.id = pp.projet_id JOIN achats a ON a.id = pp.achat_id")
    if achat_id is not None:
        return db.tous(sql + " WHERE pp.achat_id = ?", (achat_id,))
    return db.tous(sql + " ORDER BY pp.achat_id DESC")


def refuser_proposition(db: Base, achat_id: int, projet_id: int) -> None:
    db.executer("DELETE FROM propositions_projet WHERE achat_id = ? AND projet_id = ?", (achat_id, projet_id))


# --- Alertes de budget (80 % puis 100 %, un seul message par seuil) ----------------------------

def alertes_budget(db: Base) -> list[tuple[str, str, str, str]]:
    """[(clé unique, titre, message, niveau)] des projets qui ont atteint 80 % ou 100 % de leur budget."""
    resultat = []
    for b in lister(db):
        if not b["budget"] or b["pct"] is None:
            continue
        p = b["projet"]
        atteints = [s for s in SEUILS_ALERTE if b["pct"] >= s]
        if not atteints:
            continue
        seuil = atteints[-1]                                 # le plus haut seuil atteint seulement : pas de rafale
        verbe = "a dépassé son budget" if seuil == 100 else "a utilisé 80 % de son budget"
        resultat.append((f"projet:{p['id']}:{seuil}", f"Projet {p['nom']}",
                         f"Le projet « {p['nom']} » {verbe} : {euro(b['total'])} dépensés sur {euro(b['budget'])}.",
                         "urgent" if seuil == 100 else "attention"))
    return resultat


# --- Export ------------------------------------------------------------------------------------

def _lignes_export(db: Base, projet_id: int) -> list[list]:
    return [[date_fr(l["achat"]["date_achat"]), l["achat"]["nom"], l["achat"]["categorie"] or "",
             l["achat"]["magasin"] or "", f"{l['net']:.2f}".replace(".", ","), f"{l['part']:.2f}".replace(".", ","),
             "oui" if l["partage"] else ""] for l in achats_du_projet(db, projet_id)]


def exporter_csv(db: Base, projet_id: int, chemin: Path | str) -> int:
    b = bilan(db, projet_id)
    lignes = _lignes_export(db, projet_id)
    with open(chemin, "w", newline="", encoding="utf-8-sig") as f:
        ecrire = csv.writer(f, delimiter=";")
        ecrire.writerow([f"Projet : {b['projet']['nom']}"])
        ecrire.writerow(["Date", "Achat", "Catégorie", "Magasin", "Montant de l'achat", "Compté dans le projet",
                         "Partagé"])
        ecrire.writerows(lignes)
        ecrire.writerow([])
        ecrire.writerow(["", "Total du projet", "", "", "", f"{b['total']:.2f}".replace(".", ",")])
        if b["budget"]:
            ecrire.writerow(["", "Budget", "", "", "", f"{b['budget']:.2f}".replace(".", ",")])
        if b["prevu"]:
            ecrire.writerow(["", "Reste à acheter (souhaits)", "", "", "", f"{b['prevu']:.2f}".replace(".", ",")])
    return len(lignes)


def exporter_pdf(db: Base, projet_id: int, chemin: Path | str, aujourd_hui: date | None = None) -> int:
    """Récapitulatif PDF : en-tête, totaux, budget, liste des achats, total par catégorie."""
    import pymupdf
    b = bilan(db, projet_id)
    p = b["projet"]
    lignes = _lignes_export(db, projet_id)
    police = r"C:\Windows\Fonts\arial.ttf"
    options = {"fontname": "arial", "fontfile": police} if Path(police).is_file() else {"fontname": "helv"}
    document = pymupdf.open()
    page, y = None, 0

    def nouvelle_page():
        nonlocal page, y
        page = document.new_page()
        y = 50

    def ecrire(x, texte, taille=10, couleur=(0, 0, 0)):
        page.insert_text((x, y), str(texte)[:95], fontsize=taille, color=couleur, **options)

    nouvelle_page()
    ecrire(40, f"Projet : {p['nom']}", 18)
    y += 22
    ecrire(40, f"Récapitulatif au {date_fr((aujourd_hui or date.today()).isoformat())}", 10, (0.4, 0.4, 0.4))
    if p["description"]:
        y += 16
        ecrire(40, p["description"], 10, (0.3, 0.3, 0.3))
    y += 26
    resume = f"Total dépensé : {euro(b['total'])}   ·   {b['nombre']} achat(s)"
    if b["budget"]:
        resume += f"   ·   budget {euro(b['budget'])} ({b['pct']:.0f} %)"
    ecrire(40, resume.replace("\xa0", " "), 12, (0.8, 0.1, 0.1) if b["niveau"] == "depasse" else (0, 0, 0))
    if b["prevu"]:
        y += 18
        ecrire(40, f"Reste à acheter (liste de souhaits) : {euro(b['prevu'])}".replace("\xa0", " "), 10)
    y += 30
    colonnes = [(40, "Date"), (105, "Achat"), (360, "Catégorie"), (470, "Compté")]
    for x, titre in colonnes:
        ecrire(x, titre, 10, (0.4, 0.4, 0.4))
    y += 16
    for l in lignes:
        if y > 790:
            nouvelle_page()
        for (x, _), valeur in zip(colonnes, (l[0], l[1][:44], l[2][:18], l[5] + " €" + (" *" if l[6] else ""))):
            ecrire(x, valeur, 9)
        y += 14
    y += 10
    ecrire(40, "* achat partagé avec un autre projet : seule sa part est comptée ici.", 8, (0.4, 0.4, 0.4))
    y += 24
    if y > 760:
        nouvelle_page()
    ecrire(40, "Par catégorie", 12)
    y += 18
    for nom, total in par_categorie(db, projet_id):
        ecrire(40, nom, 10)
        ecrire(470, euro(total).replace("\xa0", " "), 10)
        y += 14
        if y > 790:
            nouvelle_page()
    document.save(str(chemin))
    document.close()
    return len(lignes)
