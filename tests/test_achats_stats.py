"""Base, achats, statistiques de dépenses et budgets."""

from datetime import date

from conftest import creer_achat

from inventaire import achats, alertes, chemins, retours, stats
from inventaire.base import CATEGORIES_DEFAUT, Base, sauvegarde_auto
from inventaire.outils import euro, lire_date, lire_montant


# --- Outils -------------------------------------------------------------------------------

def test_lire_montant():
    assert lire_montant("1 234,56 €") == 1234.56
    assert lire_montant("1.234,56") == 1234.56
    assert lire_montant("1,234.56") == 1234.56
    assert lire_montant("12,5") == 12.5
    assert lire_montant("12.50") == 12.5
    assert lire_montant("-3,00") == -3.0
    assert lire_montant("1 299") == 1299.0
    assert lire_montant("") is None and lire_montant("abc") is None


def test_lire_date():
    assert lire_date("12/03/2024") == date(2024, 3, 12)
    assert lire_date("2024-03-12") == date(2024, 3, 12)
    assert lire_date("le 3 février 2024") == date(2024, 2, 3)
    assert lire_date("1er août 2023") == date(2023, 8, 1)
    assert lire_date("12.03.24") == date(2024, 3, 12)
    assert lire_date("March 5, 2024") == date(2024, 3, 5)
    assert lire_date("32/13/2024") is None


def test_euro():
    assert euro(1234.5) == "1 234,50 €"
    assert euro(None) == "—"


# --- Base ---------------------------------------------------------------------------------

def test_base_creee_avec_les_categories_par_defaut(db):
    noms = [c["nom"] for c in db.categories()]
    assert noms == [nom for nom, _ in CATEGORIES_DEFAUT]
    assert len(noms) == 17
    taux = {c["nom"]: c["depreciation"] for c in db.categories()}
    assert taux["Téléphonie"] > taux["Informatique"] > taux["Outils"] == taux["Mobilier"]


def test_base_rouverte_garde_les_donnees(dossier):
    db = Base(chemins.chemin_base())
    creer_achat(db, "Écran")
    db.definir_param("theme", "clair")
    db.fermer()
    db = Base(chemins.chemin_base())
    assert db.valeur("SELECT COUNT(*) FROM achats") == 1
    assert db.param("theme") == "clair"
    assert len(db.categories()) == 17     # pas de catégories en double
    db.fermer()


def test_sauvegarde_auto_garde_les_14_dernieres(dossier):
    db = Base(chemins.chemin_base())
    creer_achat(db, "Écran")
    db.fermer()
    sauvegardes = dossier / "sauvegardes"
    for i in range(20):
        (sauvegardes / f"inventaire_2024-01-{i + 1:02d}_080000.db").write_bytes(b"x")
    cible = sauvegarde_auto(chemins.chemin_base(), sauvegardes, garder=14)
    restantes = sorted(p.name for p in sauvegardes.glob("inventaire_*.db"))
    assert len(restantes) == 14
    assert cible.name in restantes and "inventaire_2024-01-01_080000.db" not in restantes
    copie = Base(cible)
    assert copie.valeur("SELECT nom FROM achats") == "Écran"
    copie.fermer()


def test_magasin_complete_sans_ecraser(db):
    ident = db.completer_magasin("LDLC", telephone="04 27 46 60 00", site="")
    db.completer_magasin("ldlc", telephone="01 00 00 00 00", email="contact@ldlc.com")
    magasin = db.lire("magasins", ident)
    assert db.valeur("SELECT COUNT(*) FROM magasins") == 1
    assert magasin["telephone"] == "04 27 46 60 00"      # déjà rempli : conservé
    assert magasin["email"] == "contact@ldlc.com"        # vide : complété


# --- Achats -------------------------------------------------------------------------------

