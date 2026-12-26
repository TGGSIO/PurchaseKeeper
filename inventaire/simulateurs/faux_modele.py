"""Faux modèle de langage : répond aux demandes de l'appli de façon déterministe, sans IA.

Il sert aux tests et à l'essai automatique du .exe (« avec Ollama » simulé). Il peut aussi se tromper
EXPRÈS pour vérifier que les contrôles de l'appli attrapent les erreurs :
- `erreurs` : tâches pour lesquelles la PREMIÈRE réponse est fausse (chiffre ou date inventés), la
  réponse corrigée arrivant après la demande de correction ;
- `toujours_faux` : tâches pour lesquelles il se trompe à chaque fois (l'appli doit s'arrêter après
  2 corrections et marquer « À VÉRIFIER »).
"""

from __future__ import annotations

import json
import re

from ..factures.extraction import extraire, frais_de_port
from ..outils import sans_accents, trouver_dates
from ..suggestions import categorie_probable

MARQUES = ["Apple", "Samsung", "Sony", "Logitech", "Lenovo", "Dell", "HP", "Asus", "Acer", "Bosch", "Makita",
           "Philips", "Xiaomi", "Google", "Microsoft", "Nintendo", "Canon", "Nikon", "Dyson", "Seagate", "Crucial",
           "Kingston", "TP-Link", "Netgear", "Anker", "JBL", "Bose", "Garmin", "Fitbit", "LG", "Brother", "Epson"]
COULEURS = {"NAT": "naturel", "TIT": "titane", "NOIR": "noir", "BLC": "blanc", "BLANC": "blanc", "GRIS": "gris",
            "BLEU": "bleu", "ROUGE": "rouge", "SID": "sidéral"}


