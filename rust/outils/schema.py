"""Copie le schéma de la base (inventaire/base.py) dans src/schema.rs : une seule source, aucune faute de recopie."""
import pathlib, sys
sys.path.insert(0, ".")
from inventaire import base
f = pathlib.Path("rust/src/schema.rs")
r = lambda t: 'r##"' + t + '"##'
f.write_text("//! Schéma de la base, copié de l'appli habituelle par `outils/schema.py` : ne pas modifier à la main.\n\n"
    f"pub const VERSION_SCHEMA: i64 = {base.VERSION_SCHEMA};\n"
    f"pub const CATEGORIES_DEFAUT: [(&str, i64); {len(base.CATEGORIES_DEFAUT)}] = [" + ", ".join(f'("{n}", {t})' for n, t in base.CATEGORIES_DEFAUT) + "];\n"
    f"pub const ETATS: [&str; {len(base.ETATS)}] = {str(base.ETATS).replace(chr(39), chr(34))};\n"
    f"pub const SCHEMA: &str = {r(base.SCHEMA)};\n"
    f"pub const MIGRATIONS: [(i64, &str); {len(base.MIGRATIONS)}] = [\n" + ",\n".join(f"({n}, {r(t)})" for n, t in sorted(base.MIGRATIONS.items())) + ",\n];\n", "utf-8", newline="\n")
