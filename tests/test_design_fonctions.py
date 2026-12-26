"""Fonctions de la liste (design_2026-12/fonctions_actuelles.md) qui n'avaient pas encore de test automatique."""

import os
from datetime import date
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from PySide6.QtCore import QPoint, Qt, QTimer  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QPushButton  # noqa: E402

from conftest import creer_achat  # noqa: E402
from test_actions_pages import fenetre, page, reponses  # noqa: E402, F401 - fixtures partagées
from test_interface import appli, ctx  # noqa: E402, F401
from test_securite_1_6 import coffre_actif, fenetre_securisee  # noqa: E402, F401

from inventaire import achats, chemins, demo, sav, securite  # noqa: E402
from inventaire.ui.dialogues import DialogueAchat, DialoguePanne, DialogueSAV  # noqa: E402

PNG = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360606060"
                    "000000050001a5f645400000000049454e44ae426082")


def test_categories_ajouter_renommer_supprimer_annuler(fenetre, ctx, appli):  # noqa: F811
    p = page(fenetre, "parametres")
    avant = p.categories.rowCount()
    p._ajouter_categorie()
    appli.processEvents()
    assert p.categories.rowCount() == avant + 1
    ligne = next(r for r in range(p.categories.rowCount()) if p.categories.item(r, 0).text() == "Nouvelle catégorie")
    p.categories.item(ligne, 0).setText("Jardin d'hiver")
    appli.processEvents()
    ident = ctx.db.valeur("SELECT id FROM categories WHERE nom = ?", ("Jardin d'hiver",))
    assert ident
    achat = creer_achat(ctx.db, "Pot", 12, date.today().isoformat(), categorie_id=ident)
    p.rafraichir()
    ligne = next(r for r in range(p.categories.rowCount()) if p.categories.item(r, 0).text() == "Jardin d'hiver")
    p.categories.setCurrentCell(ligne, 0)
    p._supprimer_categorie()
    assert ctx.db.lire("achats", achat)["categorie_id"] is None                 # l'achat reste, sans catégorie
    next(b for b in fenetre.zone.toasts.findChildren(QPushButton) if b.text() == "Annuler").click()
    assert ctx.db.lire("achats", achat)["categorie_id"] == ident


def test_changer_de_dossier_copie_tout(fenetre, ctx, reponses, dossier, tmp_path, monkeypatch):  # noqa: F811
    demo.remplir(ctx.db)
    cible = tmp_path / "ailleurs"
    cible.mkdir()
    choisis, relances = [], []
    monkeypatch.setattr("inventaire.ui.choix_fichier.choisir_dossier", lambda titre, depart=None: cible)
    monkeypatch.setattr(chemins, "definir_dossier_donnees", choisis.append)      # le réglage réel n'est pas touché
    ctx.redemarrer.connect(lambda: relances.append(True))
    page(fenetre, "parametres")._changer_dossier()
    assert choisis == [cible] and relances == [True] and reponses["confirmations"] == ["Dossier des données"]
    from inventaire.base import Base
    copie = Base(cible / chemins.NOM_BASE)
    assert len(achats.lister(copie)) == len(achats.lister(ctx.db)) > 0
    copie.fermer()
    assert chemins.chemin_base().exists()                                        # l'ancien dossier reste


def test_nouvelle_cle_de_secours(appli, fenetre_securisee, dossier, monkeypatch):  # noqa: F811
    from inventaire.ui.pages import parametres_securite
    f, ctx = fenetre_securisee
    monkeypatch.setattr(parametres_securite, "confirmer", lambda *a, **k: True)
    f.aller("parametres")
    carte = f.pages["parametres"].carte_securite
    carte._nouvelle_cle()
    cle = carte.cle_secours.cle.text()
    assert carte.cle_secours.isVisible() and cle.count("-") == 6
    assert securite.deverrouiller_secours(dossier, cle)
    carte.cle_secours.copier()
    from PySide6.QtGui import QGuiApplication
    assert QGuiApplication.clipboard().text() == cle


def test_tri_et_clic(fenetre, ctx, appli, monkeypatch):  # noqa: F811
    demo.remplir(ctx.db)
    p = page(fenetre, "achats")
    p.b_liste.click()
    recents = p.grille.idents()

    def colonne(c):
        return [p.tableau.item(r, c).data(Qt.ItemDataRole.UserRole + 1) for r in range(p.tableau.rowCount())]
    p.tri.definir("prix")
    assert colonne(4) == sorted(colonne(4), reverse=True) and len(set(colonne(4))) > 5
    p.tri.definir("nom")
    assert colonne(0) == sorted(colonne(0)) and colonne(0) != []
    for cle in ("categorie", "magasin", "date", "garantie"):
        p.tri.definir(cle)
        ordre = [p.tableau.item(r, 0).data(Qt.ItemDataRole.UserRole) for r in range(p.tableau.rowCount())]
        assert p.grille.idents() == ordre and sorted(ordre) == sorted(recents), cle      # même ordre dans les deux vues
    ctx.modifie.emit()                                     # une mise à jour garde le tri choisi
    assert p.grille.idents() == ordre
    p.tri.definir("")
    assert p.grille.idents() == recents
    vus = []
    monkeypatch.setattr("inventaire.ui.pages.achats.modifier_achat", lambda parent, c, ident=None, *a: vus.append(ident))
    QTest.mouseClick(p.tableau.viewport(), Qt.MouseButton.LeftButton, pos=QPoint(200, 58 * 2 + 20))
    appli.processEvents()
    assert vus == [recents[2]]


