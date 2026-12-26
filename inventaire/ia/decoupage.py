"""Correction par l'IA locale d'une facture dont les lignes ne font pas le total.

Quand les règles ne retrouvent pas « articles + port − remise = total », l'IA relit le texte de CE document
(relecture habituelle : chaque valeur doit se retrouver dans le texte, 2 corrections au plus). Sa proposition
n'est retenue que si le code vérifie que tout est vert ET que le total tombe juste ; sinon rien n'est changé
et la facture reste « À VÉRIFIER ». L'IA propose, le code vérifie : rien de faux n'est écrit.
"""

from __future__ import annotations

import copy
from datetime import date

from ..factures.decoupage import TOLERANCE, Article, Document
from ..outils import euro
from . import factures
from .verification import ROUGE, VERT
from ..langues import tr


def corriger(client, doc: Document, corrections: int = 2, aujourd_hui: date | None = None) -> tuple[Document | None, str]:
    """(document corrigé ou None, explication). Le document d'origine n'est jamais modifié."""
    resultat = factures.relire_texte(client, doc.texte, aujourd_hui, corrections,
                                     doutes=[tr("articles (la somme des lignes ne fait pas le total)")])
    lignes = [l for l in resultat.lignes if l["nom"].valeur and l["montant"].valeur is not None]
    if not lignes:
        return None, tr("l'IA n'a trouvé aucun article sûr")
    douteuses = [l["nom"].valeur for l in lignes if l["nom"].statut != VERT or l["montant"].statut != VERT]
    if douteuses:
        return None, tr("l'IA hésite encore sur : {0}", ', '.join(str(d)[:40] for d in douteuses))

    def montant(cle: str, defaut):
        p = resultat.propositions.get(cle)
        return p.valeur if p is not None and p.utilisable and p.statut != ROUGE else defaut

    corrige = copy.deepcopy(doc)
    corrige.origine = "IA"
    corrige.articles = []
    for l in lignes:
        quantite = int(l["quantite"].valeur or 1)
        modele = doc.articles[0] if doc.articles else Article("")
        corrige.articles.append(Article(str(l["nom"].valeur), quantite, round(float(l["montant"].valeur), 2),
                                        modele.date_achat, modele.date_reception, modele.reception_a_confirmer))
    corrige.port = montant("frais_port", doc.port)
    corrige.remise = abs(montant("remise", doc.remise) or 0) or None
    total = montant("total", None)
    if doc.total is None and total is not None:
        corrige.extraction.total = total
    elif total is not None and abs(total - doc.total) > TOLERANCE:
        return None, tr("l'IA lit un total de {0} au lieu de {1} : à vérifier", euro(total), euro(doc.total))
    if not corrige.coherent:
        return None, tr("même après correction par l'IA, ") + corrige.explication_total()
    return corrige, tr("corrigé par l'IA locale ({0})", resultat.message.rstrip('.'))
