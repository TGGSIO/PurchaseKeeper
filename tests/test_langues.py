"""Vingt-cinq langues : dictionnaires complets, montants, mots de la base, écrans traduits."""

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
TRADUITES = dict(zip([c for c in langues.LANGUES if c != "fr"], langues.modules()))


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


@pytest.mark.parametrize("code", TRADUITES)
def test_dictionnaires_complets_et_sans_valeur_inventee(code):
    module = TRADUITES[code]
    for nom in ("TEXTES", "DONNEES", "MOTS"):
        assert list(getattr(module, nom)) == list(getattr(en, nom)), nom
    assert [len(x) for x in (module.MOIS, module.MOIS_COURTS, module.JOURS)] == [12, 12, 7]
    assert len(set(module.DONNEES.values())) == len(module.DONNEES)
    for mot, formes in module.MOTS.items():
        assert len(formes) in (1, len(module.MOTS["achat"])) and all(f.strip() for f in formes), mot
    for francais, traduit in module.TEXTES.items():
        assert traduit.strip(), francais
        assert set(re.findall(r"\{\d\}", traduit)) <= set(re.findall(r"\{\d\}", francais)), traduit
        assert "{0}" in traduit or "{0}" not in francais, traduit
        assert francais[-1:].isspace() == traduit[-1:].isspace(), traduit       # bouts de phrase collés
        assert francais.count("\n") == traduit.count("\n"), traduit


@pytest.mark.parametrize("code", TRADUITES)
def test_mots_de_la_base_dans_chaque_langue(code):
    from inventaire.achats import MOYENS_PAIEMENT
    from inventaire.base import CATEGORIES_DEFAUT, ETATS
    from inventaire.sav import STATUTS
    langues.choisir(code)
    try:
        noms = [c[0] if isinstance(c, (tuple, list)) else c for c in CATEGORIES_DEFAUT]
        for mot in (*noms, *MOYENS_PAIEMENT, *ETATS, *STATUTS):
            assert mot in TRADUITES[code].DONNEES, mot
            assert langues.origine(langues.donnee(mot)) == mot
        dit = {mot: langues.donnee(mot) for mot in (*noms, *MOYENS_PAIEMENT, *ETATS)}
    finally:
        langues.choisir("fr")
    for mot, traduit in dit.items():                        # relu après être revenu au français
        assert langues.origine_partout(traduit) == mot


@pytest.mark.parametrize("code, mille, moins", [("es", "1.234,50 €", "−5 %"), ("de", "1.234,50 €", "−5 %"),
                                                ("it", "1.234,50 €", "−5%")])
def test_montants_espagnol_allemand_italien(code, mille, moins):
    from inventaire.outils import decimal, euro, lire_montant, lire_saisie, pourcent
    langues.choisir(code)
    try:
        assert euro(1234.5).replace("\xa0", " ") == mille and pourcent(-5).replace("\xa0", " ") == moins
        for valeur in (0.5, 12.0, 1234.0, 1234.56, 1234567.89, -45.9):
            assert lire_saisie(euro(valeur)) == valeur and lire_saisie(decimal(valeur)) == valeur, valeur
        assert lire_saisie("1.234") == 1234 and lire_saisie("12.50") == 12.5 and lire_saisie("0.500") == 0.5
        assert lire_montant("1.234") == 1.234               # la lecture des factures ne change pas avec la langue
    finally:
        langues.choisir("fr")


@pytest.mark.parametrize("code", langues.LANGUES)
def test_montant_ecrit_puis_relu_dans_chaque_langue(code):
    from inventaire.outils import decimal, euro, lire_saisie
    langues.choisir(code)
    try:
        for valeur in (0.5, 12.0, 999.99, 1234.0, 1234.56, 1234567.89, -45.9):
            assert lire_saisie(euro(valeur)) == valeur and lire_saisie(decimal(valeur)) == valeur, euro(valeur)
    finally:
        langues.choisir("fr")


