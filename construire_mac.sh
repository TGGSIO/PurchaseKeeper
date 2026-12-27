#!/bin/bash
# Fabrique PurchaseKeeper.app et son image disque (.dmg). À lancer sur un Mac : bash construire_mac.sh
set -euo pipefail
cd "$(dirname "$0")"
PY="${PYTHON:-python3}"
export QT_QPA_PLATFORM=offscreen

# Seulement des paquets déjà fabriqués : pip prend la dernière version prête pour cette puce
"$PY" -m pip install --quiet --only-binary :all: -r requirements.txt dmgbuild
rm -rf build/mac && mkdir -p build/mac dist
"$PY" outils/finitions_mac.py images build/mac

"$PY" -m PyInstaller --noconfirm --clean --onedir --noupx --windowed --name PurchaseKeeper \
  --icon "$PWD/build/mac/icone.icns" --osx-bundle-identifier com.tggsio.purchasekeeper \
  --add-data "$PWD/ressources/tessdata:ressources/tessdata" --add-data "$PWD/ressources/icone.ico:ressources" \
  --add-data "$PWD/ressources/illustrations:ressources/illustrations" --add-data "$PWD/ressources/police:ressources/police" \
  --distpath build/mac/appli --workpath build/mac/travail --specpath build/mac \
  --collect-submodules msoffcrypto --hidden-import pyzipper \
  --hidden-import cryptography.hazmat.primitives.kdf.argon2 \
  --exclude-module tkinter --exclude-module numpy --exclude-module PIL --exclude-module pytest \
  --exclude-module setuptools --exclude-module PySide6.QtQml --exclude-module PySide6.QtQuick main.py

APP=build/mac/appli/PurchaseKeeper.app
"$PY" outils/finitions_mac.py fiche "$APP"

# Signature locale, gratuite : obligatoire pour s'ouvrir sur une puce Apple
codesign --force --deep --sign - "$APP"
codesign --verify --deep --strict "$APP"

"$PY" outils/finitions_mac.py dmg "$APP" build/mac
