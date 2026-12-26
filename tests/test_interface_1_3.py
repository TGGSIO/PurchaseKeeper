"""Version 1.3 : zéro fenêtre séparée. Panneaux dans la fenêtre principale, navigation et « Retour »,
Échap, confirmations en ligne, messages discrets, rappels en bandeau, visionneuse intégrée, et correction
du bug « Ouvrir » de la fiche d'un achat (photos et factures)."""

import os
import re
from datetime import date
from pathlib import Path

import pymupdf
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QMimeData, QPointF, Qt, QTimer, QUrl  # noqa: E402
from PySide6.QtGui import QDropEvent, QImage  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from PySide6.QtWidgets import QPushButton  # noqa: E402

from conftest import creer_achat  # noqa: E402
from test_interface import appli, attendre, ctx  # noqa: E402, F401 - fixtures partagées

from inventaire import achats, chemins, rappels  # noqa: E402
from inventaire.factures.extraction import extraire  # noqa: E402
from inventaire.factures.lecture import Lecture  # noqa: E402
from inventaire.ui import composants, fichiers  # noqa: E402
from inventaire.ui.dialogues import DialogueAchat  # noqa: E402
from inventaire.ui.fenetre import Fenetre  # noqa: E402
from inventaire.ui.hote import Panneau, PanneauPage, hote  # noqa: E402

RACINE = Path(__file__).resolve().parent.parent


@pytest.fixture
def fenetre(appli, ctx):  # noqa: F811
    f = Fenetre(ctx)
    f.resize(1320, 840)
    f.show()
    yield f
    for p in list(f.hote.panneaux):
        p.reject()
    f._quitter_vraiment = True
    f.hide()


def pdf(chemin: Path, pages: int = 2) -> Path:
    document = pymupdf.open()
    for n in range(pages):
        document.new_page().insert_text((50, 60), f"Facture de test, page {n + 1}", fontsize=14)
    document.save(str(chemin))
    document.close()
    return chemin


def image(chemin: Path) -> Path:
    img = QImage(320, 200, QImage.Format.Format_RGB32)
    img.fill(Qt.GlobalColor.darkCyan)
    img.save(str(chemin))
    return chemin


def fenetres_visibles() -> list:
    """Fenêtres de premier niveau visibles (hors menus contextuels)."""
    return [w for w in QApplication.topLevelWidgets() if w.isVisible() and w.isWindow()
            and not w.inherits("QMenu") and w.windowType() != Qt.WindowType.ToolTip]


# --- plus aucune fenêtre interne dans le code ----------------------------------------------

def test_aucune_boite_de_dialogue_dans_le_code():
    interdits = re.compile(r"\bQMessageBox\b|\bQDialog\b|\bQInputDialog\b|\bQErrorMessage\b|\bQProgressDialog\b")
    trouves = []
    for fichier in (RACINE / "inventaire").rglob("*.py"):
        for numero, ligne in enumerate(fichier.read_text(encoding="utf-8").splitlines(), start=1):
            if interdits.search(ligne):
                trouves.append(f"{fichier.relative_to(RACINE)}:{numero}: {ligne.strip()}")
    assert trouves == []
    # Plus aucune fenêtre Windows de choix de fichier, même sur l'écran de création du mot de passe.
    fenetres_fichier = [str(f.relative_to(RACINE)) for f in (RACINE / "inventaire").rglob("*.py")
                        if "QFileDialog." in f.read_text(encoding="utf-8")]
    assert fenetres_fichier == []
    # Toutes les anciennes boîtes de dialogue sont des panneaux affichés dans la fenêtre.
    from inventaire.ui import choix_fichier, dialogues, ia_factures
    from inventaire.ui.pages import factures
    for classe in (dialogues.DialogueAchat, dialogues.DialoguePanne, dialogues.DialogueSAV, composants.Formulaire,
                   ia_factures.DialogueNoms, choix_fichier.PanneauChoixFichier):
        assert issubclass(classe, Panneau) and not classe.mode == "page", classe
    assert issubclass(factures.DialogueVerification, PanneauPage)


# --- panneaux dans la fenêtre, navigation, Échap ------------------------------------------

def test_nouvel_achat_dans_un_panneau_de_la_fenetre(appli, ctx, fenetre):  # noqa: F811
    fenetre.aller("achats")
    vu = {}

    def remplir():
        panneau = hote().dessus()
        vu["panneau"] = panneau
        vu["fenetres"] = fenetres_visibles()
        vu["parent"] = panneau.parent()
        panneau.nom.setText("Clavier mécanique")
        panneau.prix.definir(89.0)
        panneau._enregistrer()

    QTimer.singleShot(0, remplir)
    fenetre.pages["achats"].ajouter()                      # attend la fin du panneau, sans fenêtre séparée
    assert isinstance(vu["panneau"], DialogueAchat) and vu["parent"] is fenetre.zone
    assert vu["fenetres"] == [fenetre]                      # une seule fenêtre : la principale
    assert [a["nom"] for a in achats.lister(ctx.db)] == ["Clavier mécanique"]
    assert hote().panneaux == [] and "Achat « Clavier mécanique » enregistré." in hote().historique[-1][2]


