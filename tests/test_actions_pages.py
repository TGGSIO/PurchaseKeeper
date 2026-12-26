"""Boutons des pages : chaque action est déclenchée comme par un clic, les boîtes de dialogue
étant remplacées par des réponses toutes faites."""

import os
from datetime import date, timedelta

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt, QTimer  # noqa: E402
from PySide6.QtWidgets import QFileDialog, QPushButton  # noqa: E402

from conftest import creer_achat  # noqa: E402
from test_interface import appli, ctx  # noqa: E402, F401 - fixtures partagées

from inventaire import achats, chemins, colis, echanges, retours, sav  # noqa: E402
from inventaire.ui import composants, dialogues  # noqa: E402
from inventaire.ui.fenetre import Fenetre  # noqa: E402
from inventaire.ui.pages import achats as page_achats, depenses, factures, garanties, parametres  # noqa: E402

# Pages Abonnements, Colis, Magasins, Rappels, Retours, Revente, Souhaits : retirées (simplification 2026-12).
MODULES = (dialogues, page_achats, depenses, factures, garanties, parametres)


@pytest.fixture
def reponses(monkeypatch):
    """Remplace les boîtes de dialogue : on répond « oui » aux confirmations et on fournit les formulaires."""
    etat = {"formulaire": None, "messages": [], "confirmations": []}
    for module in MODULES:
        if hasattr(module, "confirmer"):
            monkeypatch.setattr(module, "confirmer",
                                lambda parent, titre, message, *a, **k: etat["confirmations"].append(titre) or True)
        if hasattr(module, "informer"):
            monkeypatch.setattr(module, "informer",
                                lambda parent, titre, message, erreur=False: etat["messages"].append((titre, message)))

    def demander(cls, parent, titre, champs, valeurs=None, **options):
        reponse = etat["formulaire"]
        if callable(reponse):
            reponse = reponse(champs, valeurs or {})
        if reponse is None:
            return None
        # Les valeurs proposées par défaut sont gardées, sauf celles que le test remplace.
        complet = {c.cle: (valeurs or {}).get(c.cle) for c in champs}
        complet.update(reponse)
        for cle, valeur in complet.items():
            if isinstance(valeur, date):
                complet[cle] = valeur.isoformat()
        return complet

    monkeypatch.setattr(composants.Formulaire, "demander", classmethod(demander))
    return etat


@pytest.fixture
def fenetre(appli, ctx):  # noqa: F811
    f = Fenetre(ctx)
    f.show()            # affichée (sans écran) : la page visible se met à jour toute seule, comme en vrai
    yield f
    f._quitter_vraiment = True
    f.hide()
    f.deleteLater()


def page(fenetre, nom):
    fenetre.aller(nom)
    fenetre.pages[nom].rafraichir()
    return fenetre.pages[nom]


def test_achats_dupliquer_et_supprimer(fenetre, ctx, reponses, monkeypatch):  # noqa: F811
    ident = creer_achat(ctx.db, "Écran", 250)
    p = page(fenetre, "achats")
    p.tableau.selectionner(ident)
    monkeypatch.setattr(dialogues, "modifier_achat", lambda *a, **k: None)   # la fiche ne s'ouvre pas
    p.dupliquer()
    assert sorted(a["nom"] for a in achats.lister(ctx.db)) == ["Écran", "Écran (copie)"]
    p.tableau.selectionner(ident)
    p.supprimer()                     # supprimé tout de suite, sans question, avec « Annuler » quelques secondes
    assert [a["nom"] for a in achats.lister(ctx.db)] == ["Écran (copie)"] and reponses["confirmations"] == []
    toast = fenetre.zone.toasts.findChildren(QPushButton, options=Qt.FindChildOption.FindDirectChildrenOnly)
    annuler = [b for t in fenetre.zone.toasts.children() if hasattr(t, "action") and t.action for b in [t.action]]
    assert annuler and annuler[-1].text() == "Annuler" and toast == []
    annuler[-1].click()
    assert sorted(a["nom"] for a in achats.lister(ctx.db)) == ["Écran", "Écran (copie)"]