class FauxModele:
    def __init__(self):
        self.erreurs: set[str] = set()
        self.toujours_faux: set[str] = set()
        self.texte_image = ""                # ce que « voit » le faux modèle sur une image
        self.filtre_en_trop = 0               # nombre de réponses où il ajoute « acheté en ligne » sans qu'on le demande
        self.demandes: list[str] = []         # tâches reçues, dans l'ordre

    def repondre(self, corps: dict) -> str:
        messages = corps.get("messages") or []
        premiere = next((m.get("content", "") for m in messages if m.get("role") == "user"), "")
        derniere = messages[-1].get("content", "") if messages else ""
        correction = "vérification automatique" in derniere
        if 'Réponds exactement {"ok": true}' in derniere:
            return json.dumps({"ok": True})
        tache = re.search(r"\[tache:([a-z\-]+)\]", premiere)
        tache = tache.group(1) if tache else ""
        self.demandes.append(tache + (" (correction)" if correction else ""))
        fausse = tache in self.toujours_faux or (tache in self.erreurs and not correction)
        fonction = getattr(self, "_" + tache.replace("-", "_"), None)
        if fonction is None:
            return "{}"
        return json.dumps(fonction(premiere, fausse), ensure_ascii=False)

    # --- factures -------------------------------------------------------------------------

    def _facture_texte(self, demande: str, fausse: bool) -> dict:
        texte = demande.split("<<<", 1)[-1].split(">>>", 1)[0]
        return _lire_facture(texte, fausse)

    def _facture_image(self, demande: str, fausse: bool) -> dict:
        return _lire_facture(self.texte_image, fausse)

    def _noms_articles(self, demande: str, fausse: bool) -> dict:
        articles = []
        for n, nom in re.findall(r"^(\d+)\. (.+)$", demande.split("Format", 1)[0], re.M):
            articles.append(_nettoyer(int(n), nom, fausse))
        return {"articles": articles}

    # --- classement -----------------------------------------------------------------------

    def _classement(self, demande: str, fausse: bool) -> dict:
        categories = re.search(r"Catégories possibles : (.+)", demande).group(1).split(", ")
        objets = []
        for ident, nom in re.findall(r"^- id (\d+) : ([^(\n]+)", demande, re.M):
            nom = nom.strip()
            probable = categorie_probable(nom) or "Autre"
            categorie = "Bricolage et jardin" if fausse else (probable if probable in categories else categories[-1])
            marque = next((m for m in MARQUES if re.search(rf"\b{re.escape(sans_accents(m))}\b", sans_accents(nom))), None)
            objets.append({"id": int(ident), "categorie": categorie,
                           "raison": f"« {nom} » correspond à la catégorie {categorie}.",
                           "marque": marque, "marque_ecrite": True, "modele": None, "modele_ecrit": True})
        return {"objets": objets}

    def _fiche(self, demande: str, fausse: bool) -> dict:
        """Nom court, marque, modèle, catégorie d'après la désignation (ou une marque inventée si `fausse`)."""
        titre = re.search(r"Désignation sur la facture : (.+)", demande).group(1).strip()
        categories = re.search(r"Catégories possibles : (.+)", demande).group(1).split(", ")
        mots = titre.split()
        marque = next((m for m in MARQUES if re.search(rf"\b{re.escape(sans_accents(m))}\b", sans_accents(titre))), None)
        if marque is None and mots and mots[0].isupper() and len(mots[0]) > 2:
            marque = mots[0]
        avant = re.split(r"\s+(?:avec|pour|compatible|\||-|,|lot)\b", titre, maxsplit=1, flags=re.I)[0]
        modele = " ".join(avant.split()[1:]) if marque and avant.split()[0].lower() == marque.lower() else None
        lot = re.search(r"lot de (\d+)", sans_accents(titre))
        nom = avant.strip() + (f" (lot de {lot.group(1)})" if lot else "")
        probable = categorie_probable(titre) or ""
        categorie = probable if probable in categories else None
        if fausse:
            marque, modele = "Samsung", None                       # marque inventée : l'appli doit la refuser
        return {"nom_court": nom, "marque": marque, "modele": modele or None, "categorie": categorie,
                "raison": f"« {titre[:40]} » relève de {categorie}." if categorie else None,
                "sur": {"nom_court": True, "marque": True, "modele": True, "categorie": bool(categorie)}}

    def _doublons(self, demande: str, fausse: bool) -> dict:
        paires = re.findall(r"^(\d+)\. ", demande.split("Format", 1)[0], re.M)
        return {"paires": [{"n": int(n), "meme_objet": True, "raison": "même nom, même prix et même date d'achat"}
                           for n in paires]}

    # --- questions ------------------------------------------------------------------------

    def _question(self, demande: str, fausse: bool) -> dict:
        question = sans_accents(demande.rsplit("Question :", 1)[-1])
        requete = {"table": "achats", "operation": "liste", "champ": None, "filtres": [], "tri": None,
                   "limite": None, "regroupement": None}
        if "combien" in question and ("depense" in question or "coute" in question):
            requete.update(operation="somme", champ="depense")
        elif "combien" in question:
            requete["operation"] = "nombre"
        if "garantie" in question:
            requete["filtres"].append({"champ": "garantie", "op": "en_cours", "valeur": None})
        for categorie in re.findall(r"en (informatique|telephonie|outils|audio)", question):
            requete["filtres"].append({"champ": "categorie", "op": "egal", "valeur": categorie.capitalize()})
        magasin = re.search(r"chez (\w+)", demande.rsplit("Question :", 1)[-1])
        if magasin:
            requete["filtres"].append({"champ": "magasin", "op": "egal", "valeur": magasin.group(1)})
        for expression in ("cette annee", "ce mois", "le mois dernier", "l'annee derniere"):
            if expression in question:
                requete["filtres"].append({"champ": "date_achat", "op": "periode",
                                           "valeur": "l'année dernière" if fausse else expression})
                break
        else:
            mois = re.search(r"en (janvier|fevrier|mars|avril|mai|juin|juillet|aout|septembre|octobre|novembre|"
                             r"decembre)", question)
            if mois:
                requete["filtres"].append({"champ": "date_achat", "op": "periode", "valeur": mois.group(1)})
        if "plus cher" in question:
            requete.update(tri={"champ": "prix", "sens": "decroissant"}, limite=1)
        if fausse:
            requete["filtres"].append({"champ": "prix_ttc; DROP TABLE achats", "op": "egal", "valeur": 1})
        if self.filtre_en_trop > 0:            # erreur réelle vue avec gemma3:4b : « chez Amazon » -> « en ligne »
            self.filtre_en_trop -= 1
            requete["filtres"].append({"champ": "en_ligne", "op": "vrai", "valeur": True})
        return requete

    def _ajout_phrase(self, demande: str, fausse: bool) -> dict:
        phrase = demande.rsplit("Phrase :", 1)[-1].strip()
        normale = sans_accents(phrase)
        quand = re.search(r"((?:avant |apres )?(?:lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche|demain|hier|"
                          r"aujourd'hui)(?: prochain| dernier)?|dans \d+ jours)", normale)
        quand = phrase[quand.start():quand.end()] if quand else None
        if "rappel" in normale:
            titre = re.sub(r"^.*?rappelle[- ]moi (?:de |d')", "", phrase, flags=re.I)
            titre = re.split(r"\s+(?:avant|apres|lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche|demain)\b", titre)[0]
            return {"type": "rappel", "titre": titre[:1].upper() + titre[1:], "quand": quand,
                    "heure": None, "objet": titre.split()[-1] if titre else None}
        prix = re.search(r"(\d+(?:[,.]\d+)?)\s*(?:€|euros?)", phrase)
        magasin = re.search(r"chez ([A-Z][\w\-]*)", phrase)
        nom = re.search(r"achet[ée] (?:une? |des |le |la )?(.+?)(?: \d| chez| hier|$)", phrase)
        return {"type": "achat", "nom": nom.group(1) if nom else None,
                "prix": (float(prix.group(1).replace(",", ".")) + (5 if fausse else 0)) if prix else None,
                "magasin": magasin.group(1) if magasin else None, "quand": quand}

    # --- rédaction ------------------------------------------------------------------------

    def _redaction(self, demande: str, fausse: bool) -> dict:
        reperes = re.findall(r"^- \{([a-z_]+)\} : ", demande, re.M)
        champs = list(json.loads(demande.rsplit("Format : ", 1)[-1]).keys())
        phrases = {
            "objet": "{objet}", "magasin": "chez {magasin}", "date_achat": "le {date_achat}", "prix": "pour {prix}",
            "numero_commande": "(commande {numero_commande})", "fin_garantie": "Garantie jusqu'au {fin_garantie}.",
            "etat": "{etat}.", "numero_suivi": "Suivi : {numero_suivi}.", "montant_attendu": "Montant : {montant_attendu}.",
            "fin_retractation": "Délai jusqu'au {fin_retractation}.", "date_retour": "Renvoyé le {date_retour}.",
        }
        corps = " ".join(phrases[r] for r in reperes if r in phrases)
        if fausse:
            corps += " Il a coûté 999 € le 01/01/2021."
        textes = {}
        for champ in champs:
            if champ in ("objet", "titre"):
                textes[champ] = "{objet}" + (" – {etat}" if "etat" in reperes and champ == "titre" else "")
            else:
                textes[champ] = "Bonjour,\n\n" + corps + "\n\nCordialement," if champ == "message" else corps
        return textes

    def _bilan(self, demande: str, fausse: bool) -> dict:
        lignes = re.findall(r"^- ([^:\n]+) : (.+)$", demande.split("Tableau :", 1)[-1], re.M)
        phrases = [f"{libelle} : {valeur}." for libelle, valeur in lignes[:4]]
        if fausse:
            phrases.append("Vous auriez pu économiser 1 234 €.")
        return {"texte": " ".join(phrases) or "Rien à signaler."}

    _conseils = _bilan

    # --- documents ------------------------------------------------------------------------

    def _document(self, demande: str, fausse: bool) -> dict:
        extrait = demande.split("<<<", 1)[-1].split(">>>", 1)[0]
        phrases = [p.strip() for p in re.split(r"(?<=[.!?])\s+|\n", extrait) if p.strip()]
        reponse = {"duree_garantie": None, "exclusions": [], "conditions_retour": [], "autres": []}
        for p in phrases:
            n = sans_accents(p)
            duree = re.search(r"(\d+)\s*(ans?|mois)\b", n)
            if reponse["duree_garantie"] is None and "garanti" in n and duree:
                mois = int(duree.group(1)) * (1 if duree.group(2) == "mois" else 12)
                reponse["duree_garantie"] = {"valeur": duree.group(0), "mois": mois + (12 if fausse else 0),
                                             "phrase": p, "sur": True}
            elif "exclu" in n or "ne couvre pas" in n:
                reponse["exclusions"].append({"texte": p[:80], "phrase": p})
            elif "retour" in n or "rembours" in n:
                reponse["conditions_retour"].append({"texte": p[:80], "phrase": p})
        return reponse