def test_panneau_garde_sa_page_et_se_ferme_avec_echap(appli, ctx, fenetre, tmp_path):  # noqa: F811
    fenetre.aller("achats")
    panneau = fichiers.voir_fichier(pdf(tmp_path / "f.pdf"))
    assert panneau.isVisible() and fenetre.zone.voile.isVisible()
    fenetre.aller("factures")                               # autre menu : le panneau attend sur sa page
    assert not panneau.isVisible() and not fenetre.zone.voile.isVisible() and panneau in hote().panneaux
    fenetre.aller("achats")                                 # retour : il réapparaît tel quel
    assert panneau.isVisible() and panneau.visionneuse.pages == 2
    hote().echap()                                          # Échap ferme le panneau du dessus
    assert panneau not in hote().panneaux and not fenetre.zone.voile.isVisible()


def test_verification_de_facture_en_page_entiere_avec_retour(appli, ctx, fenetre, tmp_path):  # noqa: F811
    fenetre.aller("factures")
    page = fenetre.pages["factures"]
    analyses = []
    for n in range(2):
        chemin = pdf(tmp_path / f"facture{n}.pdf", 1)
        texte = f"BOULANGER\nFacture n° BL-{n}\nDate : 21/06/2024\nTotal TTC 42,00"
        e = extraire(texte)
        analyses.append((chemin, Lecture(e.texte, "texte", 1), e, f"empreinte{n}"))
    vu = {}

    def regarder():
        panneau = hote().dessus()
        vu["page"] = panneau
        vu["geometrie"] = (panneau.geometry(), fenetre.zone.rect())
        vu["boutons"] = [b.text() for b in panneau.findChildren(QPushButton) if b.isVisible()]
        panneau.b_retour.click()                            # « ← Retour » : retour à la page Factures

    QTimer.singleShot(0, regarder)
    page._verifier(analyses)
    assert isinstance(vu["page"], PanneauPage) and vu["geometrie"][0] == vu["geometrie"][1]
    assert vu["page"].b_retour.accessibleName() == "Retour"
    for libelle in ("Valider et enregistrer", "Ignorer cette facture", "Ouvrir le fichier"):
        assert libelle in vu["boutons"], libelle
    for libelle in ("Relire avec l'IA", "Lire avec l'IA (image)", "Nettoyer les noms"):     # volet IA retiré
        assert libelle not in vu["boutons"], libelle
    assert hote().panneaux == [] and ctx.db.valeur("SELECT COUNT(*) FROM factures") == 0
    assert "1 non vérifiée" in hote().historique[-1][2]       # la 2e facture n'a pas été montrée
    assert fenetre.pile.currentWidget() is page


# --- confirmations en ligne, messages discrets, historique --------------------------------


# --- visionneuse ---------------------------------------------------------------------------

def test_visionneuse_pdf_multipage_et_image(appli, ctx, fenetre, tmp_path, monkeypatch):  # noqa: F811
    ouverts = []
    monkeypatch.setattr(fichiers.QDesktopServices, "openUrl", lambda url: ouverts.append(url) or True)
    panneau = fichiers.voir_fichier(pdf(tmp_path / "trois.pdf", 3))
    v = panneau.visionneuse
    assert v.pages == 3 and not v.image.isNull() and v.b_suivante.isVisibleTo(panneau)
    v.aller(1)
    assert v.page == 1 and v.numero.text() == "Page 2 sur 3"
    v.zoomer(1.25)
    assert v.zoom == 1.25
    panneau.reject()
    panneau = fichiers.voir_fichier(image(tmp_path / "photo.png"))
    assert panneau.visionneuse.pages == 1 and not panneau.visionneuse.image.isNull()
    assert ouverts == []                                    # rien n'a été ouvert dans un autre programme
    boutons = [b.text() for b in panneau.findChildren(QPushButton)]
    assert "Ouvrir dans Windows" in boutons and "Afficher dans le dossier" in boutons
    panneau.reject()
    assert fichiers.voir_fichier(tmp_path / "absent.pdf") is None
    assert "introuvable" in hote().historique[-1][2]


# --- correction du bug « Ouvrir » de la fiche d'un achat ----------------------------------

