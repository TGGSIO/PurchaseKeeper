"""Fausses factures pour les tests (toutes les données sont inventées).

Le texte est écrit comme le rend la lecture d'un PDF : une ligne par rangée du document,
trois espaces entre deux colonnes.
"""

AMAZON = """\
amazon.fr   Facture
Payé   Numéro de la facture FR4A7B2C9ABUI
Vendu par Amazon EU S.à r.l., succursale française   Date de la facture/Date de la livraison 14.03.2024
67 Boulevard du Général Leclerc, Clichy, 92110, France   Numéro de la commande 405-1234567-7654321
TVA FR12487773327   Date de la commande 12.03.2024
Adresse de facturation   Adresse de livraison
Jean Dupont   Jean Dupont
12 rue des Lilas   12 rue des Lilas
69003 Lyon   69003 Lyon
Informations concernant la facture
Description   Qté   Prix unitaire (hors TVA)   % TVA   Prix unitaire (TTC)   Prix total (TTC)
Logitech MX Master 3S Souris sans fil   1   74,99 €   20%   89,99 €   89,99 €
ASIN: B09HM94VDS
Anker Câble USB-C 2 m   2   8,33 €   20%   9,99 €   19,98 €
ASIN: B07DC5PPFV
Frais d'expédition   0,00 €   0,00 €   0,00 €
Total à payer   109,97 €
% TVA   Total (hors TVA)   TVA
20%   91,64 €   18,33 €
Total   91,64 €   18,33 €
Mode de paiement : Visa se terminant par 1234
"""

LDLC = """\
LDLC.com   FACTURE N° FA2024031234
Groupe LDLC SA au capital de 1 137 979,08 €   Date : 12/03/2024
2 rue des Érables CS21035   Commande n° 20240312-778899
69578 Limonest Cedex   Client n° 123456
Tél : 04 27 46 60 00   www.ldlc.com
Jean Dupont
12 rue des Lilas
69003 Lyon
Référence   Désignation   Qté   P.U. TTC   Total TTC
PB00123456   Écran Dell 27 pouces S2721DS   1   249,95   249,95
PB00987654   Câble HDMI 2.1 2 m   2   9,99   19,98
Frais de port Colissimo   5,99
Total HT   229,93
TVA 20 %   45,99
Total TTC   275,92 €
Règlement par carte bancaire
Numéro de suivi Colissimo : 6A12345678901
"""

# Ticket de caisse tel que le rend l'OCR : pas de colonnes, un seul espace entre les mots.
FNAC_TICKET = """\
FNAC LYON BELLECOUR
85 rue de la République
69002 LYON
Tél. 0825 020 020
TICKET DE CAISSE
Le 05/01/2024 à 15:42 Caisse 12
Ticket n° 004512
CASQUE SONY WH-1000XM5 329,99
ADAPTATEUR USB-C JACK 14,99
2 x PILES AA DURACELL 11,98
TOTAL TTC 356, 96
Dont TVA 20,00% 59,49
CB VISA SANS CONTACT 356,96
Merci de votre visite
www.fnac.com
"""

DARTY = """\
DARTY
Etablissements Darty et Fils SAS - 129 avenue Gallieni 93140 Bondy
Service client : 0 978 970 970 - contact@darty.com
FACTURE
Numéro de facture : 7654321098
Date de facture : 3 février 2024
N° de commande : D240203-55412
Livré le 06/02/2024
Désignation   Quantité   Prix TTC
Lave-linge Bosch WGG244Z0FR   1   1 299,00 €
Extension de garantie 3 ans   1   89,99 €
Livraison à domicile   Offerte
Eco-participation   8,00 €
TOTAL TTC   1 388,99 €
dont TVA (20 %)   231,50 €
Paiement en 4 fois par carte bancaire
"""

# Petit commerçant inconnu de la liste des grands magasins.
VELO = """\
SARL Vélo Passion
14 chemin du Halage 44000 Nantes
SIRET 812 345 678 00021
contact@velopassion.fr - www.velopassion.fr
Tél : 02 40 12 34 56
Facture F-2023-0457 du 18/11/2023
Client : Jean Dupont - jean.dupont@gmail.com
Pneu Schwalbe Marathon 700x35   2 x 34,90   69,80
Chambre à air 700x35   2 x 6,50   13,00
Main d'œuvre montage   15,00
Total HT 81,50
TVA 20 % 16,30
Total TTC 97,80
Payé en espèces
"""

