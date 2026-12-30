# bash essais/langues.sh <dossier d'essai> <dossier de sortie> langue… : cinq langues à la fois
D="$1"; O="$2"; shift 2; mkdir -p "$O"
une() { rm -rf "$O/d_$1"; cp -r "$D" "$O/d_$1"; node essais/fenetre.mjs "$O/d_$1" "[[\"$O/$1_a.pdf\"],[\"$O/$1_p.pdf\"]]" essais/langues.js "$O/$1.png" "$1" > "$O/$1.txt" 2>&1 </dev/null; rm -rf "$O/d_$1"; }
for l in "$@"; do une "$l" & while [ "$(jobs -r | wc -l)" -ge 5 ]; do wait -n; done; done; wait
cat $(for l in "$@"; do echo "$O/$l.txt"; done)
