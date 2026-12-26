"""« Demander à mon inventaire » et « Ajouter par une phrase ».

L'IA ne calcule RIEN de tête. Elle traduit la question en une petite requête structurée (JSON :
opération, filtres, tri), choisie dans une liste fermée de champs et d'opérations. Le CODE :
- contrôle cette requête (champs connus, valeurs présentes dans la question, période comprise) et la
  renvoie au modèle pour correction si besoin (2 fois au plus) ;
- convertit lui-même les périodes (« cette année », « en octobre ») en dates ;
- construit la requête SQL (paramètres séparés, jamais de texte du modèle collé dans le SQL) ;
- l'exécute sur une connexion en LECTURE SEULE (mode=ro, query_only, autorisations limitées à SELECT) ;
- affiche le résultat exact, les lignes concernées et la requête utilisée.
"""

from __future__ import annotations

import json
import re
import sqlite3
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from .. import achats as achats_
from ..outils import date_fr, euro, pluriel, sans_accents
from ..stats import NET
from . import controles, dates
from .client import ReponseIllisible
from .verification import Erreur, avec_corrections, demande_correction

TACHE_QUESTION = "[tache:question]"
TACHE_PHRASE = "[tache:ajout-phrase]"

# --- Ce que le modèle a le droit de demander ----------------------------------------------

# champ -> (expression SQL, type, libellé). Seules ces expressions peuvent entrer dans le SQL.
CHAMPS = {
    "achats": {
        "nom": ("a.nom", "texte", "nom"),
        "marque": ("a.marque", "texte", "marque"),
        "modele": ("a.modele", "texte", "modèle"),
        "categorie": ("c.nom", "texte", "catégorie"),
        "magasin": ("m.nom", "texte", "magasin"),
        "date_achat": ("a.date_achat", "date", "date d'achat"),
        "prix": ("a.prix_ttc", "nombre", "prix payé"),
        "depense": (NET, "nombre", "dépense (remboursements déduits)"),
        "etat": ("a.etat", "texte", "état"),
        "lieu_stockage": ("a.lieu_stockage", "texte", "lieu de rangement"),
        "pret_a": ("a.pret_a", "texte", "prêté à"),
        "moyen_paiement": ("a.moyen_paiement", "texte", "moyen de paiement"),
        "en_ligne": ("a.en_ligne", "booleen", "acheté en ligne"),
        "occasion": ("a.occasion", "booleen", "occasion"),
        "garantie": (None, "garantie", "garantie"),     # calculée par l'appli (dates de réception, durée)
    },
    "abonnements": {
        "nom": ("b.nom", "texte", "nom"),
        "montant": ("b.montant", "nombre", "montant"),
        "frequence": ("b.frequence", "texte", "fréquence"),
        "prochaine_date": ("b.prochaine_date", "date", "prochaine échéance"),
        "date_resiliation": ("b.date_resiliation", "date", "résiliation"),
    },
}
FROM = {
    "achats": "FROM achats a LEFT JOIN categories c ON c.id = a.categorie_id LEFT JOIN magasins m ON m.id = a.magasin_id",
    "abonnements": "FROM abonnements b",
}
COLONNES = {
    "achats": [("nom", "Objet"), ("categorie", "Catégorie"), ("magasin", "Magasin"), ("date_achat", "Date"),
               ("prix", "Prix")],
    "abonnements": [("nom", "Abonnement"), ("montant", "Montant"), ("frequence", "Fréquence"),
                    ("prochaine_date", "Prochaine échéance")],
}
OPERATIONS = {"liste": "liste", "somme": "somme", "nombre": "nombre", "moyenne": "moyenne", "maximum": "plus grand",
              "minimum": "plus petit"}
REGROUPEMENTS = {"categorie": ("c.nom", "Catégorie"), "magasin": ("m.nom", "Magasin"),
                 "mois": ("substr(a.date_achat, 1, 7)", "Mois"), "annee": ("substr(a.date_achat, 1, 4)", "Année")}
_OPS = {
    "texte": {"egal": "=", "=": "=", "contient": "contient", "different": "!=", "!=": "!=", "est_vide": "vide"},
    "nombre": {"egal": "=", "=": "=", "superieur": ">", ">": ">", "superieur_ou_egal": ">=", ">=": ">=",
               "inferieur": "<", "<": "<", "inferieur_ou_egal": "<=", "<=": "<=", "different": "!=", "!=": "!="},
    "date": {"periode": "periode", "avant": "<", "apres": ">=", "est_vide": "vide"},
    "booleen": {"vrai": "vrai", "faux": "faux", "egal": "egal", "=": "egal"},
    "garantie": {"en_cours": "en_cours", "expiree": "expiree", "expire_bientot": "bientot", "egal": "egal",
                 "=": "egal"},
}
LIMITE_LIGNES = 200


class RequeteRefusee(Exception):
    """Requête qui n'est pas une simple lecture : elle n'est jamais exécutée."""


