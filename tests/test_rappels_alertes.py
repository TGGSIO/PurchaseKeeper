"""Rappels (report, fait, répétition), calendrier, alertes de retour et de garantie, retours, SAV."""

from datetime import date, datetime, timedelta

import pytest
from conftest import creer_achat

from inventaire import achats, alertes, colis, rappels, retours, sav


def _rappel(db, titre="Contrôle technique", jour="2024-03-15", heure="09:00", repetition="aucune", **champs):
    return db.inserer("rappels", {"titre": titre, "date": jour, "heure": heure, "repetition": repetition, **champs})


# --- Rappels ------------------------------------------------------------------------------

def test_rappel_sonne_a_l_heure(db):
    ident = _rappel(db)
    assert rappels.a_sonner(db, datetime(2024, 3, 15, 8, 59)) == []
    assert [r["id"] for r in rappels.a_sonner(db, datetime(2024, 3, 15, 9, 0))] == [ident]
    assert [r["id"] for r in rappels.du_jour(db, date(2024, 3, 15))] == [ident]
    assert rappels.du_jour(db, date(2024, 3, 14)) == []
    assert [r["id"] for r in rappels.du_jour(db, date(2024, 3, 20))] == [ident]      # en retard : toujours affiché


def test_reporter_un_rappel(db):
    ident = _rappel(db)
    maintenant = datetime(2024, 3, 15, 9, 5)
    assert rappels.reporter(db, ident, rappels.REPORTS["1 h"], maintenant) == datetime(2024, 3, 15, 10, 5)
    assert rappels.a_sonner(db, datetime(2024, 3, 15, 10, 0)) == []
    assert len(rappels.a_sonner(db, datetime(2024, 3, 15, 10, 5))) == 1
    rappels.reporter(db, ident, rappels.REPORTS["Demain"], maintenant)
    assert rappels.a_sonner(db, datetime(2024, 3, 15, 23, 0)) == []
    assert len(rappels.a_sonner(db, datetime(2024, 3, 16, 9, 5))) == 1
    rappels.reporter(db, ident, rappels.REPORTS["1 semaine"], maintenant)
    assert len(rappels.a_sonner(db, datetime(2024, 3, 22, 9, 5))) == 1
    assert list(rappels.REPORTS) == ["1 h", "Demain", "1 semaine"]


def test_fait_termine_un_rappel_simple(db):
    ident = _rappel(db)
    assert rappels.marquer_fait(db, ident) is None
    assert db.lire("rappels", ident)["fait"] == 1
    assert rappels.a_sonner(db, datetime(2030, 1, 1)) == []


def test_fait_fait_avancer_un_rappel_repete(db):
    demain = date.today() + timedelta(days=1)
    ident = _rappel(db, "Arroser", demain.isoformat(), repetition="semaine", reporte_a="2024-01-01 10:00")
    assert rappels.marquer_fait(db, ident) == demain + timedelta(days=7)
    rappel = db.lire("rappels", ident)
    assert rappel["fait"] == 0 and rappel["reporte_a"] is None

    # Rappel annuel resté en retard depuis longtemps : il repart sur une date à venir.
    vieux = _rappel(db, "Assurance", "2020-06-01", repetition="an")
    suivante = rappels.marquer_fait(db, vieux)
    assert suivante >= date.today() and (suivante.month, suivante.day) == (6, 1)


def test_rappel_lie_a_un_achat(db):
    achat = creer_achat(db, "Chaudière")
    lie = db.lire("rappels", _rappel(db, "Entretien", lie_type="achat", lie_id=achat))
    assert rappels.libelle_lien(db, lie) == "Achat : Chaudière"
    garantie = db.lire("rappels", _rappel(db, "Vérifier", lie_type="garantie", lie_id=achat))
    assert rappels.libelle_lien(db, garantie) == "Garantie de Chaudière"
    assert rappels.libelle_lien(db, db.lire("rappels", _rappel(db))) == ""


# --- Abonnements --------------------------------------------------------------------------

