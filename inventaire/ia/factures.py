"""Lecture de secours des factures par l'IA locale : relecture du texte, lecture de l'image, noms d'articles.

Le résultat est une liste de PROPOSITIONS contrôlées (verification.py) : l'écran de vérification les
montre avec leur couleur, et rien n'est repris dans le formulaire sans un clic sur « Appliquer ».
"""

from __future__ import annotations

import json
import re
from datetime import date

from ..factures.extraction import Extraction, frais_de_port, normaliser
from . import controles
from .client import resserrer
from .verification import (ORANGE, Erreur, Proposition, Resultat, avec_corrections, controler_champ, finaliser,
                           lire_champ)
from ..langues import tr

TACHE_TEXTE = "[tache:facture-texte]"
TACHE_IMAGE = "[tache:facture-image]"
TACHE_NOMS = "[tache:noms-articles]"

# (clé, libellé, sorte de contrôle)
CHAMPS = [
    ("magasin", tr("Magasin"), "texte"),
    ("date", tr("Date"), "date"),
    ("numero_facture", tr("N° de facture"), "facture"),
    ("numero_commande", tr("N° de commande"), "commande"),
    ("numero_suivi", tr("N° de suivi"), "suivi"),
    ("total", tr("Total TTC"), "nombre"),
    ("tva", tr("TVA"), "nombre"),
    ("frais_port", tr("Frais de port"), "nombre"),
    ("remise", tr("Remise"), "nombre"),
]
LIBELLES = {cle: libelle for cle, libelle, _ in CHAMPS}

SYSTEME = (
    "Tu relis des factures et des tickets de caisse français pour en extraire les informations. Règles absolues :\n"
    "- n'invente rien : chaque valeur doit être recopiée du document ; si elle n'y figure pas, mets null ;\n"
    "- pour chaque champ, donne \"valeur\", \"phrase\" (la ligne exacte du document où tu l'as lue, recopiée "
    "telle quelle) et \"sur\" (false si tu hésites) ;\n"
    "- dates au format JJ/MM/AAAA (jour d'abord) ; montants en nombres avec un point décimal (12.50) ;\n"
    "- \"montant\" d'un article = prix total de la ligne (quantité × prix unitaire) ;\n"
    "- réponds uniquement avec un objet JSON, sans texte autour.")

_EXEMPLE = {
    "magasin": {"valeur": "nom du vendeur", "phrase": "ligne du document", "sur": True},
    "date": {"valeur": "JJ/MM/AAAA", "phrase": "...", "sur": True},
    "numero_facture": {"valeur": None, "phrase": "", "sur": True},
    "numero_commande": {"valeur": None, "phrase": "", "sur": True},
    "numero_suivi": {"valeur": None, "phrase": "", "sur": True},
    "total": {"valeur": 0.0, "phrase": "...", "sur": True},
    "tva": {"valeur": None, "phrase": "", "sur": True},
    "frais_port": {"valeur": None, "phrase": "", "sur": True},
    "remise": {"valeur": None, "phrase": "", "sur": True},
    "articles": [{"nom": "désignation", "quantite": 1, "prix_unitaire": 0.0, "montant": 0.0, "phrase": "...",
                  "sur": True}],
}


def champs_incertains(extraction: Extraction) -> list[str]:
    """Champs sur lesquels les règles simples ne sont pas sûres (affichés pour proposer « Relire avec l'IA »)."""
    doutes = []
    if not extraction.magasin or not extraction.magasin_connu:
        doutes.append("magasin")
    if extraction.date is None:
        doutes.append("date")
    if extraction.total is None:
        doutes.append("total")
    if not extraction.lignes:
        doutes.append("articles")
    elif extraction.total is not None:
        somme = round(sum(l.prix or 0 for l in extraction.lignes), 2)
        port = frais_de_port(extraction.texte) or 0
        if abs(somme - extraction.total) > 0.05 and abs(somme + port - extraction.total) > 0.05:
            doutes.append(tr("articles (la somme des lignes ne fait pas le total)"))
    if not extraction.numero_facture and not extraction.numero_commande:
        doutes.append("numéros")
    return doutes


def _demande(tache: str, consigne: str, doutes: list[str]) -> str:
    texte = f"{tache}\n{consigne}\n"
    if doutes:
        texte += f"Les règles automatiques ne sont pas sûres de : {', '.join(doutes)}. Sois particulièrement attentif.\n"
    return texte + "Format de réponse attendu (exemple) :\n" + json.dumps(_EXEMPLE, ensure_ascii=False)