@dataclass
class Requete:
    table: str
    operation: str
    champ: str | None
    filtres: list[tuple[str, str, object]]        # (champ, opération normalisée, valeur convertie)
    tri: tuple[str, str] | None
    limite: int | None
    regroupement: str | None
    descriptions: list[str] = field(default_factory=list)   # ce que l'appli a compris, en clair
    garantie: str | None = None                   # filtre calculé après la lecture
    sql: str = ""
    parametres: list = field(default_factory=list)
    refuses: list[str] = field(default_factory=list)        # filtres ajoutés par l'IA sans être demandés : non appliqués


@dataclass
class Reponse:
    question: str
    compris: str = ""                 # requête relue en français
    sql: str = ""                     # requête exécutée, montrée telle quelle
    resultat: str = ""                # phrase de résultat (chiffres venus de la base)
    colonnes: list[str] = field(default_factory=list)
    lignes: list[list] = field(default_factory=list)
    identifiants: list[int] = field(default_factory=list)
    erreurs: list[str] = field(default_factory=list)
    corrections: int = 0
    alertes: list[str] = field(default_factory=list)   # « Filtre ajouté par l'IA, à vérifier »...
    niveau: str = ""                                   # « orange » quand une alerte demande de vérifier


FILTRE_AJOUTE = "filtre_ajoute"     # clé des erreurs « filtre que la question ne demande pas »


# --- Interprétation par le modèle ---------------------------------------------------------

SYSTEME = (
    "Tu traduis une question en français sur un inventaire d'achats en une requête JSON. Tu ne calcules jamais "
    "toi-même : tu décris seulement quoi lire. Utilise UNIQUEMENT les champs et opérations listés. N'ajoute AUCUN "
    "filtre que la question ne demande pas explicitement. Les valeurs de filtre doivent être recopiées de la "
    "question (pour une période, recopie les mots de la question, par exemple \"cette année\", \"octobre\", "
    "\"le mois dernier\"). Réponds uniquement en JSON.")


def _description_schema(categories: list[str]) -> str:
    lignes = ["Tables et champs :"]
    for table, champs in CHAMPS.items():
        lignes.append(f"- {table} : " + ", ".join(f"{c} ({t})" for c, (_, t, _) in champs.items()))
    lignes += [
        "Opérations : " + ", ".join(OPERATIONS) + " (somme/moyenne/maximum/minimum portent sur \"champ\" ; "
        "pour l'argent dépensé, utilise le champ depense).",
        "Filtres : texte -> egal, contient, different ; nombre -> egal, superieur, inferieur ; "
        "date -> periode (valeur : expression de la question), avant, apres ; booleen -> vrai, faux ; "
        "garantie -> en_cours, expiree, expire_bientot.",
        "Regroupement possible (achats) : " + ", ".join(REGROUPEMENTS) + ". Tri : champ + \"croissant\"/\"decroissant\".",
        "Catégories existantes : " + ", ".join(categories) + ".",
        "Format : " + json.dumps({"table": "achats", "operation": "somme", "champ": "depense",
                                  "filtres": [{"champ": "categorie", "op": "egal", "valeur": "Informatique"},
                                              {"champ": "date_achat", "op": "periode", "valeur": "cette année"}],
                                  "tri": None, "limite": None, "regroupement": None}, ensure_ascii=False),
    ]
    return "\n".join(lignes)


def interpreter(client, question: str, categories: list[str], magasins: list[str], aujourd_hui: date,
                corrections: int = 2) -> tuple[Requete | None, list[str], int]:
    """(requête contrôlée, erreurs restantes, corrections faites).

    Une requête invalide est redemandée jusqu'à `corrections` fois. Un filtre que la question ne demande pas
    (« acheté en ligne » pour « chez Amazon ») n'est jamais appliqué : la requête est redemandée UNE fois avec
    cette erreur ; si le modèle insiste, la requête s'exécute sans ce filtre et `requete.refuses` le signale.
    """
    historique = [{"role": "system", "content": SYSTEME},
                  {"role": "user", "content": f"{TACHE_QUESTION}\n{_description_schema(categories)}\n\n"
                                              f"Question : {question}"}]
    relance_pour_ajout = False
    corrections_faites = 0
    requete, erreurs = None, []
    for essai in range(corrections + 2):
        brut = ""
        try:
            donnees, brut = client.json(historique)
            requete, erreurs = analyser(donnees, question, categories, magasins, aujourd_hui)
        except ReponseIllisible as exc:
            requete, erreurs = None, [Erreur("", f"ta réponse n'est pas utilisable ({exc}) ; réponds en JSON")]
        graves = [e for e in erreurs if e.cle != FILTRE_AJOUTE]
        ajoutes = [e for e in erreurs if e.cle == FILTRE_AJOUTE]
        if not erreurs:
            break
        if graves and corrections_faites < corrections:
            pass                                    # requête invalide : nouvelle correction
        elif not graves and ajoutes and not relance_pour_ajout:
            relance_pour_ajout = True               # filtre non demandé : une seule relance
        else:
            break
        corrections_faites += 1
        historique = historique + [{"role": "assistant", "content": brut or "(réponse vide)"},
                                   {"role": "user", "content": demande_correction(erreurs)}]
    graves = [e for e in erreurs if e.cle != FILTRE_AJOUTE]
    if graves or requete is None:
        return None, [e.message for e in erreurs], corrections_faites
    return requete, [], corrections_faites


