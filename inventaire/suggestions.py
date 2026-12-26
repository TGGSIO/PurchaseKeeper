"""Catégorie proposée d'après le nom d'un article (simple liste de mots-clés)."""

from __future__ import annotations

import re

from .outils import sans_accents

# L'ordre compte : les mots les plus précis d'abord.
_REGLES = [
    ("Jeux vidéo", r"nintendo switch|\bps[45]\b|playstation|xbox|manette|jeu video|\bsteam\b|joy-?con"),
    ("Composants PC", r"carte graphique|carte mere|processeur|ryzen|intel core|\bddr[345]\b|barrette|\bssd\b|nvme|"
                      r"disque dur interne|ventirad|watercooling|\brtx\b|radeon|\bgpu\b|\bcpu\b|boitier pc|"
                      r"alimentation pc|alimentation atx|pate thermique"),
    ("Réseau", r"routeur|\bswitch\b|wi-?fi|ethernet|rj45|point d'acces|\bcpl\b|modem|\bmesh\b|repeteur"),
    ("Caméras et domotique", r"camera|domotique|zigbee|detecteur|prise connectee|ampoule connectee|sonnette|"
                             r"thermostat|alarme|capteur|interrupteur connecte"),
    ("Téléphonie", r"smartphone|iphone|telephone|galaxy [sa]\d|pixel \d|redmi|coque|verre trempe"),
    ("Informatique", r"ordinateur|pc portable|laptop|macbook|ecran|moniteur|clavier|souris|imprimante|webcam|"
                     r"tablette|ipad|hub usb|\bdock\b|cle usb|disque dur|disque externe|\bnas\b|tapis de souris"),
    ("Audio / voiture", r"casque|enceinte|ecouteurs|autoradio|\bampli\b|haut-parleur|subwoofer|barre de son|"
                        r"\bmicro\b|dashcam|airpods|platine"),
    ("Électroménager", r"lave-linge|lave-vaisselle|refrigerateur|\bfrigo\b|\bfour\b|micro-ondes|aspirateur|"
                       r"seche-linge|congelateur|cafetiere|bouilloire|grille-pain|robot|friteuse|climatiseur"),
    ("Outils", r"perceuse|visseuse|tournevis|\bscie\b|ponceuse|meuleuse|marteau|\bpince\b|\bforets?\b|"
               r"outil|cle a molette|niveau laser|fer a souder|multimetre"),
    ("Vélo et transport", r"\bvelo\b|trottinette|antivol|chambre a air|\bpneu\b|\bselle\b|derailleur"),
    ("Sport", r"haltere|tapis de course|raquette|ballon|running|\byoga\b|fitness|musculation|randonnee"),
    ("Vêtements", r"t-shirt|pantalon|\bjean\b|veste|\bpull\b|chaussure|basket|manteau|chemise|\brobe\b|"
                  r"\bshort\b|chaussette|sweat|blouson"),
    ("Mobilier", r"bureau|chaise|fauteuil|etagere|armoire|canape|\blit\b|matelas|\btable\b|commode|meuble"),
    ("Cuisine", r"poele|casserole|couteau|assiette|\bverres?\b|ustensile|cocotte|\bplat\b|saladier"),
    ("Câbles et accessoires", r"cable|adaptateur|chargeur|rallonge|multiprise|\bpiles?\b|batterie externe|"
                              r"support|housse|sacoche"),
]
_COMPILES = [(nom, re.compile(motif)) for nom, motif in _REGLES]


def categorie_probable(nom_article: str) -> str:
    """Nom de la catégorie par défaut la plus probable, ou chaîne vide."""
    texte = sans_accents(nom_article)
    for nom, motif in _COMPILES:
        if motif.search(texte):
            return nom
    return ""
