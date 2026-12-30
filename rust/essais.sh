# Les essais du moteur, chacun de son côté en même temps : bash essais.sh
[ -f env.sh ] && . ./env.sh
cargo test --no-run > "$TEMP/pk_t.txt" 2>&1 </dev/null; grep "^error" -A6 "$TEMP/pk_t.txt"
X=$(grep -o "(.*exe)" "$TEMP/pk_t.txt" | tail -1 | tr -d '()' | tr '\\' '/')
for t in textes_dates coffre lecture_des extraction_et base_et controles_des ia_avec echanges_sauv; do ( timeout 100 "$X" $t --nocapture > "$TEMP/pk_$t.txt" 2>&1 </dev/null; echo "$t: $(grep -E 'test result|identiques|panicked|écarts' "$TEMP/pk_$t.txt" | cut -c1-110 | tr '\n' ' ')" ) & done; wait