def analyser(donnees: dict, question: str, categories: list[str], magasins: list[str],
             aujourd_hui: date) -> tuple[Requete | None, list[Erreur]]:
    """Contrôle la requête proposée : tout ce qui n'est pas dans la liste fermée est refusé."""
    erreurs: list[Erreur] = []
    if not isinstance(donnees, dict):
        return None, [Erreur("", "la réponse doit être un objet JSON")]
    table = str(donnees.get("table") or "achats").strip().lower()
    if table not in CHAMPS:
        return None, [Erreur("table", f"table « {table} » inconnue (possibles : {', '.join(CHAMPS)})")]
    champs = CHAMPS[table]
    operation = str(donnees.get("operation") or "liste").strip().lower()
    if operation not in OPERATIONS:
        erreurs.append(Erreur("operation", f"opération « {operation} » inconnue (possibles : {', '.join(OPERATIONS)})"))
        operation = "liste"
    champ = donnees.get("champ")
    if operation in ("somme", "moyenne", "maximum", "minimum"):
        champ = str(champ or ("depense" if table == "achats" else "montant")).strip().lower()
        if champ not in champs or champs[champ][1] != "nombre":
            erreurs.append(Erreur("champ", f"« {champ} » n'est pas un champ numérique de {table} "
                                           f"(possibles : {', '.join(c for c, v in champs.items() if v[1] == 'nombre')})"))
            champ = None
    else:
        champ = None

    requete = Requete(table, operation, champ, [], None, None, None)
    question_normale = sans_accents(question)
    for numero, filtre in enumerate(donnees.get("filtres") or [], start=1):
        if not isinstance(filtre, dict):
            erreurs.append(Erreur("filtres", f"filtre {numero} : format inattendu"))
            continue
        nom = str(filtre.get("champ") or "").strip().lower()
        op = str(filtre.get("op") or "egal").strip().lower()
        valeur = filtre.get("valeur")
        if nom not in champs:
            erreurs.append(Erreur("filtres", f"filtre {numero} : champ « {nom} » inconnu pour {table} "
                                             f"(possibles : {', '.join(champs)})"))
            continue
        _, sorte, libelle = champs[nom]
        if op not in _OPS[sorte]:
            erreurs.append(Erreur("filtres", f"filtre {numero} : opération « {op} » impossible sur {nom} "
                                             f"(possibles : {', '.join(k for k in _OPS[sorte] if k.isalpha() or '_' in k)})"))
            continue
        op = _OPS[sorte][op]
        probleme, convertie, description, ajoute = _convertir(nom, sorte, op, valeur, libelle, question,
                                                              question_normale, categories, magasins, aujourd_hui)
        if ajoute:
            # Filtre que la question ne demande pas : refusé (jamais appliqué) et signalé.
            requete.refuses.append(_texte_filtre(libelle, sorte, op, valeur))
            erreurs.append(Erreur(FILTRE_AJOUTE, f"filtre {numero} ({_texte_filtre(libelle, sorte, op, valeur)}) : "
                                                 f"{probleme} ; la question ne le demande pas, ne l'ajoute pas"))
            continue
        if probleme:
            erreurs.append(Erreur("filtres", f"filtre {numero} : {probleme}"))
            continue
        if sorte == "garantie":
            requete.garantie = convertie
        else:
            requete.filtres.append((nom, op, convertie))
        requete.descriptions.append(description)

    tri = donnees.get("tri")
    if isinstance(tri, dict) and tri.get("champ"):
        nom = str(tri["champ"]).strip().lower()
        sens = "desc" if sans_accents(str(tri.get("sens") or tri.get("ordre") or "")).startswith(("dec", "desc")) else "asc"
        if nom in champs and champs[nom][0]:
            requete.tri = (nom, sens)
        else:
            erreurs.append(Erreur("tri", f"tri sur « {nom} » impossible"))
    regroupement = donnees.get("regroupement")
    if regroupement:
        regroupement = str(regroupement).strip().lower()
        if table != "achats" or regroupement not in REGROUPEMENTS:
            erreurs.append(Erreur("regroupement", f"regroupement « {regroupement} » impossible "
                                                  f"(possibles : {', '.join(REGROUPEMENTS)})"))
        else:
            requete.regroupement = regroupement
    limite = controles.lire_nombre(donnees.get("limite"))
    if limite is not None:
        if not 1 <= limite <= LIMITE_LIGNES or limite != int(limite):
            erreurs.append(Erreur("limite", f"limite « {donnees.get('limite')} » impossible"))
        elif not controles.nombre_present(limite, question) and not _mot_nombre_present(int(limite), question_normale):
            requete.refuses.append(f"seulement {int(limite)} ligne{'s' if limite > 1 else ''}")
            erreurs.append(Erreur(FILTRE_AJOUTE, f"la limite {int(limite)} n'est pas dans la question : mets null"))
        else:
            requete.limite = int(limite)
    if any(e.cle != FILTRE_AJOUTE for e in erreurs):
        return None, erreurs
    construire_sql(requete)          # sans les filtres refusés
    return requete, erreurs


