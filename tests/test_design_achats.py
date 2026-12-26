"""Nouveau design : page Achats en étiquettes ou en liste, et fiche qui rassemble toutes les actions."""

import os
from datetime import date

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtWidgets import QPushButton  # noqa: E402

from conftest import creer_achat  # noqa: E402
from test_interface import appli, attendre, ctx  # noqa: E402, F401 - fixtures partagées

from inventaire import achats, demo  # noqa: E402
from inventaire.ui.dialogues import DialogueAchat, DialoguePanne, modifier_achat  # noqa: E402
from inventaire.ui.fenetre import Fenetre  # noqa: E402


@pytest.fixture
def page(appli, ctx):
    demo.remplir(ctx.db)
    fenetre = Fenetre(ctx)
    fenetre.resize(1360, 860)
    fenetre.show()
    fenetre.aller("achats")
    appli.processEvents()
    return fenetre.pages["achats"]


def contenu(db) -> list:
    return [tuple(l) for t in ("achats", "achat_factures", "factures", "photos") for l in db.tous(f"SELECT * FROM {t}")]


def dessus(page, delai=30):
    """Agit sur le panneau du dessus un peu plus tard (la fiche attend une réponse)."""
    h = page.window().hote

    def programmer(action):
        QTimer.singleShot(delai, lambda: action(h.dessus()))
    return programmer


def test_vue_memorisee_seulement_au_clic(page):
    db = page.db
    assert db.param("achats_vue") in (None, "")                    # regarder la page n'écrit rien
    assert page.tableau.isVisible() and not page.grille.isVisible()
    page.b_etiquettes.click()
    assert page.grille.isVisible() and not page.tableau.isVisible() and db.param("achats_vue") == "etiquettes"
    page.b_liste.click()
    assert page.tableau.isVisible() and db.param("achats_vue") == "liste"


def test_memes_achats_dans_les_deux_vues(page):
    page.window().entete.recherche.setText("dell")
    dans_liste = [page.tableau.item(r, 0).data(256) for r in range(page.tableau.rowCount())]
    assert dans_liste and page.grille.idents() == dans_liste
    page.window().entete.recherche.setText("")
    assert len(page.grille.idents()) == page.tableau.rowCount() == len(achats.lister(page.db))
    page.annee.setCurrentIndex(1)
    assert page.grille.idents() == [page.tableau.item(r, 0).data(256) for r in range(page.tableau.rowCount())]
    assert page.b_effacer.isVisible()
    page.b_effacer.click()
    assert len(page.grille.idents()) == len(achats.lister(page.db))


def test_ecrans_vides(page, appli, ctx):
    page.window().entete.recherche.setText("introuvable zzz")
    assert page.vide.isVisible() and page.vide.illustration.nom == "recherche"
    assert not page.grille.isVisible() and not page.tableau.isVisible()
    page.window().entete.recherche.setText("")
    assert not page.vide.isVisible()
    for a in achats.lister(ctx.db):
        achats.supprimer(ctx.db, a["id"])
    ctx.modifie.emit()
    assert page.vide.isVisible() and page.vide.illustration.nom == "achats"


def test_memes_actions_dans_les_deux_vues(page):
    """« … » dans la liste, clic droit sur une étiquette : les mêmes actions, aussi présentes dans la fiche."""
    ident = page.grille.idents()[0]
    page.b_etiquettes.click()
    vus = []
    page.grille.menu.connect(lambda i, _: vus.append(i))
    etiquette = page.grille.visibles()[0]
    etiquette.menu.emit(etiquette.ident, etiquette.rect().center())
    from inventaire.ui.controles import Flottant
    menu = Flottant.en_cours
    assert vus == [ident] and menu is not None and menu.isVisible()
    menu.fermer()


def test_fiche_resume_en_haut(page, ctx):
    a = achats.lister(ctx.db)[0]
    fiche = DialogueAchat(page.window(), ctx, a["id"])
    fiche.ouvrir()
    assert fiche.windowTitle() == a["nom"] and "€" in fiche.resume_prix.text()
    assert "Garantie jusqu'au" in fiche.resume_garantie.text() and fiche.jauge.part > 0
    page.window().repaint()
    for b in (fiche.b_supprimer, fiche.b_dupliquer, fiche.b_panne):
        assert b.isVisible() and 24 < b.height() < 60 and fiche.contenu.rect().contains(
            b.mapTo(fiche.contenu, b.rect().center()))
    fiche.prix.setText("12,50")
    fiche.prix.textEdited.emit("12,50")
    assert "12,50" in fiche.resume_prix.text()
    fiche.reject()
    neuve = DialogueAchat(page.window(), ctx)
    assert neuve.windowTitle() == "Nouvel achat" and not [b for b in neuve.findChildren(QPushButton) if b.property("fiche")]