ALIEXPRESS = """\
AliExpress
Reçu de commande
Numéro de commande : 8171234567890123
Date de commande : 22 juil. 2024
Vendeur : Shenzhen Tech Store
Article   Quantité   Prix
Support téléphone voiture magnétique   1   7,49 €
Sous-total   7,49 €
Livraison   1,99 €
Total   9,48 €
Payé avec PayPal
Numéro de suivi : LP00123456789012
"""

CDISCOUNT = """\
Cdiscount   FACTURE
1 rue du Prêche 33000 Bordeaux   Facture n° : 2509ABCD12345
SAS au capital de 5 162 154,62 €   Date de facturation : 09/10/2025
N° commande : 2510091234ABCDE
Adresse de livraison :   Adresse de facturation :
M. Jean Dupont   M. Jean Dupont
12 rue des Lilas   12 rue des Lilas
69003 LYON   69003 LYON
Libellé   Qté   PU HT   TVA   Total TTC
SAMSUNG Galaxy A55 5G 128 Go Bleu   1   290,83   20,00 %   349,00
Coque silicone transparente   1   8,33   20,00 %   9,99
Frais de livraison   4,16   20,00 %   4,99
Total HT   303,32
Total TVA   60,66
Total TTC   363,98
Paiement : CB 4x
Votre colis a été remis à Chronopost sous le numéro XY123456789FR
"""

# Colonne « référence » au milieu du tableau, total appelé « Montant total TTC ».
DECATHLON = """\
DECATHLON FRANCE SAS
4 boulevard de Mons 59650 Villeneuve d'Ascq
Facture N° F2025-000987   du 3 mai 2025
Commande N° FR5512345678
Article   Réf.   Quantité   Prix unitaire TTC   Montant TTC
Chaussures de randonnée MH500   8501234   1   69,99 €   69,99 €
Chaussettes randonnée x2   8507777   2   7,00 €   14,00 €
Sous-total   83,99 €
Livraison en point relais   Gratuit
Montant total TTC   83,99 €
Dont TVA   14,00 €
Payé par PayPal
"""

# Ticket où la désignation est sur une ligne et les chiffres sur la suivante.
LEROY_MERLIN = """\
LEROY MERLIN
Magasin de Lyon Saint-Priest
Tél : 04 72 00 00 00
12/09/2025 18:21 Caisse 007 Ticket 4512
Vis à bois 4x40 boîte de 200
3276000123456 1 x 8,90 8,90 €
Cheville Molly 6 mm
3276000654321 2 x 5,45 10,90 €
Peinture blanche satin 10 L 54,90 €
TOTAL A PAYER 74,70 €
dont TVA 20% 12,45 €
CARTE BANCAIRE 74,70 €
Merci de votre visite - www.leroymerlin.fr
"""

# Mise en page du PDF de test : (x, texte) pour chaque rangée, afin de vérifier la reconstitution
# des lignes d'un tableau à partir des positions des mots.
PDF_BOULANGER = [
    [(40, "BOULANGER"), (330, "FACTURE N° BL-2024-88771")],
    [(40, "Avenue de la Motte 59810 Lesquin"), (330, "Date de facture : 21/06/2024")],
    [(40, "Tél : 03 20 49 47 47"), (330, "Commande n° 9900112233")],
    [],
    [(40, "Désignation"), (330, "Qté"), (390, "P.U. TTC"), (480, "Total TTC")],
    [(40, "Aspirateur Dyson V11"), (330, "1"), (390, "399,00"), (480, "399,00")],
    [(40, "Lot de filtres"), (330, "2"), (390, "12,50"), (480, "25,00")],
    [],
    [(390, "Total HT"), (480, "353,33")],
    [(390, "TVA 20 %"), (480, "70,67")],
    [(390, "Total TTC"), (480, "424,00")],
    [],
    [(40, "Paiement par carte bancaire - Livraison Chronopost")],
]


# --- Version 1.7 : plusieurs articles, plusieurs factures dans un même fichier ---------------------------
# Rangées dans l'appli (l'essai du .exe et l'outil qui fabrique les PDF d'exemple s'en servent aussi).
from inventaire.simulateurs.factures_exemples import (  # noqa: E402, F401
    _ENVOI_1, _ENVOI_2, AMAZON_DEUX_ENVOIS, AMAZON_DEUX_SUR_UNE_PAGE, AMAZON_TROIS_ARTICLES, BOULANGER_AVEC_AVOIR,
    CDISCOUNT_PORT_REMISE, LEROY_QUANTITE_TROIS, MATERIEL_DEUX_PAGES)
