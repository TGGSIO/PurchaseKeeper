# Fabrique le programme complet dans PurchaseKeeper/ : bash fabriquer.sh   (moteurs/ : voir outils/moteurs.py)
set -e
[ -f env.sh ] && . ./env.sh
export CARGO_TARGET_DIR="${CARGO_TARGET_DIR:-target}"
# Aucun chemin de ce PC dans le programme
R="$(cygpath -m "${CARGO_HOME:-$HOME/.cargo}")"; I="$(cygpath -m "$PWD")"
export CARGO_ENCODED_RUSTFLAGS="$(printf '%s\037%s\037%s\037%s' "--remap-path-prefix=${R//\//\\}=cargo" "--remap-path-prefix=$R=cargo" "--remap-path-prefix=$I=." "--remap-path-prefix=${I//\//\\}=.")"
J="${TEMP:-/tmp}/pk_r.txt"
cargo build --release > "$J" 2>&1 < /dev/null || { grep -A8 "^error" "$J"; exit 1; }
mkdir -p PurchaseKeeper
cp "$CARGO_TARGET_DIR/release/PurchaseKeeper.exe" PurchaseKeeper/
cp "$(find "$CARGO_TARGET_DIR/release" -path '*webview2-com-sys*' -path '*x64/WebView2Loader.dll' | head -1)" PurchaseKeeper/
cp -ru moteurs PurchaseKeeper/
for d in . ../version_github; do [ -f "$d/LICENSE" ] && cp "$d/LICENSE" PurchaseKeeper/ && break; done
[ -f COPYING-MuPDF.txt ] && cp COPYING-MuPDF.txt PurchaseKeeper/
python3 outils/licences.py PurchaseKeeper/THIRD-PARTY.txt
du -sh PurchaseKeeper; ls PurchaseKeeper