@pytest.mark.parametrize("code, attendu", [("ru", [0, 1, 1, 2, 2, 0, 1]), ("uk", [0, 1, 1, 2, 2, 0, 1]),
                                           ("pl", [0, 1, 1, 2, 2, 2, 1]), ("ar", [0, 1, 2, 2, 3, 3, 3]),
                                           ("ja", [0, 1, 1, 1, 1, 1, 1])])
def test_formes_des_mots(code, attendu):
    langues.choisir(code)
    try:
        assert [langues.forme(n) for n in (1, 2, 4, 5, 11, 21, 22)] == attendu
        for n in (0, 1, 2, 5, 11, 100, 103):
            for mot in en.MOTS:
                dit = langues.compter(n, mot)
                assert "{" not in dit and (str(n) in dit or code == "ar" and n in (1, 2))
    finally:
        langues.choisir("fr")


def test_aucune_langue_ne_prend_la_place_d_une_fonction():
    """« langues/tr.py » (turc) remplaçait la fonction tr() dès que toutes les langues étaient lues."""
    langues.modules()
    assert langues.tr("Achats") == "Achats"
    fonctions = {n for n in vars(langues) if callable(getattr(langues, n))}
    assert not fonctions & {p.stem for p in (RACINE / "inventaire" / "langues").glob("*.py")}


@pytest.mark.parametrize("code", ["ar", "fa", "ur"])
def test_feuille_de_style_retournee(code):
    """Une règle abîmée en changeant de côté, et Qt refuse toute la feuille : l'appli perd son style."""
    from inventaire.ui import theme
    normale = theme._sens(theme._STYLE)
    langues.choisir(code)
    try:
        retournee = theme._sens(theme._STYLE)
    finally:
        langues.choisir("fr")
    assert "padding: 0 8px 0 24px;" in retournee and "text-align: left" not in retournee
    assert re.findall(r"[{};]|[a-z-]+: ", retournee.replace("border-left", "border-right")) == \
        re.findall(r"[{};]|[a-z-]+: ", normale)


def test_noms_et_numeros_dans_une_phrase_arabe():
    langues.choisir("ar")
    try:
        assert langues.se_lit_a_l_envers("الضمان") and langues.se_lit_a_l_envers("Amazon, الضمان")
        assert not langues.se_lit_a_l_envers("Sony WH-1000XM5") and not langues.se_lit_a_l_envers("2026-1234")
        assert "\u20662026-1234\u2069" in langues.tr("Facture {0}", "2026-1234")
        assert langues.compter(1, "facture") == "فاتورة واحدة" and langues.compter(5, "facture").startswith("5")
    finally:
        langues.choisir("fr")


def test_allemand_garde_les_majuscules_des_noms():
    langues.choisir("de")
    try:
        assert langues.majuscule(langues.donnee("en service")) == "In Gebrauch"
        assert langues.minuscules("Versand") == "Versand"
    finally:
        langues.choisir("fr")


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


def test_langue_de_windows_connue_ou_anglais(monkeypatch, comme_windows):
    class Noyau:
        numero = 0
        def GetUserDefaultUILanguage(self):                  # noqa: N802
            return self.numero
    noyau = Noyau()
    monkeypatch.setattr(langues.ctypes, "windll", type("W", (), {"kernel32": noyau})(), raising=False)
    for numero, code in ((0x040C, "fr"), (0x0C0A, "es"), (0x0407, "de"), (0x0810, "it"), (0x0409, "en"), (0x0416, "pt"),
                         (0x0419, "ru"), (0x0804, "zh"), (0x0404, "zh"), (0x3801, "ar"), (0x0464, "tl"), (0x041D, "en")):
        noyau.numero = numero
        assert langues.langue_de_windows() == code


def test_ancien_dossier_des_donnees_garde(monkeypatch, tmp_path, comme_windows):
    from inventaire import chemins
    monkeypatch.delenv(chemins.VAR_DOSSIER_TEST, raising=False)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    assert chemins.dossier_base() == tmp_path / "PurchaseKeeper"
    (tmp_path / "InventaireDepenses").mkdir()
    assert chemins.dossier_base() == tmp_path / "InventaireDepenses"


