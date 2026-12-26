"""Français et anglais : dictionnaire complet, montants, mots de la base, écrans en anglais."""

import ast
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

from inventaire import langues
from inventaire.langues import en

RACINE = Path(__file__).resolve().parent.parent


@pytest.fixture
def anglais():
    langues.choisir("en")
    yield
    langues.choisir("fr")


def test_chaque_texte_a_sa_traduction():
    vus, manquants = set(), []
    for p in (RACINE / "inventaire").rglob("*.py"):
        for n in ast.walk(ast.parse(p.read_text(encoding="utf-8-sig"))):
            if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "tr" and isinstance(n.args[0], ast.Constant):
                vus.add(n.args[0].value)
                if n.args[0].value not in en.TEXTES:
                    manquants.append(f"{p.name}:{n.lineno} {n.args[0].value!r}")
    assert not manquants
    assert len(vus) > 900


def test_aucune_valeur_inventee_dans_une_traduction():
    for francais, anglais_ in en.TEXTES.items():
        assert set(re.findall(r"\{\d\}", anglais_)) <= set(re.findall(r"\{\d\}", francais)), anglais_


def test_francais_inchange_par_defaut():
    from inventaire.outils import euro, pluriel, pourcent
    assert langues.tr("Achats") == "Achats" and langues.donnee("en panne") == "en panne"
    assert langues.donnee(None) == "" and langues.origine("Espèces") == "Espèces"
    assert euro(1234.5).replace("\u202f", " ").replace("\xa0", " ") == "1 234,50 €"
    assert pluriel(0, "achat") == "0 achat" and pluriel(2, "achat") == "2 achats"
    assert pourcent(-5) == "−5\xa0%"


def test_montants_et_pluriels_anglais(anglais):
    from inventaire.outils import decimal, euro, lire_montant, lire_saisie, pluriel, pourcent
    assert euro(1234.5) == "€1,234.50" and euro(-3) == "−€3.00" and euro(None) == "—"
    assert euro(2000, False) == "€2,000" and pourcent(-5) == "−5%" and decimal(12.5) == "12.50"
    for valeur in (0.5, 12.0, 1234.0, 1234.56, 1234567.89, -45.9):
        assert lire_saisie(euro(valeur)) == valeur, valeur
        assert lire_saisie(decimal(valeur)) == valeur, valeur
    assert lire_saisie("1,234") == 1234 and lire_saisie("12,50") == 12.5
    assert lire_montant("1,234") == 1.234                   # la lecture des factures ne change pas avec la langue
    assert [pluriel(n, "achat") for n in (0, 1, 2)] == ["0 purchases", "1 purchase", "2 purchases"]


def test_mots_de_la_base_affiches_en_anglais_gardes_en_francais(anglais):
    from inventaire.achats import MOYENS_PAIEMENT
    from inventaire.base import CATEGORIES_DEFAUT, ETATS
    from inventaire.sav import STATUTS
    noms = [c[0] if isinstance(c, (tuple, list)) else c for c in CATEGORIES_DEFAUT]
    for mots in (noms, MOYENS_PAIEMENT, ETATS, STATUTS):
        for mot in mots:
            assert mot in en.DONNEES, mot
            assert langues.origine(langues.donnee(mot)) == mot
    assert langues.origine("Gardening") == "Gardening"


def test_langue_choisie_puis_langue_de_windows(monkeypatch, tmp_path):
    from inventaire import chemins
    monkeypatch.setenv("INVENTAIRE_DOSSIER", str(tmp_path))
    monkeypatch.delenv(langues.VAR_LANGUE, raising=False)
    try:
        monkeypatch.setattr(langues, "langue_de_windows", lambda: "en")
        langues.demarrer()
        assert langues.anglais()
        chemins.ecrire_config({"langue": "fr"})
        langues.demarrer()
        assert not langues.anglais()
    finally:
        langues.choisir("fr")


