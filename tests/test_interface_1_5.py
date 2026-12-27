"""Version 1.5 : fiches complètes après une facture, sans rien inventer.

L'IA invente une marque (elle reste vide), lot de 4 (quantité ou une fiche par objet), moyen de paiement lu
ou absent (réglage par défaut « supposé »), fiche créée sans Ollama, puis complétée avec un faux Ollama,
étiquettes « supposé » dans la fiche, « Compléter avec l'IA » et « Compléter les fiches incomplètes »."""

import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from conftest import creer_achat  # noqa: E402
from test_factures import creer_pdf  # noqa: E402
from test_ia import ClientFaux, ClientScripte  # noqa: E402
from test_interface import appli, attendre, ctx  # noqa: E402, F401 - fixtures partagées

from inventaire import achats  # noqa: E402
from inventaire.factures import automatique  # noqa: E402
from inventaire.factures.extraction import extraire  # noqa: E402
from inventaire.ia import enrichissement  # noqa: E402
from inventaire.simulateurs.faux_modele import FauxModele  # noqa: E402
from inventaire.simulateurs.faux_services import FauxServices  # noqa: E402
from inventaire.ui.dialogues import DialogueAchat  # noqa: E402
from inventaire.ui.fenetre import Fenetre  # noqa: E402
from inventaire.ui.hote import hote  # noqa: E402

TITRE = "UGREEN FineTrack Duo Tag avec iOS Find My et Android Find Hub Lot de 4"


@pytest.fixture
def fenetre(appli, ctx):  # noqa: F811
    f = Fenetre(ctx)
    f.show()
    yield f
    for p in list(f.hote.panneaux):
        p.reject()
    f._quitter_vraiment = True
    f.hide()


@pytest.fixture
def ollama(ctx):  # noqa: F811
    services = FauxServices()
    ctx.db.definir_param("ollama_url", services.url)
    yield services
    services.arreter()


def facture_ugreen(chemin: Path, paiement: str = "Mode de paiement : Visa se terminant par 4321") -> Path:
    return creer_pdf(chemin, [
        [(40, "amazon.fr"), (330, "Facture")],
        [(40, "Vendu par Amazon EU S.à r.l."), (330, "Numéro de la facture FR5B8C3D1ABUI")],
        [(40, "67 Boulevard du Général Leclerc, Clichy, 92110, France"), (330, "Date de la facture 10.11.2026")],
        [(330, "Numéro de la commande 405-7654321-1234567")],
        [(40, "Description"), (400, "Qté"), (450, "Prix total (TTC)")],
        [(40, TITRE), (400, "1"), (450, "39,99 €")],
        [(40, "Total à payer"), (450, "39,99 €")],
        [(40, paiement)],
    ])


def categories(db):
    return [(c["id"], c["nom"]) for c in db.categories()]


# --- IA : propositions vérifiées ----------------------------------------------------------

def test_propositions_verifiees(db):
    suggestions = enrichissement.proposer(ClientFaux(), 1, TITRE, categories(db))
    par_champ = {s.champ: s for s in suggestions}
    assert par_champ["nom"].valeur == "UGREEN FineTrack Duo Tag (lot de 4)" and par_champ["nom"].suppose
    assert par_champ["marque"].valeur == "UGREEN" and not par_champ["marque"].suppose      # écrite sur la facture
    assert par_champ["modele"].valeur == "FineTrack Duo Tag"


def test_l_ia_invente_une_marque_elle_reste_vide(db):
    modele = FauxModele()
    modele.toujours_faux.add("fiche")                       # « Samsung », absente de la désignation
    client = ClientFaux(modele)
    suggestions = enrichissement.proposer(client, 1, TITRE, categories(db))
    assert client.appels == 3 and "marque" not in {s.champ for s in suggestions}     # 2 corrections puis vide
    client = ClientScripte({"nom_court": "Traceur Bluetooth premium", "marque": None, "modele": None,
                            "categorie": "Jardinage", "raison": "?"})
    suggestions = enrichissement.proposer(client, 1, TITRE, categories(db), corrections=0)
    assert suggestions == []                                 # mots inventés, catégorie hors liste : rien
    client = ClientScripte({"nom_court": "UGREEN FineTrack (lot de 4)", "marque": "UGREEN", "categorie": "Informatique",
                            "raison": "traceur", "sur": {"categorie": False, "nom_court": True, "marque": True}})
    champs = {s.champ for s in enrichissement.proposer(client, 1, TITRE, categories(db), corrections=0)}
    assert champs == {"nom", "marque"}                       # pas sûr de la catégorie : laissée vide


def test_appliquer_ne_remplace_jamais_une_saisie(db):
    ident = creer_achat(db, TITRE, 39.99, titre_facture=TITRE, marque="Ma marque")
    suggestions = enrichissement.proposer(ClientFaux(), ident, TITRE, categories(db))
    assert enrichissement.appliquer(db, suggestions) == 2    # nom et modèle ; la marque saisie reste
    achat = achats.lire(db, ident)
    assert achat["nom"] == "UGREEN FineTrack Duo Tag (lot de 4)" and achat["marque"] == "Ma marque"
    assert f"Titre sur la facture : {TITRE}" in achat["notes"] and achats.supposes(achat) == {"nom"}


# --- sans IA : lot, occasion, paiement ----------------------------------------------------

