"""Import CSV, export annuel CSV et Excel, sauvegarde et restauration ZIP."""

import zipfile

import pytest
from conftest import creer_achat

from inventaire import achats, chemins, echanges
from inventaire.base import Base

CSV_FRANCAIS = """Nom;Catégorie;Marque;Date d'achat;Prix TTC;Magasin;En ligne;Neuf ou occasion;État;N° de série;Garantie commerciale;Couleur
Écran Dell 27 pouces;Informatique;Dell;12/03/2024;249,95 €;LDLC;oui;neuf;en service;SN-001;36;noir
Perceuse à percussion;Outils;Bosch;2023-06-01;89.90;Leroy Merlin;non;Occasion;stocké;;;
Vélo de route;Vélo cargo;;05/09/2022;1 250,00;Decathlon;non;neuf;Vendu;;;
;Outils;;01/01/2024;10;;;;;;;
Câble sans date;;;pas une date;abc;;;;;;;
"""


def test_import_csv_francais(db, tmp_path):
    fichier = tmp_path / "achats.csv"
    fichier.write_text(CSV_FRANCAIS, encoding="utf-8-sig")
    rapport = echanges.importer_achats(db, fichier)

    assert rapport.importes == 4 and rapport.ignores == 1
    assert rapport.colonnes_ignorees == ["Couleur"]
    assert any("Ligne 5" in e and "nom manquant" in e for e in rapport.erreurs)
    assert any("Ligne 6" in e and "date illisible" in e for e in rapport.erreurs)
    assert any("Ligne 6" in e and "montant illisible" in e for e in rapport.erreurs)

    ecran = achats.lister(db, "ecran dell")[0]
    assert ecran["prix_ttc"] == 249.95 and ecran["date_achat"] == "2024-03-12"
    assert ecran["categorie"] == "Informatique" and ecran["magasin"] == "LDLC" and ecran["marque"] == "Dell"
    assert ecran["en_ligne"] == 1 and ecran["occasion"] == 0 and ecran["etat"] == "en service"
    assert ecran["numero_serie"] == "SN-001" and ecran["garantie_commerciale_mois"] == 36

    perceuse = achats.lister(db, "perceuse")[0]
    assert perceuse["prix_ttc"] == 89.9 and perceuse["date_achat"] == "2023-06-01"
    assert perceuse["occasion"] == 1 and perceuse["etat"] == "stocké" and perceuse["en_ligne"] == 0

    velo = achats.lister(db, "velo")[0]
    assert velo["prix_ttc"] == 1250.0 and velo["etat"] == "vendu"
    assert velo["categorie"] == "Vélo cargo"                       # catégorie inconnue : créée
    assert db.valeur("SELECT COUNT(*) FROM categories") == 18
    assert db.valeur("SELECT COUNT(*) FROM magasins") == 3

    cable = achats.lister(db, "cable")[0]                          # importé malgré la date et le prix illisibles
    assert cable["date_achat"] is None and cable["prix_ttc"] is None


def test_import_csv_virgules_et_ancien_encodage(db, tmp_path):
    fichier = tmp_path / "export.csv"
    fichier.write_bytes('Désignation,Prix,Date,Vendeur\n"Télé, 55 pouces",599.00,2024-01-15,Darty\n'.encode("cp1252"))
    rapport = echanges.importer_achats(db, fichier)
    assert rapport.importes == 1 and rapport.erreurs == []
    tele = achats.lister(db)[0]
    assert tele["nom"] == "Télé, 55 pouces" and tele["prix_ttc"] == 599.0 and tele["magasin"] == "Darty"


def test_import_csv_sans_colonne_nom(db, tmp_path):
    fichier = tmp_path / "mauvais.csv"
    fichier.write_text("Prix;Date\n10;01/01/2024\n", encoding="utf-8")
    rapport = echanges.importer_achats(db, fichier)
    assert rapport.importes == 0 and "Nom" in rapport.erreurs[0]
    vide = tmp_path / "vide.csv"
    vide.write_text("", encoding="utf-8")
    assert echanges.importer_achats(db, vide).erreurs == ["Le fichier est vide."]


def _annee_2024(db):
    info = db.id_categorie("Informatique")
    creer_achat(db, "Écran", 249.95, "2024-03-12", categorie_id=info, magasin_id=db.id_magasin("LDLC"), tva=41.66)
    creer_achat(db, "Souris", 50.0, "2024-05-02", categorie_id=info, retour_statut="rembourse")
    db.executer("UPDATE achats SET retour_statut = 'rembourse', retour_montant = 50 WHERE nom = 'Souris'")
    creer_achat(db, "Vieux", 10.0, "2023-01-01")


