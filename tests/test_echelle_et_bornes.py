"""Interface agrandie selon la fenêtre, et valeurs absurdes tapées par erreur (décembre 2026)."""

from __future__ import annotations

import os
from datetime import date

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QRect  # noqa: E402
from PySide6.QtWidgets import QApplication, QWidget  # noqa: E402

from inventaire import regles  # noqa: E402
from inventaire.ui import echelle, theme  # noqa: E402


@pytest.fixture(scope="module")
def appli():
    a = QApplication.instance() or QApplication([])
    theme.appliquer(a, "clair")
    return a


@pytest.mark.parametrize("largeur, hauteur, attendu", [
    (900, 620, 1.0), (1160, 800, 1.0), (1500, 900, 1.0), (1920, 1032, 1.2), (2560, 1392, 1.6), (3840, 2112, 2.0),
    (2560, 700, 1.0), (1000, 2000, 1.0)])
def test_agrandissement_selon_la_fenetre(largeur, hauteur, attendu):
    assert echelle.pour_taille(largeur, hauteur) == attendu


def test_jamais_plus_petit_que_la_mise_en_page_prevue():
    """Agrandie, la page garde au moins la place de la fenêtre normale : rien ne peut être coupé."""
    for largeur in range(900, 4000, 70):
        for hauteur in range(620, 2200, 60):
            k = echelle.pour_taille(largeur, hauteur)
            assert k == 1.0 or (largeur / k >= 1399 and hauteur / k >= 859)


def test_sans_windows_l_appli_garde_sa_taille(appli):
    assert not echelle.disponible() and not echelle.appliquer(None, 1.5) and echelle.en_cours == 1.0


def test_garantie_absurde_ne_fait_pas_d_erreur():
    assert regles.ajouter_mois(date(2026, 1, 31), 1) == date(2026, 2, 28)
    assert regles.ajouter_mois(date(2026, 1, 1), 31_022_026) == date.max
    assert regles.info_garantie("2026-01-01", None, False, 31_022_026) is not None


def test_champs_de_nombres_bornes(appli):
    from inventaire.ui.composants import ChampEntier, ChampMontant
    from PySide6.QtTest import QTest
    entier, montant = ChampEntier(), ChampMontant()
    QTest.keyClicks(entier, "9" * 40)
    QTest.keyClicks(montant, "9" * 400)
    assert entier.valeur() <= 999_999 and montant.valeur() is None      # au-delà de 1e12, ce n'est pas un prix


def test_calendrier_jamais_ecrase(appli):
    """Ouvert depuis un champ placé au milieu ou en bas, le calendrier garde toute sa hauteur."""
    from inventaire.ui.composants import ChampDate
    fenetre = QWidget()
    fenetre.resize(700, 420)
    champ = ChampDate("2026-12-14")
    champ.setParent(fenetre)
    fenetre.show()
    for y in (10, 150, 200, 250, 380):
        champ.move(300, y)
        bulle = champ.ouvrir_calendrier()
        assert bulle.contenu.height() >= bulle.contenu.sizeHint().height()
        assert QRect(0, 0, 700, 420).contains(bulle.boite)
        bulle.fermer()
    fenetre.close()
