"""Fenêtre : barre latérale, Accueil, recherche, menus dans la fenêtre, thème suivi."""

import os
from datetime import date, timedelta

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402

from conftest import creer_achat  # noqa: E402
from test_interface import appli, attendre, ctx  # noqa: E402, F401 - fixtures partagées

from inventaire import achats, demo, stats  # noqa: E402
from inventaire.autotest import fenetres_separees  # noqa: E402
from inventaire.outils import euro  # noqa: E402
from inventaire.ui import mouvement, theme  # noqa: E402
from inventaire.ui.controles import Flottant  # noqa: E402
from inventaire.ui.fenetre import MENU, Fenetre, garanties_bientot  # noqa: E402


def idents(liste) -> list[int]:
    return [liste.item(r, 0).data(Qt.ItemDataRole.UserRole) for r in range(liste.rowCount())]


def ouvrir(appli, ctx, l=1360, h=860):
    fenetre = Fenetre(ctx)
    fenetre.resize(l, h)
    fenetre.show()
    appli.processEvents()
    return fenetre


def test_barre_laterale(appli, ctx):
    fenetre = ouvrir(appli, ctx)
    assert fenetre.menu.width() == 212
    for nom, libelle, icone, _ in MENU:
        b = fenetre.boutons[nom]
        assert b.text() == libelle and icone and b.accessibleName() == libelle
        b.click()
        assert fenetre.page_courante() == nom and b.isChecked()
    assert "errouiller" in fenetre.b_verrouiller.accessibleName() and fenetre.b_theme.isVisible()


def test_souris_partout_sans_erreur(appli, ctx, monkeypatch):
    """La souris passe sur toute la fenêtre, page par page : aucun survol ne doit provoquer d'erreur."""
    import sys
    erreurs = []
    monkeypatch.setattr(sys, "excepthook", lambda *e: erreurs.append(e[1]))
    monkeypatch.setattr(sys, "unraisablehook", lambda e: erreurs.append(e.exc_value))
    demo.remplir(ctx.db)
    fenetre = ouvrir(appli, ctx, 1000, 680)
    for nom, *_ in MENU:
        fenetre.aller(nom)
        appli.processEvents()
        for y in range(4, 680, 24):
            for x in range(4, 1000, 28):
                QTest.mouseMove(fenetre.windowHandle(), QPoint(x, y))
        for b in (fenetre.b_theme, fenetre.b_langue):
            QTest.mouseMove(fenetre.windowHandle(), b.mapTo(fenetre, b.rect().center()))
            assert b.underMouse()
        fenetre.grab()
    assert not erreurs, erreurs[:2]


def test_page_en_place_des_la_premiere_image(appli, ctx):
    from PySide6.QtWidgets import QWidget
    demo.remplir(ctx.db)
    fenetre = ouvrir(appli, ctx, 1360, 860)

    def places(page):
        return [w.geometry().getRect() for w in page.findChildren(QWidget) if w.isVisible()]
    for nom, *_ in MENU:
        fenetre.aller(nom)
        avant = places(fenetre.pages[nom])
        QTest.qWait(60)
        assert places(fenetre.pages[nom]) == avant, nom


def test_menus_courts_sans_vide(appli, ctx):
    """Un menu a la hauteur de ses lignes : ni vide en bas, ni ligne coupée."""
    fenetre = ouvrir(appli, ctx, 1000, 680)
    fenetre.b_theme.click()
    menu = Flottant.en_cours
    assert menu.boite.height() == menu._total == menu.LIGNE * len(menu.entrees) + 2 * menu.MARGE
    assert menu.rect().contains(menu.boite) and menu.boite.bottom() < fenetre.b_theme.mapTo(fenetre, QPoint(0, 0)).y()
    menu.fermer()


def test_menu_des_25_langues_defile(appli, ctx):
    fenetre = ouvrir(appli, ctx, 1000, 680)
    fenetre.b_langue.click()
    menu = Flottant.en_cours
    assert len(menu.entrees) == 25 and menu.boite.height() < menu._total
    assert menu.rect().contains(menu.boite) and menu.boite.bottom() < fenetre.b_langue.mapTo(fenetre, QPoint(0, 0)).y()
    QTest.keyClick(menu, Qt.Key.Key_End)                       # la dernière langue est atteinte, entière
    assert menu.courant == 24 and menu.boite.contains(menu._place(24))
    QTest.keyClick(menu, Qt.Key.Key_Home)
    assert menu.courant == 0 and menu.boite.contains(menu._place(0))
    menu.fermer()


