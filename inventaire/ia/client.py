"""Dialogue avec Ollama, qui tourne sur ce PC (http://127.0.0.1:11434) : rien ne part sur Internet.

- réponses en JSON strict, température 0 (le même texte donne la même réponse) ;
- réponse lue au fil de l'eau : « Annuler » et le délai maximum s'appliquent pendant la génération ;
- cache des réponses (même modèle, même demande) et journal des erreurs, dans un petit fichier
  `ia.db` à côté de la base (jamais la base elle-même : ce module tourne hors du fil principal).

Aucun modèle n'est livré avec l'appli.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import shutil
import sqlite3
import time
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path

from ..paresseux import requests
from ..langues import tr

URL = "http://127.0.0.1:11434"
MODELE_DEFAUT = "gemma3:4b"
MODELES_CONSEILLES = ["gemma3:4b", "qwen2.5vl:7b", "qwen2.5:7b", "llama3.2:3b", "mistral:7b"]
# Familles de modèles capables de lire une image (quand Ollama ne le dit pas lui-même).
_FAMILLES_VISION = ("gemma3", "llava", "bakllava", "qwen2.5vl", "qwen2-vl", "llama3.2-vision", "minicpm-v",
                    "moondream", "granite3.2-vision", "mistral-small3.1", "mistral-small3.2", "llama4")

DELAI_DEFAUT = 180            # secondes au plus par requête
CORRECTIONS_DEFAUT = 2
CARACTERES_MAX = 6000         # au-delà, le texte envoyé au modèle est resserré ou découpé
NOM_FICHIER = "ia.db"

# Fonctions activables une à une dans les Paramètres.
FONCTIONS = {
    "factures": tr("Lecture de secours des factures (texte, image, noms d'articles)"),
    "classement": tr("Classement automatique (catégories, marques, doublons)"),
    "fiches": tr("Fiches complétées après une facture (nom court, marque, modèle, catégorie)"),
    "questions": "Questions en français et ajout par une phrase",
    "textes": "Textes à ma place (SAV, réclamation, annonce de revente)",
    "analyses": "Bilans et conseils d'économies",
    "documents": "Lecture des garanties et manuels",
}

INDISPONIBLE = tr("IA locale non disponible")


def ollama_installe() -> bool:
    """Ollama est-il sur cet ordinateur ? Sinon, inutile de rappeler à chaque fois que l'IA manque."""
    return bool(shutil.which("ollama")) or any(p.exists() for p in (
        Path(os.environ.get("LOCALAPPDATA") or "~").expanduser() / "Programs" / "Ollama" / "ollama.exe",
        Path("/Applications/Ollama.app")))


class IAIndisponible(Exception):
    """Ollama absent, éteint, modèle manquant, délai dépassé ou réponse inexploitable."""


class Annule(Exception):
    pass


class ReponseIllisible(Exception):
    """Le modèle a répondu autre chose que du JSON : on peut lui demander de se corriger."""


@dataclass
class Reglages:
    actif: bool = True
    url: str = URL
    modele: str = MODELE_DEFAUT
    delai: float = DELAI_DEFAUT
    corrections: int = CORRECTIONS_DEFAUT
    fonctions: dict[str, bool] = field(default_factory=lambda: {cle: True for cle in FONCTIONS})
    priorite_basse: bool = True
    cache: str | None = None          # chemin du fichier ia.db (None : pas de cache ni de journal)

    def fonction_active(self, cle: str) -> bool:
        return self.actif and self.fonctions.get(cle, True)


