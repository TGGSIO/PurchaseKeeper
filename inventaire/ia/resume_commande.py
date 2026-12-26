"""Lecture des captures d'un résumé de commande (AliExpress…) par l'IA locale (gemma3 lit les images).

L'IA PROPOSE, le code VÉRIFIE (comme pour les factures) :
- chaque nombre, le numéro de commande, la date et le vendeur doivent se retrouver dans le texte reconnu sur les
  captures (OCR) ; sinon le champ est refusé ;
- articles + port − rabais = total payé ; sous-total = somme des articles ;
- en cas d'erreur, l'IA est relancée avec la liste des erreurs, 2 fois au plus ; ce qui reste faux est écarté.
Les valeurs retenues complètent la lecture par règles (factures/resume_commande.py) ; elles ne remplacent
jamais une valeur lue par les règles.
"""

from __future__ import annotations

import json
from datetime import date

from ..factures.resume_commande import ArticleResume, Resume, fusionner, marketplace, variantes
from . import controles
from .verification import Erreur, avec_corrections
from ..langues import tr

TACHE = "[tache:resume-commande]"
SYSTEME = (
    "Tu lis des captures d'écran d'une commande passée sur une marketplace (AliExpress, Temu…). Réponds uniquement "
    "en JSON. Recopie les valeurs telles qu'elles sont écrites ; si une valeur n'apparaît pas, mets null. "
    "\"vendeur\" est le nom de la boutique qui vend l'article (jamais « AliExpress » seul). Dates au format "
    "JJ/MM/AAAA. Montants en nombres avec un point décimal (68.39). \"rabais\" est un nombre positif.")
EXEMPLE = {"numero_commande": "3012345678901234", "date_commande": "14/11/2024", "date_livraison": None,
           "vendeur": "nom de la boutique", "articles": [{"nom": "désignation", "quantite": 1, "prix_unitaire": 0.0}],
           "sous_total": 0.0, "rabais": 0.0, "frais_expedition": 0.0, "total": 0.0, "moyen_paiement": "Apple Pay"}
PAIEMENTS = ("Apple Pay", "Google Pay", "PayPal", "Carte bancaire", "Paiement en plusieurs fois", "Carte cadeau",
             "Virement")


def lire(client, images: list[bytes], texte_ocr: str, corrections: int = 2,
         aujourd_hui: date | None = None) -> tuple[Resume | None, list[str]]:
    """(résumé vérifié, erreurs restantes). Le résumé ne contient que les valeurs qui ont passé les contrôles."""
    aujourd_hui = aujourd_hui or date.today()
    messages = [{"role": "system", "content": SYSTEME},
                {"role": "user", "content": f"{TACHE}\nLis la ou les captures jointes (une même commande).\n"
                                            f"Format attendu : {json.dumps(EXEMPLE, ensure_ascii=False)}"}]
    resultat, _, _, erreurs = avec_corrections(
        client, messages, lambda d: analyser(d, texte_ocr, aujourd_hui), corrections, images=images[:3])
    if resultat is None:
        return None, [e.message for e in erreurs]
    refuses = {e.cle for e in erreurs}
    for cle in refuses:                                     # ce qui reste faux après 2 corrections est écarté
        if cle == "articles":
            resultat.articles = []
        elif cle in ("sous_total", "rabais", "port", "total", "numero", "date_commande", "date_livraison",
                     "vendeur", "paiement"):
            setattr(resultat, cle, "" if cle in ("numero", "vendeur", "paiement") else None)
    return resultat, [e.message for e in erreurs]


