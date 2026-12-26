"""Lecture automatique des factures : extraction sur de fausses factures, PDF, OCR, enregistrement."""

from datetime import date
from pathlib import Path

import pymupdf
import pytest

import fausses_factures as ff
from inventaire import achats, chemins
from inventaire.factures import enregistrement, lecture
from inventaire.factures.enregistrement import LigneSaisie, Saisie
from inventaire.factures.extraction import extraire, frais_de_port
from inventaire.suggestions import categorie_probable

JOUR = date(2024, 12, 1)


def _articles(extraction):
    return [(l.nom, l.quantite, l.prix) for l in extraction.lignes]


# --- Extraction sur du texte --------------------------------------------------------------

def test_facture_amazon():
    e = extraire(ff.AMAZON, JOUR)
    assert e.magasin == "Amazon" and e.magasin_connu and e.en_ligne
    assert e.numero_facture == "FR4A7B2C9ABUI"
    assert e.numero_commande == "405-1234567-7654321"
    assert e.date == date(2024, 3, 14)
    assert e.total == 109.97 and e.tva == 18.33
    assert _articles(e) == [("Logitech MX Master 3S Souris sans fil", 1, 89.99),
                            ("Anker Câble USB-C 2 m", 2, 19.98)]
    assert e.moyen_paiement == "Carte bancaire"
    assert e.site == "www.amazon.fr"
    assert e.adresse == "67 Boulevard du Général Leclerc, Clichy, 92110, France"   # pas celle du client
    assert e.numero_suivi == ""


def test_facture_ldlc_avec_suivi():
    e = extraire(ff.LDLC, JOUR)
    assert e.magasin == "LDLC" and e.en_ligne
    assert e.numero_facture == "FA2024031234"
    assert e.numero_commande == "20240312-778899"
    assert e.date == date(2024, 3, 12)
    assert e.total == 275.92 and e.tva == 45.99
    assert _articles(e) == [("Écran Dell 27 pouces S2721DS", 1, 249.95), ("Câble HDMI 2.1 2 m", 2, 19.98)]
    assert e.moyen_paiement == "Carte bancaire"
    assert e.numero_suivi == "6A12345678901"
    assert e.telephone == "04 27 46 60 00"
    assert e.adresse == "2 rue des Érables CS21035, 69578 Limonest"
    assert frais_de_port(ff.LDLC) == 5.99


def test_ticket_de_caisse_fnac_facon_ocr():
    e = extraire(ff.FNAC_TICKET, JOUR)
    assert e.magasin == "Fnac" and not e.en_ligne          # ticket de caisse : achat en magasin
    assert e.numero_facture == "004512"
    assert e.date == date(2024, 1, 5)
    assert e.total == 356.96                               # « 356, 96 » recollé
    assert e.tva == 59.49
    assert _articles(e) == [("CASQUE SONY WH-1000XM5", 1, 329.99), ("ADAPTATEUR USB-C JACK", 1, 14.99),
                            ("PILES AA DURACELL", 2, 11.98)]
    assert e.moyen_paiement == "Carte bancaire"
    assert e.adresse == "85 rue de la République, 69002 LYON"
    assert e.telephone == "0825 020 020"


def test_facture_darty_milliers_et_date_en_lettres():
    e = extraire(ff.DARTY, JOUR)
    assert e.magasin == "Darty" and e.en_ligne
    assert e.numero_facture == "7654321098"
    assert e.numero_commande == "D240203-55412"
    assert e.date == date(2024, 2, 3)
    assert e.total == 1388.99 and e.tva == 231.5
    assert _articles(e) == [("Lave-linge Bosch WGG244Z0FR", 1, 1299.0), ("Extension de garantie 3 ans", 1, 89.99)]
    assert e.moyen_paiement == "Paiement en plusieurs fois"
    assert e.email == "contact@darty.com"
    assert e.telephone == "0 978 970 970"
    assert e.adresse == "129 avenue Gallieni, 93140 Bondy"


def test_facture_petit_commercant_inconnu():
    e = extraire(ff.VELO, JOUR)
    assert e.magasin == "SARL Vélo Passion" and not e.magasin_connu
    assert e.numero_facture == "F-2023-0457"
    assert e.date == date(2023, 11, 18)
    assert e.total == 97.8 and e.tva == 16.3
    assert _articles(e) == [("Pneu Schwalbe Marathon 700x35", 2, 69.8), ("Chambre à air 700x35", 2, 13.0),
                            ("Main d'œuvre montage", 1, 15.0)]
    assert e.moyen_paiement == "Espèces" and not e.en_ligne
    assert e.email == "contact@velopassion.fr"             # pas l'adresse Gmail du client
    assert e.site == "www.velopassion.fr"
    assert e.telephone == "02 40 12 34 56"
    assert e.adresse == "14 chemin du Halage, 44000 Nantes"