def test_ancien_dossier_des_donnees_garde(monkeypatch, tmp_path):
    from inventaire import chemins
    monkeypatch.delenv(chemins.VAR_DOSSIER_TEST, raising=False)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    assert chemins.dossier_base() == tmp_path / "PurchaseKeeper"
    (tmp_path / "InventaireDepenses").mkdir()
    assert chemins.dossier_base() == tmp_path / "InventaireDepenses"


SCRIPT = r'''
import sys
from inventaire import langues
langues.choisir("en")
from PySide6.QtWidgets import QApplication, QLabel, QAbstractButton
from inventaire import achats, chemins, demo, echanges, sav
from inventaire.base import Base
from inventaire.ui import mouvement, theme
from inventaire.ui.contexte import Contexte
from inventaire.ui.dialogues import DialogueAchat
from inventaire.ui.fenetre import Fenetre
from inventaire.ui.ia import ServiceIA
from inventaire.ui.traitement import TraitementFactures
mouvement.force = False
appli = QApplication([]); theme.appliquer(appli, "clair")
db = Base(chemins.chemin_base()); demo.remplir(db)
ctx = Contexte(db); ctx.ia = ServiceIA(ctx); ctx.traitement = TraitementFactures(ctx)
f = Fenetre(ctx)
textes = set()
for page in ("accueil", "achats", "factures", "garanties", "depenses", "parametres"):
    f.aller(page)
    textes |= {w.text() for w in f.findChildren(QLabel)} | {w.text() for w in f.findChildren(QAbstractButton)}
for mot in ("Home", "Purchases", "Invoices", "Warranties", "Spending", "Settings", "Data folder"):
    assert mot in textes, mot
for mot in ("Accueil", "Achats", "Factures", "Garanties", "Dépenses", "Réglages", "Annuler", "Enregistrer"):
    assert mot not in textes, mot

# Enregistrer une fiche en anglais ne traduit rien dans la base.
avant = [dict(a) for a in db.tous("SELECT * FROM achats ORDER BY id")]
for a in avant[:6]:
    d = DialogueAchat(f, ctx, a["id"]); d._enregistrer()
apres = [dict(a) for a in db.tous("SELECT * FROM achats ORDER BY id")]
for x, y in zip(avant, apres):
    x.pop("modifie_le"); y.pop("modifie_le")
    assert {c: v for c, v in x.items() if v != y[c] and (v or y[c])} == {}, x["nom"]
assert "Informatique" in {c["nom"] for c in db.categories()}
assert achats.lister(db, "computers")                          # recherche dans les deux langues

# Un export en anglais se réimporte avec les mots d'origine.
annee = int(avant[0]["date_achat"][:4])
nombre = echanges.exporter_csv(db, annee, sys.argv[1])
db2 = Base(chemins.dossier_base() / "deux.db")
rapport = echanges.importer_achats(db2, sys.argv[1])
assert rapport.importes == nombre and not rapport.erreurs, rapport
q = ("SELECT a.nom, a.prix_ttc, a.etat, a.en_ligne, a.moyen_paiement, c.nom AS categorie FROM achats a "
     "LEFT JOIN categories c ON c.id = a.categorie_id WHERE a.date_achat LIKE ? ORDER BY a.nom, a.prix_ttc")
un, deux = ([tuple(x or "" for x in l) for l in b.tous(q, (f"{annee}%",))] for b in (db, db2))
assert un == deux, [x for x in zip(un, deux) if x[0] != x[1]][:3]
print("REUSSI", flush=True)
f.inactivite.arreter()
import os
os._exit(0)
'''


def test_ecrans_et_base_en_anglais(tmp_path):
    """Dans un autre processus : les textes sont fixés au chargement."""
    (tmp_path / "d").mkdir()
    env = {**os.environ, "INVENTAIRE_DOSSIER": str(tmp_path / "d"), "QT_QPA_PLATFORM": "offscreen",
           "PYTHONPATH": str(RACINE), "PYTHONIOENCODING": "utf-8"}
    r = subprocess.run([sys.executable, "-X", "utf8", "-B", "-c", SCRIPT, str(tmp_path / "export.csv")], env=env,
                       cwd=RACINE, capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert "REUSSI" in r.stdout, r.stdout[-1500:] + r.stderr[-3000:]
