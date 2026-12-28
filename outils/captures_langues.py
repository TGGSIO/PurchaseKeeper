"""Photographie les écrans et les deux dossiers PDF dans une langue, avec les vraies polices de l'ordinateur.

    python outils/captures_langues.py dossier code [sombre]      une langue, avec des achats inventés
    python outils/captures_langues.py dossier toutes             les 25, quatre à la fois

Écrit aussi les textes trop longs pour leur place et les polices prises dans les PDF.
"""

import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))


def toutes(sortie: str) -> int:
    from inventaire import langues

    def une(code: str) -> tuple[str, int, str]:
        try:
            r = subprocess.run([sys.executable, "-X", "utf8", __file__, sortie, code], capture_output=True, text=True,
                               encoding="utf-8", timeout=100)
            return code, r.returncode, r.stdout + (r.stderr[-1500:] if r.returncode else "")
        except subprocess.TimeoutExpired:
            return code, 1, "bloqué"

    with ThreadPoolExecutor(4) as fils:
        resultats = list(fils.map(une, langues.LANGUES))
    for code, retour, texte in resultats:
        print("RATE " if retour else "BON  ", code, texte.strip(), flush=True)
    return int(any(retour for _, retour, _ in resultats))


def photographier(sortie: Path, code: str, theme_voulu: str) -> None:
    os.environ["INVENTAIRE_DOSSIER"], os.environ["INVENTAIRE_LANGUE"] = tempfile.mkdtemp(prefix="inv_"), code
    sortie.mkdir(parents=True, exist_ok=True)
    from inventaire import langues
    langues.demarrer()
    from PySide6.QtCore import QEventLoop, Qt, QTimer
    from PySide6.QtGui import QFontMetricsF
    from PySide6.QtWidgets import QAbstractButton, QApplication, QLabel

    from inventaire import achats, chemins, demo, dossiers_pdf, sav
    from inventaire.base import Base
    from inventaire.paresseux import pymupdf
    from inventaire.ui import mouvement, theme
    from inventaire.ui.contexte import Contexte
    from inventaire.ui.controles import Flottant
    from inventaire.ui.dialogues import DialogueAchat
    from inventaire.ui.fenetre import Fenetre
    from inventaire.ui.ia import ServiceIA
    from inventaire.ui.traitement import TraitementFactures

    mouvement.force = False
    appli = QApplication([])
    theme.appliquer(appli, theme_voulu)
    theme.charger_police_pdf()
    db = Base(chemins.chemin_base())
    demo.remplir(db)
    ctx = Contexte(db)
    ctx.ia, ctx.traitement = ServiceIA(ctx), TraitementFactures(ctx)
    f = Fenetre(ctx)
    f.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    f.resize(1180, 760)
    f.show()

    def attendre(ms: int = 250) -> None:
        boucle = QEventLoop()
        QTimer.singleShot(ms, boucle.quit)
        boucle.exec()

    def photo(nom: str) -> None:
        attendre()
        assert f.grab().save(str(sortie / f"{code}_{nom}.png"))
        for w in f.findChildren(QLabel) + f.findChildren(QAbstractButton):
            image = isinstance(w, QLabel) and (w.wordWrap() or not w.pixmap().isNull())
            if w.isVisible() and w.text() and not image and type(w).__name__ != "BoutonIcone":
                large = QFontMetricsF(w.font()).horizontalAdvance(w.text().replace("&", ""))
                if large > w.width() + 1:
                    print(f"  trop long, {nom} : {large:.0f} > {w.width()} {w.text()!r}")

    for n, page in enumerate(("accueil", "achats", "factures", "garanties", "depenses", "parametres"), 1):
        f.aller(page)
        photo(f"{n}{page[:4]}")
    f.aller("achats")
    liste = f.pages["achats"].tableau
    liste.selectRow(0)
    assert liste.ident(), "aucune ligne choisie"
    fiche = DialogueAchat(f, ctx, liste.ident())
    fiche.ouvrir()
    attendre(500)
    photo("7fiche")
    fiche.reject()
    attendre()
    f.b_langue.click()
    photo("8menu")
    if Flottant.en_cours:
        Flottant.en_cours.fermer()

    ident = db.un("SELECT min(id) AS i FROM achats")["i"]
    for nom, dossier in (
            ("9panne", dossiers_pdf.panne(dossiers_pdf.preparer_panne(db, ident, sav.fiche_panne(db, ident)["message"]))),
            ("9assur", dossiers_pdf.assurance(dossiers_pdf.preparer(db, achats.possedes(db))))):
        pdf = pymupdf.open(stream=dossier.octets, filetype="pdf")
        pdf[0].get_pixmap(dpi=90).save(str(sortie / f"{code}_{nom}.png"))
        if nom == "9panne":                              # le nom de l'objet, sous le titre, est en gras
            _, police = max((s["size"], s["font"]) for b in pdf[0].get_text("dict")["blocks"] for l in b.get("lines", ())
                            for s in l["spans"] if "Dell" in s["text"])
            assert any(gras in police for gras in ("600", "700", "Bold", "Semibold")), f"pas en gras : {police}"
        print(f"  {nom} : {pdf.page_count} p., {len(dossier.octets) // 1024} Ko, {sorted({p[3] for p in pdf[0].get_fonts()})}")


if __name__ == "__main__":
    if sys.argv[2] == "toutes":
        sys.exit(toutes(sys.argv[1]))
    code_retour = 0
    try:
        photographier(Path(sys.argv[1]), sys.argv[2], (sys.argv[3:] or ["clair"])[0])
    except Exception:
        import traceback
        traceback.print_exc()
        code_retour = 1
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(code_retour)
