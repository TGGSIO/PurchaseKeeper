"""Nouveau design : Factures, Garanties, Dépenses, Réglages et écrans de verrouillage."""

import os
from datetime import date, timedelta
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402

from conftest import creer_achat  # noqa: E402
from test_interface import appli, ctx  # noqa: E402, F401 - fixtures partagées

from inventaire import demo  # noqa: E402
from inventaire.ui import mouvement, theme  # noqa: E402
from inventaire.ui.controles import Defilement  # noqa: E402
from inventaire.ui.fenetre import Fenetre  # noqa: E402
from inventaire.ui.verrou import EcranCreation, EcranVerrou  # noqa: E402


def ouvrir(appli, ctx):
    fenetre = Fenetre(ctx)
    fenetre.resize(1360, 860)
    fenetre.show()
    appli.processEvents()
    return fenetre


def test_ecrans_vides(appli, ctx):
    fenetre = ouvrir(appli, ctx)
    fenetre.aller("factures")
    factures = fenetre.pages["factures"]
    assert factures.vide.isVisible() and not factures.tableau.isVisible() and not factures.carte.isVisible()
    assert factures.depot.isVisible()
    fenetre.aller("garanties")
    garanties = fenetre.pages["garanties"]
    assert garanties.vide.isVisible() and not garanties.garanties.isVisible()
    garanties.onglets.setCurrentIndex(1)
    assert garanties.vide_sav.isVisible() and not garanties.dossiers.isVisible()
    fenetre.aller("depenses")
    assert fenetre.pages["depenses"].vide.isVisible() and not fenetre.pages["depenses"].contenu.isVisible()
    demo.remplir(ctx.db)
    ctx.modifie.emit()
    assert not fenetre.pages["depenses"].vide.isVisible() and fenetre.pages["depenses"].contenu.isVisible()
    fenetre.aller("garanties")
    garanties.onglets.setCurrentIndex(0)
    assert garanties.garanties.isVisible() and not garanties.vide.isVisible()


def test_jauge_de_garantie(appli, ctx):
    creer_achat(ctx.db, "Récent", 10, date.today().isoformat())
    creer_achat(ctx.db, "Ancien", 10, (date.today() - timedelta(days=1500)).isoformat())
    fenetre = ouvrir(appli, ctx)
    fenetre.aller("garanties")
    page = fenetre.pages["garanties"]
    page.filtre.definir("toutes")
    parts = {page.garanties.item(r, 0).text(): page.garanties.rendus[page.garanties.item(r, 0).data(256)].part
             for r in range(page.garanties.rowCount())}
    assert parts["Récent"] > 0.95 and parts["Ancien"] == 0.0
    assert "Garantie" in page.garanties.item(0, 5).toolTip() and not page.garanties.grab().isNull()


def test_theme_a_trois_choix(appli, ctx, monkeypatch):
    fenetre = ouvrir(appli, ctx)
    fenetre.aller("parametres")
    choix = fenetre.pages["parametres"].theme
    assert {choix.itemData(i) for i in range(choix.count())} == {"clair", "sombre", "auto"}
    monkeypatch.setattr(theme, "_schema_windows", lambda _: Qt.ColorScheme.Light)
    try:
        choix.definir("auto")
        assert ctx.db.param("theme") == "auto" and theme.couleurs["fond"] == theme.CLAIR["fond"]
        choix.definir("sombre")
        assert ctx.db.param("theme") == "sombre" and theme.couleurs["fond"] == theme.SOMBRE["fond"]
    finally:
        theme.appliquer(appli, "sombre")


def test_cle_de_secours_enregistree_dans_l_ecran(appli, dossier, tmp_path):
    ecran = EcranCreation(dossier)
    ecran.resize(1200, 800)
    ecran.show()
    ecran.nouveau.mdp.setText("Mon vélo bleu dort au garage !")
    ecran.nouveau.confirmation.setText("Mon vélo bleu dort au garage !")
    ecran.b_creer.click()
    cle = ecran.cle_secours.cle.text()
    ecran.cle_secours.enregistrer()
    panneau = ecran.choix_fichier
    assert panneau is not None and panneau.isVisible() and ecran.currentIndex() == 2
    panneau.reject()                                            # « Annuler » revient à la clé, sans rien écrire
    assert ecran.currentIndex() == 1 and ecran.choix_fichier is None and ecran.count() == 2
    ecran.cle_secours.enregistrer()
    ecran.choix_fichier.aller(Path(tmp_path))
    ecran.choix_fichier.nom.setText("secours.txt")
    ecran.choix_fichier.b_ok.click()
    assert ecran.currentIndex() == 1 and cle in (tmp_path / "secours.txt").read_text(encoding="utf-8")
    assert ecran.cle_secours.cle.text() == cle


def test_ecran_de_verrouillage(appli, dossier):
    ecran = EcranVerrou(dossier)
    ecran.resize(1360, 860)
    ecran.show()
    assert ecran.widget(0).dessin.isVisible() and ecran.mdp.isVisible()
    ecran.resize(900, 420)                              # fenêtre très basse : l'écran défile, rien n'est coupé
    appli.processEvents()
    zone = ecran.widget(0).findChild(Defilement)
    assert zone.verticalScrollBar().maximum() > 0
    zone.ensureWidgetVisible(ecran.b_ouvrir)
    assert ecran.widget(0).rect().contains(ecran.b_ouvrir.mapTo(ecran.widget(0), ecran.b_ouvrir.rect().center()))


def test_verrouiller_pendant_un_fondu_n_en_laisse_rien(appli, ctx):
    demo.remplir(ctx.db)
    fenetre = ouvrir(appli, ctx)
    mouvement.force = True
    try:
        fenetre.changer_theme("clair")
        fenetre.aller("achats")
        assert mouvement.en_cours() >= 1
        fenetre.hote.tout_effacer()                     # premier geste du verrouillage
        assert mouvement.en_cours() == 0
        assert not [w for w in fenetre.findChildren(mouvement.Image) if w.isVisible()]
    finally:
        mouvement.force = None
        theme.appliquer(appli, "sombre")


def test_choix_de_fichier_est_un_vrai_panneau(appli, ctx, tmp_path):
    """Fond, étiquette et voile : le panneau ne doit pas laisser voir la page à travers lui."""
    from inventaire.ui.choix_fichier import PanneauChoixFichier
    fenetre = ouvrir(appli, ctx)
    for usage in ("ouvrir", "enregistrer", "dossier"):
        panneau = PanneauChoixFichier("Choisir", (".pdf",), usage, depart=tmp_path)
        assert panneau.mode == "lateral" and panneau.usage == usage
        panneau.ouvrir()
        appli.processEvents()
        assert fenetre.zone.voile.isVisible()
        image = panneau.grab().toImage()
        assert image.pixelColor(image.width() // 2, 6).name() == theme.couleurs["fond"]
        panneau.reject()