def relire_texte(client, texte: str, aujourd_hui: date | None = None, corrections: int = 2,
                 doutes: list[str] | None = None) -> Resultat:
    """Relecture du texte lu (PDF ou OCR) : chaque valeur doit se retrouver dans ce texte."""
    aujourd_hui = aujourd_hui or date.today()
    source = normaliser(texte)
    envoye, raccourci = resserrer(source)
    consigne = ("Voici le texte d'une facture" + (" (raccourci : seules les lignes utiles sont gardées)" if raccourci
                                                  else "") + " :\n<<<\n" + envoye + "\n>>>")
    messages = [{"role": "system", "content": SYSTEME},
                {"role": "user", "content": _demande(TACHE_TEXTE, consigne, doutes or [])}]
    resultat, essais, compte, erreurs = avec_corrections(
        client, messages, lambda d: analyser(d, source, aujourd_hui), corrections)
    resultat = finaliser(resultat or Resultat(), essais, compte, erreurs)
    resultat.message = _resume(resultat)
    return resultat


def lire_image(client, images: list[bytes], texte_ocr: str = "", aujourd_hui: date | None = None,
               corrections: int = 2) -> Resultat:
    """Lecture de l'image par un modèle capable de vision (ticket froissé, mal cadré...).

    Quand l'OCR a lu quelque chose, chaque valeur doit s'y retrouver ; sinon (ou si elle en est absente)
    elle est marquée « À VÉRIFIER ». Les contrôles de cohérence (totaux, dates) s'appliquent toujours.
    """
    aujourd_hui = aujourd_hui or date.today()
    ocr = normaliser(texte_ocr or "")
    exploitable = sum(c.isalnum() for c in ocr) >= 40
    consigne = ("Lis l'image jointe : c'est une facture ou un ticket de caisse, peut-être froissé ou mal cadré. "
                "Pour \"phrase\", recopie le texte tel qu'il est écrit sur l'image.")
    messages = [{"role": "system", "content": SYSTEME},
                {"role": "user", "content": _demande(TACHE_IMAGE, consigne, [])}]
    resultat, essais, compte, erreurs = avec_corrections(
        client, messages, lambda d: analyser(d, ocr if exploitable else None, aujourd_hui, image=True),
        corrections, images=images)
    resultat = finaliser(resultat or Resultat(), essais, compte, erreurs)
    if not exploitable:
        for p in resultat.toutes():
            if p.statut == "vert":
                p.statut, p.raison = ORANGE, tr("lu sur l'image ; aucun texte OCR pour le contrôler")
    resultat.extra["ocr_exploitable"] = exploitable
    resultat.message = _resume(resultat)
    return resultat


def analyser(donnees: dict, texte: str | None, aujourd_hui: date, image: bool = False) -> tuple[Resultat, list[Erreur]]:
    """Contrôle d'une réponse du modèle. `texte` None : rien pour vérifier la présence des valeurs."""
    resultat, erreurs = Resultat(), []
    for cle, libelle, sorte in CHAMPS:
        valeur, phrase, sur = lire_champ(donnees, cle)
        proposition, problemes = controler_champ(cle, libelle, sorte, valeur, phrase, sur, texte, aujourd_hui,
                                                 exiger_phrase=not image)
        if proposition is None:
            continue
        resultat.propositions[cle] = proposition
        erreurs.extend(_adapter_image(problemes) if image else problemes)

    tva, total = resultat.propositions.get("tva"), resultat.propositions.get("total")
    if tva and total and isinstance(tva.valeur, float) and isinstance(total.valeur, float) \
            and tva.valeur > total.valeur * 0.25:
        erreurs.append(Erreur("tva", tr("la TVA ({0}) dépasse 25 % du total : ce n'est pas plausible",
                                        controles.euro(tva.valeur))))

    articles = donnees.get("articles") if isinstance(donnees, dict) else None
    montants = []
    for numero, article in enumerate(articles if isinstance(articles, list) else [], start=1):
        if not isinstance(article, dict) or not str(article.get("nom") or "").strip():
            continue
        ligne, problemes = _controler_article(numero, article, texte, image)
        resultat.lignes.append(ligne)
        erreurs.extend(problemes)
        if ligne["montant"].valeur is not None:
            montants.append(ligne["montant"].valeur)
    if total and isinstance(total.valeur, float):
        # Frais de port : ceux proposés par le modèle, sinon ceux que les règles lisent dans le texte.
        port = _valeur(resultat, "frais_port")
        if port is None and texte:
            port = frais_de_port(texte)
        for message in controles.controler_total(
                montants, total.valeur, _valeur(resultat, "tva"), port, _valeur(resultat, "remise")):
            erreurs.append(Erreur("total", message))
    return resultat, erreurs


