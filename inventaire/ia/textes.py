"""Textes rédigés à ma place : message SAV, réclamation ou retour, annonce de revente.

Le modèle n'écrit AUCUN chiffre ni aucune date lui-même : il place des repères ({prix}, {date_achat},
{numero_commande}...) que le CODE remplace par les valeurs de la base. Puis le code vérifie que chaque
nombre et chaque date du texte final vient bien de ces valeurs (ou de ce que j'ai tapé moi-même).
Sinon le texte est redemandé (2 fois au plus), et en dernier recours l'appli propose son propre
modèle de texte. Le texte reste modifiable avant d'être copié.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import date

from .. import achats, regles
from ..outils import date_fr, date_longue, euro, pluriel, sans_accents
from . import controles
from .verification import Erreur, avec_corrections

TACHE = "[tache:redaction]"

RECLAMATIONS = {
    "colis_perdu": "Colis perdu ou jamais reçu",
    "remboursement_retard": "Remboursement en retard",
    "retractation": "Rétractation (renvoyer l'article sous 14 jours)",
}
PLATEFORMES = {"vinted": "Vinted", "leboncoin": "Leboncoin"}
ETATS_ANNONCE = {"comme neuf": "Très bon état, comme neuf", "très bon": "Très bon état", "correct": "Bon état",
                 "": "Bon état"}


@dataclass
class Fait:
    texte: str                       # tel qu'il sera écrit dans le message
    valeur: float | date | None = None


@dataclass
class Sujet:
    """Tout ce que le code sait, et la consigne de rédaction. Préparé dans le fil principal (accès à la base)."""
    sorte: str                       # sav, reclamation, annonce
    consigne: str
    faits: dict[str, Fait]
    sorties: list[str]               # champs attendus : objet + message, ou titre + description
    texte_libre: str = ""            # ce que j'ai tapé moi-même (description de la panne) : ses chiffres sont permis
    secours: dict[str, str] = field(default_factory=dict)   # texte de l'appli si l'IA échoue
    extra: dict = field(default_factory=dict)


@dataclass
class Redaction:
    textes: dict[str, str]
    par_ia: bool
    message: str
    corrections: int = 0
    erreurs: list[str] = field(default_factory=list)


# --- Préparation des faits (fil principal) ------------------------------------------------

def _designation(achat) -> str:
    nom = achat["nom"]
    precision = " ".join(x for x in (achat["marque"], achat["modele"]) if x)
    if precision and sans_accents(precision) not in sans_accents(nom):
        nom += f" ({precision})"
    return nom


def _faits_communs(db, achat) -> dict[str, Fait]:
    faits = {"objet": Fait(_designation(achat))}
    magasin = db.lire("magasins", achat["magasin_id"]) if achat["magasin_id"] else None
    if magasin:
        faits["magasin"] = Fait(magasin["nom"])
    if achat["date_achat"]:
        faits["date_achat"] = Fait(date_fr(achat["date_achat"]), date.fromisoformat(achat["date_achat"][:10]))
    if achat["date_reception"]:
        faits["date_reception"] = Fait(date_fr(achat["date_reception"]), date.fromisoformat(achat["date_reception"][:10]))
    if achat["prix_ttc"] is not None:
        faits["prix"] = Fait(euro(achat["prix_ttc"]), float(achat["prix_ttc"]))
    if achat["numero_commande"]:
        faits["numero_commande"] = Fait(achat["numero_commande"])
    if achat["numero_serie"]:
        faits["numero_serie"] = Fait(achat["numero_serie"])
    factures = achats.factures_liees(db, achat["id"])
    numero = next((f["numero_facture"] for f in factures if f["numero_facture"]), "")
    if numero:
        faits["numero_facture"] = Fait(numero)
    return faits


def sujet_sav(db, achat_id: int, panne: str, aujourd_hui: date | None = None) -> Sujet:
    from ..sav import fiche_panne
    aujourd_hui = aujourd_hui or date.today()
    achat = achats.lire(db, achat_id)
    garantie = achats.garantie(achat, aujourd_hui)
    faits = _faits_communs(db, achat)
    if garantie.fin:
        faits["fin_garantie"] = Fait(date_fr(garantie.fin), garantie.fin)
    if garantie.active:
        faits["garantie_restante"] = Fait(regles.duree_humaine(aujourd_hui, garantie.fin))
        faits["article_garantie"] = Fait("articles L. 217-3 et suivants du Code de la consommation")
    situation = ("L'objet est encore sous garantie : demander la réparation ou le remplacement au titre de la garantie "
                 "légale de conformité." if garantie.active else
                 "La garantie est terminée : demander poliment un devis de réparation.")
    consigne = ("Rédige un message court et poli au service après-vente du magasin pour signaler une panne. "
                f"{situation} Décris la panne d'après ce que j'ai écrit. Termine par « Cordialement, ».")
    secours = fiche_panne(db, achat_id, aujourd_hui)["message"].replace(
        "[décrivez ici la panne et depuis quand elle est apparue]", panne.strip() or "[décrivez ici la panne]")
    objet, _, corps = secours.partition("\n\n")
    return Sujet("sav", consigne, faits, ["objet", "message"], texte_libre=panne,
                 secours={"objet": objet.replace("Objet : ", ""), "message": corps})


def sujet_reclamation(db, achat_id: int, sorte: str, precision: str = "", aujourd_hui: date | None = None) -> Sujet:
    aujourd_hui = aujourd_hui or date.today()
    achat = achats.lire(db, achat_id)
    faits = _faits_communs(db, achat)
    colis = db.un("SELECT * FROM colis WHERE achat_id = ? AND simulation = 0 ORDER BY id DESC", (achat_id,))
    if sorte == "colis_perdu":
        if colis:
            faits["numero_suivi"] = Fait(colis["numero_suivi"])
            if colis["livraison_prevue"]:
                faits["livraison_prevue"] = Fait(date_fr(colis["livraison_prevue"][:10]),
                                                 date.fromisoformat(colis["livraison_prevue"][:10]))
        consigne = ("Rédige une réclamation polie et ferme au magasin : la commande n'a jamais été reçue (colis perdu). "
                    "Demande une enquête auprès du transporteur puis le renvoi de l'article ou le remboursement.")
    elif sorte == "remboursement_retard":
        if achat["retour_date_envoi"]:
            envoi = date.fromisoformat(achat["retour_date_envoi"][:10])
            faits["date_retour"] = Fait(date_fr(envoi), envoi)
            faits["jours_depuis_retour"] = Fait(pluriel((aujourd_hui - envoi).days, "jour"), float((aujourd_hui - envoi).days))
        if achat["retour_suivi"]:
            faits["suivi_retour"] = Fait(achat["retour_suivi"])
        montant = achat["retour_montant"] if achat["retour_montant"] is not None else achat["prix_ttc"]
        if montant is not None:
            faits["montant_attendu"] = Fait(euro(montant), float(montant))
        faits["delai_legal"] = Fait("14 jours", 14.0)
        faits["article_remboursement"] = Fait("article L. 221-24 du Code de la consommation")
        consigne = ("Rédige une relance polie et ferme : l'article a été renvoyé mais le remboursement n'est pas arrivé. "
                    "Rappelle que le remboursement doit intervenir dans le délai légal et demande une date précise.")
    else:
        info = achats.retour(achat, aujourd_hui)
        if info.fin:
            faits["fin_retractation"] = Fait(date_fr(info.fin), info.fin)
        faits["delai_legal"] = Fait("14 jours", 14.0)
        faits["article_retractation"] = Fait("article L. 221-18 du Code de la consommation")
        consigne = ("Rédige une déclaration de rétractation polie : j'exerce mon droit de rétractation pour cet "
                    "achat à distance et je demande les modalités de retour et le remboursement.")
    if precision.strip():
        consigne += " Tiens compte de cette précision que j'ai écrite : « " + precision.strip() + " »."
    secours = _secours_reclamation(sorte, faits)
    return Sujet("reclamation", consigne, faits, ["objet", "message"], texte_libre=precision, secours=secours,
                 extra={"sorte": sorte})


def sujet_annonce(db, achat_id: int, plateforme: str = "vinted", aujourd_hui: date | None = None) -> Sujet:
    aujourd_hui = aujourd_hui or date.today()
    achat = achats.lire(db, achat_id)
    valeur = achats.valeur_estimee(db, achat, aujourd_hui)
    prix = prix_conseille(valeur)
    faits = {"objet": Fait(_designation(achat)), "etat": Fait(ETATS_ANNONCE.get(achat["etat_physique"] or "", "Bon état")),
             "prix": Fait(euro(prix, decimales=False), float(prix))}
    if achat["date_achat"]:
        annee = int(achat["date_achat"][:4])
        faits["annee_achat"] = Fait(str(annee), float(annee))
    if achats.origine_valeur(achat) == "en ligne" and achat["est_bas"] is not None:
        faits["prix_bas"] = Fait(euro(achat["est_bas"], decimales=False), float(achat["est_bas"]))
        faits["prix_haut"] = Fait(euro(achat["est_haut"], decimales=False), float(achat["est_haut"]))
    if achats.garantie(achat, aujourd_hui).active:
        faits["fin_garantie"] = Fait(date_fr(achats.garantie(achat, aujourd_hui).fin), achats.garantie(achat, aujourd_hui).fin)
    nom_plateforme = PLATEFORMES.get(plateforme, plateforme)
    consigne = (f"Rédige une annonce de revente pour {nom_plateforme} : un titre court (60 caractères au plus) et "
                "une description honnête et engageante de 3 à 6 lignes (état, ce qui est inclus si on le sait, "
                "remise en main propre ou envoi). N'invente aucune caractéristique technique ni accessoire.")
    secours = {"titre": _designation(achat)[:60],
               "description": f"{_designation(achat)}.\nÉtat : {faits['etat'].texte}.\n"
                              + (f"Acheté en {faits['annee_achat'].texte}.\n" if "annee_achat" in faits else "")
                              + (f"Encore sous garantie jusqu'au {faits['fin_garantie'].texte}.\n" if "fin_garantie" in faits else "")
                              + f"Prix : {faits['prix'].texte}.\nRemise en main propre ou envoi."}
    return Sujet("annonce", consigne, faits, ["titre", "description"], secours=secours,
                 extra={"prix": prix, "valeur": valeur, "origine": achats.origine_valeur(achat),
                        "plateforme": nom_plateforme, "etat": faits["etat"].texte})


def prix_conseille(valeur: float) -> float:
    """Prix d'annonce arrondi (à 1 € sous 20 €, à 5 € ensuite) à partir de la valeur estimée."""
    if valeur <= 0:
        return 0.0
    if valeur < 20:
        return float(max(1, round(valeur)))
    return float(max(5, 5 * round(valeur / 5)))