def test_totaux_des_abonnements(db):
    db.inserer("abonnements", {"nom": "Vidéo", "montant": 13.49, "frequence": "mensuel"})
    db.inserer("abonnements", {"nom": "Assurance vélo", "montant": 120, "frequence": "annuel"})
    db.inserer("abonnements", {"nom": "Résilié", "montant": 50, "frequence": "mensuel",
                               "date_resiliation": "2024-01-31"})
    assert rappels.totaux_abonnements(db, date(2024, 3, 1)) == {"mensuel": 23.49, "annuel": 281.88}
    assert rappels.totaux_abonnements(db, date(2024, 1, 15))["mensuel"] == 73.49     # pas encore résilié


def test_la_prochaine_date_d_un_abonnement_avance_toute_seule(db):
    ident = db.inserer("abonnements", {"nom": "Vidéo", "montant": 10, "frequence": "mensuel",
                                       "prochaine_date": "2024-01-05"})
    rappels.avancer_abonnements(db, date(2024, 3, 20))
    assert db.lire("abonnements", ident)["prochaine_date"] == "2024-04-05"
    rappels.avancer_abonnements(db, date(2024, 4, 5))                                # le jour même : inchangé
    assert db.lire("abonnements", ident)["prochaine_date"] == "2024-04-05"


# --- Calendrier ---------------------------------------------------------------------------

def test_calendrier_regroupe_tout(db):
    # Reçu le 1er mars 2024 : fin de retour le 15 mars 2024, fin de garantie le 1er mars 2026.
    creer_achat(db, "Écran", 250, "2024-02-27", date_reception="2024-03-01", en_ligne=True)
    creer_achat(db, "Vieux PC", 900, "2022-03-20")                                   # garantie jusqu'au 20/03/2024
    _rappel(db, "Contrôle technique", "2024-03-15", "14:30")
    _rappel(db, "Arroser", "2024-03-04", repetition="semaine")
    db.inserer("abonnements", {"nom": "Vidéo", "montant": 13.49, "frequence": "mensuel",
                               "prochaine_date": "2024-03-10"})
    ident = colis.ajouter(db, "6A12345678901", "Clavier")
    db.modifier("colis", ident, {"livraison_prevue": "2024-03-18T00:00:00", "statut": "in_transit"})

    evenements = rappels.evenements(db, date(2024, 3, 1), date(2024, 3, 31))
    par_type = {}
    for e in evenements:
        par_type.setdefault(e.type, []).append((e.jour.day, e.titre))
    assert par_type["retour"] == [(15, "Fin du délai de retour : Écran")]
    assert par_type["garantie"] == [(20, "Fin de garantie : Vieux PC")]
    assert par_type["colis"] == [(18, "Livraison prévue : Clavier")]
    assert par_type["abonnement"] == [(10, "Vidéo : 13,49 €")]
    assert par_type["rappel"] == [(4, "Arroser"), (11, "Arroser"), (15, "Contrôle technique"),
                                  (18, "Arroser"), (25, "Arroser")]
    assert evenements == sorted(evenements, key=lambda e: (e.jour, e.type, e.titre))
    # Avril : la garantie et le retour n'y sont plus, l'abonnement mensuel si.
    avril = rappels.evenements(db, date(2024, 4, 1), date(2024, 4, 30))
    assert {e.type for e in avril} == {"abonnement", "rappel"}


# --- Alertes de retour et de garantie -----------------------------------------------------

def test_alertes_de_retour_a_7_3_et_1_jours(db):
    achat = creer_achat(db, "Écran", 250, "2024-02-27", date_reception="2024-03-01", en_ligne=True)  # fin le 15
    cle = lambda jour: [a.cle for a in alertes.nouvelles(db, jour) if a.cle.startswith("retour")]  # noqa: E731

    assert cle(date(2024, 3, 5)) == []                          # 10 jours : trop tôt
    assert cle(date(2024, 3, 8)) == [f"retour:{achat}:7"]       # 7 jours
    assert cle(date(2024, 3, 9)) == []                          # déjà prévenu
    assert cle(date(2024, 3, 12)) == [f"retour:{achat}:3"]      # 3 jours
    assert cle(date(2024, 3, 13)) == []
    assert cle(date(2024, 3, 14)) == [f"retour:{achat}:1"]      # 1 jour
    assert cle(date(2024, 3, 15)) == []
    assert cle(date(2024, 3, 16)) == []                         # délai dépassé : plus d'alerte