def test_lot_de_4_quantite_ou_une_fiche_par_objet(db):
    assert enrichissement.quantite_du_titre(TITRE) == 4
    assert enrichissement.quantite_du_titre("Piles AA pack de 12") == 12
    assert enrichissement.quantite_du_titre("Lot de vis 6 pièces") == 6
    assert enrichissement.quantite_du_titre("Écran 27 pouces") is None
    ident = creer_achat(db, TITRE, 39.99, titre_facture=TITRE)
    enrichissement.completer_sans_ia(db, ident)
    achat = achats.lire(db, ident)                    # 1.7 : 4 pièces par lot, mais 1 lot acheté
    assert achat["lot"] == 4 and achat["quantite"] == 1 and len(achats.lister(db)) == 1
    db.definir_param("lots_mode", "objets")
    autre = creer_achat(db, "Câbles USB-C lot de 3", 15.0, titre_facture="Câbles USB-C lot de 3")
    db.inserer("creations_auto", {"date": "2026-11-17", "achats": f"[{autre}]", "statut": "créé"})
    creation = db.valeur("SELECT MAX(id) FROM creations_auto")
    enrichissement.completer_sans_ia(db, autre, creation_id=creation)
    lot = [a for a in achats.lister(db) if a["nom"].startswith("Câbles")]
    assert len(lot) == 3 and round(sum(a["prix_ttc"] for a in lot), 2) == 15.0 and {a["quantite"] for a in lot} == {1}
    assert automatique.annuler(db, creation) and not [a for a in achats.lister(db) if a["nom"].startswith("Câbles")]


def test_moyen_de_paiement_lu_ou_par_defaut(db):
    e = extraire("Mode de paiement : Visa se terminant par 4321\nTotal 12,00")
    assert e.moyen_paiement == "Carte bancaire" and e.carte == "Visa ····4321"
    assert extraire("Payé par Mastercard **** **** **** 9876").carte == "Mastercard ····9876"
    assert extraire("Mode de paiement : paiement à la livraison").moyen_paiement == "Paiement à la livraison"
    assert extraire("Réglé par chèque-cadeau").moyen_paiement == "Carte cadeau"
    assert extraire("Paiement Apple Pay").moyen_paiement == "Apple Pay"
    assert extraire("Paiement : Google Pay").moyen_paiement == "Google Pay"
    assert extraire("Règlement par virement bancaire").moyen_paiement == "Virement"
    ident = creer_achat(db, "Souris", 20)
    enrichissement.completer_sans_ia(db, ident, carte="Visa ····4321")
    achat = achats.lire(db, ident)
    assert achat["moyen_paiement"] in (None, "") and "Payé avec Visa ····4321." in achat["notes"]
    db.definir_param("paiement_defaut", "Carte bancaire")   # réglage des Paramètres
    autre = creer_achat(db, "Clavier", 50)
    enrichissement.completer_sans_ia(db, autre)
    achat = achats.lire(db, autre)
    assert achat["moyen_paiement"] == "Carte bancaire" and achats.supposes(achat) == {"moyen_paiement"}


# --- de bout en bout ----------------------------------------------------------------------

@pytest.mark.parametrize("installe", [True, False])
def test_fiche_creee_sans_ollama(appli, ctx, fenetre, tmp_path, monkeypatch, installe):  # noqa: F811
    monkeypatch.setattr("inventaire.ui.traitement.ollama_installe", lambda: installe)
    ctx.traitement.deposer([facture_ugreen(tmp_path / "ugreen.pdf")])
    assert attendre(appli, lambda: not ctx.traitement.en_cours() and not ctx.ia.en_cours(), 60)
    achat = achats.lister(ctx.db)[0]
    assert achat["nom"] == TITRE and (achat["quantite"], achat["lot"]) == (1, 4) and achat["magasin"] == "Amazon"
    assert achat["moyen_paiement"] == "Carte bancaire" and "Visa ····4321" in achat["notes"]
    assert achat["marque"] in (None, "") and achat["categorie_id"] is None and achat["lieu_stockage"] in (None, "")
    assert achat["numero_serie"] in (None, "") and achat["reception_a_confirmer"] == 1
    # Ollama installé mais arrêté : dit une fois, sans bloquer. Pas installé : rien à dire.
    assert any("non complétée" in t for _, _, t in hote().historique) is installe


def test_fiche_completee_par_l_ia_apres_creation(appli, ctx, fenetre, ollama, tmp_path):  # noqa: F811
    ctx.traitement.deposer([facture_ugreen(tmp_path / "ugreen.pdf")])
    assert attendre(appli, lambda: not ctx.traitement.en_cours(), 60)
    assert attendre(appli, lambda: achats.lister(ctx.db)[0]["marque"] == "UGREEN", 60)
    achat = achats.lister(ctx.db)[0]
    assert achat["nom"] == "UGREEN FineTrack Duo Tag (lot de 4)" and achat["modele"] == "FineTrack Duo Tag"
    assert achat["titre_facture"] == TITRE and TITRE in achat["notes"] and (achat["quantite"], achat["lot"]) == (1, 4)
    assert "nom" in achats.supposes(achat) and "marque" not in achats.supposes(achat)
    # Fiche : étiquettes « supposé », corrigeables d'un clic.
    fiche = DialogueAchat(fenetre, ctx, achat["id"])
    fiche.ouvrir()
    assert fiche._etiquettes_supposees["nom"].isVisibleTo(fiche) and not fiche._etiquettes_supposees["marque"].isVisibleTo(fiche)
    fiche._nom_d_origine()
    assert fiche.nom.text() == TITRE and not fiche._etiquettes_supposees["nom"].isVisibleTo(fiche)
    fiche._enregistrer()
    assert achats.supposes(achats.lire(ctx.db, achat["id"])) == set()
