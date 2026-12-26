"""Boutons « Tester » et mode simulation des colis, avec un faux serveur Ship24 / Discord."""

from datetime import date

import pytest
from conftest import creer_achat

from inventaire import colis
from inventaire.simulateurs.faux_services import FauxServices


@pytest.fixture
def services():
    faux = FauxServices()
    yield faux
    faux.arreter()


# --- Tester la clé Ship24 -----------------------------------------------------------------

def test_cle_valide_et_quota_reel(db, services):
    mois = date.today().strftime("%Y-%m")
    services.ajouter_suivis(2, "2020-01")                    # anciens : ne comptent pas
    services.ajouter_suivis(7, mois)                         # créés ce mois-ci, par exemple par un autre outil
    nombre = colis.tester_cle_reseau("cle-valide", url=services.url)
    assert nombre == 7
    assert [r for r in services.requetes if r[0] == "POST"] == []        # le test ne crée aucun suivi : pas de quota
    message = colis.message_test_cle(db, nombre)
    assert message == "Clé valide. Ship24 compte 7 colis créés ce mois-ci : il en reste 3 sur 10."
    assert colis.quota(db)["utilises"] == 7                  # le compteur de l'appli est recalé sur le vrai chiffre

    # Le compteur ne redescend jamais (l'appli peut en savoir plus que la liste).
    colis.definir_quota_reel(db, 4)
    assert colis.quota(db)["utilises"] == 7


def test_cle_refusee_ou_absente(services):
    with pytest.raises(colis.CleRefusee, match="refusée"):
        colis.tester_cle_reseau("mauvaise-cle", url=services.url)
    with pytest.raises(colis.CleRefusee, match="Aucune clé"):
        colis.tester_cle_reseau("   ", url=services.url)
    services.arreter()
    with pytest.raises(colis.ServiceIndisponible):
        colis.Ship24("cle-valide", url=services.url, essais=1, dormir=lambda s: None).suivis_du_mois()


def test_vrai_parcours_ship24_par_le_reseau(db, services):
    """Création d'un suivi puis lecture, à travers de vraies requêtes HTTP vers le faux Ship24."""
    ident = colis.ajouter(db, "6A12345678901", "Écran")
    client = colis.Ship24("cle-valide", url=services.url, dormir=lambda s: None)
    services.statuts["6A12345678901"] = "in_transit"
    verifications = colis.verifier_reseau(client, colis.a_verifier(db))
    changement = colis.appliquer(db, verifications[0])
    assert changement["statut"] == "in_transit" and len(services.suivis) == 1
    assert db.lire("colis", ident)["tracker_id"] == "trk-1" and colis.quota(db)["utilises"] == 1

    services.quota_epuise = True
    colis.ajouter(db, "1Z999AA10123456784", "Clavier")
    erreurs = [v.erreur for v in colis.verifier_reseau(client, colis.a_verifier(db)) if v.erreur]
    assert len(erreurs) == 1 and "Quota Ship24 épuisé" in erreurs[0]


# --- Tester le webhook Discord ------------------------------------------------------------

def test_message_d_essai_discord(services):
    assert colis.envoyer_discord(services.webhook, "✅ Message d'essai") is True
    assert services.messages_discord == ["✅ Message d'essai"]
    services.discord_en_panne = True
    assert colis.envoyer_discord(services.webhook, "encore") is False
    assert colis.envoyer_discord("http://127.0.0.1:9/api/webhooks/1/abc", "injoignable") is False


# --- Mode simulation ----------------------------------------------------------------------

def test_simulation_passe_par_tous_les_statuts(db, services):
    achat = creer_achat(db, "Vrai achat", 100)
    vrai = colis.ajouter(db, "6A12345678901", "Vrai colis", achat)
    faux = colis.creer_simulation(db)
    ligne = colis.simulation(db)
    assert ligne["id"] == faux and ligne["simulation"] == 1 and "simulation" in ligne["nom"].lower()

    # Le faux colis n'est jamais envoyé à Ship24.
    assert [c["id"] for c in colis.a_verifier(db)] == [vrai]

    statuts, messages = [], []
    while True:
        changement = colis.avancer_simulation(db)
        if changement is None:
            break
        statuts.append(changement["statut"])
        messages.append(colis.message_discord(changement))
        titre, _ = colis.message_notification(changement)
        assert titre.startswith("Test — ")
    assert statuts == ["info_received", "in_transit", "out_for_delivery", "delivered"]
    assert all(m.startswith("🧪 TEST — ") and "simulation" in m for m in messages)
    assert "Livré" in messages[-1] and "En livraison" in messages[2]

    termine = colis.simulation(db)
    assert termine["termine"] == 1 and termine["statut"] == "delivered"          # passé dans « Terminés »
    assert colis.quota(db)["utilises"] == 0 and services.requetes == []          # aucun quota, aucun appel Ship24
    assert colis.avancer_simulation(db) is None                                  # terminée : plus rien

    # Les quatre messages partent sur Discord, une seule fois chacun.
    en_attente = colis.changements_a_envoyer(db)
    assert len(en_attente) == 4 and all(c["simulation"] for c in en_attente)
    for c in en_attente:
        assert colis.reserver_envoi(db, c["id"])
        assert colis.envoyer_discord(services.webhook, colis.message_discord(c))
    assert len(services.messages_discord) == 4 and colis.changements_a_envoyer(db) == []
    assert db.lire("achats", achat)["date_reception"] is None                    # le vrai achat n'est pas touché


def test_simulation_supprimable_et_relancable(db):
    colis.creer_simulation(db)
    colis.avancer_simulation(db)
    assert db.valeur("SELECT COUNT(*) FROM colis_changements") == 1
    colis.supprimer_simulation(db)                                               # en un geste, sans laisser de trace
    assert colis.simulation(db) is None and db.valeur("SELECT COUNT(*) FROM colis_changements") == 0
    assert colis.avancer_simulation(db) is None

    colis.creer_simulation(db)
    colis.avancer_simulation(db)
    colis.creer_simulation(db)                                                   # relancer remplace l'ancienne
    assert db.valeur("SELECT COUNT(*) FROM colis WHERE simulation = 1") == 1
    assert colis.simulation(db)["statut"] == "nouveau"
