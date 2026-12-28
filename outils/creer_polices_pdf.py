"""Fabrique les polices des PDF : Inter en graisse fixe (600 et 700), à partir de celle de l'appli.

    py outils/creer_polices_pdf.py        (demande fonttools ; à refaire seulement si la police change)

L'outil PDF de Qt confond les graisses d'une police variable : le premier texte écrit donne sa graisse à tous les autres.
"""

from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

POLICES = Path(__file__).resolve().parent.parent / "ressources" / "police"
for nom, famille in (("inter-latin", "Inter"), ("inter-latin-ext", "Inter Ext")):
    for graisse, dessin in ((600, 14), (700, 28)):             # 700 : seulement les grands titres
        fonte = instantiateVariableFont(TTFont(POLICES / f"{nom}.ttf"), {"wght": graisse, "opsz": dessin})
        complet = f"{famille} {graisse}"
        table = fonte["name"]
        table.names = [n for n in table.names if n.nameID not in (16, 17, 21, 22, 25)]
        for numero, texte in ((1, complet), (2, "Regular"), (3, complet), (4, complet), (6, complet.replace(" ", "-"))):
            table.setName(texte, numero, 3, 1, 0x409)
        fonte["OS/2"].usWeightClass = graisse
        fonte.save(POLICES / f"{nom}-{graisse}.ttf")
        print(complet)
