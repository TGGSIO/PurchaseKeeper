"""Colis : détection du transporteur, suivi Ship24, messages Discord, quota gratuit.

Ship24, offre « par colis » (documentation officielle docs.ship24.com) :
- authentification par l'en-tête « Authorization: Bearer <clé> » ;
- POST /public/v1/trackers crée un suivi. Un suivi = un colis décompté du quota, une seule fois ;
- GET /public/v1/trackers/{id}/results lit l'état d'un suivi existant, sans consommer de quota ;
- erreurs : quota_limit_reached, validation_error, no_active_subscription, tracker_not_found.

Les appels réseau (fonctions `*_reseau`) ne touchent pas à la base : ils tournent dans un fil
à part, puis le résultat est appliqué à la base dans le fil principal.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from datetime import date, datetime
from urllib.parse import quote

from .paresseux import requests

from .base import Base, maintenant, tout_ou_rien
from .outils import en_date

URL_SHIP24 = "https://api.ship24.com"
INTERVALLE_MINUTES = 45
QUOTA_DEFAUT = 10          # colis par mois de l'offre gratuite Ship24
SEUIL_QUOTA_ALERTE = 0.8   # on prévient à 80 % du quota

# Statuts globaux Ship24 (« statusMilestone ») -> (texte, symbole)
STATUTS = {
    "nouveau": ("Pas encore vérifié", "⏳"),
    "pending": ("En attente d'informations", "⏳"),
    "info_received": ("Annoncé / pris en charge", "📝"),
    "in_transit": ("En transit", "🚚"),
    "out_for_delivery": ("En livraison", "🛵"),
    "available_for_pickup": ("Disponible en point relais", "🏪"),
    "failed_attempt": ("Problème : échec de livraison", "⚠️"),
    "delivered": ("Livré", "✅"),
    "exception": ("Problème", "❗"),
}
# Statuts qui déclenchent un message (les états d'attente n'en sont pas).
STATUTS_ANNONCES = ("info_received", "in_transit", "out_for_delivery", "available_for_pickup",
                    "failed_attempt", "delivered", "exception")
STATUTS_PROBLEME = ("failed_attempt", "exception")

TRANSPORTEURS = {
    "colissimo": "Colissimo", "fr-post": "La Poste", "la-poste": "La Poste",
    "chronopost": "Chronopost", "chronopost-france": "Chronopost", "mondial-relay": "Mondial Relay",
    "ups": "UPS", "dhl": "DHL", "dhl-express": "DHL Express", "dhl-ecommerce": "DHL eCommerce",
    "dpd": "DPD", "dpd-fr": "DPD France", "gls": "GLS", "fedex": "FedEx", "colis-prive": "Colis Privé",
    "amazon": "Amazon Logistics", "us-post": "USPS", "cainiao": "Cainiao", "relais-colis": "Relais Colis",
    "tnt": "TNT", "yanwen": "Yanwen", "china-post": "China Post", "4px": "4PX",
}


def texte_statut(statut: str | None, symbole: bool = False) -> str:
    texte, emoji = STATUTS.get(statut or "nouveau", (statut or "Inconnu", "📦"))
    return f"{emoji} {texte}" if symbole else texte


def nom_transporteur(code: str | None) -> str:
    if not code:
        return ""
    return TRANSPORTEURS.get(code.lower(), code)


def lien_suivi(numero: str) -> str:
    """Page de suivi publique Ship24 (fonctionne pour tous les transporteurs)."""
    return f"https://www.ship24.com/tracking?p={quote(numero)}"


# --- Détection du transporteur ------------------------------------------------------------

_POIDS_S10 = (8, 6, 4, 2, 3, 5, 9, 7)


def controle_s10(numero: str) -> bool:
    """Chiffre de contrôle des numéros postaux internationaux (norme UPU S10)."""
    chiffres = numero[2:11]
    somme = sum(int(c) * p for c, p in zip(chiffres[:8], _POIDS_S10))
    cle = 11 - somme % 11
    cle = {10: 0, 11: 5}.get(cle, cle)
    return cle == int(chiffres[8])


# (transporteur probable, motif, format sûr). L'ordre compte : le premier qui correspond l'emporte.
# Un format « sûr » est assez particulier pour être repéré n'importe où sur une facture.
_FORMATS = [
    ("UPS", re.compile(r"^1Z[0-9A-Z]{16}$"), True),
    ("La Poste / international", re.compile(r"^[A-Z]{2}\d{9}[A-Z]{2}$"), True),
    ("Colissimo", re.compile(r"^\d[A-Z]\d{11}$"), True),
    ("Amazon Logistics", re.compile(r"^TBA\d{12}$"), True),
    ("DHL eCommerce", re.compile(r"^(JJD|JVGL)\d{12,22}$"), True),
    ("DHL eCommerce", re.compile(r"^GM\d{16,22}$"), True),
    ("Cainiao / AliExpress", re.compile(r"^(LP|CAINIAO|AEFR|CNFR)\d{10,18}$"), True),
    ("Chronopost", re.compile(r"^[A-Z]{2}\d{9}[A-Z]{2}$"), False),
    ("Chronopost / Colis Privé / DPD", re.compile(r"^\d{14,16}$"), False),
    ("FedEx", re.compile(r"^\d{12}$"), False),
    ("GLS", re.compile(r"^\d{11}$"), False),
    ("DHL Express", re.compile(r"^\d{10}$"), False),
    ("Mondial Relay", re.compile(r"^\d{8}$"), False),
]


def nettoyer_numero(texte: str) -> str:
    return re.sub(r"[\s.\-]", "", texte or "").upper()


def _format(numero: str) -> tuple[str, bool] | None:
    for transporteur, motif, sur in _FORMATS:
        if motif.match(numero):
            if transporteur.startswith("La Poste") and not controle_s10(numero):
                continue
            return transporteur, sur
    return None


def transporteur_probable(numero: str) -> str:
    """Transporteur deviné d'après la forme du numéro (indicatif : Ship24 trouve le vrai)."""
    trouve = _format(nettoyer_numero(numero))
    return trouve[0] if trouve else ""