def test_nouvel_achat_photo_et_facture_ajoutees_ouvertes_dans_l_appli(appli, ctx, fenetre, tmp_path,
                                                                        monkeypatch):  # noqa: F811
    ouverts = []
    monkeypatch.setattr(fichiers.QDesktopServices, "openUrl", lambda url: ouverts.append(url) or True)
    fenetre.aller("achats")
    fiche = DialogueAchat(fenetre, ctx)
    fiche.ouvrir()
    # « Ajouter » ouvre le choix de fichier DANS la fenêtre (plus de fenêtre Windows), avec les bonnes extensions.
    from inventaire.ui import choix_fichier
    choix = {}

    def choisir(titre, extensions=(), **options):
        choix["extensions"] = tuple(extensions)
        return [pdf(tmp_path / "facture.pdf", 2), tmp_path / "autre.pdf"]

    monkeypatch.setattr(choix_fichier, "choisir_fichiers", choisir)
    pdf(tmp_path / "autre.pdf", 1)
    fiche.depot_factures.choisir()
    assert set(choix["extensions"]) == {".pdf", ".jpg", ".jpeg", ".png"} and fiche.factures.rowCount() == 2
    # Glisser-déposer une photo dans la même zone que « Ajouter ».
    donnees = QMimeData()
    donnees.setUrls([QUrl.fromLocalFile(str(image(tmp_path / "photo.png")))])
    depot = QDropEvent(QPointF(5, 5), Qt.DropAction.CopyAction, donnees, Qt.MouseButton.LeftButton,
                       Qt.KeyboardModifier.NoModifier)
    fiche.depot_photos.dropEvent(depot)
    assert fiche.liste_photos.count() == 1
    # « Ouvrir » : dans la visionneuse de l'appli (avant même l'enregistrement).
    fiche.factures.selectRow(0)
    fiche._ouvrir_facture(fiche.factures.ident())
    assert isinstance(hote().dessus(), fichiers.PanneauFichier) and hote().dessus().visionneuse.pages == 2
    hote().dessus().reject()
    fiche.liste_photos.setCurrentRow(0)
    fiche._ouvrir_photo()
    assert isinstance(hote().dessus(), fichiers.PanneauFichier) and not hote().dessus().visionneuse.image.isNull()
    hote().dessus().reject()
    assert ouverts == []
    # Enregistrer : photo et factures copiées dans le dossier de l'appli et liées à l'achat.
    fiche.nom.setText("Imprimante")
    fiche._enregistrer()
    achat = achats.lister(ctx.db)[0]
    liees = achats.factures_liees(ctx.db, achat["id"])
    assert len(liees) == 2 and all(chemins.absolu(f["fichier"]).is_file() for f in liees)
    assert all(chemins.absolu(f["fichier"]).is_relative_to(chemins.dossier_donnees() / "factures") for f in liees)
    photo = achats.photos(ctx.db, achat["id"])[0]
    assert chemins.absolu(photo["fichier"]).is_relative_to(chemins.dossier_donnees() / "photos")
    # Fiche existante : « Ouvrir » sans rien choisir le dit, au lieu de ne rien faire.
    fiche = DialogueAchat(fenetre, ctx, achat["id"])
    fiche.ouvrir()
    fiche._ouvrir_facture(None)
    assert "Choisissez d'abord une facture" in hote().historique[-1][2]
    fiche.reject()


def test_retirer_une_photo_puis_annuler(appli, ctx, fenetre, tmp_path):  # noqa: F811
    ident = creer_achat(ctx.db, "Lampe", 30)
    achats.ajouter_photo(ctx.db, ident, image(tmp_path / "lampe.png"))
    fichier = chemins.absolu(achats.photos(ctx.db, ident)[0]["fichier"])
    fiche = DialogueAchat(fenetre, ctx, ident)
    fiche.ouvrir()
    fiche.liste_photos.setCurrentRow(0)
    fiche._retirer_photo()
    assert achats.photos(ctx.db, ident) == [] and not fichier.exists()
    toast = [t for t in fenetre.zone.toasts.children() if getattr(t, "action", None)][-1]
    toast.action.click()                                    # « Annuler »
    assert len(achats.photos(ctx.db, ident)) == 1 and fichier.exists() and fiche.liste_photos.count() == 1
    fiche.reject()


def test_coller_une_image(appli, ctx, fenetre):  # noqa: F811
    zone = fichiers.ZoneFichiers("Photos", fichiers.EXTENSIONS_IMAGES)
    recus = []
    zone.fichiers.connect(recus.extend)
    img = QImage(64, 64, QImage.Format.Format_RGB32)
    img.fill(Qt.GlobalColor.red)
    QApplication.clipboard().setImage(img)
    zone.coller()
    assert len(recus) == 1 and recus[0].suffix == ".png" and recus[0].is_file()


# --- rappels dans l'appli -----------------------------------------------------------------


def test_reporter_depuis_le_bandeau(appli, ctx, fenetre):  # noqa: F811
    ident = ctx.db.inserer("rappels", {"titre": "Payer", "date": date.today().isoformat(), "heure": "00:00",
                                       "repetition": "aucune"})
    ctx.afficher_rappel(ctx.db.lire("rappels", ident))
    ctx._rappels_affiches[ident]._reporter(rappels.REPORTS["Demain"])
    assert rappels.a_sonner(ctx.db) == [] and not fenetre.zone.bandeaux.isVisible()