def _texte_filtre(libelle: str, sorte: str, op: str, valeur) -> str:
    """Filtre refusé, écrit en clair pour l'utilisateur."""
    if op == "vide":
        return f"{libelle} non renseigné"
    if sorte == "booleen":
        vrai = op == "vrai" or (op == "egal" and valeur in (True, 1, "1", "vrai", "oui", "true"))
        return f"{libelle} : {'oui' if vrai else 'non'}"
    if sorte == "garantie":
        return f"garantie : {str(valeur or op).replace('_', ' ')}"
    signe = {"periode": ":", "contient": "contient", "=": "=", "!=": "différent de"}.get(op, op)
    return f"{libelle} {signe} « {valeur} »"


# Mots de la question qui justifient un filtre sans valeur recopiée (oui/non, garantie, non renseigné).
_JUSTIFICATIONS = {
    ("en_ligne", True): r"en ligne|internet|sur le (?:web|net|site)|a distance|par correspondance|commande",
    ("en_ligne", False): r"en magasin|en boutique|pas en ligne|sur place",
    ("occasion", True): r"occasion|reconditionn|seconde main",
    ("occasion", False): r"\bneu(?:f|fs|ve|ves)\b|pas d'occasion",
    "garantie": r"garanti",
    "vide": r"\bsans\b|\bpas de\b|non renseign|\bvides?\b|manqu|inconnu|\baucune?\b",
}


_NOMBRES_MOTS = {1: "un", 2: "deux", 3: "trois", 4: "quatre", 5: "cinq", 6: "six", 7: "sept", 8: "huit", 9: "neuf",
                 10: "dix"}


def _mot_nombre_present(n: int, question_normale: str) -> bool:
    return bool(re.search(rf"\b{_NOMBRES_MOTS.get(n, '§')}\b", question_normale)) or \
        (n == 1 and re.search(r"\ble plus\b|\bla plus\b", question_normale) is not None)


def _convertir(nom, sorte, op, valeur, libelle, question, question_normale, categories, magasins, aujourd_hui):
    """(problème, valeur convertie, description en clair, filtre non demandé ?) d'un filtre."""
    probleme, convertie, description = _convertir_filtre(nom, sorte, op, valeur, libelle, question, question_normale,
                                                         categories, magasins, aujourd_hui)
    non_demande = probleme.startswith(_NON_DEMANDE)
    return probleme.removeprefix(_NON_DEMANDE), convertie, description, non_demande


_NON_DEMANDE = "§"          # marque interne : la question ne demande pas ce filtre