def numero_plausible(numero: str) -> bool:
    n = nettoyer_numero(numero)
    return 8 <= len(n) <= 40 and n.isalnum() and any(c.isdigit() for c in n)


_MOTS_SUIVI = re.compile(r"suivi|tracking|\bcolis\b|exp[ée]dition\s+n|lettre suivie|n[°o]\s*d'envoi|transporteur|"
                         r"chronopost|colissimo|mondial relay|relais colis|\bups\b|\bdhl\b|\bdpd\b|\bgls\b|fedex", re.I)
_JETON = re.compile(r"(?<![A-Za-z0-9])[A-Za-z0-9]{8,34}(?![A-Za-z0-9])")


def _bruit(n: str) -> bool:
    if n.isdigit():
        if len(set(n)) <= 2:
            return True
        if len(n) == 8 and n[:2] in ("19", "20") and 1 <= int(n[4:6]) <= 12 and 1 <= int(n[6:8]) <= 31:
            return True  # ressemble à une date AAAAMMJJ
        if n.startswith("0") and len(n) == 10:
            return True  # numéro de téléphone français
    return False


def detecter_dans_texte(texte: str) -> str:
    """Numéro de suivi lu sur une facture, ou chaîne vide.

    Les formats sûrs (UPS, Colissimo, La Poste...) sont cherchés partout ; les simples suites
    de chiffres ne sont retenues que sur une ligne qui parle de suivi ou de colis.
    """
    lignes = (texte or "").splitlines()
    for ligne in lignes:
        mot = _MOTS_SUIVI.search(ligne)
        if not mot:
            continue
        for jeton in _JETON.finditer(ligne[mot.start():]):
            n = jeton.group(0).upper()
            if not _bruit(n) and _format(n):
                return n
    for ligne in lignes:
        for jeton in _JETON.finditer(ligne):
            n = jeton.group(0).upper()
            trouve = _format(n)
            if trouve and trouve[1]:
                return n
    return ""


# --- Client Ship24 ------------------------------------------------------------------------

class ErreurSuivi(Exception):
    """Erreur du service de suivi, avec un message lisible."""