def _secours_reclamation(sorte: str, faits: dict[str, Fait]) -> dict[str, str]:
    reference = f" - commande {faits['numero_commande'].texte}" if "numero_commande" in faits else ""
    achat = f"J'ai commandé chez vous : {faits['objet'].texte}"
    if "date_achat" in faits:
        achat += f", le {faits['date_achat'].texte}"
    if "prix" in faits:
        achat += f", pour {faits['prix'].texte}"
    achat += "."
    if sorte == "colis_perdu":
        objet = f"Commande non reçue{reference}"
        corps = [achat, "Je n'ai jamais reçu ce colis" + (f" (suivi : {faits['numero_suivi'].texte})" if "numero_suivi" in faits
                                                         else "") + ".",
                 "Merci d'ouvrir une enquête auprès du transporteur et de me renvoyer l'article ou de me rembourser."]
    elif sorte == "remboursement_retard":
        objet = f"Remboursement non reçu{reference}"
        corps = [achat, "Je vous ai renvoyé cet article" + (f" le {faits['date_retour'].texte}" if "date_retour" in faits else "")
                 + (f" (suivi : {faits['suivi_retour'].texte})" if "suivi_retour" in faits else "") + ".",
                 "Je n'ai toujours pas reçu le remboursement" + (f" de {faits['montant_attendu'].texte}" if "montant_attendu" in faits
                                                                  else "") + ". Le remboursement doit intervenir dans "
                 f"les {faits['delai_legal'].texte} ({faits['article_remboursement'].texte}). Merci de me préciser sa date."]
    else:
        objet = f"Rétractation{reference}"
        corps = [achat, f"J'exerce mon droit de rétractation ({faits['article_retractation'].texte})"
                 + (f", dans le délai qui court jusqu'au {faits['fin_retractation'].texte}" if "fin_retractation" in faits else "")
                 + ".", "Merci de m'indiquer les modalités de retour et de procéder au remboursement."]
    return {"objet": objet, "message": "Bonjour,\n\n" + "\n\n".join(corps) + "\n\nCordialement,"}


