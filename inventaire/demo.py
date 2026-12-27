"""Données d'exemple pour essayer l'appli sans toucher aux vraies données.

Utilisé seulement avec l'option --demo, et seulement dans un dossier de test
(variable d'environnement INVENTAIRE_DOSSIER) dont la base est encore vide.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

from . import achats, colis, langues, retours, sav
from .base import Base
from .regles import ajouter_mois

ANGLAIS = {
    "Écran Dell 27 pouces S2721DS": "Dell 27-inch monitor S2721DS",
    "Câble HDMI 2.1 2 m": "HDMI 2.1 cable, 2 m",
    "Casque Sony WH-1000XM5": "Sony WH-1000XM5 headphones",
    "Souris Logitech MX Master 3S": "Logitech MX Master 3S mouse",
    "Clavier mécanique Keychron K8": "Keychron K8 mechanical keyboard",
    "Perceuse-visseuse Bosch GSR 18V": "Bosch GSR 18V drill driver",
    "Lave-linge Bosch WGG244Z0FR": "Bosch WGG244Z0FR washing machine",
    "PC portable Lenovo ThinkPad T14": "Lenovo ThinkPad T14 laptop",
    "iPhone 13 reconditionné": "Refurbished iPhone 13",
    "Vélo de route Triban RC520": "Triban RC520 road bike",
    "Bureau assis-debout": "Standing desk",
    "Routeur Wi-Fi 6 TP-Link AX55": "TP-Link AX55 Wi-Fi 6 router",
    "Carte graphique RTX 4060": "RTX 4060 graphics card",
    "Caméra Tapo C210": "Tapo C210 camera",
    "Téléviseur Samsung 43 pouces": "Samsung 43-inch TV",
    "Disque SSD 1 To": "1 TB SSD",
    "Enceinte Bluetooth": "Bluetooth speaker",
    "Chaussures de running": "Running shoes",
    "Poêle en inox": "Stainless steel pan",
    "Veste imperméable": "Rain jacket",
    "Manette Xbox": "Xbox controller",
    "Aspirateur balai": "Cordless vacuum cleaner",
    "Multiprise parafoudre": "Surge protector",
}


def remplir(db: Base, aujourd_hui: date | None = None) -> None:
    if db.valeur("SELECT COUNT(*) FROM achats", defaut=0):
        return
    jour = aujourd_hui or date.today()

    def il_y_a(jours: int = 0, mois: int = 0) -> str:
        return (ajouter_mois(jour, -mois) - timedelta(days=jours)).isoformat()

    cat = {c["nom"]: c["id"] for c in db.categories()}
    ldlc = db.completer_magasin("LDLC", adresse="2 rue des Érables, 69578 Limonest", telephone="04 27 46 60 00",
                                site="www.ldlc.com")
    amazon = db.completer_magasin("Amazon", site="www.amazon.fr")
    leroy = db.completer_magasin("Leroy Merlin", site="www.leroymerlin.fr")
    darty = db.completer_magasin("Darty", telephone="0 978 970 970", email="contact@darty.com", site="www.darty.com")
    decathlon = db.completer_magasin("Decathlon", site="www.decathlon.fr")

    def achat(nom, prix, quand, categorie, magasin, **champs) -> int:
        return achats.enregistrer(db, {"nom": nom, "prix_ttc": prix, "date_achat": quand,
                                       "categorie_id": cat[categorie], "magasin_id": magasin, **champs})

    ecran = achat("Écran Dell 27 pouces S2721DS", 249.95, il_y_a(6), "Informatique", ldlc, en_ligne=True,
                  date_reception=il_y_a(3), marque="Dell", modele="S2721DS", numero_serie="CN-0V4G7X-FCC00",
                  numero_commande="20261110-778899", moyen_paiement="Carte bancaire", lieu_stockage="Bureau")
    achat("Câble HDMI 2.1 2 m", 19.98, il_y_a(6), "Câbles et accessoires", ldlc, en_ligne=True,
          date_reception=il_y_a(3))
    casque = achat("Casque Sony WH-1000XM5", 329.99, il_y_a(12), "Audio / voiture", amazon, en_ligne=True,
                   date_reception=il_y_a(10), marque="Sony")
    retours.definir_statut(db, casque, "a_renvoyer")
    achat("Souris Logitech MX Master 3S", 89.99, il_y_a(20), "Informatique", amazon, en_ligne=True,
          date_reception=il_y_a(18))
    achat("Clavier mécanique Keychron K8", 109.0, il_y_a(2), "Informatique", amazon, en_ligne=True)
    achat("Perceuse-visseuse Bosch GSR 18V", 139.0, il_y_a(mois=1, jours=4), "Outils", leroy, marque="Bosch",
          lieu_stockage="Garage", etat="prêté", pret_a="Paul", pret_retour=(jour + timedelta(days=5)).isoformat(),
          etat_physique="très bon")
    lave_linge = achat("Lave-linge Bosch WGG244Z0FR", 599.0, il_y_a(mois=22, jours=10), "Électroménager", darty,
                       date_reception=il_y_a(mois=22, jours=5), marque="Bosch", modele="WGG244Z0FR",
                       numero_serie="FD9912-440812", garantie_commerciale_mois=24)
    achat("PC portable Lenovo ThinkPad T14", 1149.0, il_y_a(mois=14), "Informatique", ldlc, en_ligne=True,
          date_reception=il_y_a(mois=14), marque="Lenovo", numero_serie="PF-3KX91Z")
    achat("iPhone 13 reconditionné", 479.0, il_y_a(mois=11, jours=20), "Téléphonie", amazon, en_ligne=True,
          date_reception=il_y_a(mois=11, jours=17), occasion=True)
    achat("Vélo de route Triban RC520", 899.0, il_y_a(mois=8), "Vélo et transport", decathlon,
          lieu_stockage="Cave", etat="stocké")
    achat("Bureau assis-debout", 329.0, il_y_a(mois=5), "Mobilier", amazon, en_ligne=True,
          date_reception=il_y_a(mois=5))
    achat("Routeur Wi-Fi 6 TP-Link AX55", 79.9, il_y_a(mois=3), "Réseau", ldlc, en_ligne=True,
          date_reception=il_y_a(mois=3))
    achat("Carte graphique RTX 4060", 329.0, il_y_a(mois=2, jours=8), "Composants PC", ldlc, en_ligne=True,
          date_reception=il_y_a(mois=2, jours=5))
    achat("Caméra Tapo C210", 29.9, il_y_a(mois=1, jours=20), "Caméras et domotique", amazon, en_ligne=True,
          date_reception=il_y_a(mois=1, jours=18))
    tele = achat("Téléviseur Samsung 43 pouces", 449.0, il_y_a(mois=30), "Audio / voiture", darty)
    achats.marquer_vendu(db, tele, 220.0, il_y_a(mois=1), "Leboncoin", 0)
    for decalage, (nom, prix, categorie) in enumerate([
            ("Disque SSD 1 To", 74.9, "Composants PC"), ("Enceinte Bluetooth", 59.0, "Audio / voiture"),
            ("Chaussures de running", 85.0, "Sport"), ("Poêle en inox", 39.9, "Cuisine"),
            ("Veste imperméable", 120.0, "Vêtements"), ("Manette Xbox", 54.99, "Jeux vidéo"),
            ("Aspirateur balai", 189.0, "Électroménager"), ("Multiprise parafoudre", 24.9, "Câbles et accessoires")]):
        achat(nom, prix, il_y_a(mois=4 + decalage, jours=3 * decalage), categorie, amazon if decalage % 2 else darty)

    facture = db.inserer("factures", {
        "magasin_id": ldlc, "date_facture": il_y_a(6), "numero_facture": "FA2026111234",
        "numero_commande": "20261110-778899", "total_ttc": 275.92, "tva": 45.99,
        "moyen_paiement": "Carte bancaire", "texte": "(facture d'exemple)"})
    db.executer("INSERT INTO achat_factures (achat_id, facture_id) VALUES (?, ?)", (ecran, facture))

    en_route = colis.ajouter(db, "6A12345678901", "Clavier Keychron")
    db.modifier("colis", en_route, {"statut": "in_transit", "statut_texte": "Colis en cours d'acheminement",
                                    "statut_date": datetime.now().strftime("%Y-%m-%dT08:30:00"),
                                    "transporteur": "Colissimo",
                                    "livraison_prevue": (jour + timedelta(days=2)).isoformat()})
    livre = colis.ajouter(db, "1Z999AA10123456784", "Écran Dell", ecran)
    db.modifier("colis", livre, {"statut": "delivered", "statut_texte": "Livré", "termine": 1,
                                 "statut_date": il_y_a(3) + "T11:20:00", "transporteur": "UPS"})
    colis.compter_colis(db)
    colis.compter_colis(db)

    dossier = sav.creer(db, lave_linge, il_y_a(9), "Ne vidange plus, code erreur E18")
    sav.modifier(db, dossier, {"statut": "envoyé", "date_envoi": il_y_a(5), "numero_dossier": "SAV-778412"})

    db.inserer("souhaits", {"nom": "Station d'accueil USB-C", "lien": "https://www.amazon.fr/dp/B0EXEMPLE",
                            "prix_actuel": 129.0, "prix_cible": 99.0, "priorite": 1, "categorie_id": cat["Informatique"]})
    db.inserer("souhaits", {"nom": "Ponceuse excentrique", "prix_actuel": 79.0, "prix_cible": 80.0, "priorite": 2,
                            "categorie_id": cat["Outils"]})
    db.inserer("souhaits", {"nom": "Lampe de bureau", "prix_actuel": 45.0, "priorite": 3,
                            "categorie_id": cat["Mobilier"]})

    db.inserer("abonnements", {"nom": "Vidéo à la demande", "montant": 13.49, "frequence": "mensuel",
                               "prochaine_date": (jour + timedelta(days=6)).isoformat()})
    db.inserer("abonnements", {"nom": "Forfait mobile", "montant": 9.99, "frequence": "mensuel",
                               "prochaine_date": (jour + timedelta(days=12)).isoformat()})
    db.inserer("abonnements", {"nom": "Assurance vélo", "montant": 96.0, "frequence": "annuel",
                               "prochaine_date": ajouter_mois(jour, 4).isoformat()})

    db.inserer("rappels", {"titre": "Renvoyer le casque Sony", "date": jour.isoformat(), "heure": "18:00",
                           "repetition": "aucune", "lie_type": "achat", "lie_id": casque})
    db.inserer("rappels", {"titre": "Nettoyer le filtre du lave-linge", "date": (jour + timedelta(days=9)).isoformat(),
                           "heure": "10:00", "repetition": "mois"})

    db.definir_param("budget_mensuel", "800")
    db.modifier("categories", cat["Informatique"], {"budget": 400})
    db.modifier("categories", cat["Audio / voiture"], {"budget": 300})

    if langues.langue != "fr":
        for francais, nom in ANGLAIS.items():
            db.executer("UPDATE achats SET nom = ? WHERE nom = ?", (nom, francais))
        for francais, lieu in (("Bureau", "Office"), ("Cave", "Cellar")):
            db.executer("UPDATE achats SET lieu_stockage = ? WHERE lieu_stockage = ?", (lieu, francais))
        db.executer("UPDATE sav_dossiers SET description = 'No longer drains, error code E18'")
        db.executer("UPDATE factures SET texte = '(sample invoice)'")