class QuotaEpuise(ErreurSuivi):
    pass


class CleRefusee(ErreurSuivi):
    pass


class NumeroInvalide(ErreurSuivi):
    pass


class ServiceIndisponible(ErreurSuivi):
    pass


class SuiviIntrouvable(ErreurSuivi):
    pass


@dataclass
class Evenement:
    texte: str
    date: str | None
    lieu: str | None
    statut: str | None


@dataclass
class Resultat:
    statut: str = "pending"
    transporteur: str | None = None
    livraison_prevue: str | None = None
    evenements: list[Evenement] = field(default_factory=list)  # du plus récent au plus ancien

    @property
    def dernier(self) -> Evenement | None:
        return self.evenements[0] if self.evenements else None


_STATUTS_A_REESSAYER = {409, 429, 500, 502, 503, 504}


class Ship24:
    def __init__(self, cle: str, session=None, url: str = URL_SHIP24, essais: int = 3,
                 delai: float = 2.0, dormir=time.sleep, delai_max: float = 30.0):
        self._cle = cle.strip()
        self._session = session or requests.Session()
        self._url = url.rstrip("/")
        self._essais = essais
        self._delai = delai
        self._dormir = dormir
        self._delai_max = delai_max

    def _appel(self, methode: str, chemin: str, corps: dict | None = None) -> dict:
        """Appel HTTP avec nouvelles tentatives espacées (2 s, 4 s...)."""
        probleme = "inconnu"
        for essai in range(1, self._essais + 1):
            attente = self._delai * 2 ** (essai - 1)
            try:
                reponse = self._session.request(
                    methode, self._url + chemin, json=corps, timeout=30,
                    headers={"Authorization": f"Bearer {self._cle}",
                             "Content-Type": "application/json; charset=utf-8"})
                try:
                    donnees = reponse.json()
                    if not isinstance(donnees, dict):
                        donnees = {}
                except ValueError:
                    donnees = {}
                if reponse.status_code < 300:
                    return donnees
                code, message = _erreur(donnees)
                if reponse.status_code in _STATUTS_A_REESSAYER:
                    apres = reponse.headers.get("Retry-After", "")
                    if apres.isdigit():
                        attente = max(attente, float(apres))
                    probleme = f"HTTP {reponse.status_code} {code or ''}".strip()
                else:
                    _lever(reponse.status_code, code, message)
            except requests.RequestException as exc:
                probleme = type(exc).__name__
            if essai < self._essais:
                self._dormir(min(attente, self._delai_max))
        raise ServiceIndisponible(f"Ship24 ne répond pas ({probleme}). Nouvel essai à la prochaine vérification.")

    def creer_suivi(self, numero: str) -> str:
        """Déclare un colis à Ship24 (consomme 1 colis du quota) et renvoie l'identifiant du suivi."""
        donnees = self._appel("POST", "/public/v1/trackers", {"trackingNumber": numero})
        try:
            return donnees["data"]["tracker"]["trackerId"]
        except (KeyError, TypeError):
            raise ErreurSuivi("Réponse inattendue de Ship24 à la création du suivi") from None

    def resultats(self, tracker_id: str) -> Resultat:
        """État actuel d'un suivi existant (ne consomme pas de quota)."""
        return lire_reponse(self._appel("GET", f"/public/v1/trackers/{tracker_id}/results"))

    def suivis_du_mois(self, mois: str | None = None, pages_max: int = 4) -> int:
        """Nombre de suivis créés chez Ship24 pendant le mois (« AAAA-MM »), tous outils confondus.

        Lit la liste des suivis, du plus récent au plus ancien (GET /public/v1/trackers) : cela ne
        consomme pas de quota et échoue avec CleRefusee si la clé n'est pas valide.
        """
        mois = mois or _mois_courant()
        nombre = 0
        for page in range(1, pages_max + 1):
            donnees = self._appel("GET", f"/public/v1/trackers?page={page}&limit=500&sort=-1")
            suivis = (donnees.get("data") or {}).get("trackers") or []
            du_mois = [s for s in suivis if str(s.get("createdAt") or "").startswith(mois)]
            nombre += len(du_mois)
            if len(suivis) < 500 or len(du_mois) < len(suivis):
                break
        return nombre