# --- Rédaction et vérification (hors du fil principal) ------------------------------------

SYSTEME = (
    "Tu rédiges des messages en français, clairs et polis. RÈGLE ABSOLUE : tu n'écris aucun chiffre ni aucune date "
    "toi-même. Pour chaque information chiffrée ou datée (prix, dates, numéros, durées), écris le repère entre "
    "accolades fourni dans la liste, par exemple {prix} ou {date_achat} ; l'application le remplacera par la "
    "valeur exacte. N'utilise que les repères listés ; n'en invente pas. Réponds uniquement en JSON.")


def _demande(sujet: Sujet) -> str:
    reperes = "\n".join(f"- {{{cle}}} : {fait.texte}" for cle, fait in sujet.faits.items())
    exemple = {cle: "..." for cle in sujet.sorties}
    texte = f"{TACHE}\n{sujet.consigne}\nRepères disponibles (et leur valeur, pour information) :\n{reperes}\n"
    if sujet.texte_libre.strip():
        texte += f"Ce que j'ai écrit : « {sujet.texte_libre.strip()} »\n"
    return texte + "Format : " + json.dumps(exemple, ensure_ascii=False)


_REPERE = re.compile(r"\{([a-z_]+)\}")


def remplir(texte: str, faits: dict[str, Fait]) -> str:
    return _REPERE.sub(lambda m: faits[m.group(1)].texte if m.group(1) in faits else m.group(0), texte)