def test_recu_aliexpress():
    e = extraire(ff.ALIEXPRESS, JOUR)
    assert e.magasin == "AliExpress" and e.en_ligne
    assert e.numero_commande == "8171234567890123"
    assert e.date == date(2024, 7, 22)
    assert e.total == 9.48
    assert _articles(e) == [("Support téléphone voiture magnétique", 1, 7.49)]
    assert e.moyen_paiement == "PayPal"
    assert e.numero_suivi == "LP00123456789012"
    assert frais_de_port(ff.ALIEXPRESS) == 1.99


def test_facture_cdiscount_suivi_dans_une_phrase():
    e = extraire(ff.CDISCOUNT, date(2026, 11, 16))
    assert e.magasin == "Cdiscount" and e.en_ligne
    assert e.numero_facture == "2509ABCD12345" and e.numero_commande == "2510091234ABCDE"
    assert e.date == date(2025, 10, 9)
    assert e.total == 363.98 and e.tva == 60.66
    assert _articles(e) == [("SAMSUNG Galaxy A55 5G 128 Go Bleu", 1, 349.0), ("Coque silicone transparente", 1, 9.99)]
    assert e.moyen_paiement == "Paiement en plusieurs fois"
    assert e.numero_suivi == "XY123456789FR"
    assert e.adresse == "1 rue du Prêche, 33000 Bordeaux"          # pas l'adresse du client (69003 Lyon)
    assert frais_de_port(ff.CDISCOUNT) == 4.99


def test_facture_decathlon_colonne_reference():
    e = extraire(ff.DECATHLON, date(2026, 11, 16))
    assert e.magasin == "Decathlon" and e.en_ligne
    assert e.numero_facture == "F2025-000987" and e.numero_commande == "FR5512345678"
    assert e.date == date(2025, 5, 3)
    assert e.total == 83.99 and e.tva == 14.0
    assert _articles(e) == [("Chaussures de randonnée MH500", 1, 69.99), ("Chaussettes randonnée x2", 2, 14.0)]
    assert e.moyen_paiement == "PayPal"
    assert e.adresse == "4 boulevard de Mons, 59650 Villeneuve d'Ascq"


def test_ticket_leroy_merlin_designation_sur_la_ligne_du_dessus():
    e = extraire(ff.LEROY_MERLIN, date(2026, 11, 16))
    assert e.magasin == "Leroy Merlin" and not e.en_ligne
    assert e.date == date(2025, 9, 12)
    assert e.total == 74.7 and e.tva == 12.45
    assert _articles(e) == [("Vis à bois 4x40 boîte de 200", 1, 8.9), ("Cheville Molly 6 mm", 2, 10.9),
                            ("Peinture blanche satin 10 L", 1, 54.9)]
    assert e.moyen_paiement == "Carte bancaire" and e.telephone == "04 72 00 00 00"


def test_texte_vide_ou_sans_rapport():
    vide = extraire("", JOUR)
    assert vide.magasin == "" and vide.total is None and vide.lignes == [] and vide.date is None
    lettre = extraire("Bonjour,\nVoici la photo de mes vacances.\nÀ bientôt", JOUR)
    assert lettre.total is None and lettre.lignes == [] and lettre.numero_facture == ""


def test_une_date_future_n_est_pas_la_date_de_facture():
    texte = "Boulanger\nFacture n° 123456\nLivraison prévue le 15/01/2031\nCommandé le 02/05/2024\nTotal TTC 10,00"
    assert extraire(texte, JOUR).date == date(2024, 5, 2)


def test_categorie_probable():
    assert categorie_probable("Écran Dell 27 pouces") == "Informatique"
    assert categorie_probable("Carte graphique RTX 4070") == "Composants PC"
    assert categorie_probable("Perceuse Bosch") == "Outils"
    assert categorie_probable("Câble HDMI 2 m") == "Câbles et accessoires"
    assert categorie_probable("Manette Nintendo Switch") == "Jeux vidéo"
    assert categorie_probable("Switch 8 ports") == "Réseau"
    assert categorie_probable("Truc inconnu") == ""


# --- Lecture de fichiers ------------------------------------------------------------------

def creer_pdf(chemin: Path, rangees=ff.PDF_BOULANGER) -> Path:
    """Fabrique un vrai PDF avec un tableau, chaque cellule posée à sa position."""
    document = pymupdf.open()
    page = document.new_page()
    police = {"fontname": "arial", "fontfile": r"C:\Windows\Fonts\arial.ttf"} \
        if Path(r"C:\Windows\Fonts\arial.ttf").is_file() else {"fontname": "helv"}
    y = 60
    for rangee in rangees:
        for x, texte in rangee:
            page.insert_text((x, y), texte, fontsize=10, **police)
        y += 20
    document.save(str(chemin))
    document.close()
    return chemin