def _erreur(donnees: dict) -> tuple[str | None, str]:
    erreurs = donnees.get("errors") or []
    if erreurs and isinstance(erreurs[0], dict):
        return erreurs[0].get("code"), str(erreurs[0].get("message") or "")
    return None, ""


def _lever(statut: int, code: str | None, message: str) -> None:
    if code == "quota_limit_reached":
        raise QuotaEpuise("Quota Ship24 épuisé pour ce mois : ce colis ne peut pas être suivi.")
    if statut in (401, 403) or code == "no_active_subscription":
        raise CleRefusee("Clé Ship24 refusée ou offre inactive. Vérifiez la clé dans les Paramètres.")
    if code == "tracker_not_found" or statut == 404:
        raise SuiviIntrouvable("Suivi introuvable chez Ship24.")
    if code == "validation_error" or statut in (400, 422):
        raise NumeroInvalide(message or "Numéro de suivi refusé par Ship24.")
    raise ErreurSuivi(f"Erreur Ship24 (HTTP {statut} {code or ''})".strip())


def lire_reponse(donnees: dict) -> Resultat:
    """Transforme la réponse JSON de Ship24 en Resultat."""
    suivis = (donnees.get("data") or {}).get("trackings") or []
    if not suivis:
        return Resultat()
    suivi = suivis[0]
    envoi = suivi.get("shipment") or {}
    evenements = [
        Evenement(texte=e.get("status") or "", date=e.get("occurrenceDatetime"), lieu=e.get("location"),
                  statut=e.get("statusMilestone"))
        for e in (suivi.get("events") or [])
    ]
    transporteur = next((e.get("courierCode") for e in (suivi.get("events") or []) if e.get("courierCode")), None)
    if not transporteur:
        codes = (suivi.get("tracker") or {}).get("courierCode")
        transporteur = codes[0] if isinstance(codes, list) and codes else (codes or None)
    return Resultat(
        statut=envoi.get("statusMilestone") or "pending",
        transporteur=transporteur,
        livraison_prevue=(envoi.get("delivery") or {}).get("estimatedDeliveryDate"),
        evenements=evenements,
    )


# --- Quota --------------------------------------------------------------------------------

def _mois_courant(jour: date | None = None) -> str:
    return (jour or date.today()).strftime("%Y-%m")


def quota(db: Base, jour: date | None = None) -> dict:
    """Colis déclarés à Ship24 ce mois-ci, quota restant et niveau d'alerte."""
    limite = int(db.param_nombre("quota_ship24", QUOTA_DEFAUT))
    utilises = db.valeur("SELECT nombre FROM colis_quota WHERE mois = ?", (_mois_courant(jour),), 0)
    restants = max(0, limite - utilises)
    if utilises >= limite:
        niveau = "epuise"
    elif limite and utilises >= limite * SEUIL_QUOTA_ALERTE:
        niveau = "alerte"
    else:
        niveau = "ok"
    return {"utilises": utilises, "limite": limite, "restants": restants, "niveau": niveau}


def compter_colis(db: Base, jour: date | None = None) -> None:
    db.executer("INSERT INTO colis_quota (mois, nombre) VALUES (?, 1) "
                "ON CONFLICT(mois) DO UPDATE SET nombre = nombre + 1", (_mois_courant(jour),))


def definir_quota_reel(db: Base, nombre: int, jour: date | None = None) -> None:
    """Cale le compteur du mois sur le nombre réel de suivis donné par Ship24 (jamais vers le bas)."""
    mois = _mois_courant(jour)
    actuel = db.valeur("SELECT nombre FROM colis_quota WHERE mois = ?", (mois,), 0)
    if nombre > actuel:
        db.executer("INSERT INTO colis_quota (mois, nombre) VALUES (?, ?) "
                    "ON CONFLICT(mois) DO UPDATE SET nombre = excluded.nombre", (mois, nombre))


