"""Double vérification de ce que propose le modèle.

1. Le modèle répond en JSON strict : pour chaque champ, la valeur ET la phrase exacte du texte source.
2. Le code contrôle chaque champ (controles.py) : présence dans le texte, dates plausibles, totaux...
3. S'il reste des erreurs (ou si le modèle dit hésiter), on le relance avec la liste précise des erreurs,
   2 fois au plus (réglable).
4. Ce qui reste incohérent n'est pas deviné : le champ est marqué « À VÉRIFIER » (orange) avec la
   raison, ou « non retrouvé » (rouge) et laissé vide.

Indicateurs : vert = retrouvé dans le texte et cohérent ; orange = incertain ou corrigé 2 fois ;
rouge = non retrouvé dans le texte.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import date

from . import controles
from .client import ReponseIllisible
from ..langues import tr

VERT, ORANGE, ROUGE = "vert", "orange", "rouge"


@dataclass
class Erreur:
    cle: str              # champ concerné (« total », « date », « ligne2 »...) ou « » pour toute la réponse
    message: str
    grave: bool = False   # valeur introuvable dans le texte : le champ sera laissé vide


@dataclass
class Proposition:
    """Un champ proposé par le modèle, après contrôle."""
    cle: str
    libelle: str
    valeur: object = None              # valeur proposée, déjà convertie (nombre, date ISO, texte)
    source: str = ""                   # phrase citée par le modèle
    position: tuple[int, int] | None = None   # où elle se trouve dans le texte (pour la surligner)
    statut: str = VERT
    raison: str = ""
    corrections: int = 0               # nombre de fois où ce champ a dû être corrigé
    suppose: bool = False              # deviné (marque, modèle...) : jamais vert

    @property
    def utilisable(self) -> bool:
        """Une valeur rouge (introuvable dans le texte) n'est jamais appliquée."""
        return self.valeur not in (None, "") and self.statut != ROUGE

    @property
    def texte_statut(self) -> str:
        if self.statut == VERT:
            return tr("retrouvé dans le texte et cohérent") + (tr(" (corrigé une fois)") if self.corrections == 1 else "")
        if self.statut == ROUGE:
            return tr("non retrouvé : ") + self.raison if self.raison else tr("non retrouvé dans le texte")
        return tr("À VÉRIFIER : ") + (self.raison or tr("incertain"))


@dataclass
class Resultat:
    propositions: dict[str, Proposition] = field(default_factory=dict)
    lignes: list[dict[str, Proposition]] = field(default_factory=list)
    essais: int = 0                      # réponses demandées au modèle
    corrections: int = 0
    erreurs: list[str] = field(default_factory=list)     # erreurs restantes, en clair
    message: str = ""
    extra: dict = field(default_factory=dict)

    def toutes(self) -> list[Proposition]:
        return list(self.propositions.values()) + [p for ligne in self.lignes for p in ligne.values()]


def demande_correction(erreurs: list[Erreur]) -> str:
    lignes = "\n".join(f"- {e.message}" for e in erreurs)
    return ("Une vérification automatique de ta réponse a trouvé ces erreurs :\n" + lignes + "\n\n"
            "Corrige-les en t'appuyant UNIQUEMENT sur le texte fourni. Si une valeur ne figure pas dans le texte, "
            "mets null au lieu de l'inventer. Recopie les phrases sources exactement. "
            "Réponds avec le JSON complet corrigé, au même format, sans rien d'autre.")


def avec_corrections(client, messages: list[dict], analyser, corrections_max: int,
                     images: list[bytes] | None = None):
    """Interroge le modèle, contrôle, relance avec les erreurs. Renvoie (résultat, essais, compte, erreurs).

    `analyser(donnees)` -> (résultat, [Erreur]). `compte` : nombre de réponses où chaque champ était en erreur.
    La meilleure réponse (le moins d'erreurs, la plus récente à égalité) est gardée.
    """
    historique = list(messages)
    meilleur, erreurs_meilleur = None, None
    compte: Counter = Counter()
    essais = 0
    erreurs: list[Erreur] = []
    for essai in range(corrections_max + 1):
        essais += 1
        brut = ""
        try:
            donnees, brut = client.json(historique, images)     # l'image est remontrée à chaque correction
            resultat, erreurs = analyser(donnees)
        except ReponseIllisible as exc:
            resultat, erreurs = None, [Erreur("", tr("ta réponse n'est pas utilisable ({0}) ; réponds en JSON", exc))]
        for cle in {e.cle for e in erreurs}:
            compte[cle] += 1
        if resultat is not None and (erreurs_meilleur is None or len(erreurs) <= len(erreurs_meilleur)):
            meilleur, erreurs_meilleur = resultat, erreurs
        if not erreurs:
            break
        if essai < corrections_max:
            historique = historique + [{"role": "assistant", "content": brut or tr("(réponse vide)")},
                                       {"role": "user", "content": demande_correction(erreurs)}]
    if meilleur is None:
        # Aucune réponse exploitable : on rend les dernières erreurs, qui expliquent pourquoi.
        return None, essais, compte, erreurs or [Erreur("", tr("le modèle n'a pas donné de réponse utilisable"))]
    return meilleur, essais, compte, erreurs_meilleur


