#!/bin/bash
# Installe l'image disque comme le ferait quelqu'un, dans un dossier à part, et essaie l'appli qui en sort.
set -uo pipefail
SORTIE="$1"; mkdir -p "$SORTIE"; BOITE="$(mktemp -d)"; rate=0
ok() { if [ "$1" = 0 ]; then echo "BON   $2"; else echo "RATE  $2"; rate=1; fi; }
hdiutil attach -nobrowse -readonly -mountpoint "$BOITE/dmg" dist/PurchaseKeeper_*.dmg >/dev/null; ok $? "image disque lisible"
[ -L "$BOITE/dmg/Applications" ]; ok $? "raccourci vers Applications"
cp -R "$BOITE/dmg/PurchaseKeeper.app" "$BOITE/"; hdiutil detach "$BOITE/dmg" >/dev/null
APPLI="$BOITE/PurchaseKeeper.app"; PROG="$APPLI/Contents/MacOS/PurchaseKeeper"
codesign --verify --deep --strict "$APPLI"; ok $? "signature locale"
file "$PROG"

reseau() {                                         # demande d'accès au réseau local : à quel moment ?
  log show --last 15m --style compact --predicate 'eventMessage CONTAINS[c] "local network" AND eventMessage CONTAINS[c] "purchasekeeper"' \
    > "$SORTIE/reseau_$1.txt" 2>&1; echo "réseau local, $1 : $(grep -ci purchasekeeper "$SORTIE/reseau_$1.txt") ligne(s)"; }

# Vraie ouverture, dans la langue du Mac, puis fermeture normale
export INVENTAIRE_DOSSIER="$BOITE/neuf"
debut=$(python3 -c 'import time; print(time.time())')
"$PROG" & P=$!
for i in $(seq 100); do pgrep -f "$PROG" >/dev/null && [ -d "$INVENTAIRE_DOSSIER/sauvegardes" ] && break; sleep .1; done
sleep 6; kill -0 $P; ok $? "appli ouverte"
screencapture -x "$SORTIE/fenetre.png"
"$PROG"; ok $? "une seule appli à la fois"
osascript -e 'tell application id "com.tggsio.purchasekeeper" to quit'
for i in $(seq 20); do kill -0 $P 2>/dev/null || break; sleep .5; done
! kill -0 $P 2>/dev/null; ok $? "quitter (Cmd+Q) ferme l'appli"
kill $P 2>/dev/null

reseau ouverture

# Toute l'appli : pages, fiches, facture PDF et facture en image, verrouillage
export INVENTAIRE_DOSSIER="$BOITE/essai"
INVENTAIRE_LANGUE=fr "$PROG" --demo --autotest "$SORTIE/autotest" & P=$!
for i in $(seq 200); do kill -0 $P 2>/dev/null || break; sleep 1; done
if kill -0 $P 2>/dev/null; then                    # bloqué : où ?
  sample $P 2 -file "$SORTIE/bloque.txt" >/dev/null 2>&1
  tail -n 60 "$SORTIE/autotest/blocage.txt"; ls -t "$SORTIE/autotest" | head -3
fi
kill $P 2>/dev/null; wait $P; ok $? "essai automatique de toute l'appli"
python3 - "$SORTIE/autotest/rapport.json" <<'P'
import json, sys
r = json.load(open(sys.argv[1], encoding="utf-8"))
print("pages", r["pages"], "| texte des images :", r["ocr"], "| erreurs", r["erreurs"])
P
ok $? "rapport écrit"

reseau essai

# L'appli fabriquée contient bien les autres langues
for c in tr ar ja; do
  INVENTAIRE_DOSSIER="$BOITE/l_$c" INVENTAIRE_LANGUE=$c "$PROG" --demo & P=$!
  sleep 9; kill -0 $P; ok $? "appli ouverte ($c)"; screencapture -x "$SORTIE/fenetre_$c.png"; kill $P 2>/dev/null; wait $P 2>/dev/null
done

# Alerte de garantie : une notification, puis le programme s'arrête
export INVENTAIRE_DOSSIER="$BOITE/alerte"; mkdir -p "$INVENTAIRE_DOSSIER"
python3 - "$INVENTAIRE_DOSSIER/config.json" <<'P'
import datetime, json, sys
json.dump({"alerte_garantie": 30, "garanties_fins": [str(datetime.date.today() + datetime.timedelta(days=5))]}, open(sys.argv[1], "w"))
P
"$PROG" --alerte; ok $? "alerte lancée"
for i in 1 2 3; do screencapture -x "$SORTIE/alerte_$i.png"; sleep 1.5; done
log show --last 1m --style compact --predicate 'process == "usernoted" OR process == "NotificationCenter" OR process == "osascript"' \
  > "$SORTIE/notification.txt" 2>&1
grep -q alertes_faites "$INVENTAIRE_DOSSIER/config.json"; ok $? "alerte donnée une fois"

cat "$BOITE"/*/journal.log 2>/dev/null && ok 1 "journal sans erreur" || ok 0 "journal sans erreur"
exit $rate