def _convertir_filtre(nom, sorte, op, valeur, libelle, question, question_normale, categories, magasins, aujourd_hui):
    if op == "vide":
        if not re.search(_JUSTIFICATIONS["vide"], question_normale):
            return f"{_NON_DEMANDE}« {libelle} non renseigné » n'est pas demandé", None, ""
        return "", None, f"{libelle} non renseigné"
    if sorte == "booleen":
        vrai = op == "vrai" or (op == "egal" and valeur in (True, 1, "1", "vrai", "oui", "true"))
        motif = _JUSTIFICATIONS.get((nom, vrai))
        if motif is None or not re.search(motif, question_normale):
            return f"{_NON_DEMANDE}« {libelle} : {'oui' if vrai else 'non'} » n'est pas demandé", None, ""
        return "", vrai, f"{libelle} : {'oui' if vrai else 'non'}"
    if sorte == "garantie":
        if not re.search(_JUSTIFICATIONS["garantie"], question_normale):
            return f"{_NON_DEMANDE}la garantie n'est pas évoquée", None, ""
        cle = op if op != "egal" else {"en cours": "en_cours", "en_cours": "en_cours", "expiree": "expiree",
                                       "expire_bientot": "bientot"}.get(sans_accents(str(valeur or "")), "")
        if cle not in ("en_cours", "expiree", "bientot"):
            return "garantie : utilise en_cours, expiree ou expire_bientot", None, ""
        return "", cle, {"en_cours": "garantie en cours", "expiree": "garantie expirée",
                         "bientot": "garantie qui expire dans moins de 90 jours"}[cle] + " (calculée par l'appli)"
    if valeur in (None, ""):
        return f"valeur manquante pour {nom}", None, ""
    if sorte == "date":
        texte = str(valeur)
        if op == "periode":
            p = dates.periode(texte, aujourd_hui)
            if p is None:
                return (f"période « {texte} » incomprise : recopie les mots de la question "
                        "(par exemple « cette année », « octobre », « le mois dernier », « 2025 »)"), None, ""
            if not _expression_dans_question(texte, question_normale):
                return f"{_NON_DEMANDE}la période « {texte} » n'est pas dans la question", None, ""
            return "", (p.debut.isoformat(), p.fin.isoformat()), (
                f"{libelle} : {p.libelle} (du {date_fr(p.debut)} au {date_fr(p.dernier_jour)}, calculé par l'appli)")
        j = dates.jour(texte, aujourd_hui, sens="passe")
        if j is None:
            return f"date « {texte} » incomprise", None, ""
        if not _expression_dans_question(texte, question_normale):
            return f"{_NON_DEMANDE}la date « {texte} » n'est pas dans la question", None, ""
        return "", j.date.isoformat(), f"{libelle} {'avant le' if op == '<' else 'depuis le'} {date_fr(j.date)}"
    if sorte == "nombre":
        n = controles.lire_nombre(valeur)
        if n is None:
            return f"« {valeur} » n'est pas un nombre", None, ""
        if not controles.nombre_present(n, question):
            return f"{_NON_DEMANDE}le nombre {n:g} n'est pas dans la question", None, ""
        return "", n, f"{libelle} {op} {euro(n)}"
    texte = str(valeur).strip()
    if nom == "categorie":
        exacte = next((c for c in categories if sans_accents(c) == sans_accents(texte)), None)
        if exacte is None:
            return f"la catégorie « {texte} » n'existe pas (catégories : {', '.join(categories)})", None, ""
        if not any(len(m) >= 3 and m[:5] in question_normale for m in re.findall(r"[a-z0-9]+", sans_accents(exacte))):
            return f"{_NON_DEMANDE}la catégorie « {exacte} » ne correspond à rien dans la question", None, ""
        texte = exacte
    elif not controles.texte_present(texte, question, seuil=1.0) and not (
            nom == "magasin" and any(sans_accents(texte) == sans_accents(m) for m in magasins)
            and controles.texte_present(texte, question, seuil=0.6)):
        return f"{_NON_DEMANDE}la valeur « {texte} » n'est pas dans la question", None, ""
    description = {"=": f"{libelle} = « {texte} »", "!=": f"{libelle} différent de « {texte} »",
                   "contient": f"{libelle} contient « {texte} »"}[op]
    return "", texte, description


def _expression_dans_question(expression: str, question_normale: str) -> bool:
    mots = [m for m in re.findall(r"[a-z0-9]+", sans_accents(expression)) if m not in ("le", "la", "l", "les", "en", "de")]
    return all(m in question_normale for m in mots) if mots else False


# --- Construction et exécution de la requête ----------------------------------------------

def construire_sql(requete: Requete) -> None:
    """SQL paramétré à partir de la requête contrôlée. Aucun texte venant du modèle n'y est collé."""
    champs = CHAMPS[requete.table]
    alias = "a" if requete.table == "achats" else "b"
    conditions, parametres = [], []
    for nom, op, valeur in requete.filtres:
        expression, sorte, _ = champs[nom]
        if op == "vide":
            conditions.append(f"({expression} IS NULL OR {expression} = '')")
        elif sorte == "booleen":
            conditions.append(f"{expression} = ?")
            parametres.append(1 if valeur else 0)
        elif sorte == "date" and op == "periode":
            conditions.append(f"{expression} >= ? AND {expression} < ?")
            parametres.extend(valeur)
        elif sorte == "date":
            conditions.append(f"{expression} {op} ?")
            parametres.append(valeur)
        elif sorte == "nombre":
            conditions.append(f"{expression} {op} ?")
            parametres.append(valeur)
        elif op == "contient":
            conditions.append(f"sans_accents({expression}) LIKE ?")
            parametres.append(f"%{sans_accents(valeur)}%")
        else:
            conditions.append(f"sans_accents({expression}) {op} ?")
            parametres.append(sans_accents(valeur))
    ou =(" WHERE " + " AND ".join(conditions)) if conditions else ""
    colonnes = [f"{alias}.id AS id"] + [f"{champs[c][0]} AS {c}" for c, _ in COLONNES[requete.table]]
    if requete.table == "achats":
        colonnes += [f"{NET} AS depense", "a.date_reception AS date_reception", "a.occasion AS occasion_",
                     "a.garantie_commerciale_mois AS garantie_mois"]
    if requete.champ and requete.champ not in [c for c, _ in COLONNES[requete.table]] + ["depense"]:
        colonnes.append(f"{champs[requete.champ][0]} AS {requete.champ}")
    ordre = ""
    if requete.tri:
        ordre = f" ORDER BY {champs[requete.tri[0]][0]} {'DESC' if requete.tri[1] == 'desc' else 'ASC'}"
    elif requete.table == "achats":
        ordre = " ORDER BY COALESCE(a.date_achat, '') DESC"
    limite = min(requete.limite or LIMITE_LIGNES, LIMITE_LIGNES)
    requete.sql = f"SELECT {', '.join(colonnes)} {FROM[requete.table]}{ou}{ordre} LIMIT {limite}"
    requete.parametres = parametres