SCRIPT = r'''
import sys
from inventaire import langues
code = sys.argv[2]
langues.choisir(code)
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
appli = QApplication([])
from inventaire.ui import envers
envers.installer(appli); theme.appliquer(appli, "clair")
db = Base(chemins.chemin_base()); demo.remplir(db)
ctx = Contexte(db); ctx.ia = ServiceIA(ctx); ctx.traitement = TraitementFactures(ctx)
f = Fenetre(ctx)
textes = set()
for page in ("accueil", "achats", "factures", "garanties", "depenses", "parametres"):
    f.aller(page)
    textes |= {w.text() for w in f.findChildren(QLabel)} | {w.text() for w in f.findChildren(QAbstractButton)}
if code == "en":
    for mot in ("Home", "Purchases", "Invoices", "Warranties", "Spending", "Settings", "Data folder"):
        assert mot in textes, mot
for mot in ("Accueil", "Achats", "Factures", "Garanties", "Dépenses", "Réglages", "Annuler", "Enregistrer"):
    if (code, mot) != ("nl", "Garanties"):                      # même mot en néerlandais
        assert langues.tr(mot) != mot and mot not in textes, mot
assert f.b_langue.text() == code.upper()

if langues.de_droite_a_gauche():
    from inventaire.ui.composants import ChampDate
    liste = f.pages["achats"].tableau
    f.aller("achats"); f.show(); appli.processEvents(); liste.selectRow(1)          # la liste se remplit en s'affichant
    assert liste.currentRow() == 1 and liste.ident()
    assert ChampDate("2026-12-28").edition.text() == "28/12/2026" and ChampDate("2026-12-28").valeur() == "2026-12-28"

# Enregistrer une fiche en anglais ne traduit rien dans la base.
avant = [dict(a) for a in db.tous("SELECT * FROM achats ORDER BY id")]
for a in avant[:6]:
    d = DialogueAchat(f, ctx, a["id"]); d._enregistrer()
apres = [dict(a) for a in db.tous("SELECT * FROM achats ORDER BY id")]
for x, y in zip(avant, apres):
    x.pop("modifie_le"); y.pop("modifie_le")
    assert {c: v for c, v in x.items() if v != y[c] and (v or y[c])} == {}, x["nom"]
assert "Informatique" in {c["nom"] for c in db.categories()}
assert achats.lister(db, langues.donnee("Informatique").lower())                          # recherche dans les deux langues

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


@pytest.mark.parametrize("code", TRADUITES)
def test_ecrans_et_base_traduits(tmp_path, code):
    """Dans un autre processus : les textes sont fixés au chargement."""
    (tmp_path / "d").mkdir()
    env = {**os.environ, "INVENTAIRE_DOSSIER": str(tmp_path / "d"), "QT_QPA_PLATFORM": "offscreen",
           "PYTHONPATH": str(RACINE), "PYTHONIOENCODING": "utf-8"}
    r = subprocess.run([sys.executable, "-X", "utf8", "-B", "-c", SCRIPT, str(tmp_path / "export.csv"), code], env=env,
                       cwd=RACINE, capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert "REUSSI" in r.stdout, r.stdout[-1500:] + r.stderr[-3000:]


@pytest.mark.parametrize("code", TRADUITES)
def test_choix_de_fichier_ouvert_dans_toutes_les_langues(tmp_path, monkeypatch, code):
    """Le dossier Documents porte un nom traduit à l'écran, mais pas sur le disque."""
    from PySide6.QtWidgets import QApplication
    from inventaire import chemins
    from inventaire.ui.choix_fichier import PanneauChoixFichier, documents
    monkeypatch.setenv(chemins.VAR_DOSSIER_TEST, str(tmp_path))
    assert QApplication.instance() or QApplication([])
    langues.choisir(code)
    try:
        assert documents().is_dir()
        panneau = PanneauChoixFichier("x", (".pdf",))
        assert panneau.dossier_actuel.text() == str(documents())
        panneau._parent()
        assert panneau.dossier_actuel.text() == str(documents().parent)
        assert not [p.name for p in (RACINE / "inventaire").rglob("*.py")
                    if '/ tr("Documents")' in p.read_text(encoding="utf-8")]
    finally:
        langues.choisir("fr")


LARGEURS = r'''
import os, sys
from pathlib import Path
from inventaire import langues
langues.choisir(sys.argv[2])
import pymupdf
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QAbstractButton, QApplication, QScrollArea, QSplitter
from inventaire import chemins
from inventaire.base import Base
from inventaire.factures import decoupage, lecture
from inventaire.factures.extraction import extraire
from inventaire.ui import mouvement, theme
from inventaire.ui.contexte import Contexte
from inventaire.ui.decoupage import PageDecoupage
from inventaire.ui.fenetre import Fenetre
from inventaire.ui.ia import ServiceIA
from inventaire.ui.pages.factures import DialogueVerification
from inventaire.ui.traitement import TraitementFactures
mouvement.force = False
appli = QApplication([])
from inventaire.ui import envers
envers.installer(appli); theme.appliquer(appli, "clair")
ctx = Contexte(Base(chemins.chemin_base())); ctx.ia = ServiceIA(ctx); ctx.traitement = TraitementFactures(ctx)
f = Fenetre(ctx)
f.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)              # vraies polices, mais rien à l'écran
f.resize(f.minimumSize()); f.show()
pdf = Path(sys.argv[1]); d = pymupdf.open()
texte = "Boulanger\\nFacture N BL-2026-88771\\nDate 21/06/2026\\nCasque audio Sony 1 99,99 99,99\\nTotal TTC 99,99"
for _ in range(3):                                      # trois pages : les flèches prennent aussi de la place
    d.new_page().insert_text((60, 60), texte)