def autorises(sujet: Sujet) -> tuple[list[float], list[date]]:
    """Nombres et dates qui ont le droit d'apparaître : ceux des faits et ce que j'ai tapé moi-même."""
    nombres, jours = [], []
    for fait in sujet.faits.values():
        if isinstance(fait.valeur, date):
            jours.append(fait.valeur)
        elif isinstance(fait.valeur, (int, float)):
            nombres.append(float(fait.valeur))
        nombres.extend(controles.nombres(fait.texte))
        jours.extend(controles.dates_du_texte(fait.texte))
    nombres.extend(controles.nombres(sujet.texte_libre))
    jours.extend(controles.dates_du_texte(sujet.texte_libre))
    return nombres, jours


def verifier(donnees: dict, sujet: Sujet) -> tuple[dict | None, list[Erreur]]:
    """Contrôle d'une rédaction : repères connus, aucun chiffre ni date inventés, champs présents."""
    if not isinstance(donnees, dict):
        return None, [Erreur("", "la réponse doit être un objet JSON")]
    erreurs, textes = [], {}
    nombres, jours = autorises(sujet)
    for cle in sujet.sorties:
        brut = donnees.get(cle)
        if not isinstance(brut, str) or not brut.strip():
            erreurs.append(Erreur(cle, f"le champ « {cle} » est vide"))
            continue
        inconnus = sorted({r for r in _REPERE.findall(brut) if r not in sujet.faits})
        if inconnus:
            erreurs.append(Erreur(cle, f"repère(s) inconnu(s) dans « {cle} » : {', '.join('{' + r + '}' for r in inconnus)} "
                                       f"(repères possibles : {', '.join('{' + c + '}' for c in sujet.faits)})"))
        final = remplir(brut, sujet.faits)
        mauvais = controles.nombres_inconnus(final, nombres, jours)
        if mauvais:
            erreurs.append(Erreur(cle, f"« {cle} » contient des nombres ou dates écrits à la main qui ne viennent pas "
                                       f"de la base : {', '.join(mauvais[:6])}. Utilise uniquement les repères."))
        textes[cle] = final.strip()
    if sujet.sorte == "annonce" and "titre" in textes and len(textes["titre"]) > 70:
        textes["titre"] = textes["titre"][:70].rstrip()
    return textes, erreurs


def rediger(client, sujet: Sujet, corrections: int = 2) -> Redaction:
    messages = [{"role": "system", "content": SYSTEME}, {"role": "user", "content": _demande(sujet)}]
    textes, essais, _, erreurs = avec_corrections(client, messages, lambda d: verifier(d, sujet), corrections)
    if textes and not erreurs:
        return Redaction(textes, True, "Texte rédigé par l'IA locale ; chiffres et dates insérés par l'appli depuis "
                                       "la base et vérifiés." + (f" ({pluriel(essais - 1, 'correction')})" if essais > 1 else ""),
                         essais - 1)
    return Redaction(dict(sujet.secours), False,
                     "L'IA n'a pas donné un texte fiable (nombres non vérifiables) : voici le modèle de texte de l'appli, "
                     "à compléter.", essais - 1, [e.message for e in erreurs])


def resume_annonce(sujet: Sujet) -> str:
    e = sujet.extra
    origine = {"en ligne": "estimation en ligne", "manuelle": "valeur fixée à la main",
               "calcul": "calcul par dégressivité"}.get(e.get("origine"), "")
    texte = f"Prix conseillé : {euro(e['prix'], decimales=False)} (valeur estimée {euro(e['valeur'])}, {origine}"
    if "prix_bas" in sujet.faits:
        texte += f", annonces entre {sujet.faits['prix_bas'].texte} et {sujet.faits['prix_haut'].texte}"
    return texte + f"). État indiqué : {e['etat']}."


def date_du_jour(aujourd_hui: date | None = None) -> str:
    return date_longue(aujourd_hui or date.today())
