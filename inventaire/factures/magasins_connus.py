"""Grands magasins reconnus sur les factures.

Chaque magasin a des motifs (cherchés dans le texte en minuscules sans accents), son site,
et un indicateur « vente à distance uniquement » qui pré-coche la case « achat en ligne ».
Les noms qui sont aussi des mots courants (But, Action, Orange, Free...) ne sont reconnus
que par leur site ou leur raison sociale, pour éviter les fausses détections.
"""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class MagasinConnu:
    nom: str
    motifs: tuple[str, ...]
    site: str
    en_ligne: bool = False  # vend uniquement à distance


def _m(nom: str, motifs: str | tuple[str, ...], site: str, en_ligne: bool = False) -> MagasinConnu:
    if isinstance(motifs, str):
        motifs = (motifs,)
    return MagasinConnu(nom, motifs, site, en_ligne)


MAGASINS = [
    _m("Amazon", (r"\bamazon\b", r"amazon\.(?:fr|com|de|es|it|co\.uk)", r"amazon eu s\.?a"), "www.amazon.fr", True),
    _m("Fnac", (r"\bfnac\b", r"fnac\.com", r"fnac direct"), "www.fnac.com"),
    _m("Darty", (r"\bdarty\b", r"darty\.com", r"etablissements darty"), "www.darty.com"),
    _m("Boulanger", (r"\bboulanger\b", r"boulanger\.com"), "www.boulanger.com"),
    _m("LDLC", (r"\bldlc\b", r"ldlc\.com", r"groupe ldlc"), "www.ldlc.com", True),
    _m("Cdiscount", (r"\bcdiscount\b", r"cdiscount\.com"), "www.cdiscount.com", True),
    _m("Leroy Merlin", (r"leroy\s?merlin", r"leroymerlin\.fr"), "www.leroymerlin.fr"),
    _m("Decathlon", (r"\bdecathlon\b", r"decathlon\.fr"), "www.decathlon.fr"),
    _m("AliExpress", (r"\baliexpress\b", r"aliexpress\.com", r"alibaba\.com \(europe\)"), "fr.aliexpress.com", True),
    _m("eBay", (r"\bebay\b", r"ebay\.(?:fr|com)"), "www.ebay.fr", True),
    _m("Materiel.net", (r"materiel\.net",), "www.materiel.net", True),
    _m("TopAchat", (r"\btop\s?achat\b", r"topachat\.com"), "www.topachat.com", True),
    _m("Rue du Commerce", (r"rue\s?du\s?commerce", r"rueducommerce\.fr"), "www.rueducommerce.fr", True),
    _m("Grosbill", (r"\bgrosbill\b",), "www.grosbill.com", True),
    _m("Cybertek", (r"\bcybertek\b",), "www.cybertek.fr"),
    _m("Back Market", (r"back\s?market", r"backmarket\.fr", r"jung sas"), "www.backmarket.fr", True),
    _m("Rakuten", (r"\brakuten\b", r"priceminister"), "fr.shopping.rakuten.com", True),
    _m("IKEA", (r"\bikea\b", r"meubles ikea"), "www.ikea.com/fr", False),
    _m("Castorama", (r"\bcastorama\b",), "www.castorama.fr"),
    _m("Brico Dépôt", (r"brico\s?depot",), "www.bricodepot.fr"),
    _m("Bricomarché", (r"\bbricomarche\b",), "www.bricomarche.com"),
    _m("Mr.Bricolage", (r"mr\.?\s?bricolage",), "www.mr-bricolage.fr"),
    _m("ManoMano", (r"\bmanomano\b", r"colibri sas"), "www.manomano.fr", True),
    _m("Conforama", (r"\bconforama\b",), "www.conforama.fr"),
    _m("But", (r"\bbut\.fr\b", r"but international"), "www.but.fr"),
    _m("Electro Dépôt", (r"electro\s?depot",), "www.electrodepot.fr"),
    _m("Ubaldi", (r"\bubaldi\b",), "www.ubaldi.com", True),
    _m("Son-Vidéo.com", (r"son-video\.com", r"son video distribution"), "www.son-video.com"),
    _m("Apple", (r"apple distribution international", r"apple store", r"apple\.com", r"apple retail"),
       "www.apple.com/fr"),
    _m("Samsung", (r"samsung electronics france", r"samsung\.com", r"shop samsung"), "www.samsung.com/fr", True),
    _m("Xiaomi", (r"xiaomi technology", r"mi\.com", r"\bxiaomi store\b"), "www.mi.com/fr", True),
    _m("Dell", (r"dell sas", r"dell\.com", r"dell france"), "www.dell.com/fr-fr", True),
    _m("Microsoft", (r"microsoft ireland", r"microsoft store", r"microsoft\.com"), "www.microsoft.com/fr-fr", True),
    _m("Google Store", (r"google store", r"google commerce", r"store\.google"), "store.google.com", True),
    _m("Steam", (r"\bsteam\b.{0,40}\bvalve\b", r"steampowered\.com", r"valve corp"), "store.steampowered.com", True),
    _m("PlayStation Store", (r"playstation\s?store", r"sony interactive entertainment"), "store.playstation.com", True),
    _m("Nintendo", (r"nintendo eshop", r"nintendo of europe", r"nintendo\.fr"), "www.nintendo.fr", True),
    _m("Micromania", (r"\bmicromania\b",), "www.micromania.fr"),
    _m("Cultura", (r"\bcultura\b", r"cultura\.com"), "www.cultura.com"),
    _m("Zalando", (r"\bzalando\b",), "www.zalando.fr", True),
    _m("Vinted", (r"\bvinted\b",), "www.vinted.fr", True),
    _m("Leboncoin", (r"\bleboncoin\b", r"lbc france"), "www.leboncoin.fr", True),
    _m("Shein", (r"\bshein\b", r"infinite styles"), "fr.shein.com", True),
    _m("Temu", (r"\btemu\b", r"whaleco"), "www.temu.com", True),
    _m("Banggood", (r"\bbanggood\b",), "www.banggood.com", True),
    _m("La Redoute", (r"la\s?redoute", r"laredoute\.fr"), "www.laredoute.fr", True),
    _m("Veepee", (r"\bveepee\b", r"vente-privee"), "www.veepee.fr", True),
    _m("Showroomprivé", (r"showroomprive",), "www.showroomprive.com", True),
    _m("Kiabi", (r"\bkiabi\b",), "www.kiabi.com"),
    _m("H&M", (r"h\s?&\s?m hennes", r"\bhm\.com\b"), "www2.hm.com/fr_fr"),
    _m("Zara", (r"\bzara\b", r"zara\.com"), "www.zara.com/fr"),
    _m("Uniqlo", (r"\buniqlo\b",), "www.uniqlo.com/fr"),
    _m("Nike", (r"nike retail", r"nike\.com", r"nike france"), "www.nike.com/fr"),
    _m("Adidas", (r"adidas france", r"adidas\.fr", r"adidas international"), "www.adidas.fr"),
    _m("Intersport", (r"\bintersport\b",), "www.intersport.fr"),
    _m("Go Sport", (r"go\s?sport",), "www.go-sport.com"),
    _m("Alltricks", (r"\balltricks\b",), "www.alltricks.fr", True),
    _m("Probikeshop", (r"probikeshop",), "www.probikeshop.fr", True),
    _m("Norauto", (r"\bnorauto\b",), "www.norauto.fr"),
    _m("Feu Vert", (r"feu\s?vert",), "www.feuvert.fr"),
    _m("Oscaro", (r"\boscaro\b",), "www.oscaro.com", True),
    _m("Action", (r"action\.com", r"action france"), "www.action.com/fr-fr"),
    _m("Lidl", (r"\blidl\b",), "www.lidl.fr"),
    _m("Auchan", (r"\bauchan\b",), "www.auchan.fr"),
    _m("Carrefour", (r"\bcarrefour\b",), "www.carrefour.fr"),
    _m("E.Leclerc", (r"e\.?\s?leclerc", r"\bleclerc\b"), "www.e.leclerc"),
    _m("Intermarché", (r"\bintermarche\b",), "www.intermarche.com"),
    _m("Picwictoys", (r"picwic",), "www.picwictoys.com"),
    _m("King Jouet", (r"king\s?jouet",), "www.king-jouet.com"),
    _m("Maisons du Monde", (r"maisons du monde",), "www.maisonsdumonde.com"),
    _m("Gifi", (r"\bgifi\b",), "www.gifi.fr"),
    _m("Sosh", (r"\bsosh\b",), "www.sosh.fr", True),
    _m("Orange", (r"orange\.fr", r"\borange sa\b", r"boutique orange"), "www.orange.fr"),
    _m("Free", (r"\bfree\.fr\b", r"free mobile", r"\bfree sas\b", r"\bfreebox\b"), "www.free.fr", True),
    _m("SFR", (r"\bsfr\b",), "www.sfr.fr"),
    _m("Bouygues Telecom", (r"bouygues telecom",), "www.bouyguestelecom.fr"),
]

_COMPILES = [(m, [re.compile(motif) for motif in m.motifs]) for m in MAGASINS]
_PAR_NOM = {m.nom.lower(): m for m in MAGASINS}


def reconnaitre(texte_normalise: str) -> MagasinConnu | None:
    """Magasin le plus probable dans un texte déjà mis en minuscules sans accents.

    Le haut du document compte triple : c'est là que se trouve l'en-tête du vendeur.
    """
    entete = texte_normalise[:700]
    meilleur, meilleur_score, meilleure_position = None, 0, 0
    for magasin, motifs in _COMPILES:
        score, position = 0, len(texte_normalise)
        for motif in motifs:
            trouves = list(motif.finditer(texte_normalise))
            if not trouves:
                continue
            position = min(position, trouves[0].start())
            score += min(len(trouves), 3)
            score += 3 * min(len(motif.findall(entete)), 2)
        if score > meilleur_score or (score == meilleur_score and score and position < meilleure_position):
            meilleur, meilleur_score, meilleure_position = magasin, score, position
    return meilleur


def par_nom(nom: str) -> MagasinConnu | None:
    return _PAR_NOM.get((nom or "").strip().lower())
