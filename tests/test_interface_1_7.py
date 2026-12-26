"""Version 1.7 dans l'interface : dépôt d'un PDF de plusieurs factures (création automatique annulable en un clic),
doublon signalé dans la fenêtre, écran de découpage (fusionner, séparer, prix, quantité, retirer), onglet
« Commandes », « Ré-analyser cette facture » annulable. Aucun pop-up : tout s'affiche dans la fenêtre."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QTableWidgetSelectionRange  # noqa: E402

import fausses_factures as ff  # noqa: E402
from PySide6.QtWidgets import QPushButton  # noqa: E402

from test_factures_1_7 import _ancien_import, pdf_depuis_texte  # noqa: E402
from test_interface import appli, attendre, ctx  # noqa: E402, F401 - fixtures partagées
from test_interface_1_4 import fenetre, fin, quand_page, toasts  # noqa: E402, F401

from inventaire import achats  # noqa: E402
from inventaire.autotest import fenetres_separees  # noqa: E402
from inventaire.factures import automatique, commandes  # noqa: E402
from inventaire.ui.decoupage import QTE, TOTAL, UNITAIRE, PageDecoupage  # noqa: E402
from inventaire.ui.dialogues import DialogueAchat  # noqa: E402
from inventaire.ui.hote import hote  # noqa: E402


def test_pdf_de_deux_factures_cree_tout_seul_puis_annule_en_un_clic(appli, ctx, fenetre, tmp_path):  # noqa: F811
    chemin = pdf_depuis_texte(tmp_path / "amazon_envois.pdf", ff.AMAZON_DEUX_ENVOIS)
    ctx.traitement.deposer([chemin])
    assert fin(appli, ctx)
    liste = achats.lister(ctx.db)
    assert len(liste) == 3 and len({a["commande_id"] for a in liste}) == 1
    assert ctx.db.valeur("SELECT COUNT(*) FROM factures") == 2
    toast = toasts(fenetre)[-1]
    assert toast.texte.text() == "Achat créé : Amazon, 209,97\xa0€ (2 factures, 3 articles)"
    toast.actions["Annuler"].click()                                  # un clic : tout est défait
    for table in ("achats", "factures", "commandes"):
        assert ctx.db.valeur(f"SELECT COUNT(*) FROM {table}") == 0, table


def test_meme_fichier_deux_fois_rien_en_double(appli, ctx, fenetre, tmp_path):  # noqa: F811
    chemin = pdf_depuis_texte(tmp_path / "boulanger.pdf", ff.BOULANGER_AVEC_AVOIR)
    ctx.traitement.deposer([chemin])
    assert fin(appli, ctx) and len(achats.lister(ctx.db)) == 3
    enceinte = next(a for a in achats.lister(ctx.db) if "JBL" in a["nom"])
    assert enceinte["retour_statut"] == "rembourse"                  # l'avoir est appliqué à l'article renvoyé
    ctx.traitement.deposer([pdf_depuis_texte(tmp_path / "copie.pdf", ff.BOULANGER_AVEC_AVOIR)])
    assert fin(appli, ctx)
    assert len(achats.lister(ctx.db)) == 3 and automatique.nombre_en_attente(ctx.db) == 0
    assert "rien n'a été créé en double" in hote().historique[-1][2]


def test_ecran_de_decoupage_fusionner_separer_prix_quantite_retirer(appli, ctx, fenetre, tmp_path):  # noqa: F811
    texte = ff.AMAZON_DEUX_ENVOIS.replace("Total à payer   69,99 €", "Total à payer   75,00 €")   # total faux
    vu = {}

    def travailler(page: PageDecoupage):
        # Une seule facture à vérifier : l'appli ouvre elle-même l'écran de découpage, rien n'est encore écrit.
        attente = automatique.en_attente(ctx.db)
        vu["attente"] = (len(attente), attente[0]["raisons"], len(achats.lister(ctx.db)))
        vu["documents"] = len(page.documents)
        vu["verdict"] = page.verdicts[1].text()
        t = page.tableau
        assert t.rowCount() == 3
        t.item(2, QTE).setText("2")                                    # batterie : quantité 2 au même prix
        vu["total_qte"] = t.item(2, TOTAL).text()
        t.item(2, UNITAIRE).setText("37,50")                           # puis prix unitaire corrigé : 2 × 37,50
        t.clearSelection()
        t.selectRow(2)
        page._separer()                                                # 2 batteries -> 2 objets
        vu["apres_separer"] = t.rowCount()
        t.clearSelection()
        t.setRangeSelected(QTableWidgetSelectionRange(2, 0, 3, 7), True)   # Ctrl + clic sur les 2 lignes
        page._fusionner()                                              # et de nouveau réunies
        vu["apres_fusion"] = t.rowCount()
        vu["verdict_ok"] = page.verdicts[1].text()
        t.clearSelection()
        t.selectRow(1)
        page._retirer()                                                # coffret d'embouts retiré
        vu["apres_retrait"] = t.rowCount()
        vu["verdict_1"] = page.verdicts[0].text()
        page.ports[0].definir(None)
        page.totaux[0].definir(119.99)                                 # total de la 1re facture ajusté à la main
        page._lire_montants_docs()
        page._valider()

    minuteur = quand_page(travailler, PageDecoupage)  # noqa: F841
    ctx.traitement.deposer([pdf_depuis_texte(tmp_path / "faux.pdf", texte)])
    assert fin(appli, ctx) and attendre(appli, lambda: "verdict_1" in vu, 30)
    nombre, raisons, achats_avant = vu["attente"]
    assert nombre == 1 and achats_avant == 0 and "Facture FR1ENVOI0002B" in raisons     # rien d'écrit de faux
    assert vu["documents"] == 2 and "écart" in vu["verdict"]
    assert vu["total_qte"] == "139,98" and vu["apres_separer"] == 4 and vu["apres_fusion"] == 3
    assert "= total de la facture 75,00\xa0€ ✓" in vu["verdict_ok"] and vu["apres_retrait"] == 2
    liste = achats.lister(ctx.db)
    assert sorted(a["nom"] for a in liste) == ["2 × Makita Batterie 18 V 5 Ah", "Bosch Perceuse visseuse sans fil 18 V"]
    batterie = next(a for a in liste if "Makita" in a["nom"])
    assert (batterie["quantite"], batterie["prix_unitaire"], batterie["prix_ttc"]) == (2, 37.5, 75.0)
    assert automatique.nombre_en_attente(ctx.db) == 0


def test_ecran_de_decoupage_rien_de_tronque_a_la_largeur_habituelle(appli, ctx, fenetre, tmp_path):  # noqa: F811
    from inventaire.factures import decoupage, lecture
    from inventaire.ui.decoupage import CATEGORIE, DOC, NOM
    chemin = pdf_depuis_texte(tmp_path / "boulanger.pdf", ff.BOULANGER_AVEC_AVOIR)
    lu = lecture.lire_fichier(chemin)
    page = PageDecoupage(None, ctx, chemin, lu, decoupage.decouper(lu.texte), "")
    page.ouvrir()                                                       # dans la fenêtre de 1320 × 840 du test
    assert attendre(appli, lambda: page.isVisible() and page.tableau.width() > 100, 5)
    attendre(appli, lambda: False, 0.3)
    t = page.tableau
    texte = t.fontMetrics()
    for r in range(t.rowCount()):
        document = t.item(r, DOC).text()
        assert document.startswith(("Facture FB2026", "Avoir AV2026"))     # numéro complet, pas « Fact. … »
        assert t.columnWidth(DOC) >= texte.horizontalAdvance(document) + 10
        assert t.item(r, NOM).toolTip() == t.item(r, NOM).text()          # nom complet au survol
        liste = t.cellWidget(r, CATEGORIE)
        plus_long = max(texte.horizontalAdvance(libelle) for _, libelle in page.categories)
        assert t.columnWidth(CATEGORIE) >= plus_long + 30 and liste.width() >= plus_long + 20
    # La colonne de gauche tient dans sa zone : plus rien ne déborde à droite.
    zone = page.zone_gauche
    assert zone.horizontalScrollBar().maximum() == 0 and page.gauche.width() <= zone.viewport().width()
    assert page.gauche.minimumSizeHint().width() <= zone.viewport().width()
    # Les colonnes qui ne tiennent pas défilent DANS le tableau (barre horizontale), sans rien couper.
    largeur = sum(t.columnWidth(c) for c in range(t.columnCount()))
    if largeur > t.viewport().width():
        assert t.horizontalScrollBar().maximum() > 0
    assert not fenetre.hote.dessus() is None and fenetres_separees(fenetre) == []
    page.reject()


def test_reanalyser_une_ancienne_facture_depuis_la_fiche_puis_annuler(appli, ctx, fenetre, tmp_path):  # noqa: F811
    facture_id, ancien = _ancien_import(ctx.db, tmp_path)
    fiche = DialogueAchat(fenetre, ctx, ancien)
    fiche.ouvrir()
    textes = [b.text() for b in fiche.findChildren(QPushButton)]
    assert "Ré-analyser cette facture" in textes and "Annuler la ré-analyse" not in textes
    vu = {}
    minuteur = quand_page(lambda page: (vu.update(lignes=page.tableau.rowCount(), titre=page.windowTitle()),  # noqa: F841
                                        page._valider()), PageDecoupage)
    fiche._reanalyser()
    assert vu["lignes"] == 3 and vu["titre"].startswith("Ré-analyser la facture")
    liste = achats.lister(ctx.db)
    assert len(liste) == 3 and ancien in [a["id"] for a in liste]
    assert len(achats.photos(ctx.db, ancien)) == 1
    annuler = toasts(fenetre)[-1]
    assert "Facture ré-analysée" in annuler.texte.text() and "Annuler" in annuler.actions
    fiche = DialogueAchat(fenetre, ctx, ancien)
    fiche.ouvrir()
    assert "Annuler la ré-analyse" in [b.text() for b in fiche.findChildren(QPushButton)]
    assert "Commande 402-7654321-1234567" in " ".join(l.text() for l in fiche.findChildren(type(fiche.message)))
    fiche.reject()
    annuler.actions["Annuler"].click()
    assert [a["nom"] for a in achats.lister(ctx.db)] == ["Commande Amazon"]
    assert commandes.reanalyse_active(ctx.db, ancien) is None
