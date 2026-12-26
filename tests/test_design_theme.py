"""Nouveau design (décembre 2026) : couleurs lisibles, thème automatique, logo et illustrations."""

import os
import re

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QColor, QIcon  # noqa: E402

from test_interface import appli, ctx  # noqa: E402, F401 - fixtures partagées

from inventaire import chemins  # noqa: E402
from inventaire.ui import illustrations, logo, theme  # noqa: E402

THEMES = {"clair": theme.CLAIR, "sombre": theme.SOMBRE}
COUPLES = [(t, f) for t in ("texte", "secondaire", "orange", "rouge", "vert", "lien") for f in ("carte", "fond", "cote")]
COUPLES += [("sur_accent", "bouton_rouge"), ("texte", "segment")]
# Fonds transparents, posés sur une carte.
PALES = [("orange", "orange_pale"), ("rouge", "rouge_pale"), ("vert", "vert_pale"), ("texte", "accent_pale"),
         ("texte", "remplissage"), ("texte", "remplissage_fort"), ("secondaire", "remplissage")]


def poser(couleur: str, fond: str) -> str:
    a, b = QColor(couleur), QColor(fond)
    k = a.alphaF()
    return QColor.fromRgbF(*(x * k + y * (1 - k) for x, y in ((a.redF(), b.redF()), (a.greenF(), b.greenF()),
                                                             (a.blueF(), b.blueF())))).name()


def _lumiere(couleur: str) -> float:
    c = QColor(couleur)
    v = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in (c.redF(), c.greenF(), c.blueF())]
    return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]


def contraste(a: str, b: str) -> float:
    x, y = sorted((_lumiere(a), _lumiere(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


@pytest.mark.parametrize("nom", THEMES)
def test_texte_lisible(nom):
    c = THEMES[nom]
    faibles = {f"{t} sur {f}": round(contraste(c[t], c[f]), 2) for t, f in COUPLES if contraste(c[t], c[f]) < 4.5}
    # Blanc sur le bleu du bouton principal : couleur demandée (celle de MediaGrabber), en texte demi-gras.
    assert contraste(c["sur_accent"], c["accent"]) >= 4.2
    # « secondaire » sur un remplissage : indications en gris dans les champs, un peu plus claires que le reste.
    faibles |= {f"{t} sur {f}": v for t, f in PALES if (v := round(contraste(c[t], poser(c[f], c["carte"])), 2))
                < (3.8 if t == "secondaire" else 4.5)}
    assert faibles == {}


def test_les_deux_themes_ont_les_memes_couleurs_et_rien_n_est_en_dur():
    assert set(theme.CLAIR) == set(theme.SOMBRE)
    assert re.findall(r"#[0-9a-fA-F]{6}\b|rgba?\(", theme._STYLE) == []


def test_theme_automatique_suit_windows(appli, dossier, monkeypatch):
    try:
        for schema, attendu in ((Qt.ColorScheme.Light, theme.CLAIR), (Qt.ColorScheme.Dark, theme.SOMBRE)):
            monkeypatch.setattr(theme, "_schema_windows", lambda _appli, s=schema: s)
            theme.appliquer(appli, "auto")
            assert theme.choisi == "auto" and theme.couleurs == attendu
            assert theme.sombre() is (attendu is theme.SOMBRE)
        theme.appliquer(appli, "clair")
        assert theme.choisi == "clair" and not theme.sombre()
    finally:
        theme.appliquer(appli, "sombre")


def test_illustrations(appli, dossier):
    for nom in ("achats", "factures", "garanties", "recherche", "depenses", "verrou"):
        assert chemins.ressource(f"ressources/illustrations/{nom}.png").is_file() and not illustrations.image(nom).isNull()


def test_police_livree_avec_l_appli(appli):
    theme.appliquer(appli, "sombre")
    assert appli.font().family() == "Inter" and chemins.ressource("ressources/police/inter-LICENSE.txt").is_file()


def test_logo_et_icone_windows(appli):
    assert not logo.dessiner(64).isNull() and not logo.dessiner(64, fond=False).isNull()
    icone = QIcon(str(chemins.ressource("ressources/icone.ico")))
    assert {16, 24, 32, 48, 256} <= {t.width() for t in icone.availableSizes()}


def test_ecran_vide(appli, dossier):
    vide = illustrations.EcranVide("achats", "Aucun achat", "Rien pour l'instant.")
    vide.resize(600, 400)
    vide.definir("recherche", "Aucun résultat", "Rien ne correspond.")
    assert vide.titre.text() == "Aucun résultat" and vide.phrase.text() == "Rien ne correspond." and not vide.grab().isNull()
