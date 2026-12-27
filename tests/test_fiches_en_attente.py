"""Deux fiches ouvertes sur deux pages : ce qu'on fait dans l'une agit tout de suite, sans attendre l'autre."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest
from PySide6.QtCore import QTimer

from test_interface import appli, ctx  # noqa: F401 - fixtures partagées

from inventaire import achats
from inventaire.ui.choix_fichier import PanneauChoixFichier, choisir_fichier
from inventaire.ui.dialogues import DialogueAchat, modifier_achat
from inventaire.ui.fenetre import Fenetre
from inventaire.ui.hote import Panneau, hote


@pytest.fixture
def fenetre(appli, ctx):  # noqa: F811
    f = Fenetre(ctx)
    f.resize(1360, 860)
    f.show()
    yield f
    while hote() is not None and hote().panneaux:
        hote().panneaux[-1].reject()
    f.deleteLater()


def creer(ctx, nom: str) -> int:
    return achats.enregistrer(ctx.db, {"nom": nom, "date_achat": date.today(), "prix_ttc": 10})


def scenario(fenetre, action) -> list:
    """Ouvre la fiche de A dans Achats, puis celle de B dans Garanties, revient sur A et fait `action`.
    Renvoie ce que `action` a changé AVANT la fermeture de B."""
    ctx = fenetre.ctx
    a, b = creer(ctx, "Objet A"), creer(ctx, "Objet B")
    vus = []

    def ensuite() -> None:
        fiche_a = hote().dessus()
        fenetre.aller("garanties")

        def et_puis() -> None:
            fiche_b = hote().dessus()
            assert isinstance(fiche_b, DialogueAchat) and fiche_b is not fiche_a
            fenetre.aller("achats")

            def fin() -> None:
                vus.append(sorted(x["nom"] for x in ctx.db.tous("SELECT nom FROM achats")))
                for p in list(hote().panneaux):
                    p.reject()
            QTimer.singleShot(120, fin)
            action(fiche_a)
        QTimer.singleShot(50, et_puis)
        modifier_achat(fenetre, ctx, b)
    fenetre.aller("achats")
    QTimer.singleShot(50, ensuite)
    modifier_achat(fenetre, ctx, a)
    return vus


def test_supprimer_agit_tout_de_suite(fenetre):
    assert scenario(fenetre, lambda fiche: fiche._supprimer()) == [["Objet B"]]


def test_dupliquer_agit_tout_de_suite(fenetre):
    (noms,) = scenario(fenetre, lambda fiche: fiche._dupliquer())
    assert len(noms) == 3


def test_choix_de_fichier_ferme_en_quittant_la_page(fenetre):
    fenetre.aller("achats")
    restes = []

    def partir() -> None:
        fenetre.aller("factures")
        restes.append([p for p in hote().panneaux if isinstance(p, PanneauChoixFichier)])
        for p in list(hote().panneaux):                 # (sans la correction, l'essai ne finirait jamais)
            p.reject()
    QTimer.singleShot(50, partir)
    assert choisir_fichier("x", (".pdf",)) is None and restes == [[]]


def test_fiche_garde_ses_changements_en_quittant_la_page(fenetre):
    ident = creer(fenetre.ctx, "Objet A")
    vus = []

    def partir() -> None:
        fiche = hote().dessus()
        fiche.nom.setText("Nom changé")
        fenetre.aller("factures")
        fenetre.aller("achats")
        vus.append(hote().dessus() is fiche and fiche.nom.text())
        fiche._enregistrer()
    fenetre.aller("achats")
    QTimer.singleShot(50, partir)
    assert modifier_achat(fenetre, fenetre.ctx, ident) == ident and vus == ["Nom changé"]


@pytest.mark.parametrize("valide", [True, False])
def test_facture_verifiee_quitte_la_file_tout_de_suite(fenetre, monkeypatch, valide):
    from inventaire.factures import automatique
    ctx = fenetre.ctx
    service = ctx.traitement
    ident = ctx.db.inserer("factures_attente", {"fichier": "factures/x.pdf", "nom_original": "x.pdf", "empreinte": "e"})
    b, vus = creer(ctx, "Objet B"), []

    class Page(Panneau):
        mode = "page"
        retour_demande = False
    page = Page()
    monkeypatch.setattr(service, "page_de_verification", lambda *_: page)

    def ensuite() -> None:
        fenetre.aller("achats")

        def et_puis() -> None:
            fenetre.aller("factures")
            page.accept() if valide else page.reject()
            vus.append(automatique.nombre_en_attente(ctx.db))
            for p in list(hote().panneaux):
                p.reject()
        QTimer.singleShot(50, et_puis)
        modifier_achat(fenetre, ctx, b)
    QTimer.singleShot(50, ensuite)
    monkeypatch.setattr(automatique, "relire_attente", lambda _: (Path("x.pdf"), None, None, "", []))
    assert service.verifier(ident) is True and vus == [0]


@pytest.mark.parametrize("cause", ["quitter", "verrouiller"])
def test_quitter_ou_verrouiller_garde_la_facture_a_verifier(fenetre, monkeypatch, cause):
    """La facture n'a été ni validée ni ignorée : elle doit rester dans la file."""
    from inventaire.factures import automatique
    ctx = fenetre.ctx
    ident = ctx.db.inserer("factures_attente", {"fichier": "factures/x.pdf", "nom_original": "x.pdf", "empreinte": "e"})
    monkeypatch.setattr(automatique, "relire_attente", lambda _: (Path("x.pdf"), None, None, "", []))

    class Page(Panneau):
        mode = "page"
        retour_demande = False
    page = Page()
    monkeypatch.setattr(ctx.traitement, "page_de_verification", lambda *_: page)
    # « Quitter » arrête l'attente sans fermer la fiche ; verrouiller ferme toutes les fiches.
    QTimer.singleShot(50, lambda: page._boucle.exit(-1) if cause == "quitter" else hote().tout_effacer())
    assert ctx.traitement.verifier(ident) is False
    assert automatique.nombre_en_attente(ctx.db) == 1
