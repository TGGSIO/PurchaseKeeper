"""Fabrique PurchaseKeeper.exe, en gardant toujours la version précédente qui marche.

Étapes (on s'arrête à la première qui échoue, et l'ancien .exe reste en place) :
  1. lancer tous les tests ;
  2. compiler avec PyInstaller (--noconsole --onefile) dans un dossier provisoire ;
  3. essayer le nouveau .exe pour de vrai (toutes les pages, lecture d'une facture PDF et image) ;
  4. ranger l'ancien .exe dans backups/, puis installer le nouveau dans dist/ ;
  5. archiver dans backups/ les sources et le .exe de cette version.

Usage : .venv\\Scripts\\python.exe construire.py [--sans-tests]
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path

RACINE = Path(__file__).resolve().parent
NOM = "PurchaseKeeper"
ANCIEN_NOM = "InventaireDepenses"                 # jusqu'à la version 3.1
DIST = RACINE / "dist"
BACKUPS = RACINE / "backups"
PROVISOIRE = RACINE / "build" / "nouveau"
SOURCES = ("inventaire", "tests", "outils", "ressources", "main.py", "construire.py", "requirements.txt",
           "construire_mac.sh", "README.md", "LICENSE")
BACKUPS_GARDES = 6
# Le .exe se décompresse à chaque ouverture : ce que l'appli n'utilise jamais (dessin 3D, moteurs d'affichage de secours)
# n'y est pas mis, pour qu'elle s'ouvre plus vite.
INUTILES = ("opengl32sw.dll", "qdirect2d.dll", "qminimal.dll", "qtuiotouchplugin.dll", "Qt6Pdf.dll", "qpdf.dll")

# Bibliothèques rangées dans le .exe et sorties seulement après l'ouverture (voir inventaire/reserve.py).
RESERVE = ("tesserocr/", "tesserocr.libs/", "pymupdf/")
RECETTE = '''
def _reserve(a):
    """Chaque fichier devient un module Python qui ne contient que ses octets : le .exe ne le décompresse pas."""
    from PyInstaller.config import CONF
    codes = CONF["code_cache"][id(a.pure)]
    def ranger(nom, contenu, source):
        modele = compile("CONTENU = 'ici'", nom, "exec")
        assert "ici" in modele.co_consts
        codes[nom] = modele.replace(co_consts=tuple(contenu if c == "ici" else c for c in modele.co_consts))
        a.pure.append((nom, source, "PYMODULE"))
    gardes, ranges = [], []
    for b in a.binaries:
        (ranges if b[0].replace(chr(92), "/").startswith(@RESERVE@) else gardes).append(b)
    assert ranges, "réserve vide"
    a.binaries = gardes
    ranger("_reserve", tuple(b[0].replace(chr(92), "/") for b in ranges), ranges[0][1])
    for numero, b in enumerate(ranges):
        with open(b[1], "rb") as f:
            ranger(f"_reserve_{numero}", f.read(), b[1])


_reserve(a)
'''

sys.path.insert(0, str(RACINE))
from inventaire import VERSION  # noqa: E402


def etape(texte: str) -> None:
    print(f"\n=== {texte} ===", flush=True)


def lancer_tests() -> None:
    etape("1. Tests")
    resultat = subprocess.run([sys.executable, "-m", "pytest", "tests", "-q", "-p", "no:cacheprovider"], cwd=RACINE)
    if resultat.returncode != 0:
        sys.exit("Des tests échouent : compilation annulée, l'ancien .exe n'est pas touché.")


def compiler() -> Path:
    etape("2. Compilation PyInstaller (--noconsole --onefile)")
    shutil.rmtree(PROVISOIRE, ignore_errors=True)
    options = [
        "--noconsole", "--onefile",
        "--name", NOM, "--icon", str(RACINE / "ressources" / "icone.ico"),
        "--add-data", f"{RACINE / 'ressources' / 'tessdata'}{os.pathsep}ressources/tessdata",
        "--add-data", f"{RACINE / 'ressources' / 'icone.ico'}{os.pathsep}ressources",
        "--add-data", f"{RACINE / 'ressources' / 'illustrations'}{os.pathsep}ressources/illustrations",
        "--add-data", f"{RACINE / 'ressources' / 'police'}{os.pathsep}ressources/police",
        "--specpath", str(RACINE / "build"),
        # Bibliothèques qui chargent leurs modules à la demande : PyInstaller ne les voit pas tout seul.
        "--collect-submodules", "keyring.backends",
        # Chiffrement (1.6) : exports Excel protégés et ZIP AES, importés seulement au moment de l'export.
        "--collect-submodules", "msoffcrypto", "--hidden-import", "pyzipper",
        "--hidden-import", "cryptography.hazmat.primitives.kdf.argon2",
        # Modules lourds dont l'appli n'a pas besoin.
        "--exclude-module", "tkinter", "--exclude-module", "numpy", "--exclude-module", "PIL",
        "--exclude-module", "pytest", "--exclude-module", "PySide6.QtQml", "--exclude-module", "PySide6.QtQuick",
        "--exclude-module", "setuptools", "--exclude-module", "lxml", "--exclude-module", "qh3",
        "--exclude-module", "caldav", "--exclude-module", "icalendar", "--exclude-module", "niquests",
        str(RACINE / "main.py"),
    ]
    recette = RACINE / "build" / f"{NOM}.spec"
    if subprocess.run([sys.executable, "-m", "PyInstaller.utils.cliutils.makespec", *options], cwd=RACINE).returncode == 0:
        texte = recette.read_text(encoding="utf-8")
        assert texte.count("pyz = PYZ(") == 1
        recette.write_text(texte.replace("pyz = PYZ(", f"a.binaries = [b for b in a.binaries if b[0].replace(chr(92), "
                                         f"'/').rsplit('/', 1)[-1] not in {INUTILES!r}]\n"
                                         + RECETTE.replace("@RESERVE@", repr(RESERVE)) + "pyz = PYZ("), encoding="utf-8")
    commande = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--distpath", str(PROVISOIRE),
                "--workpath", str(RACINE / "build" / "travail"), str(recette)]
    if subprocess.run(commande, cwd=RACINE).returncode != 0:
        sys.exit("La compilation a échoué : l'ancien .exe n'est pas touché.")
    exe = PROVISOIRE / f"{NOM}.exe"
    print(f"{exe.name} : {exe.stat().st_size / 1_048_576:.1f} Mo")
    return exe


def essayer(exe: Path) -> dict:
    etape("3. Essai du nouveau .exe")
    with tempfile.TemporaryDirectory() as tmp:
        sortie = Path(tmp) / "captures"
        environnement = {**os.environ, "INVENTAIRE_DOSSIER": str(Path(tmp) / "donnees"),
                         "INVENTAIRE_LANGUE": "fr"}         # l'essai cherche les textes français
        environnement.pop("QT_QPA_PLATFORM", None)
        resultat = subprocess.run([str(exe), "--demo", "--autotest", str(sortie)], env=environnement, timeout=300)
        fichier = sortie / "rapport.json"
        if not fichier.exists():
            sys.exit(f"Le .exe n'a pas produit de rapport (code {resultat.returncode}) : l'ancien .exe est gardé.")
        rapport = json.loads(fichier.read_text(encoding="utf-8"))
        captures = RACINE / "build" / "captures_exe"
        shutil.rmtree(captures, ignore_errors=True)
        shutil.copytree(sortie, captures)
    if resultat.returncode != 0 or not rapport.get("reussi"):
        print(json.dumps(rapport.get("erreurs"), ensure_ascii=False, indent=2))
        sys.exit("Le nouveau .exe ne passe pas l'essai : l'ancien .exe est gardé.")
    print(f"{len(rapport['pages'])} pages et {len(rapport['dialogues'])} boîtes de dialogue affichées, "
          f"facture PDF lue ({rapport['facture_pdf']['methode']}), facture image lue ({rapport['facture_image']['methode']}).")
    print(f"OCR : {rapport['ocr'][1]}")
    if "ia_facture" in rapport:
        print(f"IA locale sans Ollama : {rapport['ia_sans_ollama']}")
        print(f"IA locale avec Ollama simulé : facture {rapport['ia_facture']['message']} · bilan : {rapport['ia_bilan']}")
    print(f"Captures d'écran du .exe : {captures}")
    return rapport


def installer(exe: Path) -> Path:
    etape("4. Mise en place (l'ancienne version est gardée)")
    DIST.mkdir(exist_ok=True)
    BACKUPS.mkdir(exist_ok=True)
    cible = DIST / f"{NOM}.exe"
    for ancien in (cible, DIST / f"{ANCIEN_NOM}.exe"):
        if not ancien.exists():
            continue
        date_ancien = datetime.fromtimestamp(ancien.stat().st_mtime).strftime("%Y-%m-%d_%H%M")
        garde = BACKUPS / f"{ancien.stem}_precedent_{date_ancien}.exe"
        try:
            shutil.move(str(ancien), str(garde))
        except PermissionError:
            sys.exit("L'ancien .exe est en cours d'utilisation : quittez l'appli (clic droit sur son icône près "
                     "de l'horloge, « Quitter ») puis relancez la compilation.")
        print(f"Version précédente gardée : {garde}")
    shutil.move(str(exe), str(cible))
    print(f"Nouvelle version : {cible}")
    return cible


def archiver(exe: Path, etiquette: str) -> None:
    etape("5. Archive de cette version")
    dossier = BACKUPS / f"{datetime.now():%Y-%m-%d_%H%M}_v{VERSION}_{etiquette}"
    dossier.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(dossier / "sources.zip", "w", zipfile.ZIP_DEFLATED) as archive:
        for nom in SOURCES:
            chemin = RACINE / nom
            fichiers = [chemin] if chemin.is_file() else sorted(chemin.rglob("*")) if chemin.is_dir() else []
            for fichier in fichiers:
                if fichier.is_file() and "__pycache__" not in fichier.parts:
                    archive.write(fichier, fichier.relative_to(RACINE).as_posix())
    shutil.copy2(exe, dossier / exe.name)
    print(f"Sources et .exe archivés dans : {dossier}")
    # On ne garde que les archives les plus récentes, mais jamais celles faites avant une mise à jour
    # (« avant-maj ») : ce sont les versions qui marchaient, à garder pour pouvoir revenir en arrière.
    versions = sorted(d for d in BACKUPS.iterdir() if d.is_dir() and "avant-maj" not in d.name)
    for ancien in versions[:-BACKUPS_GARDES]:
        shutil.rmtree(ancien, ignore_errors=True)
    precedents = sorted(BACKUPS.glob(f"{NOM}_precedent_*.exe"))
    for ancien in precedents[:-2]:
        ancien.unlink(missing_ok=True)


def main() -> None:
    if "--sans-tests" not in sys.argv:
        lancer_tests()
    nouveau = compiler()
    essayer(nouveau)
    exe = installer(nouveau)
    archiver(exe, "tests-ok")
    print(f"\nTerminé. Lancez : {exe}")


if __name__ == "__main__":
    main()
