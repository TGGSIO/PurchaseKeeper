"""Colis : détection du transporteur, Ship24 (faux serveur), messages sans doublon, quota."""

from datetime import date

import pytest
import requests
from conftest import creer_achat

from inventaire import colis
from inventaire.colis import Resultat, Evenement, Ship24, Verification


# --- Détection ----------------------------------------------------------------------------

def test_transporteur_devine_d_apres_le_numero():
    assert colis.transporteur_probable("6A12345678901") == "Colissimo"
    assert colis.transporteur_probable("1Z999AA10123456784") == "UPS"
    assert colis.transporteur_probable("TBA123456789012") == "Amazon Logistics"
    assert colis.transporteur_probable("LP00123456789012") == "Cainiao / AliExpress"
    assert colis.transporteur_probable("RR123456785FR") == "La Poste / international"    # clé de contrôle juste
    assert colis.transporteur_probable("XY123456789FR") == "Chronopost"                  # clé fausse
    assert colis.transporteur_probable(" 6a 123 456 789 01 ") == "Colissimo"              # espaces et minuscules
    assert colis.transporteur_probable("12345678") == "Mondial Relay"
    assert colis.transporteur_probable("???") == ""


def test_numero_de_suivi_lu_sur_une_facture():
    assert colis.detecter_dans_texte("Numéro de suivi Colissimo : 6A12345678901") == "6A12345678901"
    assert colis.detecter_dans_texte("Expédié par UPS\n1Z999AA10123456784\nMerci") == "1Z999AA10123456784"
    assert colis.detecter_dans_texte("N° de colis : 12345678") == "12345678"
    # Une suite de chiffres n'est pas un suivi si la ligne ne parle pas de colis.
    assert colis.detecter_dans_texte("Commande 8171234567890123\nSIRET 81234567800021") == ""
    assert colis.detecter_dans_texte("Suivi de commande : appelez le 0123456789") == ""
    assert colis.detecter_dans_texte("") == ""


# --- Faux serveur Ship24 ------------------------------------------------------------------

class FausseReponse:
    def __init__(self, statut=200, corps=None, entetes=None):
        self.status_code = statut
        self._corps = corps if corps is not None else {}
        self.headers = entetes or {}

    def json(self):
        return self._corps


class FausseSession:
    """Rejoue une liste de réponses et note les appels reçus."""

    def __init__(self, *reponses):
        self.reponses = list(reponses)
        self.appels = []

    def request(self, methode, url, **options):
        self.appels.append((methode, url, options.get("json"), options.get("headers")))
        reponse = self.reponses.pop(0)
        if isinstance(reponse, Exception):
            raise reponse
        return reponse

    def post(self, url, **options):
        return self.request("POST", url, **options)


def _suivi(statut, evenements=()):
    return {"data": {"trackings": [{
        "tracker": {"trackerId": "trk-1"},
        "shipment": {"statusMilestone": statut, "delivery": {"estimatedDeliveryDate": "2024-03-15T00:00:00"}},
        "events": [{"status": texte, "occurrenceDatetime": quand, "location": lieu, "statusMilestone": jalon,
                    "courierCode": "colissimo"} for texte, quand, lieu, jalon in evenements],
    }]}}


def _client(*reponses):
    session = FausseSession(*reponses)
    return Ship24("cle-secrete", session=session, dormir=lambda s: None), session


def test_ship24_creation_puis_lecture():
    client, session = _client(
        FausseReponse(201, {"data": {"tracker": {"trackerId": "trk-1"}}}),
        FausseReponse(200, _suivi("in_transit", [("Colis en cours d'acheminement", "2024-03-13T08:30:00", "Lyon",
                                                  "in_transit")])))
    assert client.creer_suivi("6A12345678901") == "trk-1"
    resultat = client.resultats("trk-1")
    assert resultat.statut == "in_transit" and resultat.transporteur == "colissimo"
    assert resultat.dernier.texte == "Colis en cours d'acheminement" and resultat.dernier.lieu == "Lyon"
    assert resultat.livraison_prevue == "2024-03-15T00:00:00"
    methode, url, corps, entetes = session.appels[0]
    assert (methode, url) == ("POST", "https://api.ship24.com/public/v1/trackers")
    assert corps == {"trackingNumber": "6A12345678901"}
    assert entetes["Authorization"] == "Bearer cle-secrete"
    assert session.appels[1][:2] == ("GET", "https://api.ship24.com/public/v1/trackers/trk-1/results")