_INTERDITS = re.compile(r"\b(?:insert|update|delete|drop|alter|create|attach|detach|pragma|replace|vacuum|reindex|"
                        r"analyze|savepoint|release|begin|commit|rollback|load_extension|writefile|readfile)\b", re.I)


def verifier_sql(sql: str) -> None:
    """Refuse tout ce qui n'est pas UNE lecture simple. Lève RequeteRefusee."""
    texte = (sql or "").strip()
    if texte.endswith(";"):
        texte = texte[:-1]
    if ";" in texte:
        raise RequeteRefusee("plusieurs instructions dans une même requête")
    if not re.match(r"(?is)^select\b", texte):
        raise RequeteRefusee("seules les lectures (SELECT) sont permises")
    sans_chaines = re.sub(r"'(?:[^']|'')*'", "''", texte)
    mot = _INTERDITS.search(sans_chaines)
    if mot:
        raise RequeteRefusee(f"mot interdit dans une lecture : {mot.group(0).upper()}")


_AUTORISES = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION}


def _autoriser(action, *_):
    return sqlite3.SQLITE_OK if action in _AUTORISES else sqlite3.SQLITE_DENY


def executer_lecture_seule(chemin_base: Path | str, sql: str, parametres=()) -> list[sqlite3.Row]:
    """Exécute une lecture sur une connexion qui ne PEUT PAS écrire, même si le SQL le demandait :
    fichier ouvert en lecture seule, query_only, et autorisations limitées à la lecture."""
    verifier_sql(sql)
    if hasattr(chemin_base, "cx") and getattr(chemin_base, "chiffree", False):
        # Base chiffrée (ouverte en mémoire) : la question porte sur une copie en mémoire, jamais sur le disque.
        cx = sqlite3.connect(":memory:")
        cx.deserialize(chemin_base.cx.serialize())
    else:
        chemin = chemin_base.chemin if hasattr(chemin_base, "cx") else chemin_base
        cx = sqlite3.connect(Path(chemin).resolve().as_uri() + "?mode=ro", uri=True, timeout=5)
    try:
        cx.row_factory = sqlite3.Row
        cx.execute("PRAGMA query_only = ON")
        cx.create_function("sans_accents", 1, sans_accents, deterministic=True)
        cx.set_authorizer(_autoriser)
        compteur = [0]

        def garde_fou():
            compteur[0] += 1
            return 1 if compteur[0] > 20000 else 0       # requête anormalement longue : abandon
        cx.set_progress_handler(garde_fou, 1000)
        try:
            return cx.execute(sql, tuple(parametres)).fetchall()
        except sqlite3.DatabaseError as exc:
            raise RequeteRefusee(f"requête refusée par la base : {exc}") from None
    finally:
        cx.close()


def sql_lisible(sql: str, parametres) -> str:
    """Requête affichée à l'utilisateur, avec les valeurs à la place des « ? »."""
    morceaux = sql.split("?")
    texte = morceaux[0]
    for valeur, suite in zip(parametres, morceaux[1:]):
        texte += (f"'{valeur}'" if isinstance(valeur, str) else str(valeur)) + suite
    return texte


def executer(chemin_base, requete: Requete, question: str, aujourd_hui: date | None = None) -> Reponse:
    """Exécute la requête et met en forme le résultat. Tous les chiffres viennent de la base."""
    aujourd_hui = aujourd_hui or date.today()
    lignes = executer_lecture_seule(chemin_base, requete.sql, requete.parametres)
    if requete.garantie:
        lignes = [l for l in lignes if _garantie_ok(l, requete.garantie, aujourd_hui)]
    reponse = Reponse(question, sql=sql_lisible(requete.sql, requete.parametres))
    morceaux = [OPERATIONS[requete.operation].capitalize()]
    if requete.champ:
        morceaux[0] += f" de « {CHAMPS[requete.table][requete.champ][2]} »"
    morceaux[0] += f" ({requete.table})"
    reponse.compris = " · ".join(morceaux + requete.descriptions)
    colonnes = COLONNES[requete.table]
    reponse.colonnes = [titre for _, titre in colonnes]
    for l in lignes:
        reponse.identifiants.append(l["id"])
        reponse.lignes.append([_cellule(c, l[c]) for c, _ in colonnes])
    valeurs = [l[requete.champ] for l in lignes if requete.champ and l[requete.champ] is not None]
    if requete.refuses:
        reponse.alertes.append("Filtre ajouté par l'IA, à vérifier : " + " ; ".join(requete.refuses)
                               + " (non appliqué : la question ne le demande pas).")
        reponse.niveau = "orange"
    if not lignes:
        # Zéro résultat : on rappelle les critères pour qu'une erreur de compréhension saute aux yeux.
        criteres = requete.descriptions or ["aucun critère (tous les " + requete.table + ")"]
        reponse.resultat = "Aucune ligne trouvée avec ces critères : " + " ; ".join(criteres) + "."
        return reponse
    if requete.regroupement:
        reponse.resultat = _regrouper(requete, lignes)
    elif requete.operation == "somme":
        reponse.resultat = f"{euro(round(sum(valeurs), 2))} sur {pluriel(len(lignes), 'ligne')}"
    elif requete.operation == "moyenne":
        reponse.resultat = (f"{euro(round(sum(valeurs) / len(valeurs), 2))} en moyenne sur "
                            f"{pluriel(len(valeurs), 'ligne')}") if valeurs else "Aucune ligne concernée."
    elif requete.operation in ("maximum", "minimum"):
        if valeurs:
            choix = max if requete.operation == "maximum" else min
            meilleure = choix((l for l in lignes if l[requete.champ] is not None), key=lambda l: l[requete.champ])
            reponse.resultat = f"{euro(meilleure[requete.champ])} : {meilleure['nom']}"
        else:
            reponse.resultat = "Aucune ligne concernée."
    else:
        reponse.resultat = pluriel(len(lignes), "ligne trouvée", "lignes trouvées")
    if len(lignes) >= min(requete.limite or LIMITE_LIGNES, LIMITE_LIGNES) and not requete.limite:
        reponse.resultat += f" (affichage limité à {LIMITE_LIGNES} lignes)"
    return reponse


