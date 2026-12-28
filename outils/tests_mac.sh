#!/bin/bash
# Lance les tests, un fichier par programme et trois à la fois. Un test bloqué est arrêté, et l'endroit est noté.
export QT_QPA_PLATFORM=offscreen SORTIE="$1/tests"; mkdir -p "$SORTIE"
ls tests/test_*.py | xargs -n1 -P3 bash -c '
  nom=$(basename "$0" .py)
  perl -e "alarm 400; exec @ARGV" python3 -m pytest "$0" -q -p no:cacheprovider -o faulthandler_timeout=50 \
    --basetemp "$(mktemp -d)/t" > "$SORTIE/$nom.txt" 2>&1
  code=$?; echo "$code $nom : $(tail -n 1 "$SORTIE/$nom.txt" | cut -c1-150)"; [ $code = 0 ] || touch "$SORTIE/rate"' 
[ ! -f "$SORTIE/rate" ] && exit 0
for f in "$SORTIE"/test_*.txt; do
  tail -n 1 "$f" | grep -q " passed" && ! tail -n 1 "$f" | grep -q failed && continue
  echo "=== $f"; tail -n 70 "$f"
done
rm -f "$SORTIE/rate"; exit 1