def test_ship24_erreurs_lisibles():
    client, _ = _client(FausseReponse(403, {"errors": [{"code": "quota_limit_reached"}]}))
    with pytest.raises(colis.QuotaEpuise):
        client.creer_suivi("6A12345678901")
    client, _ = _client(FausseReponse(401, {"errors": [{"code": "unauthorized"}]}))
    with pytest.raises(colis.CleRefusee):
        client.creer_suivi("6A12345678901")
    client, _ = _client(FausseReponse(400, {"errors": [{"code": "validation_error", "message": "Numéro trop court"}]}))
    with pytest.raises(colis.NumeroInvalide, match="trop court"):
        client.creer_suivi("123")
    client, _ = _client(FausseReponse(404, {"errors": [{"code": "tracker_not_found"}]}))
    with pytest.raises(colis.SuiviIntrouvable):
        client.resultats("inconnu")


def test_ship24_reessaie_puis_abandonne():
    client, session = _client(FausseReponse(503), requests.ConnectionError("coupure"),
                              FausseReponse(200, _suivi("pending")))
    assert client.resultats("trk-1").statut == "pending"
    assert len(session.appels) == 3
    client, session = _client(FausseReponse(500), FausseReponse(500), FausseReponse(500))
    with pytest.raises(colis.ServiceIndisponible):
        client.resultats("trk-1")
    assert len(session.appels) == 3


def test_reponse_vide_ou_inattendue():
    assert colis.lire_reponse({}).statut == "pending"
    assert colis.lire_reponse({"data": {"trackings": []}}).evenements == []
    client, _ = _client(FausseReponse(201, {"data": {}}))
    with pytest.raises(colis.ErreurSuivi):
        client.creer_suivi("6A12345678901")


# --- Ajout, vérification, changements de statut -------------------------------------------

def _resultat(statut, texte="", quand="2024-03-13T08:30:00", lieu="Lyon"):
    evenements = [Evenement(texte, quand, lieu, statut)] if texte else []
    return Resultat(statut=statut, transporteur="colissimo", evenements=evenements)


def test_ajouter_un_colis(db):
    ident = colis.ajouter(db, " 6a 123 456 789 01 ", "Écran Amazon")
    c = db.lire("colis", ident)
    assert c["numero_suivi"] == "6A12345678901" and c["nom"] == "Écran Amazon"
    assert c["transporteur"] == "Colissimo" and c["statut"] == "nouveau" and c["termine"] == 0
    with pytest.raises(colis.ColisExistant):
        colis.ajouter(db, "6A12345678901")
    with pytest.raises(colis.NumeroInvalide):
        colis.ajouter(db, "abc")
    assert colis.a_verifier(db) == [{"id": ident, "numero_suivi": "6A12345678901", "tracker_id": None}]


def test_un_seul_message_par_changement_de_statut(db):
    ident = colis.ajouter(db, "6A12345678901", "Écran Amazon")

    # 1re vérification : suivi créé, colis en attente -> rien à annoncer.
    assert colis.appliquer(db, Verification(ident, "trk-1", True, _resultat("pending"))) is None
    assert db.lire("colis", ident)["tracker_id"] == "trk-1"

    # Passage « en transit » : un changement.
    changement = colis.appliquer(db, Verification(ident, "trk-1", False, _resultat("in_transit", "Pris en charge")))
    assert changement["statut"] == "in_transit" and changement["nom"] == "Écran Amazon"
    assert changement["transporteur"] == "Colissimo"

    # Même statut aux vérifications suivantes (même avec un nouvel événement) : aucun message.
    for _ in range(3):
        assert colis.appliquer(db, Verification(ident, "trk-1", False,
                                                _resultat("in_transit", "Arrivé au centre de tri"))) is None
    assert db.lire("colis", ident)["statut_texte"] == "Arrivé au centre de tri"     # la liste reste à jour

    assert colis.appliquer(db, Verification(ident, "trk-1", False, _resultat("out_for_delivery", "En livraison")))
    assert colis.appliquer(db, Verification(ident, "trk-1", False, _resultat("delivered", "Livré"))) is not None
    assert colis.appliquer(db, Verification(ident, "trk-1", False, _resultat("delivered", "Livré"))) is None

    statuts = [c["statut"] for c in db.tous("SELECT statut FROM colis_changements ORDER BY id")]
    assert statuts == ["in_transit", "out_for_delivery", "delivered"]
    assert db.lire("colis", ident)["termine"] == 1                                  # livré -> « Terminés »
    assert colis.a_verifier(db) == []