def test_ligne_grisee_suit_le_defilement(appli, ctx):
    from PySide6.QtGui import QCursor
    demo.remplir(ctx.db)
    fenetre = ouvrir(appli, ctx, 1000, 680)
    fenetre.aller("garanties")
    appli.processEvents()
    page = fenetre.pages["garanties"]
    point = QPoint(620, 420)
    QCursor.setPos(fenetre.mapToGlobal(point))
    QTest.mouseMove(fenetre.windowHandle(), point)
    avant = page.garanties._survol
    page.defilement.verticalScrollBar().setValue(3 * page.garanties.HAUTEUR)
    assert avant >= 0 and page.garanties._survol == avant + 3


def test_bouton_de_langue(appli, ctx, monkeypatch):
    from inventaire import chemins, langues
    fenetre = ouvrir(appli, ctx)
    assert fenetre.b_langue.text() == "FR" and "Français" in fenetre.b_langue.toolTip()
    fenetre.b_langue.click()
    menu = Flottant.en_cours
    assert [e.texte for e in menu.entrees] == list(langues.LANGUES.values()) and menu.window() is fenetre
    assert [e.texte for e in menu.entrees if e.coche] == ["Français"]
    relances = []
    ctx.redemarrer.connect(lambda: relances.append(1))
    monkeypatch.setattr("inventaire.ui.pages.parametres.confirmer", lambda *a: False)
    menu.choisir(3)
    assert not relances and chemins.lire_config().get("langue") in (None, "fr")
    monkeypatch.setattr("inventaire.ui.pages.parametres.confirmer", lambda *a: True)
    fenetre.choisir_langue("fr")
    assert not relances                                             # déjà la langue de l'appli
    fenetre.choisir_langue("de")
    assert relances and chemins.lire_config()["langue"] == "de"


def test_pas_de_contour_au_clavier_apres_un_clic(appli, ctx):
    """Quand le champ actif disparaît, Qt passe au suivant comme avec Tab : pas de contour si l'on est à la souris."""
    fenetre = Fenetre(ctx)
    fenetre.show()
    appli.processEvents()
    lignes = [fenetre.boutons[c] for c in ("accueil", "achats")]
    QTest.mouseClick(lignes[1], Qt.MouseButton.LeftButton)
    lignes[0].setFocus(Qt.FocusReason.TabFocusReason)
    assert lignes[0].hasFocus() and not lignes[0]._clavier
    lignes[0].clearFocus()
    QTest.keyClick(fenetre, Qt.Key.Key_Tab)
    lignes[0].clearFocus()
    lignes[0].setFocus(Qt.FocusReason.TabFocusReason)
    assert lignes[0]._clavier
    fenetre.close()


def test_loupe_et_plus_sur_les_autres_pages(appli, ctx):
    demo.remplir(ctx.db)
    fenetre = ouvrir(appli, ctx)
    assert fenetre.entete.recherche.isVisible() and fenetre.entete.b_achat.isVisible()
    for nom in ("factures", "garanties", "depenses", "parametres"):
        fenetre.aller(nom)
        page = fenetre.pages[nom]
        assert page.b_chercher.isVisible() and page.b_ajouter.isVisible(), nom
        page.b_chercher.click()
        assert fenetre.page_courante() == "achats" and fenetre.pages["achats"].recherche.isVisible(), nom
    fenetre.aller("garanties")
    fenetre.pages["garanties"].b_ajouter.click()
    menu = Flottant.en_cours
    assert [e.texte for e in menu.entrees] == ["Ajouter un achat", "Ajouter une facture"] and menu.window() is fenetre
    menu.fermer()


def test_recherche_partagee_accueil_et_achats(appli, ctx):
    demo.remplir(ctx.db)
    fenetre = ouvrir(appli, ctx)
    achats_ = fenetre.pages["achats"]
    fenetre.entete.recherche.setText("dell")
    assert fenetre.page_courante() == "achats" and achats_.recherche.text() == "dell"
    achats_.recherche.setText("dell 27")
    assert fenetre.entete.recherche.text() == "dell 27"
    achats_.effacer_filtres()
    assert fenetre.entete.recherche.text() == achats_.recherche.text() == ""


