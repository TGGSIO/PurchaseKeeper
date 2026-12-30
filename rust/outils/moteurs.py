"""Rassemble les moteurs PDF et reconnaissance de texte (MuPDF, Tesseract) depuis les paquets Python de requirements.txt.
Depuis la racine : python rust/outils/moteurs.py"""
import shutil
from importlib.util import find_spec
from pathlib import Path

ICI = Path(__file__).resolve().parent.parent
paquet = lambda nom: Path(find_spec(nom).origin).parent
moteurs = ICI / "moteurs"
(moteurs / "tessdata").mkdir(parents=True, exist_ok=True)
mupdf, tess, qt = paquet("pymupdf"), paquet("tesserocr"), paquet("PySide6")
for f in [mupdf / "mupdfcpp64.dll", *(tess.parent / "tesserocr.libs").glob("*.dll"), *(qt / f"{n}.dll" for n in ("msvcp140", "vcruntime140", "vcruntime140_1"))]:
    shutil.copy2(f, moteurs)
shutil.copy2(ICI.parent / "ressources/tessdata/fra.traineddata", moteurs / "tessdata")
shutil.copytree(mupdf / "mupdf-devel/include", ICI / "pont/include", dirs_exist_ok=True)
print(len(list(moteurs.glob("*.dll"))), "bibliothèques")
