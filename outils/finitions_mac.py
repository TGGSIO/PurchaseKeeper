"""Finitions de la version Mac, appelées par construire_mac.sh.

    images <dossier>          icône (.icns) et fond de l'image disque
    fiche <appli.app>         nom, version et textes demandés par macOS (Info.plist)
    dmg <appli.app> <dossier> image disque avec le raccourci vers Applications, dans dist/
"""

from __future__ import annotations

import os
import platform
import plistlib
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))
from inventaire import VERSION  # noqa: E402
from inventaire.langues import LANGUES  # noqa: E402

LARGEUR, HAUTEUR = 600, 380


def images(dossier: Path) -> None:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QPointF, QRectF, Qt
    from PySide6.QtGui import QColor, QFont, QFontDatabase, QImage, QPainter, QPen, QPolygonF
    from PySide6.QtWidgets import QApplication
    from inventaire.ui import logo
    appli = QApplication.instance() or QApplication([])
    logo.ecrire_icns(dossier / "icone.icns")
    familles = []
    for police in (RACINE / "ressources" / "police").rglob("inter-latin.ttf"):
        familles += QFontDatabase.applicationFontFamilies(QFontDatabase.addApplicationFont(str(police)))
    image = QImage(LARGEUR * 2, HAUTEUR * 2, QImage.Format.Format_RGB32)       # deux fois plus fin : écran Retina
    image.fill(QColor("#f5f5f7"))
    p = QPainter(image)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
    p.scale(2, 2)
    for texte, haut, taille, couleur in (("Drag PurchaseKeeper into Applications", 40, 20, "#1d1d1f"),
                                         ("Glissez PurchaseKeeper dans Applications", 70, 14, "#6e6e73")):
        police = QFont(familles[0] if familles else "Helvetica")
        police.setPixelSize(taille)
        p.setFont(police)
        p.setPen(QColor(couleur))
        p.drawText(QRectF(0, haut, LARGEUR, 30), Qt.AlignmentFlag.AlignCenter, texte)
    p.setPen(QPen(QColor(logo.BLEU), 5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(QPointF(264, 205), QPointF(332, 205))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(logo.BLEU))
    p.drawPolygon(QPolygonF([QPointF(330, 191), QPointF(352, 205), QPointF(330, 219)]))
    p.end()
    image.setDotsPerMeterX(5669)                                                # 144 points par pouce
    image.setDotsPerMeterY(5669)
    image.save(str(dossier / "fond.png"))
    appli.quit()


def fiche(appli: Path) -> None:
    fichier = appli / "Contents" / "Info.plist"
    infos = plistlib.loads(fichier.read_bytes())
    acces = "PurchaseKeeper affiche ce dossier pour choisir ou enregistrer un fichier. / To choose or save a file."
    infos |= {
        "CFBundleShortVersionString": VERSION, "CFBundleVersion": VERSION, "CFBundleDisplayName": "PurchaseKeeper",
        "LSMinimumSystemVersion": "15.0", "NSHighResolutionCapable": True,
        "LSApplicationCategoryType": "public.app-category.productivity", "CFBundleDevelopmentRegion": "en",
        "CFBundleLocalizations": [{"zh": "zh-Hans", "tl": "fil"}.get(c, c) for c in LANGUES],
        "NSHumanReadableCopyright": "© 2026 Thomas Joao, MIT License",
        **{f"NS{nom}UsageDescription": acces for nom in ("DesktopFolder", "DocumentsFolder", "DownloadsFolder",
                                                         "RemovableVolumes", "NetworkVolumes")}}
    fichier.write_bytes(plistlib.dumps(infos))


def dmg(appli: Path, dossier: Path) -> None:
    import dmgbuild
    puce = "Apple" if platform.machine() == "arm64" else "Intel"
    sortie = RACINE / "dist" / f"PurchaseKeeper_v{VERSION}_Mac_{puce}.dmg"
    sortie.unlink(missing_ok=True)
    dmgbuild.build_dmg(str(sortie), "PurchaseKeeper", settings={
        "files": [str(appli)], "symlinks": {"Applications": "/Applications"}, "background": str(dossier / "fond.png"),
        "icon": str(dossier / "icone.icns"), "format": "ULMO", "window_rect": ((200, 200), (LARGEUR, HAUTEUR + 20)),
        "default_view": "icon-view", "icon_size": 112, "text_size": 13,
        "icon_locations": {appli.name: (150, 205), "Applications": (450, 205)}})
    print(f"{sortie.name} : {sortie.stat().st_size / 1_048_576:.0f} Mo")


if __name__ == "__main__":
    {"images": images, "fiche": fiche, "dmg": dmg}[sys.argv[1]](*map(Path, sys.argv[2:]))
