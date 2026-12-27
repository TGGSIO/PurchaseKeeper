"""Nouveau design : étiquettes d'achat, jauge de garantie, animations qui ne bloquent rien et ne laissent rien."""

import os
from datetime import date, timedelta

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from PySide6.QtCore import QPoint, Qt, QTimer  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402

from conftest import creer_achat  # noqa: E402
from test_interface import appli, attendre, ctx  # noqa: E402, F401 - fixtures partagées

from inventaire import achats  # noqa: E402
from inventaire.ui import mouvement  # noqa: E402
from inventaire.ui.dialogues import DialogueAchat  # noqa: E402
from inventaire.ui.etiquettes import Etiquette, GrilleEtiquettes, infos_garantie  # noqa: E402
from inventaire.ui.fenetre import Fenetre  # noqa: E402

JOUR = date(2026, 12, 23)


@pytest.fixture
def anime():
    """Animations actives, même sans écran."""
    mouvement.force = True
    yield
    mouvement.force = None
    mouvement.tout_arreter()


def ligne(db, **champs):
    ident = creer_achat(db, **champs)
    return next(a for a in achats.lister(db) if a["id"] == ident)


def test_infos_garantie(db):
    texte, part, niveau = infos_garantie(ligne(db, date_achat="2026-12-20"), JOUR)
    assert texte == "garantie jusqu'au 20/12/2028" and 0.98 < part <= 1 and niveau == "ok"
    texte, part, niveau = infos_garantie(ligne(db, date_achat="2025-02-01"), JOUR)          # finit le 01/02/2027
    assert "01/02/2027" in texte and 0 < part < 0.1 and niveau == "orange"
    texte, part, niveau = infos_garantie(ligne(db, date_achat="2020-02-01"), JOUR)
    assert texte == "garantie terminée" and part == 0 and niveau == "gris"
    texte, part, niveau = infos_garantie(ligne(db, date_achat="2026-12-20", etat="vendu"), JOUR)
    assert texte == "vendu" and part is None and niveau == "gris"
    texte, part, niveau = infos_garantie(ligne(db, date_achat=None), JOUR)
    assert "inconnue" in texte and part is None


def test_etiquette_incomplete_ou_nom_tres_long(appli, db):
    for champs in ({"nom": "x", "prix": None, "date_achat": None}, {"nom": "Très long nom " * 22},
                   {"nom": "Sansespace" * 30, "prix": 123456.78}):
        e = Etiquette()
        e.definir(ligne(db, **champs), JOUR)
        e.resize(212, 228)
        assert not e.grab().isNull() and champs["nom"].strip() in e.accessibleName()


def test_clic_et_entree_ouvrent(appli, db):
    e = Etiquette()
    a = ligne(db, nom="Lampe")
    e.definir(a, JOUR)
    e.resize(212, 228)
    vus = []
    e.active.connect(vus.append)
    e.show()
    QTest.mouseClick(e, Qt.MouseButton.LeftButton)
    QTest.keyClick(e, Qt.Key.Key_Return)
    QTest.keyClick(e, Qt.Key.Key_Space)
    assert vus == [a["id"]] * 3


def test_grille_selon_la_largeur(appli, db):
    for i in range(9):
        creer_achat(db, f"Objet {i}", 10, f"2026-12-{10 + i}")
    lignes = achats.lister(db)
    tout = GrilleEtiquettes()
    tout.remplir(lignes, JOUR)
    tout.show()
    for largeur, attendu in ((700, 3), (430, 2), (300, 1)):
        tout.resize(largeur, 400)
        appli.processEvents()
        places = [e.geometry() for e in tout.visibles()]
        assert len({g.x() for g in places}) == attendu, largeur
        assert len(places) == 9 and max(g.right() for g in places) < largeur
    assert tout.idents() == [a["id"] for a in lignes]
    tout.remplir(lignes[:2], JOUR)                        # les étiquettes en trop disparaissent
    assert tout.idents() == [a["id"] for a in lignes[:2]]