def reglages(db, dossier: Path | None = None) -> Reglages:
    """Réglages lus dans la base (à appeler dans le fil principal)."""
    from .. import chemins
    dossier = dossier or chemins.dossier_donnees()
    return Reglages(
        actif=db.param_oui("ia_actif", True),
        url=db.param("ollama_url", URL) or URL,
        modele=(db.param("ollama_modele", MODELE_DEFAUT) or MODELE_DEFAUT).strip(),
        delai=max(10.0, db.param_nombre("ia_delai", DELAI_DEFAUT)),
        corrections=int(max(0, min(5, db.param_nombre("ia_corrections", CORRECTIONS_DEFAUT)))),
        fonctions={cle: db.param_oui(f"ia_fonction_{cle}", True) for cle in FONCTIONS},
        priorite_basse=db.param_oui("ia_priorite_basse", True),
        cache=str(Path(dossier) / NOM_FICHIER))


# --- Cache et journal ---------------------------------------------------------------------

def _chiffreur():
    """Chiffreur des contenus du cache et du journal (textes de factures...) si la sécurité est active."""
    from .. import securite
    c = securite.coffre()
    return c.chiffreur("ia") if c is not None else None


def _proteger(texte: str) -> str:
    c = _chiffreur()
    return c.chiffrer_texte(texte) if c is not None else texte


def _lire_protege(texte: str | None) -> str | None:
    from .. import securite
    if texte is None or not str(texte).startswith(securite.PREFIXE_TEXTE):
        return texte
    c = _chiffreur()
    if c is None:
        return None                               # verrouillé : illisible
    try:
        return c.dechiffrer_texte(texte)
    except Exception:  # noqa: BLE001 - autre clé (ancienne installation) : considéré comme absent
        return None


def _connexion(chemin: str) -> sqlite3.Connection:
    cx = sqlite3.connect(chemin, timeout=10)
    cx.execute("CREATE TABLE IF NOT EXISTS cache (cle TEXT PRIMARY KEY, modele TEXT, date TEXT, reponse TEXT)")
    cx.execute("CREATE TABLE IF NOT EXISTS journal (id INTEGER PRIMARY KEY, date TEXT, fonction TEXT, message TEXT)")
    return cx


def journaliser(chemin: str | None, fonction: str, message: str) -> None:
    """Note une erreur dans le journal de l'IA (les 300 dernières sont gardées)."""
    if not chemin:
        return
    try:
        with _connexion(chemin) as cx:
            cx.execute("INSERT INTO journal (date, fonction, message) VALUES (?, ?, ?)",
                       (datetime.now().isoformat(sep=" ", timespec="seconds"), fonction, _proteger(message[:500])))
            cx.execute("DELETE FROM journal WHERE id NOT IN (SELECT id FROM journal ORDER BY id DESC LIMIT 300)")
        cx.close()
    except sqlite3.Error:
        pass


def journal(chemin: str | None, nombre: int = 40) -> list[tuple[str, str, str]]:
    if not chemin or not Path(chemin).is_file():
        return []
    try:
        cx = _connexion(chemin)
        try:
            lignes = cx.execute("SELECT date, fonction, message FROM journal ORDER BY id DESC LIMIT ?",
                                (nombre,)).fetchall()
            return [(d, f, _lire_protege(m) or "(illisible)") for d, f, m in lignes]
        finally:
            cx.close()
    except sqlite3.Error:
        return []


def vider_cache(chemin: str | None) -> int:
    """Bouton « Vider le cache de l'IA ». Renvoie le nombre de réponses oubliées."""
    if not chemin or not Path(chemin).is_file():
        return 0
    cx = _connexion(chemin)
    try:
        with cx:
            return cx.execute("DELETE FROM cache").rowcount
    finally:
        cx.close()


def taille_cache(chemin: str | None) -> int:
    if not chemin or not Path(chemin).is_file():
        return 0
    cx = _connexion(chemin)
    try:
        return cx.execute("SELECT COUNT(*) FROM cache").fetchone()[0]
    finally:
        cx.close()


# --- Lecture des réponses -----------------------------------------------------------------