def tester_cle_reseau(cle: str, session=None, url: str = URL_SHIP24) -> int:
    """Vérifie la clé auprès de Ship24 et renvoie le nombre de colis déjà créés ce mois-ci.

    Aucun accès à la base (peut tourner dans un autre fil). Lève une ErreurSuivi lisible sinon.
    """
    if not cle.strip():
        raise CleRefusee("Aucune clé Ship24 n'est saisie.")
    client = Ship24(cle, session=session, url=url, essais=2, delai=1.0)
    return client.suivis_du_mois()


def message_test_cle(db: Base, nombre_reel: int) -> str:
    """Enregistre le quota réel et renvoie le message affiché après « Tester la clé Ship24 »."""
    definir_quota_reel(db, nombre_reel)
    q = quota(db)
    return (f"Clé valide. Ship24 compte {nombre_reel} colis créé{'s' if nombre_reel > 1 else ''} ce mois-ci : "
            f"il en reste {q['restants']} sur {q['limite']}.")


def texte_quota(q: dict) -> str:
    base = f"Quota gratuit Ship24 : {q['utilises']} colis sur {q['limite']} ce mois-ci"
    if q["niveau"] == "epuise":
        return base + " — quota atteint, Ship24 refusera les nouveaux colis jusqu'au mois prochain."
    if q["niveau"] == "alerte":
        return base + f" — attention, il n'en reste que {q['restants']}."
    return base + f" (reste {q['restants']})."


# --- Gestion des colis dans la base -------------------------------------------------------

class ColisExistant(Exception):
    pass


def ajouter(db: Base, numero: str, nom: str = "", achat_id: int | None = None) -> int:
    """Ajoute un colis à suivre. Le transporteur est deviné, puis confirmé par Ship24."""
    numero = nettoyer_numero(numero)
    if not numero_plausible(numero):
        raise NumeroInvalide("Ce numéro de suivi n'a pas l'air valide (8 à 40 lettres ou chiffres).")
    existant = db.un("SELECT id FROM colis WHERE numero_suivi = ?", (numero,))
    if existant:
        raise ColisExistant("Ce colis est déjà dans la liste.")
    return db.inserer("colis", {
        "numero_suivi": numero, "nom": nom.strip(), "transporteur": transporteur_probable(numero),
        "achat_id": achat_id, "cree_le": maintenant()})


def a_verifier(db: Base) -> list[dict]:
    """Colis en cours, sous la forme attendue par `verifier_reseau`."""
    return [dict(c) for c in db.tous("SELECT id, numero_suivi, tracker_id FROM colis "
                                     "WHERE termine = 0 AND simulation = 0")]


@dataclass
class Verification:
    colis_id: int
    tracker_id: str | None = None
    nouveau_suivi: bool = False      # un suivi vient d'être créé chez Ship24 (1 colis de quota)
    resultat: Resultat | None = None
    erreur: str | None = None


def verifier_reseau(client: Ship24, liste: list[dict]) -> list[Verification]:
    """Interroge Ship24 pour chaque colis. Aucun accès à la base : peut tourner dans un autre fil."""
    verifications = []
    for c in liste:
        v = Verification(c["id"], c.get("tracker_id"))
        try:
            if not v.tracker_id:
                v.tracker_id = client.creer_suivi(c["numero_suivi"])
                v.nouveau_suivi = True
            v.resultat = client.resultats(v.tracker_id)
        except CleRefusee as exc:
            v.erreur = str(exc)
            verifications.append(v)
            break  # inutile d'insister avec une clé refusée
        except ErreurSuivi as exc:
            v.erreur = str(exc)
        verifications.append(v)
    return verifications