def test_envoi_discord_jamais_en_double(db):
    ident = colis.ajouter(db, "6A12345678901", "Écran")
    colis.appliquer(db, Verification(ident, "trk-1", True, _resultat("in_transit", "Pris en charge")))
    attente = colis.changements_a_envoyer(db)
    assert len(attente) == 1 and attente[0]["nom"] == "Écran"

    # On réserve avant d'envoyer : une seconde tentative simultanée est refusée.
    assert colis.reserver_envoi(db, attente[0]["id"]) is True
    assert colis.reserver_envoi(db, attente[0]["id"]) is False
    assert colis.changements_a_envoyer(db) == []

    # Échec réseau : le message repart en attente, et sera retenté une seule fois de plus.
    colis.envoi_echoue(db, attente[0]["id"])
    assert len(colis.changements_a_envoyer(db)) == 1
    assert colis.reserver_envoi(db, attente[0]["id"]) is True
    assert colis.changements_a_envoyer(db) == []

    # Sans webhook, les messages en attente sont classés.
    colis.appliquer(db, Verification(ident, "trk-1", False, _resultat("delivered", "Livré")))
    colis.abandonner_envois(db)
    assert colis.changements_a_envoyer(db) == []


def test_message_discord_et_webhook():
    changement = {"nom": "Écran Amazon", "statut": "out_for_delivery", "texte": "Colis en cours de livraison",
                  "lieu": "Lyon", "date": "2024-03-14T07:45:00", "numero_suivi": "6A12345678901",
                  "transporteur": "Colissimo"}
    message = colis.message_discord(changement)
    assert "**Écran Amazon**" in message and "En livraison" in message
    assert "Colis en cours de livraison (Lyon · 14/03 à 07:45)" in message
    assert "`6A12345678901`" in message and "ship24.com/tracking?p=6A12345678901" in message
    titre, corps = colis.message_notification(changement)
    assert titre == "Colis : Écran Amazon" and corps.startswith("En livraison")

    assert colis.webhook_valide("https://discord.com/api/webhooks/123456789012345678/AbC-dEf_123")
    assert not colis.webhook_valide("https://exemple.com/api/webhooks/1/abc")
    assert not colis.webhook_valide("")

    session = FausseSession(FausseReponse(204))
    assert colis.envoyer_discord("https://discord.com/api/webhooks/1/abc", message, session=session) is True
    assert session.appels[0][2]["content"] == message
    session = FausseSession(FausseReponse(429, {"retry_after": 0.1}), FausseReponse(204))
    assert colis.envoyer_discord("https://discord.com/api/webhooks/1/abc", "x", session, dormir=lambda s: None)
    session = FausseSession(FausseReponse(404))
    assert colis.envoyer_discord("https://discord.com/api/webhooks/1/abc", "x", session) is False
    session = FausseSession(requests.ConnectionError("coupure"))
    assert colis.envoyer_discord("https://discord.com/api/webhooks/1/abc", "x", session) is False