def _valeur(resultat: Resultat, cle: str):
    p = resultat.propositions.get(cle)
    return p.valeur if p else None


def _adapter_image(erreurs: list[Erreur]) -> list[Erreur]:
    """Lecture d'image : une valeur absente du texte OCR n'est pas forcément fausse (l'OCR a pu échouer)."""
    adaptees = []
    for e in erreurs:
        if tr("la phrase citée") in e.message or tr("ne figure pas dans la phrase") in e.message:
            continue
        if tr("n'apparaît pas dans le texte") in e.message:
            adaptees.append(Erreur(e.cle, e.message.replace(
                tr("n'apparaît pas dans le texte"), tr("lu sur l'image mais absent du texte reconnu par l'OCR"))))
        else:
            adaptees.append(e)
    return adaptees


def _controler_article(numero: int, article: dict, texte: str | None, image: bool) -> tuple[dict, list[Erreur]]:
    cle = f"ligne{numero}"
    nom = str(article.get("nom")).strip()
    phrase = str(article.get("phrase") or "")
    erreurs: list[Erreur] = []
    p_nom = Proposition(cle, tr("Article {0}", numero), valeur=nom, source=phrase)
    quantite = controles.lire_nombre(article.get("quantite")) or 1
    if quantite != int(quantite) or not 1 <= quantite <= 999:
        erreurs.append(Erreur(cle, tr("ligne {0} : la quantité « {1} » n'est pas plausible", numero,
                                      article.get('quantite'))))
        quantite = 1
    p_quantite = Proposition(cle, tr("Quantité ligne {0}", numero), valeur=int(quantite))
    montant = controles.lire_nombre(article.get("montant"))
    unitaire = controles.lire_nombre(article.get("prix_unitaire"))
    if montant is None and unitaire is not None:
        montant = round(unitaire * quantite, 2)
    p_montant = Proposition(cle, tr("Montant ligne {0}", numero), valeur=None if montant is None else round(montant, 2))
    if texte is not None:
        if not controles.texte_present(nom, texte, seuil=0.6):
            erreurs.append(Erreur(cle, tr("ligne {0} : l'article « {1} » n'apparaît pas dans le texte", numero, nom), True))
        if montant is not None and not controles.nombre_present(montant, texte):
            erreurs.append(Erreur(cle, tr("ligne {0} : le montant {1} n'apparaît pas dans le texte", numero,
                                          controles.euro(montant)), True))
        if unitaire is not None and quantite > 1 and not controles.nombre_present(unitaire, texte):
            erreurs.append(Erreur(cle, tr("ligne {0} : le prix unitaire {1} n'apparaît pas dans le texte", numero,
                                          controles.euro(unitaire))))
        position = controles.localiser(phrase, texte) if phrase else None
        if phrase and position is None and not image:
            erreurs.append(Erreur(cle, tr("ligne {0} : la phrase citée n'apparaît pas dans le texte", numero)))
        p_nom.position = position or controles.localiser(nom, texte)
    if montant is None:
        erreurs.append(Erreur(cle, tr("ligne {0} : montant manquant pour « {1} »", numero, nom)))
    erreurs.extend(Erreur(cle, m) for m in controles.controler_ligne(numero, quantite, unitaire, montant))
    if article.get("sur") is False:
        erreurs.append(Erreur(cle, tr("ligne {0} : tu as indiqué un doute ; relis cette ligne", numero)))
    if image:
        erreurs = _adapter_image(erreurs)
    return {"nom": p_nom, "quantite": p_quantite, "montant": p_montant}, erreurs


def _resume(resultat: Resultat) -> str:
    toutes = resultat.toutes()
    noms = [p for p in toutes if p.cle in LIBELLES] + [l["nom"] for l in resultat.lignes]
    verts = sum(1 for p in noms if p.statut == "vert")
    a_verifier = sum(1 for p in noms if p.statut == "orange")
    rouges = sum(1 for p in noms if p.statut == "rouge")
    morceaux = [tr("{0} vérifié{1}", verts, 's' if verts > 1 else '')]
    if a_verifier:
        morceaux.append(tr("{0} à vérifier", a_verifier))
    if rouges:
        morceaux.append(tr("{0} non retrouvé{1} (laissé{2} vide{3})", rouges, 's' if rouges > 1 else '',
                           's' if rouges > 1 else '', 's' if rouges > 1 else ''))
    correction = {0: "", 1: tr(", après 1 correction")}.get(resultat.corrections, tr(", après {0} corrections", resultat.corrections))
    return tr("Propositions de l'IA : {0}{1}.", ', '.join(morceaux), correction)


