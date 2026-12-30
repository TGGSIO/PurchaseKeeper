"""Copie les 25 langues de l'appli (inventaire/langues/*.py) en JSON pour la version Rust.
À lancer depuis le dossier du projet : .venv\\Scripts\\python.exe -X utf8 rust\\outils\\langues.py"""
import json, pathlib, sys
sys.path.insert(0, ".")
from inventaire import langues
sortie = pathlib.Path("rust/langues"); sortie.mkdir(exist_ok=True)
for code in langues.LANGUES:
    if code == "fr": continue
    m = langues._charger(code)
    d = {"DEFAIRE": m.DEFAIRE, "REVENIR": m.REVENIR, "REGION": m.REGION, "MOIS": m.MOIS, "MOIS_COURTS": m.MOIS_COURTS,
         "JOURS": m.JOURS, "DATE_LONGUE": getattr(m, "DATE_LONGUE", "{0} {1} {2} {3}"), "TEXTES": m.TEXTES,
         "DONNEES": m.DONNEES, "MOTS": {k: list(v) for k, v in m.MOTS.items()}}
    autres = [n for n in dir(m) if n.isupper() and n not in d and n != "MAC"]
    if autres: print(code, "aussi :", autres)
    (sortie / f"{code}.json").write_text(json.dumps(d, ensure_ascii=False, indent=0), "utf-8", newline="\n")
print(len(list(sortie.glob("*.json"))), "langues")