def test_livraison_remplit_la_date_de_reception_de_l_achat(db):
    achat = creer_achat(db, "Écran", 250, "2024-03-10", en_ligne=True)
    ident = colis.ajouter(db, "6A12345678901", "Écran", achat)
    colis.appliquer(db, Verification(ident, "trk-1", True, _resultat("in_transit", "Pris en charge")))
    assert db.lire("achats", achat)["date_reception"] is None
    colis.appliquer(db, Verification(ident, "trk-1", False, _resultat("delivered", "Livré", "2024-03-14T11:20:00")))
    assert db.lire("achats", achat)["date_reception"] == "2024-03-14"

    # Une date de réception déjà saisie n'est pas écrasée.
    achat2 = creer_achat(db, "Clavier", 80, "2024-03-10", date_reception="2024-03-12")
    ident2 = colis.ajouter(db, "1Z999AA10123456784", "Clavier", achat2)
    colis.appliquer(db, Verification(ident2, "trk-2", True, _resultat("delivered", "Livré", "2024-03-14T11:20:00")))
    assert db.lire("achats", achat2)["date_reception"] == "2024-03-12"


def test_verification_complete_avec_faux_serveur(db):
    ident = colis.ajouter(db, "6A12345678901", "Écran")
    client, session = _client(
        FausseReponse(201, {"data": {"tracker": {"trackerId": "trk-9"}}}),
        FausseReponse(200, _suivi("info_received", [("Étiquette créée", "2024-03-12T18:00:00", None,
                                                     "info_received")])))
    verifications = colis.verifier_reseau(client, colis.a_verifier(db))
    assert len(verifications) == 1 and verifications[0].nouveau_suivi and verifications[0].tracker_id == "trk-9"
    changement = colis.appliquer(db, verifications[0])
    assert changement["statut"] == "info_received"
    assert colis.quota(db)["utilises"] == 1

    # Vérification suivante : le suivi existe déjà, pas de nouvelle création ni de quota consommé.
    client, session = _client(FausseReponse(200, _suivi("info_received")))
    verifications = colis.verifier_reseau(client, colis.a_verifier(db))
    assert [a[0] for a in session.appels] == ["GET"] and not verifications[0].nouveau_suivi
    assert colis.appliquer(db, verifications[0]) is None
    assert colis.quota(db)["utilises"] == 1


def test_erreur_de_verification_affichee_sans_rien_casser(db):
    ident = colis.ajouter(db, "6A12345678901", "Écran")
    client, _ = _client(FausseReponse(403, {"errors": [{"code": "quota_limit_reached"}]}))
    verifications = colis.verifier_reseau(client, colis.a_verifier(db))
    assert colis.appliquer(db, verifications[0]) is None
    c = db.lire("colis", ident)
    assert "Quota Ship24 épuisé" in c["erreur"] and c["statut"] == "nouveau" and c["tracker_id"] is None
    assert colis.quota(db)["utilises"] == 0

    # Clé refusée : on n'insiste pas pour les colis suivants.
    colis.ajouter(db, "1Z999AA10123456784", "Clavier")
    client, session = _client(FausseReponse(401, {}))
    verifications = colis.verifier_reseau(client, colis.a_verifier(db))
    assert len(verifications) == 1 and len(session.appels) == 1 and "Clé Ship24 refusée" in verifications[0].erreur


def test_quota_mensuel(db):
    jour = date(2024, 3, 15)
    assert colis.quota(db, jour) == {"utilises": 0, "limite": 10, "restants": 10, "niveau": "ok"}
    for _ in range(7):
        colis.compter_colis(db, jour)
    assert colis.quota(db, jour)["niveau"] == "ok"
    colis.compter_colis(db, jour)
    q = colis.quota(db, jour)                                   # 8 sur 10 : on prévient avant la limite
    assert q["niveau"] == "alerte" and q["restants"] == 2 and "il n'en reste que 2" in colis.texte_quota(q)
    colis.compter_colis(db, jour)
    colis.compter_colis(db, jour)
    q = colis.quota(db, jour)
    assert q["niveau"] == "epuise" and q["restants"] == 0 and "quota atteint" in colis.texte_quota(q)
    assert colis.quota(db, date(2024, 4, 1))["utilises"] == 0   # le compteur repart chaque mois
    db.definir_param("quota_ship24", "100")
    assert colis.quota(db, jour)["niveau"] == "ok" and colis.quota(db, jour)["restants"] == 90