def test_export_csv(db, tmp_path):
    _annee_2024(db)
    cible = tmp_path / "depenses_2024.csv"
    assert echanges.exporter_csv(db, 2024, cible) == 2
    lignes = cible.read_text(encoding="utf-8-sig").splitlines()
    assert lignes[0].startswith("Date d'achat;Nom;Catégorie")
    assert lignes[1].split(";")[:10] == ["12/03/2024", "Écran", "Informatique", "", "", "LDLC",
                                         "249,95", "41,66", "0", "249,95"]
    assert lignes[2].split(";")[6:10] == ["50,00", "", "50,00", "0,00"]     # remboursé : dépense nette nulle
    assert len(lignes) == 3
    # Le fichier exporté se réimporte tel quel.
    entetes, contenu = echanges.lire_csv(cible)
    assert entetes[1] == "Nom" and len(contenu) == 2


def test_export_excel(db, tmp_path):
    from openpyxl import load_workbook
    _annee_2024(db)
    cible = tmp_path / "depenses_2024.xlsx"
    assert echanges.exporter_excel(db, 2024, cible) == 2
    classeur = load_workbook(cible)
    assert classeur.sheetnames == ["Achats 2024", "Par mois", "Par catégorie", "Par magasin"]
    achats_2024 = classeur["Achats 2024"]
    assert achats_2024["B2"].value == "Écran" and achats_2024["G2"].value == 249.95
    assert achats_2024["J3"].value == 0                              # dépense nette de l'achat remboursé
    mois = classeur["Par mois"]
    assert mois["A4"].value == "Mars" and mois["B4"].value == 249.95
    assert mois["A14"].value == "Total" and mois["B14"].value == 249.95
    assert classeur["Par catégorie"]["A2"].value == "Informatique"


def test_sauvegarde_zip_puis_restauration(dossier, tmp_path):
    db = Base(chemins.chemin_base())
    ident = creer_achat(db, "Écran", 250)
    photo = tmp_path / "photo.jpg"
    photo.write_bytes(b"image d'origine")
    achats.ajouter_photo(db, ident, photo)
    (dossier / "factures" / "2024").mkdir()
    (dossier / "factures" / "2024" / "00001_facture.pdf").write_bytes(b"%PDF facture")

    archive = echanges.sauvegarde_zip(tmp_path / "sauvegarde.zip")
    with zipfile.ZipFile(archive) as z:
        noms = set(z.namelist())
    assert "inventaire.db" in noms and "factures/2024/00001_facture.pdf" in noms
    assert any(n.startswith("photos/achat") for n in noms)

    # On abîme tout, puis on restaure.
    creer_achat(db, "Ajouté après la sauvegarde", 10)
    relatif = achats.photos(db, ident)[0]["fichier"]
    chemins.absolu(relatif).write_bytes(b"photo modifiee")
    db.fermer()

    ancien = echanges.restaurer_zip(archive)
    db = Base(chemins.chemin_base())
    assert [a["nom"] for a in achats.lister(db)] == ["Écran"]
    assert chemins.absolu(relatif).read_bytes() == b"image d'origine"
    assert (dossier / "factures" / "2024" / "00001_facture.pdf").read_bytes() == b"%PDF facture"
    # Les données d'avant la restauration ne sont pas perdues.
    assert (ancien / "inventaire.db").is_file() and (ancien / "photos").is_dir()
    db.fermer()


def test_restauration_refuse_une_archive_invalide(dossier, tmp_path):
    Base(chemins.chemin_base()).fermer()
    pas_zip = tmp_path / "faux.zip"
    pas_zip.write_text("pas une archive")
    with pytest.raises(echanges.SauvegardeInvalide):
        echanges.restaurer_zip(pas_zip)
    sans_base = tmp_path / "sans_base.zip"
    with zipfile.ZipFile(sans_base, "w") as z:
        z.writestr("photos/a.jpg", "x")
    with pytest.raises(echanges.SauvegardeInvalide):
        echanges.restaurer_zip(sans_base)
    assert chemins.chemin_base().is_file()       # la base actuelle n'a pas bougé
    piege = tmp_path / "piege.zip"
    with zipfile.ZipFile(piege, "w") as z:
        z.writestr("inventaire.db", "pas une base sqlite")
        z.writestr("../dehors.txt", "x")
    with pytest.raises(echanges.SauvegardeInvalide):
        echanges.restaurer_zip(piege)
    assert not (dossier.parent / "dehors.txt").exists()