def test_pas_d_alerte_de_retour_inutile(db):
    creer_achat(db, "En magasin", 50, "2024-03-01", date_reception="2024-03-01", en_ligne=False)
    creer_achat(db, "Pas reçu", 50, "2024-03-01", en_ligne=True)
    garde = creer_achat(db, "Gardé", 50, "2024-03-01", date_reception="2024-03-01", en_ligne=True)
    retours.definir_statut(db, garde, "garde")
    renvoye = creer_achat(db, "Renvoyé", 50, "2024-03-01", date_reception="2024-03-01", en_ligne=True)
    retours.definir_statut(db, renvoye, "renvoye", date_envoi="2024-03-05")
    assert [a for a in alertes.nouvelles(db, date(2024, 3, 13)) if a.cle.startswith("retour")] == []


def test_alertes_de_garantie_a_60_30_et_7_jours(db):
    achat = creer_achat(db, "Lave-linge", 600, "2022-03-31")    # garantie jusqu'au 31/03/2024
    cle = lambda jour: [a.cle for a in alertes.nouvelles(db, jour) if a.cle.startswith("garantie")]  # noqa: E731

    assert cle(date(2024, 1, 15)) == []
    assert cle(date(2024, 1, 31)) == [f"garantie:{achat}:60"]
    assert cle(date(2024, 2, 15)) == []
    assert cle(date(2024, 3, 1)) == [f"garantie:{achat}:30"]
    assert cle(date(2024, 3, 24)) == [f"garantie:{achat}:7"]
    assert cle(date(2024, 3, 31)) == []
    assert cle(date(2024, 4, 1)) == []                          # expirée
    vendu = creer_achat(db, "Vendu", 600, "2022-03-31", etat="vendu")
    assert f"garantie:{vendu}:7" not in [a.cle for a in alertes.calculer(db, date(2024, 3, 30))]


# --- Retours ------------------------------------------------------------------------------

def test_vue_a_renvoyer_bientot(db):
    jour = date(2024, 3, 12)
    urgent = creer_achat(db, "Urgent", 50, "2024-02-25", date_reception="2024-02-28", en_ligne=True)    # fin le 13
    large = creer_achat(db, "Large", 50, "2024-03-05", date_reception="2024-03-08", en_ligne=True)      # fin le 22
    creer_achat(db, "Magasin", 50, "2024-03-08", date_reception="2024-03-08", en_ligne=False)
    creer_achat(db, "Trop tard", 50, "2024-02-01", date_reception="2024-02-05", en_ligne=True)
    oublie = creer_achat(db, "À renvoyer oublié", 50, "2024-02-01", date_reception="2024-02-05", en_ligne=True)
    retours.definir_statut(db, oublie, "a_renvoyer")

    liste = retours.delais_en_cours(db, jour)
    assert [a["id"] for a, _ in liste] == [oublie, urgent, large]             # les plus urgents d'abord
    assert [info.texte for _, info in liste] == ["Délai dépassé", "Plus que 1 jour !",
                                                 "Retour possible encore 10 jours"]