d.save(pdf); d.close()
lu = lecture.Lecture(texte, "ocr", 3)
for cree in (lambda: DialogueVerification(None, ctx, pdf, lu, extraire(texte), "e"),
             lambda: PageDecoupage(None, ctx, pdf, lu, decoupage.decouper(texte), "e")):
    page = cree(); page.ouvrir()
    for _ in range(20):
        appli.processEvents()
    nom = type(page).__name__
    if len(sys.argv) > 3:
        f.grab().save(sys.argv[3] + nom + ".png")
    separateur = page.findChild(QSplitter)
    zone = separateur.widget(0)
    assert isinstance(zone, QScrollArea)
    assert zone.widget().width() <= zone.viewport().width(), (nom, zone.widget().width(), zone.viewport().width())
    assert separateur.width() <= page.width() <= f.width() and page.minimumSizeHint().width() <= page.width(), (
        nom, separateur.width(), page.width(), page.minimumSizeHint().width())
    for b in page.findChildren(QAbstractButton):
        if b.isVisible() and b.text():
            assert b.width() >= b.minimumSizeHint().width(), (nom, b.text())
    page.message.setText("x" * 20)
    assert page.message.isVisible()
    page.message.setText("")
    assert not page.message.isVisible()
    page.reject()
print("REUSSI", flush=True)
f.inactivite.arreter()
os._exit(0)
'''


@pytest.mark.parametrize("code", ["fr", *TRADUITES])
def test_verifier_et_decouper_tiennent_dans_la_plus_petite_fenetre(tmp_path, code):
    """Les textes sont plus longs dans certaines langues : la page ne doit jamais être coupée sur le côté."""
    (tmp_path / "d").mkdir()                                          # sans « offscreen », qui n'a pas toutes les polices
    env = {**os.environ, "INVENTAIRE_DOSSIER": str(tmp_path / "d"),
           "PYTHONPATH": str(RACINE), "PYTHONIOENCODING": "utf-8"}
    env.pop("QT_QPA_PLATFORM", None)
    r = subprocess.run([sys.executable, "-X", "utf8", "-B", "-c", LARGEURS, str(tmp_path / "f.pdf"), code], env=env,
                       cwd=RACINE, capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert "REUSSI" in r.stdout, r.stdout[-1500:] + r.stderr[-3000:]