def test_recherche_et_filtres(db):
    info = db.id_categorie("Informatique")
    outils = db.id_categorie("Outils")
    ldlc = db.id_magasin("LDLC")
    creer_achat(db, "Écran Dell 27 pouces", 250, "2024-03-12", categorie_id=info, magasin_id=ldlc, marque="Dell")
    creer_achat(db, "Perceuse Bosch", 90, "2023-06-01", categorie_id=outils, occasion=True, etat="stocké")
    creer_achat(db, "Clavier mécanique", 80, "2024-05-20", categorie_id=info)

    assert [a["nom"] for a in achats.lister(db)] == ["Clavier mécanique", "Écran Dell 27 pouces", "Perceuse Bosch"]
    assert [a["nom"] for a in achats.lister(db, "ecran dell")] == ["Écran Dell 27 pouces"]   # sans accent
    assert [a["nom"] for a in achats.lister(db, "MECANIQUE")] == ["Clavier mécanique"]
    assert len(achats.lister(db, categorie_id=info)) == 2
    assert [a["nom"] for a in achats.lister(db, magasin_id=ldlc)] == ["Écran Dell 27 pouces"]
    assert len(achats.lister(db, annee=2024)) == 2
    assert [a["nom"] for a in achats.lister(db, etat="stocké")] == ["Perceuse Bosch"]
    assert [a["nom"] for a in achats.lister(db, occasion=True)] == ["Perceuse Bosch"]
    assert len(achats.lister(db, occasion=False)) == 2
    assert achats.lister(db, "ldlc ecran")[0]["magasin"] == "LDLC"
    assert achats.annees(db) == [2024, 2023]


def test_dupliquer_et_supprimer(db, dossier, tmp_path):
    ident = creer_achat(db, "Écran", 250, numero_serie="SN123", etat="vendu")
    photo = tmp_path / "photo.jpg"
    photo.write_bytes(b"image")
    achats.ajouter_photo(db, ident, photo)
    fichier = chemins.absolu(achats.photos(db, ident)[0]["fichier"])
    assert fichier.is_file()

    copie = db.lire("achats", achats.dupliquer(db, ident))
    assert copie["nom"] == "Écran (copie)" and copie["prix_ttc"] == 250
    assert copie["numero_serie"] is None and copie["etat"] == "en service"

    achats.supprimer(db, ident)
    assert db.lire("achats", ident) is None
    assert not fichier.exists()
    assert db.valeur("SELECT COUNT(*) FROM photos") == 0


def test_valeur_estimee_et_correction_manuelle(db):
    info = db.id_categorie("Informatique")
    ident = creer_achat(db, "PC", 1000, "2024-03-12", categorie_id=info)
    jour = date(2026, 3, 12)
    assert abs(achats.valeur_estimee(db, achats.lire(db, ident), jour) - 506.25) < 0.5
    achats.enregistrer(db, {"valeur_manuelle": 600.0}, ident)
    assert achats.valeur_estimee(db, achats.lire(db, ident), jour) == 600.0


def test_vente(db):
    ident = creer_achat(db, "Téléphone", 500)
    assert achats.marquer_vendu(db, ident, 320, "2025-01-10", "Leboncoin", 12.5) == -192.5
    achat = db.lire("achats", ident)
    assert achat["etat"] == "vendu" and achat["vente_plateforme"] == "Leboncoin"
    assert achats.possedes(db) == []
    achats.annuler_vente(db, ident)
    assert db.lire("achats", ident)["etat"] == "en service"


# --- Statistiques -------------------------------------------------------------------------

def _jeu_de_donnees(db):
    info, outils = db.id_categorie("Informatique"), db.id_categorie("Outils")
    ldlc, leroy = db.id_magasin("LDLC"), db.id_magasin("Leroy Merlin")
    creer_achat(db, "Écran", 250, "2024-03-12", categorie_id=info, magasin_id=ldlc)
    creer_achat(db, "Souris", 50, "2024-03-28", categorie_id=info, magasin_id=ldlc)
    creer_achat(db, "Perceuse", 100, "2024-03-31", categorie_id=outils, magasin_id=leroy)
    creer_achat(db, "Clavier", 80, "2024-02-10", categorie_id=info, magasin_id=ldlc)
    creer_achat(db, "Scie", 60, "2023-03-05", categorie_id=outils, magasin_id=leroy)
    creer_achat(db, "Cadeau sans prix", None, "2024-03-15")
    creer_achat(db, "Sans date", 999, None)
    return info, outils