def test_dupliquer_depuis_la_fiche(page, ctx):
    ident = achats.lister(ctx.db)[0]["id"]
    avant = len(achats.lister(ctx.db))
    suite = dessus(page)
    vus = []
    suite(lambda f: (vus.append(f.achat_id), suite(lambda g: (vus.append(g.achat_id), g.reject())),
                     f.b_dupliquer.click()))
    modifier_achat(page.window(), ctx, ident)
    assert len(achats.lister(ctx.db)) == avant + 1 and vus[0] == ident and vus[1] not in (None, ident)
    assert page.window().hote.dessus() is None


def test_dupliquer_avec_une_saisie_en_cours_demande_avant(page, ctx):
    ident = achats.lister(ctx.db)[0]["id"]
    nom = ctx.db.lire("achats", ident)["nom"]
    avant = len(achats.lister(ctx.db))
    h = page.window().hote
    fiche = DialogueAchat(page.window(), ctx, ident)
    fiche.ouvrir()
    assert not fiche.change()
    fiche.notes.setPlainText("Pas encore enregistré")
    assert fiche.change()
    QTimer.singleShot(30, lambda: h.barre.repondre(False))
    fiche.b_dupliquer.click()
    assert fiche.ouvert() and fiche.notes.toPlainText() == "Pas encore enregistré"      # rien n'est perdu
    assert len(achats.lister(ctx.db)) == avant and ctx.db.lire("achats", ident)["nom"] == nom
    fiche.reject()


def test_supprimer_depuis_la_fiche_puis_annuler(page, ctx, appli):
    ident = achats.lister(ctx.db)[0]["id"]
    avant = contenu(ctx.db)
    dessus(page)(lambda f: f.b_supprimer.click())
    modifier_achat(page.window(), ctx, ident)
    assert ctx.db.lire("achats", ident) is None
    bouton = next(b for b in page.window().zone.toasts.findChildren(QPushButton) if b.text() == "Annuler")
    bouton.click()
    assert contenu(ctx.db) == avant


def test_panne_depuis_la_fiche_garde_la_saisie(page, ctx, appli):
    ident = achats.lister(ctx.db)[0]["id"]
    fiche = DialogueAchat(page.window(), ctx, ident)
    fiche.ouvrir()
    fiche.notes.setPlainText("En cours de saisie")
    vus = []
    dessus(page)(lambda p: (vus.append(type(p)), p.reject()))
    fiche.b_panne.click()
    assert vus == [DialoguePanne] and page.window().hote.dessus() is fiche
    assert fiche.notes.toPlainText() == "En cours de saisie"
    fiche.reject()


def test_enregistrer_sans_changement_garde_les_memes_valeurs(page, ctx):
    ident = creer_achat(ctx.db, "Table", 80, date.today().isoformat(), magasin_id=ctx.db.id_magasin("Ikea"))
    avant = dict(ctx.db.lire("achats", ident))
    fiche = DialogueAchat(page.window(), ctx, ident)
    fiche._enregistrer()
    apres = dict(ctx.db.lire("achats", ident))
    assert {k: v for k, v in apres.items() if (avant[k] or None) != (v or None) and k not in ("modifie_le", "maj")} == {}


def test_fiche_creee_automatiquement_entiere_en_largeur(page, ctx, appli):
    """Avec « à confirmer » et ses boutons, la fiche s'élargit au lieu de couper les champs."""
    ident = creer_achat(ctx.db, "Balise", 40, date.today().isoformat())
    ctx.db.modifier("achats", ident, {"champs_supposes": "nom,marque,magasin_id", "reception_a_confirmer": 1,
                                      "date_reception": date.today().isoformat()})
    fiche = DialogueAchat(page.window(), ctx, ident)
    fiche.ouvrir()
    appli.processEvents()
    demandee = fiche.minimumSizeHint().width()             # contenu compris (polices d'essai plus larges : plafonnée)
    assert demandee >= fiche.onglets.widget(0).widget().minimumSizeHint().width()
    assert fiche.width() >= min(demandee, 1100)
    fiche.reject()


def test_messages_jamais_ecrases(page, appli):
    h = page.window().hote
    toasts = [h.message("Un message assez long pour passer à la ligne dans la petite carte du bas de la fenêtre.", "ok",
                        ("Annuler", lambda: None)) for _ in range(3)]
    appli.processEvents()
    for t in toasts:
        assert t.height() >= t.layout().heightForWidth(t.width()) - 1