def analyser(donnees: dict, texte: str, aujourd_hui: date) -> tuple[Resume, list[Erreur]]:
    r, erreurs = Resume(texte=texte), []
    if not isinstance(donnees, dict):
        return r, [Erreur("", tr("la réponse doit être un objet JSON"))]
    present = sum(c.isalnum() for c in texte or "") >= 40      # texte OCR utilisable pour contrôler

    numero = str(donnees.get("numero_commande") or "").strip()
    if numero:
        if present and not controles.identifiant_present(numero, texte):
            erreurs.append(Erreur("numero", tr("le numéro de commande « {0} » n'apparaît pas sur les captures",
                                               numero)))
        r.numero = numero
    r.marketplace = marketplace(texte, r.numero)
    for cle, champ in (("date_commande", "date_commande"), ("date_livraison", "date_livraison")):
        valeur = donnees.get(cle)
        if valeur in (None, ""):
            continue
        problemes = controles.controler_date(valeur, texte if present else None, aujourd_hui)
        if problemes:
            erreurs.append(Erreur(champ, f"{cle.replace('_', ' ')} : {problemes[0]}"))
        setattr(r, champ, controles.lire_date_ia(valeur))
    vendeur = str(donnees.get("vendeur") or "").strip()
    if vendeur:
        if vendeur.lower() in ("aliexpress", "temu", "shein"):
            erreurs.append(Erreur("vendeur", tr("« vendeur » doit être le nom de la boutique, pas la marketplace")))
        elif present and not controles.texte_present(vendeur, texte, seuil=0.8):
            erreurs.append(Erreur("vendeur", tr("le vendeur « {0} » n'apparaît pas sur les captures", vendeur)))
        r.vendeur = vendeur
    for cle, champ in (("sous_total", "sous_total"), ("rabais", "rabais"), ("frais_expedition", "port"),
                       ("total", "total")):
        n = controles.lire_nombre(donnees.get(cle))
        if n is None:
            continue
        n = abs(n)
        if present and n and not _lu(n, texte):
            erreurs.append(Erreur(champ, tr("{0} : {1} n'apparaît pas sur les captures", cle.replace('_', ' '),
                                            controles.euro(n))))
        setattr(r, champ, round(n, 2))
    paiement = str(donnees.get("moyen_paiement") or "").strip()
    r.paiement = next((p for p in PAIEMENTS if p.lower() == paiement.lower()), "Carte bancaire" if paiement else "")
    for article in donnees.get("articles") or []:
        if not isinstance(article, dict) or not str(article.get("nom") or "").strip():
            continue
        quantite = controles.lire_nombre(article.get("quantite")) or 1
        unitaire = controles.lire_nombre(article.get("prix_unitaire"))
        nom = str(article["nom"]).strip()
        if present and not controles.texte_present(nom, texte, seuil=0.6):
            erreurs.append(Erreur("articles", tr("l'article « {0} » n'apparaît pas sur les captures", nom[:50])))
        if unitaire is not None and present and not _lu(unitaire, texte):
            erreurs.append(Erreur("articles", tr("le prix {0} de « {1} » n'apparaît pas", controles.euro(unitaire),
                                                 nom[:40])))
        r.articles.append(ArticleResume(nom[:300], max(1, int(quantite)), unitaire))
    if r.articles and r.total is not None and all(a.prix is not None for a in r.articles):
        somme = round(sum(a.prix for a in r.articles), 2)
        if r.sous_total is not None and abs(somme - r.sous_total) > 0.05:
            erreurs.append(Erreur("articles", tr("les articles font {0} mais le sous-total est {1}",
                                                 controles.euro(somme), controles.euro(r.sous_total))))
        elif not r.coherent:
            erreurs.append(Erreur("total", tr("articles {0} + port {1} − rabais {2} ne font pas le total "
                                              "payé {3}", controles.euro(somme), controles.euro(r.port or 0),
                                              controles.euro(r.rabais or 0), controles.euro(r.total))))
    return r, erreurs


def _lu(n: float, texte: str) -> bool:
    """Le nombre est sur les captures, tel quel ou avec un chiffre que l'OCR confond souvent (l'IA lit l'image
    « 2,71 € » là où l'OCR a lu « 2,11 € ») : la valeur de l'IA n'est alors qu'une PROPOSITION, à confirmer."""
    return controles.nombre_present(n, texte) or any(controles.nombre_present(v, texte) for v in variantes(n))


def completer(regles: Resume, ia: Resume | None) -> Resume:
    """Les règles d'abord ; l'IA (vérifiée) ne fait que remplir ce qui manque. Si les articles des règles ne
    tombent pas juste et que ceux de l'IA si, on garde ceux de l'IA."""
    if ia is None:
        return regles
    final = fusionner([regles, ia])
    final.texte = regles.texte
    final.articles = list(regles.articles or ia.articles)   # jamais les deux listes mélangées
    if not final.coherent and ia.articles:
        final.articles, avant = list(ia.articles), final.articles
        if not final.coherent:
            final.articles = avant
    return final