def _regrouper(requete: Requete, lignes) -> str:
    groupes: dict[str, list] = {}
    for l in lignes:
        if requete.regroupement == "categorie":
            cle = l["categorie"] or "Sans catégorie"
        elif requete.regroupement == "magasin":
            cle = l["magasin"] or "Magasin inconnu"
        elif requete.regroupement == "mois":
            cle = (l["date_achat"] or "?")[:7]
        else:
            cle = (l["date_achat"] or "?")[:4]
        groupes.setdefault(cle, []).append(l)
    morceaux = []
    for cle, membres in sorted(groupes.items(), key=lambda g: -sum((m[requete.champ] or 0) for m in g[1])
                               if requete.champ else -len(g[1])):
        if requete.champ and requete.operation == "somme":
            morceaux.append(f"{cle} : {euro(round(sum(m[requete.champ] or 0 for m in membres), 2))}")
        else:
            morceaux.append(f"{cle} : {len(membres)}")
    return " · ".join(morceaux) if morceaux else "Aucune ligne trouvée."


def _garantie_ok(ligne, filtre: str, aujourd_hui: date) -> bool:
    from ..regles import info_garantie
    g = info_garantie(ligne["date_achat"], ligne["date_reception"], bool(ligne["occasion_"]), ligne["garantie_mois"],
                      aujourd_hui)
    if filtre == "en_cours":
        return g.active
    if filtre == "expiree":
        return g.jours_restants is not None and g.jours_restants < 0
    return g.active and g.jours_restants < 90


def _cellule(champ: str, valeur):
    if valeur is None:
        return ""
    if champ in ("prix", "montant", "depense"):
        return euro(valeur)
    if champ in ("date_achat", "prochaine_date"):
        return date_fr(valeur)
    return str(valeur)


def demander(client, chemin_base, question: str, categories: list[str], magasins: list[str],
             aujourd_hui: date | None = None, corrections: int = 2) -> Reponse:
    aujourd_hui = aujourd_hui or date.today()
    requete, erreurs, faites = interpreter(client, question, categories, magasins, aujourd_hui, corrections)
    if requete is None:
        return Reponse(question, erreurs=erreurs, corrections=faites,
                       resultat="Je n'ai pas su traduire cette question en requête fiable : aucun chiffre n'est "
                                "donné plutôt qu'un chiffre faux. Reformulez-la plus simplement.")
    reponse = executer(chemin_base, requete, question, aujourd_hui)
    reponse.corrections = faites
    return reponse


# --- Ajout par une phrase -----------------------------------------------------------------

SYSTEME_PHRASE = (
    "Tu transformes une phrase en français en une action à préparer : un rappel ou un achat. Tu ne calcules "
    "jamais de date : recopie EXACTEMENT les mots de la phrase qui indiquent le jour (\"vendredi\", "
    "\"avant vendredi\", \"hier\", \"dans 3 jours\") et l'heure. Recopie aussi le prix et le magasin tels "
    "qu'ils sont écrits. Mets null pour ce qui n'est pas dans la phrase. Réponds uniquement en JSON.")


@dataclass
class Preparation:
    type: str = ""                  # rappel, achat
    titre: str = ""                 # rappel : titre ; achat : nom de l'objet
    jour: dates.Jour | None = None
    expression_jour: str = ""
    heure: str | None = None
    prix: float | None = None
    magasin: str = ""
    objet_lie: int | None = None    # rappel : achat concerné (trouvé par le code)
    avertissements: list[str] = field(default_factory=list)
    erreurs: list[str] = field(default_factory=list)