@tout_ou_rien
def appliquer(db: Base, v: Verification) -> dict | None:
    """Enregistre le résultat d'une vérification.

    Renvoie le changement de statut à annoncer (un dictionnaire) ou None si rien n'a changé.
    Un changement n'est créé que si le statut diffère du précédent : jamais deux fois le même.
    """
    colis = db.lire("colis", v.colis_id)
    if colis is None:
        return None
    maj: dict = {"verifie_le": maintenant(), "erreur": v.erreur}
    if v.tracker_id and v.tracker_id != colis["tracker_id"]:
        maj["tracker_id"] = v.tracker_id
    if v.nouveau_suivi:
        compter_colis(db)
    changement = None
    r = v.resultat
    if r is not None:
        if r.transporteur:
            maj["transporteur"] = nom_transporteur(r.transporteur)
        if r.livraison_prevue:
            maj["livraison_prevue"] = r.livraison_prevue
        dernier = r.dernier
        if dernier:
            maj["statut_texte"] = dernier.texte
            maj["statut_date"] = dernier.date
        if r.statut != colis["statut"]:
            maj["statut"] = r.statut
            if not dernier:
                maj["statut_date"] = maintenant()
            if r.statut == "delivered":
                maj["termine"] = 1
            if r.statut in STATUTS_ANNONCES:
                changement = {
                    "colis_id": v.colis_id, "statut": r.statut,
                    "texte": dernier.texte if dernier else "", "lieu": dernier.lieu if dernier else None,
                    "date": dernier.date if dernier else maintenant(), "cree_le": maintenant()}
    db.modifier("colis", v.colis_id, maj)
    if changement:
        changement["id"] = db.inserer("colis_changements", changement)
        changement["nom"] = colis["nom"] or colis["numero_suivi"]
        changement["numero_suivi"] = colis["numero_suivi"]
        changement["transporteur"] = maj.get("transporteur") or colis["transporteur"] or ""
        changement["simulation"] = bool(colis["simulation"])
        if changement["statut"] == "delivered" and colis["achat_id"]:
            _remplir_reception(db, colis["achat_id"], changement["date"])
    return changement


def _remplir_reception(db: Base, achat_id: int, date_livraison: str | None) -> None:
    """À la livraison, remplit la date de réception de l'achat lié si elle est encore vide, ou si elle
    n'était qu'une estimation « à confirmer » (date de la facture) : la vraie date la remplace."""
    achat = db.lire("achats", achat_id)
    if achat is not None and (not achat["date_reception"] or achat["reception_a_confirmer"]):
        jour = en_date((date_livraison or "")[:10]) or date.today()
        db.modifier("achats", achat_id, {"date_reception": jour.isoformat(), "reception_a_confirmer": 0,
                                         "modifie_le": maintenant()})


def marquer_termine(db: Base, colis_id: int, termine: bool = True) -> None:
    db.modifier("colis", colis_id, {"termine": 1 if termine else 0})


# --- Messages -----------------------------------------------------------------------------

def _date_courte(texte: str | None) -> str:
    if not texte:
        return ""
    try:
        d = datetime.fromisoformat(texte.replace("Z", "+00:00"))
        return d.strftime("%d/%m à %H:%M")
    except ValueError:
        return texte[:16]


def message_discord(changement: dict) -> str:
    essai = "🧪 TEST — " if changement.get("simulation") else ""
    lignes = [f"{essai}📦 **{changement['nom']}** — {texte_statut(changement['statut'], symbole=True)}"]
    detail = changement.get("texte") or ""
    if detail:
        complement = " · ".join(x for x in (changement.get("lieu"), _date_courte(changement.get("date"))) if x)
        lignes.append(f"{detail}" + (f" ({complement})" if complement else ""))
    transporteur = changement.get("transporteur")
    numero = changement["numero_suivi"]
    lignes.append(f"{transporteur + ' · ' if transporteur else ''}`{numero}` · <{lien_suivi(numero)}>")
    return "\n".join(lignes)


def message_notification(changement: dict) -> tuple[str, str]:
    titre = ("Test — " if changement.get("simulation") else "") + f"Colis : {changement['nom']}"
    corps = texte_statut(changement["statut"])
    if changement.get("texte"):
        corps += f"\n{changement['texte']}"
    return titre, corps


def webhook_valide(url: str) -> bool:
    return bool(re.match(r"^https://(?:(?:canary|ptb)\.)?discord(?:app)?\.com/api/webhooks/\d+/[\w\-]+", url or ""))


