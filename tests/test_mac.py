"""Version Mac. Ce qui demande un vrai Mac n'est essayé que là ; le reste est vérifié partout."""

from __future__ import annotations

import json
import plistlib
import re
import sys
from datetime import date, timedelta
from pathlib import Path, PurePosixPath

import pytest

from inventaire import alerte_garantie as alerte
from inventaire import chemins, langues, mac, mise_a_jour as maj
from inventaire.langues import en

SUR_MAC = pytest.mark.skipif(sys.platform != "darwin", reason="demande un Mac")


@pytest.fixture
def faux_mac(monkeypatch):
    monkeypatch.setattr(mac, "ICI", True)
    avant = langues.langue
    yield monkeypatch
    monkeypatch.undo()
    langues.choisir(avant)


@pytest.mark.parametrize("code", list(langues.LANGUES))
def test_textes_pour_mac(faux_mac, code):
    langues.choisir(code)
    # le coffre de mots de passe ne servait qu'à des fonctions retirées
    restes = [t for t in (langues.tr(cle) for cle in en.TEXTES if "coffre" not in cle)
              if re.search(r"Ctrl ?\+|Strg|\bPC\b|WinRAR|\.exe|Windows", t)]
    assert not restes
    assert "Cmd" in langues.tr(" (Ctrl + clic pour en choisir plusieurs)")
    assert set(mac._PRECIS) <= set(en.TEXTES)


def test_textes_de_windows_inchanges():
    langues.choisir("fr")
    assert mac.ICI or langues.tr("Ouvrir dans Windows") == "Ouvrir dans Windows"


def test_valeurs_gardees_dans_les_textes(faux_mac):
    for code in langues.LANGUES:
        langues.choisir(code)
        for cle in en.TEXTES:
            normal = langues.module.TEXTES[cle] if langues.module else cle
            assert re.findall(r"\{\d}", langues.tr(cle)) == re.findall(r"\{\d}", normal), (code, cle)


def test_racine_d_un_disque(monkeypatch):
    monkeypatch.setattr(mac, "VOLUMES", PurePosixPath("/Volumes"))
    monkeypatch.setattr(mac, "Path", PurePosixPath)
    assert mac.racine("/Volumes/Mon disque/Copies/a") == PurePosixPath("/Volumes/Mon disque")
    assert mac.racine("/Volumes/Mon disque") == PurePosixPath("/Volumes/Mon disque")
    assert mac.racine("/Users/alex/Documents") == mac.racine("/Volumes") == PurePosixPath("/")


def test_numero_du_disque():
    assert mac._numero({"ParentWholeDisk": "disk4"}) == 4
    assert mac._numero({"ParentWholeDisk": "disk3", "APFSPhysicalStores": [{"APFSPhysicalStore": "disk0s2"}]}) == 0
    assert mac._numero({}) is None


def test_application_autour_du_programme():
    assert mac.application("/Applications/PurchaseKeeper.app/Contents/MacOS/PurchaseKeeper").name == "PurchaseKeeper.app"
    assert mac.application("/usr/bin/python3") is None


def test_alerte_a_l_ouverture_de_session(tmp_path, monkeypatch):
    monkeypatch.setattr(mac.Path, "home", classmethod(lambda _: tmp_path))
    mac.lancer_a_l_ouverture(True, ["/a/PurchaseKeeper", "--alerte"])
    fiche = plistlib.loads(mac.fichier_agent().read_bytes())
    assert fiche["RunAtLoad"] is True and fiche["ProgramArguments"] == ["/a/PurchaseKeeper", "--alerte"]
    mac.lancer_a_l_ouverture(False, [])
    mac.lancer_a_l_ouverture(False, [])                             # déjà retirée : aucune erreur
    assert not mac.fichier_agent().exists()


