# PurchaseKeeper in Rust (beta)

The same look and the same features as PurchaseKeeper 3.6, with the engine rewritten in Rust. Windows only for now. The main version stays the Python one, on the [main page](https://github.com/TGGSIO/PurchaseKeeper).

**Download**: [v3.6.0-rust-beta](https://github.com/TGGSIO/PurchaseKeeper/releases/tag/v3.6.0-rust-beta)

## Build it

You need Rust with the `x86_64-pc-windows-gnu` target, MinGW-w64 (`gcc`, `windres` and `as` in the PATH), Python 3 and Git Bash.

1. At the root of this repository, run `pip install -r requirements.txt`, then `python rust/outils/moteurs.py`. It copies the PDF and text recognition engines (MuPDF and Tesseract) from the Python packages.
2. In `rust/`, run `bash fabriquer.sh`. The app is in `rust/PurchaseKeeper/`.

To compare it with the Python version, run `python -X utf8 outils/creer_factures_exemple.py` and `python -X utf8 rust/essais/attendus.py` at the root, then `bash essais.sh` in `rust/`.

## How it works

- `web/` and `langues/`: the interface and its 25 languages.
- `src/`: the window (WebView2), the encrypted database, invoice reading, and everything the page can ask for.
- `pont/`: a small bridge in C to MuPDF.
- `essais/`: scripts that compare the engine with the Python version, or drive the real window. They only use made-up data.

The code is released under the [MIT license](LICENSE). The downloadable app also contains MuPDF, which is under the [AGPL](COPYING-MuPDF.txt): if you distribute the app, or a changed version of it, you must also make its full source code available.
