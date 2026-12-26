"""Captures d'écran de chaque page de l'appli, avec des données d'EXEMPLE dans un dossier de test.

    set INVENTAIRE_DOSSIER=<dossier de test vide>
    .venv\\Scripts\\python.exe outils\\captures.py <dossier des captures>

Refuse de tourner sans INVENTAIRE_DOSSIER : les vraies données ne sont jamais ouvertes ni modifiées.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def principal() -> int:
    from inventaire import chemins
    if not os.environ.get(chemins.VAR_DOSSIER_TEST):
        print("Refusé : définissez INVENTAIRE_DOSSIER (dossier de test) pour ne jamais toucher aux vraies données.")
        return 1
    sortie = Path(sys.argv[1] if len(sys.argv) > 1 else "captures")
    sortie.mkdir(parents=True, exist_ok=True)

    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    from inventaire import demo
    from inventaire.base import Base
    from inventaire.ui import theme
    from inventaire.ui.contexte import Contexte
    from inventaire.ui.fenetre import MENU, Fenetre
    from inventaire.ui.ia import ServiceIA
    from inventaire.ui.traitement import TraitementFactures

    appli = QApplication(sys.argv[:1])
    theme.appliquer(appli, os.environ.get("THEME", "sombre"))
    db = Base(chemins.chemin_base())              # dossier de test, sans mot de passe
    demo.remplir(db)
    ctx = Contexte(db)
    ctx.ia = ServiceIA(ctx)
    ctx.traitement = TraitementFactures(ctx)
    fenetre = Fenetre(ctx)
    fenetre.resize(1400, 880)
    fenetre.show()
    etapes = [ident for ident, *_ in MENU]
    faites: list[Path] = []

    def attendre(ms: int = 400) -> None:
        from PySide6.QtCore import QEventLoop
        boucle = QEventLoop()
        QTimer.singleShot(ms, boucle.quit)
        boucle.exec()

    def capturer() -> None:
        for numero, ident in enumerate(etapes, start=1):
            fenetre.aller(ident)
            attendre()
            fichier = sortie / f"{numero}_{ident}.png"
            fenetre.grab().save(str(fichier))
            faites.append(fichier)
        # La fiche d'un achat (panneau dans la fenêtre)
        fenetre.aller("achats")
        page = fenetre.pages["achats"]
        page.tableau.selectRow(0)
        ident = page.tableau.ident()
        from inventaire.ui.dialogues import DialogueAchat
        fiche = DialogueAchat(fenetre, ctx, ident)
        fiche.ouvrir()
        attendre(600)
        fichier = sortie / f"{len(etapes) + 1}_fiche_achat.png"
        fenetre.grab().save(str(fichier))
        faites.append(fichier)
        fiche.reject()
        # Le choix de fichier dans la fenêtre (à la place de la fenêtre Windows)
        from inventaire.ui.choix_fichier import PanneauChoixFichier
        choix = PanneauChoixFichier("Ajouter des factures", (".pdf", ".jpg", ".jpeg", ".png"), plusieurs=True)
        choix.ouvrir()
        attendre(900)
        fichier = sortie / f"{len(etapes) + 2}_choix_fichier.png"
        fenetre.grab().save(str(fichier))
        faites.append(fichier)
        choix.reject()
        # Recherche depuis l'en-tête
        fenetre.entete.recherche.setText("dell")
        attendre()
        fichier = sortie / f"{len(etapes) + 3}_recherche.png"
        fenetre.grab().save(str(fichier))
        faites.append(fichier)
        appli.quit()

    QTimer.singleShot(800, capturer)
    appli.exec()
    db.fermer()
    print("\n".join(str(f) for f in faites))
    return 0


if __name__ == "__main__":
    sys.exit(principal())