def lire_json(texte: str) -> dict:
    """JSON de la réponse, même entouré de ```json ... ``` ou d'une phrase. Lève ReponseIllisible sinon."""
    propre = re.sub(r"^\s*```(?:json)?|```\s*$", "", (texte or "").strip(), flags=re.I).strip()
    try:
        donnees = json.loads(propre)
    except ValueError:
        debut, fin = propre.find("{"), propre.rfind("}")
        if debut < 0 or fin <= debut:
            raise ReponseIllisible(tr("la réponse n'est pas du JSON")) from None
        try:
            donnees = json.loads(propre[debut:fin + 1])
        except ValueError:
            raise ReponseIllisible(tr("la réponse n'est pas du JSON valide")) from None
    if not isinstance(donnees, dict):
        raise ReponseIllisible("la réponse doit être un objet JSON { ... }")
    return donnees


def resserrer(texte: str, limite: int = CARACTERES_MAX) -> tuple[str, bool]:
    """Texte à envoyer au modèle, limité à `limite` caractères.

    On garde le début (en-tête : magasin, date, numéros), puis les lignes de totaux, puis les autres
    lignes qui contiennent des chiffres (articles), dans leur ordre d'origine. Renvoie (texte, raccourci ?).
    """
    texte = texte or ""
    if len(texte) <= limite:
        return texte, False
    lignes = texte.splitlines()
    tete, debut_reste, taille = [], len(lignes), 0
    for numero, ligne in enumerate(lignes):
        if taille + len(ligne) + 1 > limite * 0.4:
            debut_reste = numero
            break
        tete.append(ligne)
        taille += len(ligne) + 1
    candidates = []
    for numero in range(debut_reste, len(lignes)):
        ligne = lignes[numero]
        if _MOTS_TOTAUX.search(ligne):
            candidates.append((0, numero))
        elif re.search(r"\d", ligne):
            candidates.append((1, numero))
    gardees = set()
    for _, numero in sorted(candidates):
        if taille + len(lignes[numero]) + 1 <= limite:
            gardees.add(numero)
            taille += len(lignes[numero]) + 1
    return "\n".join(tete + ["[…]"] + [lignes[n] for n in sorted(gardees)]), True


_MOTS_TOTAUX = re.compile(r"total|tva|t\.v\.a|net [aà] payer|montant|port|livraison|remise|r[ée]duction", re.I)