def preparer(client, phrase: str, aujourd_hui: date | None = None, corrections: int = 2,
             objets: list[tuple[int, str]] | None = None) -> Preparation:
    """Prépare (sans rien créer) un rappel ou un achat décrit par une phrase. L'écran demande confirmation."""
    aujourd_hui = aujourd_hui or date.today()
    exemple = {"type": "rappel", "titre": "Renvoyer le casque", "quand": "avant vendredi", "heure": None,
               "objet": "casque", "nom": None, "prix": None, "magasin": None}
    messages = [{"role": "system", "content": SYSTEME_PHRASE},
                {"role": "user", "content": f"{TACHE_PHRASE}\nFormat (exemple) : {json.dumps(exemple, ensure_ascii=False)}\n"
                                            f"Pour un achat : type \"achat\", \"nom\" de l'objet, \"prix\", \"magasin\", "
                                            f"\"quand\".\nPhrase : {phrase}"}]
    preparation, essais, _, erreurs = avec_corrections(
        client, messages, lambda d: _analyser_phrase(d, phrase, aujourd_hui), corrections)
    preparation = preparation or Preparation()
    for e in erreurs:
        if e.cle == "quand":
            preparation.jour = None
            preparation.avertissements.append("date non comprise : choisissez-la vous-même")
        elif e.cle in ("prix", "magasin"):
            setattr(preparation, e.cle, None if e.cle == "prix" else "")
            preparation.avertissements.append(f"{e.message} : laissé vide")
        else:
            preparation.erreurs.append(e.message)
    if preparation.type == "rappel" and objets:
        preparation.objet_lie = _objet_concerne(preparation.titre, objets)
    return preparation


def _analyser_phrase(donnees: dict, phrase: str, aujourd_hui: date) -> tuple[Preparation | None, list[Erreur]]:
    if not isinstance(donnees, dict):
        return None, [Erreur("", "la réponse doit être un objet JSON")]
    erreurs = []
    p = Preparation()
    p.type = str(donnees.get("type") or "").strip().lower()
    if p.type not in ("rappel", "achat"):
        return None, [Erreur("type", "type inconnu : choisis \"rappel\" ou \"achat\"")]
    titre = donnees.get("titre") if p.type == "rappel" else (donnees.get("nom") or donnees.get("titre"))
    p.titre = str(titre or "").strip()
    if not p.titre:
        erreurs.append(Erreur("titre", "il manque le titre du rappel ou le nom de l'objet"))
    elif p.type == "achat" and not controles.texte_present(p.titre, phrase, seuil=0.6):
        erreurs.append(Erreur("titre", f"l'objet « {p.titre} » n'est pas dans la phrase"))
    quand = str(donnees.get("quand") or "").strip()
    if quand:
        p.expression_jour = quand
        if not _expression_dans_question(quand, sans_accents(phrase)):
            erreurs.append(Erreur("quand", f"« {quand} » n'est pas écrit dans la phrase : recopie les mots exacts"))
        else:
            p.jour = dates.jour(quand, aujourd_hui, sens="futur" if p.type == "rappel" else "passe")
            if p.jour is None:
                erreurs.append(Erreur("quand", f"le jour « {quand} » n'a pas été compris : recopie seulement les mots "
                                               "du jour (par exemple « vendredi », « hier », « dans 3 jours »)"))
    elif p.type == "achat":
        p.jour = dates.Jour(aujourd_hui, "aujourd'hui (aucun jour dans la phrase)")
    heure = donnees.get("heure")
    if heure:
        p.heure = dates.heure(str(heure))
        if p.heure is None or not controles.nombre_present(float(p.heure[:2]), phrase) and "midi" not in sans_accents(phrase):
            erreurs.append(Erreur("heure", f"l'heure « {heure} » n'est pas dans la phrase"))
            p.heure = None
    if p.type == "achat":
        prix = controles.lire_nombre(donnees.get("prix"))
        if prix is not None:
            if controles.nombre_present(prix, phrase):
                p.prix = round(prix, 2)
            else:
                erreurs.append(Erreur("prix", f"le prix {euro(prix)} n'est pas dans la phrase"))
        magasin = str(donnees.get("magasin") or "").strip()
        if magasin:
            if controles.texte_present(magasin, phrase):
                p.magasin = magasin
            else:
                erreurs.append(Erreur("magasin", f"le magasin « {magasin} » n'est pas dans la phrase"))
    return p, erreurs


def _objet_concerne(titre: str, objets: list[tuple[int, str]]) -> int | None:
    """Objet de l'inventaire dont le nom contient un mot du rappel (« casque »), s'il n'y en a qu'un."""
    mots = [m for m in re.findall(r"[a-z0-9]+", sans_accents(titre)) if len(m) >= 4]
    trouves = [i for i, nom in objets if any(re.search(rf"\b{m}", sans_accents(nom)) for m in mots)]
    return trouves[0] if len(trouves) == 1 else None


def objets_possedes(db) -> list[tuple[int, str]]:
    return [(a["id"], a["nom"]) for a in achats_.possedes(db)]