def envoyer_discord(webhook: str, contenu: str, session=None, dormir=time.sleep) -> bool:
    """Envoie un message dans le salon Discord. Vrai si Discord l'a accepté."""
    session = session or requests
    for _ in range(2):
        try:
            reponse = session.post(webhook, json={"content": contenu[:1900], "username": "Inventaire & Dépenses"},
                                   timeout=20)
        except requests.RequestException:
            return False
        if reponse.status_code == 429:
            try:
                attente = float(reponse.json().get("retry_after", 2))
            except (ValueError, AttributeError):
                attente = 2
            dormir(min(attente, 10))
            continue
        return 200 <= reponse.status_code < 300
    return False


def changements_a_envoyer(db: Base) -> list[dict]:
    """Changements de statut pas encore annoncés sur Discord."""
    lignes = db.tous(
        "SELECT ch.*, c.nom AS nom_colis, c.numero_suivi, c.transporteur, c.simulation FROM colis_changements ch "
        "JOIN colis c ON c.id = ch.colis_id WHERE ch.discord = 0 ORDER BY ch.id")
    resultat = []
    for l in lignes:
        d = dict(l)
        d["nom"] = d.pop("nom_colis") or d["numero_suivi"]
        resultat.append(d)
    return resultat


def reserver_envoi(db: Base, changement_id: int) -> bool:
    """Marque le message comme envoyé AVANT l'envoi : en cas de plantage, on perd au pire
    un message, mais on n'en envoie jamais deux."""
    cur = db.executer("UPDATE colis_changements SET discord = 1 WHERE id = ? AND discord = 0", (changement_id,))
    return cur.rowcount == 1


def envoi_echoue(db: Base, changement_id: int, essais_max: int = 30) -> None:
    """Remet le message en attente après un échec réseau (abandon après trop d'essais)."""
    db.executer("UPDATE colis_changements SET essais = essais + 1, "
                "discord = CASE WHEN essais + 1 >= ? THEN 2 ELSE 0 END WHERE id = ?", (essais_max, changement_id))


def abandonner_envois(db: Base) -> None:
    """Sans webhook, les messages en attente sont classés pour ne pas partir en rafale plus tard."""
    db.executer("UPDATE colis_changements SET discord = 2 WHERE discord = 0")


# --- Mode simulation ----------------------------------------------------------------------
# Un faux colis, clairement marqué, qui passe par tous les statuts : il sert à vérifier les
# messages Discord, les notifications Windows et le passage dans « Terminés ».
# Il n'est jamais déclaré à Ship24 : aucun quota consommé.

NUMERO_SIMULATION = "TEST-SIMULATION"
NOM_SIMULATION = "Colis de test (simulation)"
ETAPES_SIMULATION = [
    ("info_received", "Colis pris en charge par le transporteur (simulation)"),
    ("in_transit", "Colis en transit vers votre région (simulation)"),
    ("out_for_delivery", "Colis en cours de livraison (simulation)"),
    ("delivered", "Colis livré (simulation)"),
]


def simulation(db: Base):
    """Le colis de simulation s'il existe, sinon None."""
    return db.un("SELECT * FROM colis WHERE simulation = 1 ORDER BY id DESC LIMIT 1")


def supprimer_simulation(db: Base) -> None:
    db.executer("DELETE FROM colis WHERE simulation = 1")


def creer_simulation(db: Base) -> int:
    """Crée le faux colis (en remplaçant l'ancien s'il y en avait un)."""
    supprimer_simulation(db)
    return db.inserer("colis", {"numero_suivi": NUMERO_SIMULATION, "nom": NOM_SIMULATION,
                                "transporteur": "Simulation", "simulation": 1, "cree_le": maintenant()})


def avancer_simulation(db: Base) -> dict | None:
    """Fait passer le faux colis au statut suivant, par le même chemin qu'un vrai colis.

    Renvoie le changement à annoncer, ou None quand la simulation est terminée (ou absente).
    """
    faux = simulation(db)
    if faux is None or faux["termine"]:
        return None
    statuts = [statut for statut, _ in ETAPES_SIMULATION]
    rang = statuts.index(faux["statut"]) + 1 if faux["statut"] in statuts else 0
    statut, texte = ETAPES_SIMULATION[rang]
    quand = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    resultat = Resultat(statut=statut, evenements=[Evenement(texte, quand, "Simulation", statut)])
    return appliquer(db, Verification(faux["id"], None, False, resultat))