def test_menu_d_une_ligne(fenetre, ctx, appli, monkeypatch):  # noqa: F811
    """« … » et le clic droit : ouvrir, panne, dupliquer, supprimer, sans ouvrir la fiche."""
    demo.remplir(ctx.db)
    p = page(fenetre, "achats")
    p.b_liste.click()
    ident = p.tableau.item(1, 0).data(Qt.ItemDataRole.UserRole)
    vus = []
    for nom in ("modifier", "panne", "dupliquer", "supprimer"):
        monkeypatch.setattr(p, nom, lambda i=None, n=nom: vus.append((n, i)))
    entrees = [e for e in p.actions(ident) if not e.trait]
    assert [e.texte for e in entrees] == ["Ouvrir la fiche", "Si ça tombe en panne", "Dupliquer", "Supprimer"]
    for i in range(4):
        menu = p.tableau.menu(1)
        assert menu.isVisible() and menu.window() is fenetre
        menu.choisir([j for j, e in enumerate(p.actions(ident)) if not e.trait][i])
        appli.processEvents()
    assert vus == [(n, ident) for n in ("modifier", "panne", "dupliquer", "supprimer")]


def test_lier_puis_delier_une_facture(fenetre, ctx, reponses):  # noqa: F811
    demo.remplir(ctx.db)
    facture = ctx.db.valeur("SELECT id FROM factures")
    ident = creer_achat(ctx.db, "Clavier", 50, date.today().isoformat())
    fiche = DialogueAchat(fenetre, ctx, ident)
    reponses["formulaire"] = {"facture": facture}
    fiche._lier_facture()
    assert ctx.db.valeur("SELECT facture_id FROM achat_factures WHERE achat_id = ?", (ident,)) == facture
    fiche._delier_facture(facture)
    assert ctx.db.valeur("SELECT COUNT(*) FROM achat_factures WHERE achat_id = ?", (ident,)) == 0
    assert ctx.db.lire("factures", facture) is not None                          # elle reste dans Factures


def test_coller_une_liste_de_numeros(fenetre, ctx, reponses):  # noqa: F811
    fiche = DialogueAchat(fenetre, ctx, creer_achat(ctx.db, "Balises", 40, date.today().isoformat()))
    reponses["formulaire"] = {"numeros": "SN1\nSN2\n\nSN3"}
    fiche._coller_numeros()
    assert fiche.numero_serie.text() == "SN1, SN2, SN3" and fiche.quantite.valeur() == 3


def test_dossier_sav_note_et_piece_jointe(fenetre, ctx, tmp_path):  # noqa: F811
    ident = creer_achat(ctx.db, "Four", 400, date.today().isoformat())
    dossier_id = sav.creer(ctx.db, ident, date.today().isoformat(), "Ne chauffe plus")
    d = DialogueSAV(fenetre, ctx, dossier_id)
    d.note.setText("Appelé le magasin")
    d._ajouter_note()
    assert ctx.db.valeur("SELECT COUNT(*) FROM sav_historique WHERE dossier_id = ? AND texte LIKE '%Appelé%'",
                         (dossier_id,)) == 1
    image = Path(tmp_path) / "preuve.png"
    image.write_bytes(PNG)
    d._joindre([image])
    piece = ctx.db.valeur("SELECT id FROM sav_pieces WHERE dossier_id = ?", (dossier_id,))
    assert piece and d.pieces.count() == 1
    d._retirer_piece(piece)
    assert d.pieces.count() == 0


def test_panne_copier_le_message(fenetre, ctx, appli):  # noqa: F811
    from PySide6.QtGui import QGuiApplication
    ident = creer_achat(ctx.db, "Aspirateur", 200, date.today().isoformat())
    d = DialoguePanne(fenetre, ctx, ident)
    d._copier()
    assert "Aspirateur" in QGuiApplication.clipboard().text() and "copié" in d.confirmation.text()


def test_les_boutons_du_haut_ouvrent_les_bons_ecrans(fenetre, ctx, appli, monkeypatch):  # noqa: F811
    vus = []
    QTimer.singleShot(50, lambda: (vus.append(type(fenetre.hote.dessus()).__name__), fenetre.hote.dessus().reject()))
    fenetre.entete.b_achat.click()
    QTimer.singleShot(50, lambda: (vus.append(type(fenetre.hote.dessus()).__name__), fenetre.hote.dessus().reject()))
    fenetre.entete.b_facture.click()
    assert vus == ["DialogueAchat", "PanneauChoixFichier"]


@pytest.mark.parametrize("filtre", ["en_cours", "bientot", "expirees", "toutes"])
def test_filtres_des_garanties(fenetre, ctx, filtre):  # noqa: F811
    demo.remplir(ctx.db)
    p = page(fenetre, "garanties")
    p.filtre.definir(filtre)
    toutes = [achats.garantie(a) for a in achats.possedes(ctx.db)]
    attendu = {"en_cours": sum(1 for g in toutes if g.fin and g.active), "toutes": len(toutes),
               "bientot": sum(1 for g in toutes if g.fin and g.active and g.jours_restants < 90),
               "expirees": sum(1 for g in toutes if g.fin and not g.active)}[filtre]
    assert p.garanties.rowCount() == attendu
