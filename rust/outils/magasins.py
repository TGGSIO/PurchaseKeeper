"""Écrit src/factures/magasins.rs d'après l'appli habituelle (à lancer depuis le dossier du projet)."""
import sys, json, pathlib
sys.path.insert(0, ".")
from inventaire.factures import magasins_connus as m, extraction as x, resume_commande as rc
from inventaire import colis, suggestions
def r(s):
    return f'r"{s}"' if '"' not in s else f'r#"{s}"#'
o = ["//! Grands magasins reconnus sur les factures. Les noms qui sont aussi des mots courants (But, Action, Orange, Free…) ne",
 "//! sont reconnus que par leur site ou leur raison sociale. Écrit d'après l'appli habituelle par outils/magasins.py.", "",
 "/// (nom, motifs cherchés dans le texte en minuscules sans accents, site, vend uniquement à distance)",
 "pub const MAGASINS: &[(&str, &[&str], &str, bool)] = &["]
for k in m.MAGASINS: o.append(f'    ({json.dumps(k.nom, ensure_ascii=False)}, &[{", ".join(r(z) for z in k.motifs)}], "{k.site}", {str(k.en_ligne).lower()}),')
o += ["];", "", "/// (catégorie proposée, mots qui la désignent) : les plus précis d'abord.", "pub const CATEGORIES: &[(&str, &str)] = &["]
for n, z in suggestions._REGLES: o.append(f'    ("{n}", {r(z)}),')
o += ["];", "", "pub const PAIEMENTS: &[(&str, &str)] = &["]
for n, z in x._PAIEMENTS: o.append(f'    ("{n}", {r(z)}),')
o += ["];", ""]
pathlib.Path("rust/src/factures/magasins.rs").write_text("\n".join(o), "utf8", newline="\n")