def finaliser(resultat: Resultat, essais: int, compte: Counter, erreurs: list[Erreur]) -> Resultat:
    """Couleur finale de chaque champ, d'après les erreurs restantes et le nombre de corrections."""
    resultat.essais = essais
    resultat.corrections = essais - 1
    par_cle: dict[str, list[Erreur]] = {}
    for e in erreurs:
        par_cle.setdefault(e.cle, []).append(e)
    for p in resultat.toutes():
        p.corrections = compte.get(p.cle, 0)
        restantes = par_cle.get(p.cle, [])
        if restantes:
            p.statut = ROUGE if any(e.grave for e in restantes) else ORANGE
            p.raison = " ; ".join(e.message for e in restantes)
        elif p.suppose:
            p.statut = ORANGE
            p.raison = p.raison or tr("supposé (n'est pas écrit tel quel)")
        elif p.corrections >= 2:
            p.statut = ORANGE
            p.raison = tr("corrigé 2 fois par le modèle : vérifiez")
        else:
            p.statut = VERT
    resultat.erreurs = [e.message for e in erreurs]
    return resultat


# --- Lecture et contrôle d'un champ -------------------------------------------------------

def lire_champ(donnees: dict, cle: str) -> tuple[object, str, bool]:
    """(valeur, phrase source, sûr ?) d'un champ, sous la forme {"valeur": ..., "phrase": ..., "sur": ...}."""
    brut = donnees.get(cle) if isinstance(donnees, dict) else None
    if isinstance(brut, dict):
        valeur = brut.get("valeur", brut.get("value"))
        phrase = brut.get("phrase") or brut.get("source") or ""
        sur = brut.get("sur", brut.get("sûr", True))
        return _vide(valeur), str(phrase or ""), sur is not False
    return _vide(brut), "", True


def _vide(valeur):
    if isinstance(valeur, str) and valeur.strip().lower() in ("", "null", "none", "inconnu", "n/a", "aucun", "-"):
        return None
    return valeur


def controler_champ(cle: str, libelle: str, sorte: str, valeur, phrase: str, sur: bool, texte: str | None,
                    aujourd_hui: date, exiger_phrase: bool = True) -> tuple[Proposition | None, list[Erreur]]:
    """Contrôle un champ simple. `sorte` : texte, nombre, date, facture, commande, suivi, serie.

    `texte` None : pas de texte source (lecture d'une image sans OCR) : la présence ne peut pas être
    vérifiée, le champ sera au mieux orange.
    """
    if valeur is None:
        return None, []
    erreurs: list[Erreur] = []
    proposition = Proposition(cle, libelle, source=phrase)
    if sorte == "nombre":
        n = controles.lire_nombre(valeur)
        if n is None:
            return proposition, [Erreur(cle, tr("« {0} » : « {1} » n'est pas un nombre", libelle, valeur), True)]
        proposition.valeur = round(n, 2)
        if texte is not None and not controles.nombre_present(n, texte):
            erreurs.append(Erreur(cle, tr("« {0} » : {1} n'apparaît pas dans le texte", libelle, controles.euro(n)), True))
    elif sorte == "date":
        d = controles.lire_date_ia(valeur)
        proposition.valeur = d.isoformat() if d else None
        for message in controles.controler_date(valeur, texte, aujourd_hui):
            erreurs.append(Erreur(cle, tr("« {0} » : {1}", libelle, message), grave=tr("n'apparaît pas") in message or d is None))
    elif sorte in ("facture", "commande", "suivi", "serie"):
        proposition.valeur = str(valeur).strip()
        probleme = controles.controler_format(sorte, proposition.valeur)
        if probleme:
            erreurs.append(Erreur(cle, probleme))
        if texte is not None and not controles.identifiant_present(proposition.valeur, texte):
            erreurs.append(Erreur(cle, tr("« {0} » : « {1} » n'apparaît pas dans le texte", libelle,
                                          proposition.valeur), True))
    else:
        proposition.valeur = str(valeur).strip()
        if texte is not None and not controles.texte_present(proposition.valeur, texte):
            erreurs.append(Erreur(cle, tr("« {0} » : « {1} » n'apparaît pas dans le texte", libelle,
                                          proposition.valeur), True))

    if texte is not None:
        position = controles.localiser(phrase, texte) if phrase else None
        if phrase and position is None:
            erreurs.append(Erreur(cle, tr("« {0} » : la phrase citée (« {1} ») n'apparaît pas dans le texte",
                                          libelle, phrase[:80])))
        elif phrase and not controles.phrase_contient(phrase, valeur, _sorte_phrase(sorte)):
            erreurs.append(Erreur(cle, tr("« {0} » : la valeur « {1} » ne figure pas dans la phrase citée", libelle,
                                          valeur)))
        elif not phrase and exiger_phrase:
            erreurs.append(Erreur(cle, tr("« {0} » : indique la phrase exacte du texte où tu l'as trouvé", libelle)))
        proposition.position = position or controles.localiser(str(valeur), texte)
    if not sur:
        erreurs.append(Erreur(cle, tr("« {0} » : tu as indiqué un doute ; relis le texte et confirme ou "
                                      "mets null", libelle)))
    return proposition, erreurs


def _sorte_phrase(sorte: str) -> str:
    if sorte in ("facture", "commande", "suivi", "serie"):
        return "identifiant"
    return sorte if sorte in ("nombre", "date") else "texte"