def test_totaux_par_mois_et_par_annee(db):
    _jeu_de_donnees(db)
    assert stats.total_mois(db, 2024, 3) == 400
    assert stats.total_mois(db, 2024, 2) == 80
    assert stats.total_mois(db, 2024, 4) == 0          # le 31 mars ne déborde pas sur avril
    assert stats.total_annee(db, 2024) == 480
    assert stats.total_annee(db, 2023) == 60
    mois = stats.par_mois(db, 2024)
    assert len(mois) == 12 and mois[1] == 80 and mois[2] == 400 and sum(mois) == 480
    assert stats.par_annee(db) == [(2024, 480.0, 5), (2023, 60.0, 1)]


def test_par_categorie_et_par_magasin(db):
    _jeu_de_donnees(db)
    debut, fin = stats.bornes_mois(2024, 3)
    assert stats.par_categorie(db, debut, fin) == [("Informatique", 300.0), ("Outils", 100.0)]
    assert stats.par_magasin(db, debut, fin) == [("LDLC", 300.0), ("Leroy Merlin", 100.0)]
    assert stats.bornes_mois(2024, 12) == ("2024-12-01", "2025-01-01")


def test_comparaisons(db):
    _jeu_de_donnees(db)
    assert stats.mois_precedent(2024, 1) == (2023, 12)
    assert stats.mois_precedent(2024, 3) == (2024, 2)
    assert stats.evolution(400, 80) == 400.0          # mars contre février : +400 %
    assert stats.evolution(60, 400) == -85.0
    assert stats.evolution(100, 0) is None            # pas de comparaison possible
    # Du 1er janvier au 20 mars : 2024 contre 2023.
    assert stats.total_annee_a_date(db, date(2024, 3, 20)) == 330
    assert stats.total_annee_a_date(db, date(2024, 3, 20), 2023) == 60
    assert stats.total_annee_a_date(db, date(2024, 3, 12)) == 330   # le jour même est compté


def test_un_achat_rembourse_ne_compte_plus(db):
    _jeu_de_donnees(db)
    ident = db.valeur("SELECT id FROM achats WHERE nom = 'Écran'")
    retours.definir_statut(db, ident, "renvoye", date_envoi="2024-03-20")
    assert stats.total_mois(db, 2024, 3) == 400                    # pas encore remboursé
    retours.definir_statut(db, ident, "rembourse", montant=250.0, date_remboursement="2024-04-02")
    assert stats.total_mois(db, 2024, 3) == 150
    retours.definir_statut(db, ident, "rembourse", montant=200.0)  # remboursement partiel
    assert stats.total_mois(db, 2024, 3) == 200


def test_plus_chers_et_valeur_totale(db):
    _jeu_de_donnees(db)
    assert [a["nom"] for a in stats.plus_chers(db, 3)] == ["Sans date", "Écran", "Perceuse"]
    assert [a["nom"] for a in stats.plus_chers(db, 2, annee=2024)] == ["Écran", "Perceuse"]
    valeur = stats.valeur_totale(db, date(2024, 4, 1))
    assert valeur["nombre"] == 7 and valeur["prix_achat"] == 1539
    assert 0 < valeur["valeur"] < valeur["prix_achat"]


def test_budgets_et_alertes_a_80_et_100_pour_cent(db):
    info, outils = _jeu_de_donnees(db)
    assert stats.budgets(db, 2024, 3) == []                        # aucun budget défini
    db.definir_param("budget_mensuel", "500")
    db.modifier("categories", info, {"budget": 300})
    db.modifier("categories", outils, {"budget": 400})
    etat = {b["nom"]: b for b in stats.budgets(db, 2024, 3)}
    assert etat["Budget global"]["pct"] == 80.0 and etat["Budget global"]["niveau"] == "alerte"
    assert etat["Informatique"]["niveau"] == "depasse" and etat["Informatique"]["pct"] == 100.0
    assert etat["Outils"]["niveau"] == "ok" and etat["Outils"]["depense"] == 100

    jour = date(2024, 3, 31)
    premieres = [a.cle for a in alertes.nouvelles(db, jour) if a.cle.startswith("budget")]
    assert premieres == ["budget:global:2024-03:80", f"budget:cat{info}:2024-03:100"]
    assert [a for a in alertes.nouvelles(db, jour) if a.cle.startswith("budget")] == []   # jamais répétées
    creer_achat(db, "Imprévu", 150, "2024-03-31")
    suivantes = [a.cle for a in alertes.nouvelles(db, jour) if a.cle.startswith("budget")]
    assert suivantes == ["budget:global:2024-03:100"]