def test_parcours_d_un_retour(db):
    ident = creer_achat(db, "Écran", 250, "2024-03-01", date_reception="2024-03-04", en_ligne=True)
    retours.definir_statut(db, ident, "a_renvoyer")
    retours.definir_statut(db, ident, "renvoye", date_envoi="2024-03-10", transporteur="Colissimo",
                           suivi="6A12345678901")
    assert [a["id"] for a in retours.en_cours(db)] == [ident]
    assert retours.delais_en_cours(db, date(2024, 3, 11)) == []
    retours.definir_statut(db, ident, "remboursement_attendu")
    achat = db.lire("achats", ident)
    assert achat["retour_transporteur"] == "Colissimo" and achat["retour_suivi"] == "6A12345678901"
    retours.definir_statut(db, ident, "rembourse", montant=250.0, date_remboursement="2024-03-20")
    assert retours.en_cours(db) == [] and [a["id"] for a in retours.termines(db)] == [ident]
    assert achats.possedes(db) == []                                          # je ne l'ai plus
    retours.definir_statut(db, ident, "")                                     # annulation : tout est effacé
    assert db.lire("achats", ident)["retour_montant"] is None
    with pytest.raises(ValueError):
        retours.definir_statut(db, ident, "inconnu")


# --- SAV ----------------------------------------------------------------------------------

def test_dossier_sav_avec_historique_et_pieces(db, tmp_path):
    achat = creer_achat(db, "Lave-linge", 600, "2023-05-10")
    dossier = sav.creer(db, achat, "2024-03-01", "Ne vidange plus")
    assert [d["id"] for d in sav.lister(db, termines=False)] == [dossier]
    sav.modifier(db, dossier, {"statut": "envoyé", "date_envoi": "2024-03-05", "numero_dossier": "SAV-778"})
    assert db.lire("achats", achat)["etat"] == "en réparation"
    sav.ajouter_note(db, dossier, "Appel du réparateur : pièce commandée")
    piece = tmp_path / "bon de dépôt.pdf"
    piece.write_bytes(b"%PDF")
    sav.ajouter_piece(db, dossier, piece)
    sav.modifier(db, dossier, {"statut": "remplacé"})

    textes = [h["texte"] for h in sav.historique(db, dossier)]
    assert textes == ["Dossier ouvert", "Statut : ouvert → envoyé", "Appel du réparateur : pièce commandée",
                      "Pièce jointe ajoutée : bon de dépôt.pdf", "Statut : envoyé → remplacé"]
    assert sav.pieces(db, dossier)[0]["nom_original"] == "bon de dépôt.pdf"
    assert sav.lister(db, termines=False) == [] and len(sav.lister(db, termines=True)) == 1
    assert db.lire("achats", achat)["etat"] == "en service"
    sav.supprimer(db, dossier)
    assert sav.lister(db) == [] and db.valeur("SELECT COUNT(*) FROM sav_historique") == 0


def test_fiche_si_ca_tombe_en_panne(db):
    magasin = db.completer_magasin("Darty", telephone="0 978 970 970", email="contact@darty.com")
    achat = creer_achat(db, "Lave-linge", 600, "2023-05-10", date_reception="2023-05-14", marque="Bosch",
                        modele="WGG244Z0FR", numero_serie="SN-4471", numero_commande="D230510-1",
                        magasin_id=magasin)
    facture = db.inserer("factures", {"numero_facture": "7654321098", "magasin_id": magasin})
    db.executer("INSERT INTO achat_factures (achat_id, facture_id) VALUES (?, ?)", (achat, facture))

    fiche = sav.fiche_panne(db, achat, date(2024, 3, 1))
    assert fiche["garantie"].active and fiche["garantie"].fin == date(2025, 5, 14)
    assert fiche["magasin"]["telephone"] == "0 978 970 970"
    assert [f["numero_facture"] for f in fiche["factures"]] == ["7654321098"]
    message = fiche["message"]
    assert "Objet : Demande de prise en charge sous garantie - Lave-linge (commande n° D230510-1)" in message
    assert "- Article : Lave-linge (Bosch WGG244Z0FR)" in message
    assert "- Numéro de série : SN-4471" in message and "- Numéro de facture : 7654321098" in message
    assert "- Date de réception : 14/05/2023" in message
    assert "couvert par la garantie jusqu'au 14/05/2025" in message and "garantie légale de conformité" in message

    expiree = sav.fiche_panne(db, achat, date(2026, 1, 1))
    assert not expiree["garantie"].active
    assert "Demande de réparation" in expiree["message"] and "devis" in expiree["message"]