# --- Nettoyage des noms d'articles --------------------------------------------------------

SYSTEME_NOMS = (
    "Tu rends lisibles des noms d'articles abrégés écrits sur des factures (souvent en majuscules). "
    "Sépare marque, modèle, capacité et couleur. N'ajoute AUCUN chiffre qui n'est pas dans le nom d'origine "
    "(256GB devient 256 Go, mais n'invente ni capacité ni numéro de modèle). Si tu n'es pas sûr d'une partie, "
    "laisse-la vide. Réponds uniquement en JSON.")


def nettoyer_noms(client, noms: list[str], corrections: int = 2) -> list[dict]:
    """Version lisible de chaque nom : {"original", "propose", "marque", "modele", "capacite", "couleur",
    "statut", "raison"}. L'original reste toujours proposé : l'utilisateur choisit."""
    resultats = []
    for debut in range(0, len(noms), 12):
        lot = noms[debut:debut + 12]
        liste = "\n".join(f"{n}. {nom}" for n, nom in enumerate(lot, start=1))
        exemple = {"articles": [{"n": 1, "nom": "iPhone 15 Pro 256 Go, titane naturel", "marque": "Apple",
                                 "modele": "iPhone 15 Pro", "capacite": "256 Go", "couleur": "titane naturel"}]}
        messages = [{"role": "system", "content": SYSTEME_NOMS},
                    {"role": "user", "content": f"{TACHE_NOMS}\nNoms à rendre lisibles :\n{liste}\n"
                                                f"Format (exemple pour « APPLE IPHONE 15 PRO 256GB NAT TIT ») :\n"
                                                + json.dumps(exemple, ensure_ascii=False)}]
        meilleur, essais, compte, erreurs = avec_corrections(
            client, messages, lambda d, lot=lot: _analyser_noms(d, lot), corrections)
        restantes = {e.cle: e.message for e in erreurs}
        for n, original in enumerate(lot, start=1):
            propose = (meilleur or {}).get(n) or {}
            cle = f"nom{n}"
            if not propose.get("nom") or cle in restantes:
                resultats.append({"original": original, "propose": "", "marque": "", "modele": "", "capacite": "",
                                  "couleur": "", "statut": "orange" if cle in restantes else "gris",
                                  "raison": restantes.get(cle, tr("pas de proposition"))})
                continue
            supposes = [c for c in ("marque", "couleur") if propose.get(c) and
                        not controles.texte_present(propose[c], original, seuil=1.0)]
            statut = "orange" if supposes or compte.get(cle, 0) >= 2 else "vert"
            raison = (tr("{0} supposé{1} d'après le nom", tr(' et ').join(supposes), 's' if len(supposes) > 1 else '')
                      if supposes else (tr("corrigé 2 fois") if compte.get(cle, 0) >= 2 else tr("aucun chiffre ajouté")))
            resultats.append({"original": original, "propose": propose["nom"], **{
                c: str(propose.get(c) or "") for c in ("marque", "modele", "capacite", "couleur")},
                "statut": statut, "raison": raison})
    return resultats


def _analyser_noms(donnees: dict, lot: list[str]) -> tuple[dict, list[Erreur]]:
    trouves, erreurs = {}, []
    articles = donnees.get("articles") if isinstance(donnees, dict) else None
    for article in articles if isinstance(articles, list) else []:
        if not isinstance(article, dict):
            continue
        try:
            n = int(article.get("n"))
        except (TypeError, ValueError):
            continue
        if not 1 <= n <= len(lot):
            continue
        original = lot[n - 1]
        chiffres_origine = set(re.findall(r"\d+", original))
        ajoutes = set()
        for champ in ("nom", "modele", "capacite"):
            ajoutes |= set(re.findall(r"\d+", str(article.get(champ) or ""))) - chiffres_origine
        if ajoutes:
            erreurs.append(Erreur(f"nom{n}", tr("article {0} (« {1} ») : les chiffres {2} n'existent pas "
                                                "dans le nom d'origine, ne les invente pas", n, original,
                                                ', '.join(sorted(ajoutes)))))
        trouves[n] = article
    return trouves, erreurs