def test_accueil_complet(appli, ctx):
    demo.remplir(ctx.db)
    fenetre = ouvrir(appli, ctx)
    page = fenetre.pages["accueil"]
    jour = date.today()
    nombre = ctx.db.valeur("SELECT COUNT(*) FROM achats")
    assert fenetre.entete.resume.text() == f"{nombre} objets, {euro(stats.total_annee(ctx.db, jour.year))} dépensés en {jour.year}"
    bientot = garanties_bientot(ctx.db)
    assert page.garanties.rowCount() == len(bientot) == fenetre.boutons["garanties"].nombre
    assert idents(page.derniers) == [a["id"] for a in achats.lister(ctx.db)[:6]]
    assert not page.carte_attente.isVisible() and page.carte_garanties.isVisible() and page.carte_graphique.isVisible()
    assert fenetres_separees(fenetre) == []


def test_accueil_ouvre_la_fiche_d_un_clic(appli, ctx):
    demo.remplir(ctx.db)
    fenetre = ouvrir(appli, ctx)
    vus = []
    ctx.ouvrir_achat.disconnect()
    ctx.ouvrir_achat.connect(vus.append)
    page = fenetre.pages["accueil"]
    QTest.mouseClick(page.derniers.viewport(), Qt.MouseButton.LeftButton, pos=QPoint(200, 58 * 2 + 20))
    appli.processEvents()
    assert vus == [idents(page.derniers)[2]]


def test_accueil_sans_achat(appli, ctx):
    fenetre = ouvrir(appli, ctx)
    page = fenetre.pages["accueil"]
    assert page.vide.isVisible() and not page.contenu_achats.isVisible()
    creer_achat(ctx.db, "Lampe", 20, date.today().isoformat())
    ctx.modifie.emit()
    assert not page.vide.isVisible() and page.contenu_achats.isVisible()


def test_animation_du_lancement_une_seule_fois(appli, ctx):
    demo.remplir(ctx.db)
    mouvement.force = True
    try:
        fenetre = ouvrir(appli, ctx)
        assert mouvement.en_cours() >= 1
        assert attendre(appli, lambda: mouvement.en_cours() == 0, 4)
        ctx.modifie.emit()                                  # une simple mise à jour ne la rejoue pas
        assert mouvement.en_cours() == 0
    finally:
        mouvement.force = None
        mouvement.tout_arreter()


def test_petite_fenetre(appli, ctx):
    demo.remplir(ctx.db)
    fenetre = ouvrir(appli, ctx, 900, 620)
    assert (fenetre.width(), fenetre.height()) == (900, 620)
    for nom, *_ in MENU:                                # rien ne dépasse à droite, la page défile seulement de haut en bas
        fenetre.aller(nom)
        appli.processEvents()
        zone = fenetre.pages[nom].defilement
        assert zone.widget().width() <= zone.viewport().width() and zone.horizontalScrollBar().maximum() == 0, nom


def test_changement_de_theme_windows_meme_verrouillee(appli, ctx, dossier, monkeypatch):
    fenetre = ouvrir(appli, ctx)
    try:
        monkeypatch.setattr(theme, "_schema_windows", lambda _: Qt.ColorScheme.Dark)
        theme.appliquer(appli, "auto")
        monkeypatch.setattr(theme, "_schema_windows", lambda _: Qt.ColorScheme.Light)
        ctx.db.fermer()                                     # base fermée : rien n'y est lu ni écrit
        fenetre.suivre_windows()
        assert theme.couleurs["fond"] == theme.CLAIR["fond"]
        theme.appliquer(appli, "sombre")
        fenetre.suivre_windows()                            # thème choisi à la main : Windows ne le change pas
        assert theme.couleurs["fond"] == theme.SOMBRE["fond"]
    finally:
        theme.appliquer(appli, "sombre")
        ctx.db.ouvrir() if hasattr(ctx.db, "ouvrir") and not ctx.db.ouverte else None


def test_les_garanties_proches_restent_listees(appli, ctx):
    ident = creer_achat(ctx.db, "Four", 400, (date.today() - timedelta(days=700)).isoformat())
    fenetre = ouvrir(appli, ctx)
    vus = []
    ctx.ouvrir_achat.disconnect()
    ctx.ouvrir_achat.connect(vus.append)
    page = fenetre.pages["accueil"]
    assert page.garanties.item(0, 0).text() == "Four"
    QTest.keyClick(page.garanties, Qt.Key.Key_Down)
    QTest.keyClick(page.garanties, Qt.Key.Key_Return)      # au clavier aussi
    appli.processEvents()
    assert vus == [ident]