def _verifier_boulanger(e):
    assert e.magasin == "Boulanger"
    assert e.numero_facture == "BL-2024-88771"
    assert e.numero_commande == "9900112233"
    assert e.date == date(2024, 6, 21)
    assert e.total == 424.0 and e.tva == 70.67
    assert _articles(e) == [("Aspirateur Dyson V11", 1, 399.0), ("Lot de filtres", 2, 25.0)]
    assert e.moyen_paiement == "Carte bancaire"
    assert e.telephone == "03 20 49 47 47"


def test_pdf_avec_texte_lu_directement(tmp_path):
    pdf = creer_pdf(tmp_path / "boulanger.pdf")
    lu = lecture.lire_fichier(pdf)
    assert lu.methode == "texte" and lu.pages == 1 and lu.avertissement == ""
    # Les cellules d'une même rangée du tableau sont bien sur la même ligne.
    assert any("Aspirateur Dyson V11" in l and "399,00" in l for l in lu.texte.splitlines())
    e = extraire(lu.texte, JOUR)
    _verifier_boulanger(e)
    assert e.adresse == "Avenue de la Motte, 59810 Lesquin"


def _image_de(pdf: Path, cible: Path, dpi: int = 200) -> Path:
    with pymupdf.open(str(pdf)) as document:
        document[0].get_pixmap(dpi=dpi).save(str(cible))
    return cible


def test_ocr_disponible():
    disponible, message = lecture.etat_ocr()
    assert disponible, message
    assert "français" in message


def test_image_lue_par_ocr(tmp_path):
    image = _image_de(creer_pdf(tmp_path / "boulanger.pdf"), tmp_path / "boulanger.png")
    lu = lecture.lire_fichier(image)
    assert lu.methode == "ocr" and lu.avertissement == ""
    _verifier_boulanger(extraire(lu.texte, JOUR))


@pytest.mark.parametrize("angle", [90, 180, 270])
def test_photo_prise_de_travers_remise_a_l_endroit(tmp_path, angle):
    pdf = creer_pdf(tmp_path / "boulanger.pdf")
    photo = tmp_path / f"photo_{angle}.png"
    with pymupdf.open(str(pdf)) as document:
        document[0].get_pixmap(matrix=pymupdf.Matrix(2.5, 2.5).prerotate(angle)).save(str(photo))
    lu = lecture.lire_fichier(photo)
    assert lu.methode == "ocr"
    _verifier_boulanger(extraire(lu.texte, JOUR))


def test_pdf_scanne_lu_par_ocr(tmp_path):
    image = _image_de(creer_pdf(tmp_path / "boulanger.pdf"), tmp_path / "scan.png")
    scan = tmp_path / "scan.pdf"
    document = pymupdf.open()
    page = document.new_page()
    page.insert_image(page.rect, filename=str(image))      # une image dans un PDF : aucun texte à lire
    document.save(str(scan))
    document.close()
    lu = lecture.lire_fichier(scan)
    assert lu.methode == "ocr"
    e = extraire(lu.texte, JOUR)
    assert e.magasin == "Boulanger" and e.total == 424.0 and e.date == date(2024, 6, 21)


def test_fichiers_illisibles(tmp_path):
    texte = tmp_path / "notes.txt"
    texte.write_text("bonjour")
    assert "non pris en charge" in lecture.lire_fichier(texte).avertissement
    faux = tmp_path / "faux.pdf"
    faux.write_bytes(b"ceci n'est pas un pdf")
    lu = lecture.lire_fichier(faux)
    assert lu.methode == "aucune" and lu.texte == "" and lu.avertissement
    assert lecture.apercu_png(faux) is None
    assert lecture.apercu_png(creer_pdf(tmp_path / "ok.pdf"))[:4] == b"\x89PNG"


# --- Enregistrement après vérification ----------------------------------------------------

def _saisie_ldlc(fichier, **changements) -> Saisie:
    e = extraire(ff.LDLC, JOUR)
    saisie = Saisie(
        fichier=fichier, magasin=e.magasin, adresse=e.adresse, telephone=e.telephone, email=e.email, site=e.site,
        date=e.date.isoformat(), numero_facture=e.numero_facture, numero_commande=e.numero_commande,
        total=e.total, tva=e.tva, moyen_paiement=e.moyen_paiement, numero_suivi=e.numero_suivi,
        en_ligne=e.en_ligne, lignes=[LigneSaisie(l.nom, l.quantite, l.prix) for l in e.lignes], texte=e.texte)
    for cle, valeur in changements.items():
        setattr(saisie, cle, valeur)
    return saisie