def _ligne_contenant(lignes: list[str], test) -> str:
    return next((l.strip() for l in lignes if test(l)), "")


def _lire_facture(texte: str, fausse: bool) -> dict:
    e = extraire(texte)
    lignes = [l for l in texte.splitlines() if l.strip()]

    def montant(valeur):
        if valeur is None:
            return {"valeur": None, "phrase": "", "sur": True}
        ecrit = f"{valeur:.2f}".replace(".", ",")
        return {"valeur": valeur, "phrase": _ligne_contenant(lignes, lambda l: ecrit in l.replace(" ", "")
                                                                    or f"{valeur:.2f}" in l), "sur": True}

    date_texte = e.date.strftime("%d/%m/%Y") if e.date else None
    phrase_date = _ligne_contenant(lignes, lambda l: any(d == e.date for _, d in trouver_dates(l))) if e.date else ""
    total = montant(e.total)
    if fausse and e.total is not None:
        total["valeur"] = round(e.total + 10, 2)          # total inventé
        date_texte = "31/12/2031"                         # date inventée, dans le futur
    articles = []
    for l in e.lignes:
        prix = l.prix or 0
        articles.append({"nom": l.nom, "quantite": l.quantite, "prix_unitaire": round(prix / max(1, l.quantite), 2),
                         "montant": prix, "phrase": _ligne_contenant(lignes, lambda x, n=l.nom: n[:12] in x),
                         "sur": True})
    return {
        "magasin": {"valeur": e.magasin or None,
                    "phrase": _ligne_contenant(lignes, lambda l: sans_accents(e.magasin or "§")[:5] in sans_accents(l)),
                    "sur": True},
        "date": {"valeur": date_texte, "phrase": phrase_date, "sur": True},
        "numero_facture": {"valeur": e.numero_facture or None,
                           "phrase": _ligne_contenant(lignes, lambda l: bool(e.numero_facture) and e.numero_facture in l),
                           "sur": True},
        "numero_commande": {"valeur": e.numero_commande or None,
                            "phrase": _ligne_contenant(lignes, lambda l: bool(e.numero_commande) and e.numero_commande in l),
                            "sur": True},
        "numero_suivi": {"valeur": None, "phrase": "", "sur": True},
        "total": total, "tva": montant(e.tva), "frais_port": montant(frais_de_port(texte)),
        "remise": {"valeur": None, "phrase": "", "sur": True},
        "articles": articles,
    }