def decouper(texte: str, taille: int = CARACTERES_MAX, chevauchement: int = 300) -> list[str]:
    """Morceaux d'au plus `taille` caractères, coupés entre deux lignes (pour les longs documents)."""
    texte = texte or ""
    if len(texte) <= taille:
        return [texte]
    morceaux, debut = [], 0
    while debut < len(texte):
        fin = min(len(texte), debut + taille)
        if fin < len(texte):
            coupure = texte.rfind("\n", debut + taille // 2, fin)
            fin = coupure if coupure > debut else fin
        morceaux.append(texte[debut:fin])
        if fin >= len(texte):
            break
        debut = max(fin - chevauchement, debut + 1)
    return morceaux


# --- Client -------------------------------------------------------------------------------

class Client:
    """Un client par tâche. Il ne touche jamais à la base de l'appli."""

    def __init__(self, reglages_: Reglages, annule=None, fonction: str = ""):
        self.reglages = reglages_
        self.annule = annule or (lambda: False)
        self.fonction = fonction
        self.requetes = 0              # demandes réellement envoyées au modèle (hors cache)
        self.depuis_cache = 0
        self.session = requests.Session()
        self.session.trust_env = False          # jamais de proxy : Ollama est sur ce PC

    # -- état --

    def modeles(self, delai: float = 2.0) -> list[str] | None:
        try:
            reponse = self.session.get(self.reglages.url.rstrip("/") + "/api/tags", timeout=delai)
            if reponse.status_code != 200:
                return None
            return sorted(m.get("name", "") for m in reponse.json().get("models", []) if m.get("name"))
        except (requests.RequestException, ValueError):
            return None

    def verifier(self) -> None:
        """Lève IAIndisponible avec une explication si l'IA ne peut pas servir maintenant."""
        if not self.reglages.actif:
            raise IAIndisponible(tr("{0} : l'IA locale est désactivée dans les Paramètres.", INDISPONIBLE))
        modeles = self.modeles()
        if modeles is None:
            raise IAIndisponible(tr("{0} : Ollama ne répond pas sur ce PC (pas installé ou pas lancé).",
                                    INDISPONIBLE))
        if not _modele_present(self.reglages.modele, modeles):
            raise IAIndisponible(tr("{0} : le modèle « {1} » n'est pas installé (commande : ollama pull {2}).",
                                    INDISPONIBLE, self.reglages.modele, self.reglages.modele))

    def lit_les_images(self) -> bool:
        """Vrai si le modèle choisi sait lire une image (Ollama le dit dans /api/show)."""
        try:
            reponse = self.session.post(self.reglages.url.rstrip("/") + "/api/show",
                                        json={"model": self.reglages.modele}, timeout=5)
            if reponse.status_code == 200:
                capacites = reponse.json().get("capabilities")
                if isinstance(capacites, list):
                    return "vision" in capacites
        except (requests.RequestException, ValueError):
            pass
        nom = self.reglages.modele.lower()
        return any(nom.startswith(f) for f in _FAMILLES_VISION) and not nom.startswith("gemma3:1b")

    # -- demandes --

    def json(self, messages: list[dict], images: list[bytes] | None = None) -> tuple[dict, str]:
        """(données, texte brut) d'une demande qui attend du JSON. ReponseIllisible si ce n'en est pas."""
        texte = self.discuter(messages, images, format_json=True)
        return lire_json(texte), texte

    def discuter(self, messages: list[dict], images: list[bytes] | None = None, format_json: bool = True) -> str:
        cle = self._cle(messages, images, format_json)
        en_cache = self._lire_cache(cle)
        if en_cache is not None:
            self.depuis_cache += 1
            return en_cache
        if self.annule():
            raise Annule()
        envoyes = [dict(m) for m in messages]
        if images:
            # Les images accompagnent le dernier message de l'utilisateur.
            envoyes[-1]["images"] = [base64.b64encode(i).decode("ascii") for i in images]
        corps = {"model": self.reglages.modele, "messages": envoyes, "stream": True,
                 "options": {"temperature": 0, "num_ctx": 8192, "num_predict": 2048}}
        if format_json:
            corps["format"] = "json"
        texte = self._generer(corps)
        self.requetes += 1
        self._ecrire_cache(cle, texte)
        return texte

    def _generer(self, corps: dict) -> str:
        debut = time.monotonic()
        delai = self.reglages.delai
        try:
            reponse = self.session.post(self.reglages.url.rstrip("/") + "/api/chat", json=corps, stream=True,
                                        timeout=(5, delai))
        except requests.Timeout:
            raise IAIndisponible(tr("le modèle n'a pas répondu en {0} s (délai maximum)", f"{delai:.0f}")) from None
        except requests.RequestException as exc:
            raise IAIndisponible(tr("{0} : Ollama ne répond pas ({1})", INDISPONIBLE, type(exc).__name__)) from None
        with reponse:
            if reponse.status_code != 200:
                detail = ""
                try:
                    detail = reponse.json().get("error", "")
                except ValueError:
                    pass
                raise IAIndisponible(tr("Ollama a répondu {0}", reponse.status_code)
                                     + (f" : {detail}" if detail else tr(" (modèle « {0} » installé ?)",
                                                                         corps['model'])))
            morceaux = []
            try:
                for ligne in reponse.iter_lines():
                    if self.annule():
                        raise Annule()
                    if time.monotonic() - debut > delai:
                        raise IAIndisponible(tr("le modèle n'a pas fini en {0} s (délai maximum)", f"{delai:.0f}"))
                    if not ligne:
                        continue
                    try:
                        morceau = json.loads(ligne)
                    except ValueError:
                        continue
                    if morceau.get("error"):
                        raise IAIndisponible(tr("erreur d'Ollama : {0}", morceau['error']))
                    morceaux.append((morceau.get("message") or {}).get("content", ""))
                    if morceau.get("done"):
                        break
            except requests.RequestException as exc:
                raise IAIndisponible(tr("la réponse d'Ollama a été coupée ({0})", type(exc).__name__)) from None
        return "".join(morceaux)

    # -- cache --

    def _cle(self, messages, images, format_json) -> str:
        empreinte = hashlib.sha256()
        empreinte.update(json.dumps([self.reglages.modele, messages, format_json], ensure_ascii=False,
                                    sort_keys=True).encode("utf-8"))
        for image in images or []:
            empreinte.update(hashlib.sha256(image).digest())
        return empreinte.hexdigest()

    def _lire_cache(self, cle: str) -> str | None:
        if not self.reglages.cache:
            return None
        try:
            cx = _connexion(self.reglages.cache)
            try:
                ligne = cx.execute("SELECT reponse FROM cache WHERE cle = ?", (cle,)).fetchone()
            finally:
                cx.close()
        except sqlite3.Error:
            return None
        return _lire_protege(ligne[0]) if ligne else None

    def _ecrire_cache(self, cle: str, texte: str) -> None:
        if not self.reglages.cache or not texte.strip():
            return
        try:
            with _connexion(self.reglages.cache) as cx:
                cx.execute("INSERT OR REPLACE INTO cache (cle, modele, date, reponse) VALUES (?, ?, ?, ?)",
                           (cle, self.reglages.modele, datetime.now().isoformat(timespec="seconds"), _proteger(texte)))
            cx.close()
        except sqlite3.Error:
            pass

    def journaliser(self, message: str) -> None:
        journaliser(self.reglages.cache, self.fonction, message)


def _modele_present(modele: str, installes: list[str]) -> bool:
    """« gemma3:4b » est installé ; « gemma3 » désigne « gemma3:latest »."""
    voulu = modele if ":" in modele else f"{modele}:latest"
    return any(m == modele or m == voulu for m in installes)


def tester(reglages_: Reglages) -> dict:
    """Bouton « Tester Ollama » : présence, modèle installé, lecture d'image, vitesse d'une petite réponse."""
    client = Client(replace(reglages_, cache=None))
    resultat = {"ollama": False, "modeles": [], "modele_present": False, "vision": False, "secondes": None,
                "message": ""}
    modeles = client.modeles()
    if modeles is None:
        resultat["message"] = (tr("{0} : Ollama ne répond pas sur ce PC (pas installé ou pas lancé). "
                                  "L'appli marche sans lui, avec ses règles simples.", INDISPONIBLE))
        return resultat
    resultat.update(ollama=True, modeles=modeles, modele_present=_modele_present(reglages_.modele, modeles))
    if not resultat["modele_present"]:
        resultat["message"] = (f"Ollama fonctionne, mais le modèle « {reglages_.modele} » n'est pas installé "
                               f"(commande : ollama pull {reglages_.modele}). "
                               + (f"Modèles présents : {', '.join(modeles)}." if modeles else "Aucun modèle installé."))
        return resultat
    resultat["vision"] = client.lit_les_images()
    debut = time.monotonic()
    try:
        donnees, _ = client.json([{"role": "user", "content": 'Réponds exactement {"ok": true} en JSON.'}])
    except (IAIndisponible, ReponseIllisible) as exc:
        resultat["message"] = f"Le modèle « {reglages_.modele} » est installé mais n'a pas répondu correctement : {exc}"
        return resultat
    resultat["secondes"] = round(time.monotonic() - debut, 1)
    correct = donnees.get("ok") is True
    resultat["message"] = (
        f"Ollama fonctionne avec « {reglages_.modele} » : réponse {'correcte' if correct else 'inattendue'} en "
        f"{resultat['secondes']:g} s (le premier appel charge le modèle et prend plus de temps). "
        + ("Il sait lire les images." if resultat["vision"] else "Il ne lit pas les images (lecture par image indisponible)."))
    return resultat
