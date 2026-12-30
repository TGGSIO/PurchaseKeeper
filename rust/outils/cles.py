"""Textes de l'appli qui n'ont pas de traduction : tr!("…") dans src/, tr("…") dans web/js/."""
import glob, json, re, sys
sys.stdout.reconfigure(encoding="utf-8")
d = json.load(open("langues/en.json", encoding="utf-8"))
textes = d["TEXTES"]
manque = set()
def ajoute(f, k):
    k = re.sub(r"\\\n\s*", "", k)
    k = re.sub(r"\\u\{([0-9a-f]+)\}", lambda m: chr(int(m[1], 16)), k)
    k = k.replace("\\n", "\n").replace('\\"', '"').replace("\\\\", "\\")
    if k not in textes: manque.add((f.replace("\\", "/"), k))
for f in glob.glob("src/**/*.rs", recursive=True):
    for m in re.finditer(r'\btr!\(\s*"((?:[^"\\]|\\.)*)"', open(f, encoding="utf-8").read(), re.S): ajoute(f, m[1])
for f in glob.glob("web/js/*.js"):
    for m in re.finditer(r'\btr\(\s*"((?:[^"\\]|\\.)*)"', open(f, encoding="utf-8").read(), re.S): ajoute(f, m[1])
for x in sorted(manque): print(x)
print(len(manque), "sans traduction")