def test_enregistrer_un_achat_par_ligne(db, tmp_path):
    pdf = creer_pdf(tmp_path / "Facture LDLC mars.pdf")
    resultat = enregistrement.enregistrer(db, _saisie_ldlc(pdf))

    # La facture originale est copiée dans le dossier de l'appli.
    facture = db.lire("factures", resultat.facture_id)
    copie = chemins.absolu(facture["fichier"])
    assert copie.is_file() and copie.read_bytes() == pdf.read_bytes()
    assert facture["fichier"].startswith("factures/2024/") and facture["numero_facture"] == "FA2024031234"

    # Le magasin est créé avec ses coordonnées.
    magasin = db.lire("magasins", resultat.magasin_id)
    assert magasin["nom"] == "LDLC" and magasin["telephone"] == "04 27 46 60 00" and magasin["site"] == "www.ldlc.com"

    # Un achat par ligne, chacun lié à la facture.
    assert len(resultat.achat_ids) == 2
    ecran, cable = (achats.lire(db, i) for i in resultat.achat_ids)
    assert ecran["nom"] == "Écran Dell 27 pouces S2721DS" and ecran["prix_ttc"] == 249.95
    assert cable["nom"] == "2 × Câble HDMI 2.1 2 m" and cable["prix_ttc"] == 19.98
    assert ecran["date_achat"] == "2024-03-12" and ecran["magasin"] == "LDLC" and ecran["en_ligne"] == 1
    assert ecran["numero_commande"] == "20240312-778899" and ecran["moyen_paiement"] == "Carte bancaire"
    assert round(ecran["tva"] + cable["tva"], 2) == 45.99          # TVA répartie selon les prix
    assert [f["id"] for f in achats.factures_liees(db, ecran["id"])] == [resultat.facture_id]

    # Le numéro de suivi crée un colis lié au premier achat.
    colis = db.lire("colis", resultat.colis_id)
    assert colis["numero_suivi"] == "6A12345678901" and colis["achat_id"] == ecran["id"]
    assert colis["transporteur"] == "Colissimo"


def test_enregistrer_un_seul_achat(db, tmp_path):
    pdf = creer_pdf(tmp_path / "facture.pdf")
    saisie = _saisie_ldlc(pdf, un_achat_par_ligne=False, nom_achat="Poste de travail", suivre_colis=False)
    resultat = enregistrement.enregistrer(db, saisie)
    assert len(resultat.achat_ids) == 1 and resultat.colis_id is None
    achat = achats.lire(db, resultat.achat_ids[0])
    assert achat["nom"] == "Poste de travail" and achat["prix_ttc"] == 275.92 and achat["tva"] == 45.99
    assert "Écran Dell 27 pouces S2721DS" in achat["notes"] and "2 × Câble HDMI" in achat["notes"]
    assert db.valeur("SELECT COUNT(*) FROM colis") == 0


def test_doublons_detectes(db, tmp_path):
    pdf = creer_pdf(tmp_path / "facture.pdf")
    assert enregistrement.chercher_doublons(db, "FA2024031234", 275.92, "2024-03-12",
                                            enregistrement.empreinte(pdf)) == []
    enregistrement.enregistrer(db, _saisie_ldlc(pdf))

    meme_fichier = enregistrement.chercher_doublons(db, empreinte_fichier=enregistrement.empreinte(pdf))
    assert len(meme_fichier) == 1 and "déjà été enregistré" in meme_fichier[0] and "LDLC" in meme_fichier[0]
    meme_numero = enregistrement.chercher_doublons(db, numero_facture="fa2024031234")
    assert len(meme_numero) == 1 and "numéro" in meme_numero[0]
    meme_montant = enregistrement.chercher_doublons(db, total=275.92, date_iso="2024-03-12")
    assert len(meme_montant) == 1 and "même montant" in meme_montant[0]
    # Une seule alerte même si les trois critères correspondent à la même facture.
    assert len(enregistrement.chercher_doublons(db, "FA2024031234", 275.92, "2024-03-12",
                                                enregistrement.empreinte(pdf))) == 1
    # Autre montant, autre date, autre numéro : pas de doublon.
    assert enregistrement.chercher_doublons(db, "AUTRE-1", 275.92, "2024-03-13") == []
    assert enregistrement.chercher_doublons(db, "", 100.0, "2024-03-12") == []


def test_supprimer_une_facture_garde_les_achats(db, tmp_path):
    resultat = enregistrement.enregistrer(db, _saisie_ldlc(creer_pdf(tmp_path / "facture.pdf")))
    fichier = chemins.absolu(db.lire("factures", resultat.facture_id)["fichier"])
    assert len(enregistrement.lister(db)) == 1 and enregistrement.lister(db)[0]["nb_achats"] == 2
    enregistrement.supprimer_facture(db, resultat.facture_id)
    assert not fichier.exists() and enregistrement.lister(db) == []
    assert db.valeur("SELECT COUNT(*) FROM achats") == 2