def _nettoyer(n: int, nom: str, fausse: bool) -> dict:
    mots = nom.split()
    marque = next((m for m in MARQUES if mots and sans_accents(mots[0]) == sans_accents(m)), "")
    reste = mots[1:] if marque else mots
    capacite = ""
    couleurs = []
    gardes = []
    for mot in reste:
        go = re.fullmatch(r"(\d+)\s*(GB|GO|TB|TO)", mot.upper())
        if go:
            capacite = f"{go.group(1)} {'Go' if go.group(2) in ('GB', 'GO') else 'To'}"
        elif mot.upper() in COULEURS:
            couleurs.append(COULEURS[mot.upper()])
        else:
            gardes.append(mot if any(c.isdigit() for c in mot) or mot.upper() in ("SSD", "USB", "HDMI", "TV", "PC")
                          else mot.capitalize())
    modele = " ".join(gardes)
    if modele.upper().startswith("IPHONE"):
        modele = "iPhone" + modele[6:]
    couleur = " ".join(reversed(couleurs))
    propre = modele + (f" {capacite}" if capacite else "") + (f", {couleur}" if couleur else "")
    if fausse:
        propre += " (2024)"
    return {"n": n, "nom": propre.strip(), "marque": marque, "modele": modele, "capacite": capacite, "couleur": couleur}
