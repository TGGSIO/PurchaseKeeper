"""Écrit la liste des projets inclus : python outils/licences.py <fichier> (depuis ce dossier-ci, cargo dans le PATH)."""
import json, subprocess, sys
m = json.loads(subprocess.run(["cargo", "metadata", "--format-version", "1", "--locked", "--filter-platform", "x86_64-pc-windows-gnu"], capture_output=True, check=True, encoding="utf-8").stdout)
graphe = {n["id"]: [d["pkg"] for d in n["deps"] if any(k["kind"] is None for k in d["dep_kinds"])] for n in m["resolve"]["nodes"]}
pris, reste = set(), [m["resolve"]["root"]]
while reste:
    x = reste.pop()
    if x not in pris: pris.add(x); reste += graphe[x]
lignes = sorted(f"- {p['name']} {p['version']}, {p['license'] or 'see its page'}, {p['repository'] or 'https://crates.io/crates/' + p['name']}" for p in m["packages"] if p["id"] in pris and p["source"])
open(sys.argv[1], "w", encoding="utf-8", newline="\n").write("""The code of PurchaseKeeper is released under the MIT license (see LICENSE). It includes these projects, as published by their authors.

Because MuPDF is under the AGPL, anyone who shares this app, or a changed version of it, must also make its full source code available.
Source code of this version: https://github.com/TGGSIO/PurchaseKeeper/tree/rust/rust

In the moteurs folder:
- MuPDF (mupdfcpp64.dll, from PyMuPDF 1.26.7), GNU AGPL 3.0 (see COPYING-MuPDF.txt), https://github.com/pymupdf/PyMuPDF and https://mupdf.com
- Tesseract, Apache-2.0, https://github.com/tesseract-ocr/tesseract
- Tesseract French model (fra.traineddata), Apache-2.0, https://github.com/tesseract-ocr/tessdata_best
- Leptonica, BSD-2-Clause, https://github.com/DanBloomberg/leptonica
- libjpeg-turbo, libpng, libtiff, giflib, libwebp, OpenJPEG, LERC, libdeflate, zlib, Zstandard, LZ4, bzip2, XZ Utils (liblzma), libarchive, libxml2, libiconv, ICU, curl, libssh2, libpsl and OpenSSL, taken from tesserocr 2.13.0, each under its own license: https://github.com/simonflueckiger/tesserocr-windows_build
- Microsoft Visual C++ runtime (msvcp140, vcruntime140)

Font: Inter, OFL, https://rsms.me/inter/
WebView2Loader.dll: Microsoft, https://developer.microsoft.com/microsoft-edge/webview2/

Rust libraries:
""" + "\n".join(lignes) + "\n")
print(len(lignes), "bibliothèques Rust")