def test_grille_ne_fabrique_que_ce_qui_se_voit(appli, ctx):
    """Des centaines d'achats : quelques cartes seulement existent, et ce sont toujours les bonnes."""
    for i in range(300):
        creer_achat(ctx.db, f"Objet {i:03}", 10, (JOUR - timedelta(days=i)).isoformat())
    fenetre = Fenetre(ctx)
    fenetre.resize(1000, 680)
    fenetre.show()
    fenetre.aller("achats")
    page = fenetre.pages["achats"]
    assert not page.grille.findChildren(Etiquette)                 # en liste, aucune carte
    page.b_etiquettes.click()
    appli.processEvents()
    grille, barre = page.grille, page.defilement.verticalScrollBar()
    assert len(grille.idents()) == 300
    for valeur in (0, 500, 5000, barre.maximum(), 3000, 0):
        barre.setValue(valeur)
        cartes = grille.visibles()
        assert 0 < len(grille.findChildren(Etiquette)) <= 30
        haut = grille.mapFrom(page.defilement.viewport(), QPoint(0, 0)).y()
        vues = {i for i in range(300) if grille._place(i).bottom() >= haut
                and grille._place(i).top() <= haut + page.defilement.viewport().height()}
        assert vues <= set(grille._cartes)                         # aucun trou à l'écran
        for i, e in grille._cartes.items():
            assert e.ident == grille.idents()[i] and e.geometry() == grille._place(i) and not e.isHidden()
        for avant, apres in zip(cartes, cartes[1:]):
            assert avant.nextInFocusChain() in (apres, avant.surface)       # Tab suit la grille
    page.recherche.setText("Objet 29")
    assert len(grille.idents()) == 13                               # 029, 129, 229, 290 à 299
    vues = [e.ident for e in grille.visibles()]
    assert vues == grille.idents()[:len(vues)] and len(vues) >= 6
    page.recherche.setText("Objet 299")
    assert [e.ident for e in grille.visibles()] == grille.idents()


def test_carte_choisie_au_clavier_garde_sa_place(appli, ctx):
    for i in range(200):
        creer_achat(ctx.db, f"Objet {i:03}", 10, (JOUR - timedelta(days=i)).isoformat())
    fenetre = Fenetre(ctx)
    fenetre.resize(1000, 680)
    fenetre.show()
    fenetre.aller("achats")
    page = fenetre.pages["achats"]
    page.b_etiquettes.click()
    carte = page.grille.visibles()[1]
    carte.setFocus(Qt.FocusReason.TabFocusReason)
    ident = carte.ident
    page.defilement.verticalScrollBar().setValue(4000)
    assert carte.ident == ident and fenetre.focusWidget() is carte and carte in page.grille.visibles()


def test_ouvrir_et_fermer_sans_attendre_l_animation(appli, ctx, anime):
    ident = creer_achat(ctx.db, "Perceuse", 120, "2026-11-01")
    fenetre = Fenetre(ctx)
    fenetre.show()
    appli.processEvents()
    fiche = DialogueAchat(fenetre, ctx, ident)
    vu = {}

    def pendant():
        vu.update(images=mouvement.en_cours(), dessus=fenetre.hote.dessus() is fiche)
        fenetre.hote.echap()                               # Échap pendant que la feuille apparaît
    QTimer.singleShot(40, pendant)
    assert fiche.exec() == 0
    assert vu["images"] >= 1 and vu["dessus"] and fenetre.hote.dessus() is None
    assert attendre(appli, lambda: mouvement.en_cours() == 0, 3)


def test_verrouiller_pendant_une_animation_ne_laisse_aucune_image(appli, ctx, anime):
    ident = creer_achat(ctx.db, "Perceuse", 120, "2026-11-01")
    fenetre = Fenetre(ctx)
    fenetre.show()
    appli.processEvents()
    fiche = DialogueAchat(fenetre, ctx, ident)
    fiche.ouvrir()
    assert mouvement.en_cours() >= 1
    fenetre.hote.tout_effacer()
    assert mouvement.en_cours() == 0
    assert not [w for w in fenetre.findChildren(mouvement.Image) if w.isVisible()]


def test_fermer_quand_l_etiquette_n_existe_plus(appli, ctx, anime):
    ident = creer_achat(ctx.db, "Perceuse", 120, "2026-11-01")
    fenetre = Fenetre(ctx)
    fenetre.show()
    appli.processEvents()
    fiche = DialogueAchat(fenetre, ctx, ident)
    fiche.ouvrir()
    achats.supprimer(ctx.db, ident)
    ctx.modifie.emit()
    fenetre.aller("depenses")                              # la page d'origine n'est même plus affichée
    fiche.reject()
    assert attendre(appli, lambda: mouvement.en_cours() == 0, 3)
    assert fenetre.hote.dessus() is None


def test_animations_coupees_pendant_les_tests_et_si_windows_les_reduit(appli, monkeypatch):
    assert mouvement.actif() is False                      # plateforme sans écran
    monkeypatch.setattr(mouvement, "_sans_ecran", lambda: False)
    monkeypatch.setattr(mouvement, "_windows_anime", lambda: False)
    assert mouvement.actif() is False
    vus = []
    mouvement.animer(appli, 200, vus.append, lambda: vus.append("fini"))
    assert vus == [1.0, "fini"]                            # état final tout de suite