def test_garanties_et_dossier_sav(fenetre, ctx, reponses):  # noqa: F811
    ident = creer_achat(ctx.db, "Lave-linge", 600, (date.today() - timedelta(days=700)).isoformat())
    creer_achat(ctx.db, "Vieux", 50, "2015-01-01")
    p = page(fenetre, "garanties")
    assert p.garanties.rowCount() == 1 and "il reste" in p.garanties.item(0, 5).text()     # en cours seulement
    p.filtre.definir("expirees")
    assert p.garanties.rowCount() == 1 and "expirée" in p.garanties.item(0, 5).text().lower()
    p.filtre.definir("bientot")
    assert p.garanties.rowCount() == 1 and p.garanties.item(0, 0).text() == "Lave-linge"
    p.filtre.definir("toutes")
    assert p.garanties.rowCount() == 2

    dossier = dialogues.DialogueSAV(fenetre, ctx, achat_id=ident)
    dossier.description.setPlainText("Ne vidange plus")
    dossier._enregistrer()
    assert ctx.db.lire("achats", ident)["etat"] == "en panne"
    assert p.dossiers.rowCount() == 1
    suite = dialogues.DialogueSAV(fenetre, ctx, dossier.dossier_id)
    suite.note.setText("Appel du SAV")
    suite._ajouter_note()
    suite.statut.definir("clos")
    suite._enregistrer()
    assert [h["texte"] for h in sav.historique(ctx.db, dossier.dossier_id)] == [
        "Dossier ouvert", "Appel du SAV", "Statut : ouvert → clos"]
    assert p.dossiers.rowCount() == 0                             # terminé : masqué par défaut
    p.termines.setChecked(True)
    assert p.dossiers.rowCount() == 1
    p.dossiers.selectionner(dossier.dossier_id)
    p._supprimer_dossier()
    assert sav.lister(ctx.db) == []


def test_depenses_export_depuis_la_page(fenetre, ctx, reponses, monkeypatch, tmp_path):  # noqa: F811
    from inventaire.ui import choix_fichier
    from inventaire.ui.hote import hote
    creer_achat(ctx.db, "Écran", 250, date.today().isoformat(), categorie_id=ctx.db.id_categorie("Informatique"))
    p = page(fenetre, "depenses")
    assert p.resume_annee.text().startswith("250,00")
    for extension in ("csv", "xlsx"):
        cible = tmp_path / f"export.{extension}"
        # Le fichier se choisit dans la fenêtre de l'appli (plus de fenêtre Windows).
        monkeypatch.setattr(choix_fichier, "choisir_enregistrement", lambda *a, cible=cible, **k: cible)
        # 1.6 : un panneau avertit d'abord que l'export n'est pas protégé (on continue sans mot de passe).
        QTimer.singleShot(50, lambda: hote().dessus()._valider())
        p._exporter(extension)
        assert cible.stat().st_size > 100 and "1 achat exporté" in reponses["messages"][-1][1]


def test_parametres_reglages_import_et_sauvegarde(fenetre, ctx, reponses, monkeypatch, tmp_path):  # noqa: F811
    from inventaire.ui import choix_fichier
    p = page(fenetre, "parametres")
    assert p.titre == "Réglages"
    # Catégories : seul le nom reste visible (perte de valeur et budget cachés, valeurs gardées).
    assert p.categories.rowCount() == 17 and p.categories.item(0, 0).text() == "Informatique"
    assert p.categories.isColumnHidden(1) and p.categories.isColumnHidden(2)
    p.categories.item(0, 0).setText("Informatique et PC")
    assert ctx.db.un("SELECT COUNT(*) FROM categories WHERE nom = 'Informatique et PC'")[0] == 1

    # Import CSV puis sauvegarde ZIP, fichiers choisis dans la fenêtre de l'appli.
    fichier = tmp_path / "achats.csv"
    fichier.write_text("Nom;Prix;Date\nÉcran;249,95;12/03/2024\n", encoding="utf-8")
    monkeypatch.setattr(choix_fichier, "choisir_fichier", lambda *a, **k: fichier)
    p._importer()
    assert "1 achat importé" in reponses["messages"][-1][1] and achats.lister(ctx.db)[0]["prix_ttc"] == 249.95
    archive = tmp_path / "sauvegarde.zip"
    monkeypatch.setattr(choix_fichier, "choisir_enregistrement", lambda *a, **k: archive)
    p._sauvegarder()
    echanges.verifier_zip(archive)
    assert reponses["messages"][-1][0].startswith("Sauvegarde terminée")        # 1.6 : « … et vérifiée »
    assert str(chemins.dossier_donnees()) in p.dossier.text()