def test_alerte_mac_une_seule_fois(faux_mac, dossier):
    fin = date.today() + timedelta(days=5)
    alerte.definir_delai(30, [fin])
    dits = []
    faux_mac.setattr(mac, "notifier", lambda titre, texte: dits.append((titre, texte)) or len(dits) > 1)
    assert alerte.executer() == 0 and len(dits) == 1
    assert alerte.a_prevenir() == [fin]                             # macOS a refusé : on réessaiera
    alerte.executer()
    alerte.executer()
    assert len(dits) == 2 and "PurchaseKeeper" in dits[0][1]


@pytest.mark.parametrize("puce, fichiers, proposee", [
    ("arm64", ["PurchaseKeeper.exe", "PurchaseKeeper_v99.0.0_Mac_Apple.dmg"], True),
    ("x86_64", ["PurchaseKeeper.exe", "PurchaseKeeper_v99.0.0_Mac_Apple.dmg"], False),
    ("arm64", ["PurchaseKeeper.exe"], False)])
def test_mise_a_jour_mac_ouvre_la_page(faux_mac, puce, fichiers, proposee):
    import io
    reponse = {"tag_name": "v99.0.0", "assets": [{"name": n} for n in fichiers]}
    faux_mac.setattr(maj, "_demander", lambda *_: io.BytesIO(json.dumps(reponse).encode()))
    faux_mac.setattr(maj.platform, "machine", lambda: puce)
    n = maj.chercher()
    assert (n is not None) == proposee
    if proposee:
        assert n.page.endswith("/releases/tag/v99.0.0") and not maj.peut_installer(n)


def test_icone_mac(tmp_path):
    from PySide6.QtWidgets import QApplication
    from inventaire.ui import logo
    assert QApplication.instance() or QApplication([])
    logo.ecrire_icns(tmp_path / "a.icns")
    donnees = (tmp_path / "a.icns").read_bytes()
    assert donnees[:4] == b"icns" and int.from_bytes(donnees[4:8], "big") == len(donnees)


# --- sur un vrai Mac ------------------------------------------------------------------------------

@SUR_MAC
def test_dossier_des_donnees(monkeypatch, tmp_path):
    monkeypatch.delenv(chemins.VAR_DOSSIER_TEST, raising=False)
    monkeypatch.setattr(mac.Path, "home", classmethod(lambda _: tmp_path))
    assert chemins.dossier_base() == tmp_path / "Library" / "Application Support" / "PurchaseKeeper"


@SUR_MAC
def test_disque_branche_reconnu(dossier, tmp_path):
    """Une petite image disque fait office de clé USB : reconnue, retrouvée sous un autre nom, jamais confondue."""
    import subprocess
    import time
    from inventaire import copie_disque as copie

    def monter(image: Path) -> None:
        subprocess.run(["hdiutil", "attach", "-nobrowse", str(image)], check=True, capture_output=True)

    def ejecter(point: Path) -> None:
        for _ in range(10):                            # macOS lit parfois encore le disque : « occupé » (16)
            fait = subprocess.run(["hdiutil", "detach", "-force", str(point)], capture_output=True)
            if fait.returncode != 16:
                break
            time.sleep(1)
        fait.check_returncode()

    def creer(nom: str) -> tuple[Path, Path]:
        image = tmp_path / f"{nom}.dmg"
        subprocess.run(["hdiutil", "create", "-size", "20m", "-fs", "APFS", "-volname", nom, str(image)], check=True,
                       capture_output=True)
        return image, Path("/Volumes") / nom
    image, point = creer("PKessai")
    autre_image, autre_point = creer("PKautre")
    monter(image)
    monter(autre_image)
    try:
        copies = point / "Copies"
        copies.mkdir()
        assert copie.numero_volume(copies) and copie.numero_volume(copies) != copie.numero_volume(autre_point)
        assert not copie.meme_disque(copies) and copie.meme_disque(Path.home())
        copie.definir(copies)
        assert copie.trouver() == copies
        subprocess.run(["diskutil", "rename", str(point), "PKrenomme"], check=True, capture_output=True)
        point = Path("/Volumes/PKrenomme")
        assert copie.trouver() == point / "Copies"
        ejecter(point)
        assert copie.trouver() is None
        monter(image)
    finally:
        for p in (point, autre_point):
            if p.exists():
                ejecter(p)
