"""Les deux dossiers PDF : inventaire pour l'assurance et dossier de panne."""

import os
import re
import unicodedata
from datetime import date
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from PySide6.QtCore import QThreadPool  # noqa: E402
from PySide6.QtGui import QColor, QImage  # noqa: E402

from conftest import creer_achat  # noqa: E402
from test_actions_pages import fenetre, page, reponses  # noqa: E402, F401 - fixtures partagées
from test_interface import appli, ctx  # noqa: E402, F401
from test_securite_1_6 import coffre_actif, fenetre_securisee  # noqa: E402, F401

from inventaire import achats, chemins, dossiers_pdf, langues, sav  # noqa: E402
from inventaire.paresseux import pymupdf  # noqa: E402
from inventaire.ui import dossiers, theme  # noqa: E402
from inventaire.ui.dialogues import DialoguePanne  # noqa: E402

SECRET = "Un vélo très bleu 2026"


@pytest.fixture(autouse=True)
def police(appli):  # noqa: F811
    theme.charger_police_pdf()


def fichier_pdf(chemin: Path, textes, angles=None, **options) -> Path:
    d = pymupdf.open()
    for i, texte in enumerate(textes):
        p = d.new_page()
        p.insert_text((60, 90), texte, fontsize=30)
        p.set_rotation((angles or {}).get(i, 0))
    d.save(chemin, **options)
    return chemin


def image(chemin: Path, couleur="#d02020", taille=(1600, 900)) -> Path:
    i = QImage(*taille, QImage.Format.Format_RGB32)
    i.fill(QColor(couleur))
    assert i.save(str(chemin))
    return chemin


def lier(db, fichier: Path, *idents, numero="F-1") -> int:
    f = db.inserer("factures", {"fichier": achats.copier_fichier(fichier, "factures", "f"), "numero_facture": numero})
    for i in idents:
        db.executer("INSERT INTO achat_factures (achat_id, facture_id) VALUES (?, ?)", (i, f))
    return f


def ouvrir(resultat):
    return pymupdf.open(stream=resultat.octets, filetype="pdf")


def tout(db):
    return dossiers_pdf.preparer(db, achats.possedes(db))


# --- contenu des PDF -----------------------------------------------------------------------

def test_assurance_objets_totaux_et_renvois(db, tmp_path):
    casque = creer_achat(db, "Casque WH-1000XM5", 330, numero_serie="CN-0V4G7X-FCC00", lieu_stockage="Salon")
    creer_achat(db, "Lampe", 20)
    creer_achat(db, "Vieux vélo", 500, etat="vendu")
    lier(db, fichier_pdf(tmp_path / "f.pdf", ["PREMIERE PAGE", "SECONDE PAGE"]), casque)
    r = dossiers_pdf.assurance(tout(db), "Camille Exemple, contrat 1")
    d = ouvrir(r)
    texte = "".join(p.get_text() for p in d)
    assert r.illisibles == 0 and r.pages == d.page_count == 4
    assert "Camille Exemple, contrat 1" in texte and "350,00" in d[0].get_text().replace("\xa0", " ")
    assert "WH-1000XM5" in texte and "CN-0V4G7X-FCC00" in texte and "Salon" in texte      # copiable tel quel
    assert "Vieux vélo" not in texte                                                        # plus chez vous
    numero = int(re.search(r"page (\d+)", d[1].get_text()).group(1))
    assert "PREMIERE PAGE" in d[numero - 1].get_text() and "SECONDE PAGE" in d[numero].get_text()
    assert "Page 4 sur 4" in d[3].get_text()


def test_facture_commune_une_seule_fois(db, tmp_path):
    a, b = creer_achat(db, "Écran", 100), creer_achat(db, "Clavier", 50)
    lier(db, fichier_pdf(tmp_path / "f.pdf", ["COMMUNE"]), a, b)
    d = ouvrir(dossiers_pdf.assurance(tout(db)))
    avec = [p for p in d if "COMMUNE" in p.get_text()]
    assert len(avec) == 1 and "Écran" in avec[0].get_text() and "Clavier" in avec[0].get_text()


@pytest.mark.parametrize("angle", [0, 90, 180, 270])
def test_facture_tournee_recopiee_comme_on_la_voit(db, tmp_path, angle):
    source = fichier_pdf(tmp_path / "f.pdf", ["HAUT"], {0: angle})
    lier(db, source, creer_achat(db))
    contenu = tout(db)
    d = ouvrir(dossiers_pdf.assurance(contenu))
    cadre = dossiers_pdf._Piece(next(iter(contenu.factures.values()))).cadre(0)
    zone = pymupdf.Rect(cadre.x(), cadre.y(), cadre.right(), cadre.bottom())
    with pymupdf.open(source) as s:
        vue, attendue = s[0].rect, s[0].search_for("HAUT")[0] * s[0].rotation_matrix
    trouvee = d[-1].search_for("HAUT", clip=zone)[0]
    for a, b in ((trouvee.x0 - zone.x0, attendue.x0), (trouvee.y0 - zone.y0, attendue.y0)):
        assert a == pytest.approx(b * zone.width / vue.width, abs=3)


def test_factures_illisibles_signalees_et_le_dossier_se_fait(db, tmp_path):
    ident = creer_achat(db)
    lier(db, fichier_pdf(tmp_path / "p.pdf", ["X"], encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="a", owner_pw="b"), ident)
    (tmp_path / "abime.pdf").write_bytes(b"%PDF-1.7 rien")
    (tmp_path / "abimee.jpg").write_bytes(b"rien")
    lier(db, tmp_path / "abime.pdf", ident)
    lier(db, tmp_path / "abimee.jpg", ident)
    lier(db, image(tmp_path / "ticket.jpg"), ident)
    r = dossiers_pdf.assurance(tout(db))
    d = ouvrir(r)
    assert r.illisibles == 3 and sum("n'a pas pu être lu" in p.get_text() for p in d) == 3
    assert sum(bool(p.get_images()) for p in d) == 1


def test_photo_presente_ou_non_et_photo_abimee(db, tmp_path):
    a, b = creer_achat(db, "Avec"), creer_achat(db, "Abîmée")
    achats.ajouter_photo(db, a, image(tmp_path / "p.jpg"))
    achats.ajouter_photo(db, b, image(tmp_path / "q.jpg"))
    chemins.absolu(achats.photos(db, b)[0]["fichier"]).write_bytes(b"rien")
    d = ouvrir(dossiers_pdf.assurance(tout(db)))
    lignes = [x.strip() for x in d[0].get_text().splitlines() if x.strip()]
    assert len(d[1].get_images()) == 1 and lignes[lignes.index("avec photo") - 1] == "1"      # l'abîmée ne compte pas
    sans = dossiers_pdf.preparer(db, achats.possedes(db), photos=False)
    assert not ouvrir(dossiers_pdf.assurance(sans))[1].get_images()


def test_sans_factures_entieres_le_numero_reste_ecrit(db, tmp_path):
    lier(db, fichier_pdf(tmp_path / "f.pdf", ["CONTENU"]), creer_achat(db), numero="F-2026-77")
    r = dossiers_pdf.assurance(dossiers_pdf.preparer(db, achats.possedes(db), factures=False))
    texte = "".join(p.get_text() for p in ouvrir(r))
    assert r.pages == 2 and "F-2026-77" in texte and "CONTENU" not in texte


def test_mot_de_passe_du_pdf(db):
    creer_achat(db, "Objet secret")
    r = dossiers_pdf.assurance(tout(db), "", SECRET)
    d = ouvrir(r)
    assert d.needs_pass and not d.authenticate("autre") and b"Objet secret" not in r.octets
    assert d.authenticate(SECRET) and "Objet secret" in d[1].get_text()


def test_gros_inventaire_et_donnees_extremes(db):
    creer_achat(db, "Nom interminable " * 30, None, None, numero_serie="S" * 200, quantite=4)
    for i in range(300):
        creer_achat(db, f"Objet {i}", i)
    r = dossiers_pdf.assurance(tout(db), "Identité " * 60)
    d = ouvrir(r)
    texte = "".join(p.get_text() for p in d)
    assert all(f"Objet {i}\n" in texte for i in range(300)) and f"sur {r.pages}" in d[-1].get_text()
    for p in d:                                       # rien ne sort de la page
        assert all(m[0] >= 40 and m[2] <= 556 and m[3] <= 820 for m in p.get_text("words"))


def test_assurance_vide(db):
    assert dossiers_pdf.assurance(tout(db)).pages >= 1


def test_dossier_de_panne(db, tmp_path):
    ident = creer_achat(db, "Lave-linge", 599, date.today().isoformat(), numero_serie="FD-1")
    message = sav.fiche_panne(db, ident)["message"].replace(sav.panne_a_decrire(), "Ne vidange plus.")
    sans = ouvrir(dossiers_pdf.panne(dossiers_pdf.preparer_panne(db, ident, message, "Camille")))
    assert "La facture est jointe" not in sans[0].get_text() and sans.page_count == 1
    lier(db, fichier_pdf(tmp_path / "f.pdf", ["FACTURE ORIGINALE"]), ident)
    d = ouvrir(dossiers_pdf.panne(dossiers_pdf.preparer_panne(db, ident, message, "Camille")))
    texte = d[0].get_text()
    assert "Ne vidange plus." in texte and "La facture est jointe" in texte and "à votre disposition" not in texte
    assert "sous garantie" in texte and "FD-1" in texte and texte.count("Camille") == 2
    assert "FACTURE ORIGINALE" in d[1].get_text()


def test_gras_et_normal_dans_le_pdf(db):
    """La 3.5.0 écrivait le titre en maigre et la lettre en gras : Qt confondait les graisses d'Inter."""
    ident = creer_achat(db, "Radio", 20, date.today().isoformat())
    d = ouvrir(dossiers_pdf.panne(dossiers_pdf.preparer_panne(db, ident, "Objet : panne\n\nBonjour,\nElle est en panne.")))
    fontes = {s["text"].strip(): s["font"] for b in d[0].get_text("dict")["blocks"] for l in b.get("lines", ())
              for s in l["spans"]}
    titre, lettre = fontes[langues.tr("Demande de prise en charge sous garantie")], fontes["Bonjour,"]
    assert "700" in titre and ("400" in lettre or "Regular" in lettre) and "600" in fontes["Objet : panne"], fontes


def test_police_des_pdf_sur_mac(monkeypatch):
    """La police de macOS est variable comme Inter : le russe et l'arabe prennent Helvetica Neue, un fichier par graisse."""
    monkeypatch.setattr(dossiers_pdf.mac, "ICI", True)
    try:
        for code, premiere in (("ru", "Helvetica Neue"), ("ar", "Helvetica Neue"), ("fr", "Inter 700"), ("ja", "Inter 700")):
            langues.choisir(code)
            assert dossiers_pdf._Feuille.fonte(26, 700).families()[0] == premiere, code
            assert dossiers_pdf._Feuille.fonte(11, 600).weight() == (700 if code in ("ru", "ar") else 600), code
    finally:
        langues.choisir("fr")


def test_panne_hors_garantie_et_message_tres_long(db):
    ident = creer_achat(db, "Radio", 20, "2015-01-01")
    p = dossiers_pdf.preparer_panne(db, ident, "Bonjour,\n" + "Longue histoire. " * 900 + "\n" + "m" * 700 + "\nFIN")
    d = ouvrir(dossiers_pdf.panne(p))
    assert "Demande de réparation" in d[0].get_text() and d.page_count > 2 and "FIN" in d[-1].get_text()
    for q in d:
        assert all(m[2] <= 556 and m[3] <= 820 for m in q.get_text("words"))


@pytest.mark.parametrize("code", langues.LANGUES)
def test_les_deux_dossiers_dans_chaque_langue(db, tmp_path, code):
    ident = creer_achat(db, "Radio", 20, date.today().isoformat())
    lier(db, fichier_pdf(tmp_path / "f.pdf", ["X"]), ident)
    langues.choisir(code)
    try:
        a = ouvrir(dossiers_pdf.assurance(tout(db)))
        p = ouvrir(dossiers_pdf.panne(dossiers_pdf.preparer_panne(db, ident, sav.fiche_panne(db, ident)["message"])))
        titre = langues.tr("Inventaire de mes biens")
        assert len(a) >= 2 and len(p) >= 2
        if code != "vi" and all("LATIN" in unicodedata.name(c) for c in titre if c.isalpha()):
            # les autres écritures viennent des polices de Windows, absentes de cet essai sans écran
            assert titre in a[0].get_text() and sav.phrase_facture(jointe=True)[:20] in p[0].get_text()
        for d in (a, p):
            assert all(m[0] >= 40 and m[2] <= 556 for q in d for m in q.get_text("words"))
    finally:
        langues.choisir("fr")


def test_ecriture_impossible_garde_l_ancien_fichier(tmp_path, monkeypatch):
    but = tmp_path / "d.pdf"
    but.write_bytes(b"ancien")
    monkeypatch.setattr(chemins, "patienter", lambda action, essais=8: (_ for _ in ()).throw(PermissionError(13, "occupé")))
    with pytest.raises(achats.CopieImpossible):
        dossiers_pdf.ecrire(dossiers_pdf.Resultat(b"nouveau", 1, 0), but)
    assert but.read_bytes() == b"ancien" and [f.name for f in tmp_path.iterdir()] == ["d.pdf"]


# --- écrans --------------------------------------------------------------------------------

@pytest.fixture
def vers(tmp_path, monkeypatch):
    """L'emplacement du PDF est choisi d'avance ; les fichiers ouverts dans la visionneuse sont notés."""
    from inventaire.ui import fichiers
    sortie, vus = tmp_path / "dossier.pdf", []
    monkeypatch.setattr(dossiers, "demander_emplacement", lambda titre, nom: sortie)
    monkeypatch.setattr(fichiers, "voir_fichier", lambda chemin, titre="": vus.append(Path(chemin)))
    sortie_et_vus = (sortie, vus)
    return sortie_et_vus


def finir(appli, ctx):  # noqa: F811
    for _ in range(200):
        QThreadPool.globalInstance().waitForDone(50)
        appli.processEvents()
        if not ctx._taches:
            break


def test_bouton_cache_sans_achat(fenetre, ctx, appli):  # noqa: F811
    p = page(fenetre, "achats")
    assert p.b_assurance.isHidden()
    creer_achat(ctx.db, "Casque", 100)
    ctx.modifie.emit()
    fenetre.aller("achats")
    appli.processEvents()
    assert not p.b_assurance.isHidden()
    p.b_assurance.click()
    assert isinstance(fenetre.hote.dessus(), dossiers.PanneauAssurance)
    fenetre.hote.dessus().reject()


def test_tout_puis_choisir(fenetre, ctx, appli, vers):  # noqa: F811
    ids = [creer_achat(ctx.db, n, p) for n, p in (("Casque", 100), ("Vélo", 900), ("Lampe", 20))]
    d = dossiers.PanneauAssurance(fenetre, ctx)
    d.ouvrir()
    assert "3 objets" in d.resume.text() and d.b_creer.isEnabled()
    d.b_choisir.click()
    assert "0 objet" in d.resume.text() and not d.b_creer.isEnabled()      # rien n'est coché d'avance
    d._choisir(ids[1], True)
    d.identite.setText("  Camille  ")
    d._creer()
    finir(appli, ctx)
    texte = "".join(p.get_text() for p in pymupdf.open(vers[0]))
    assert "Vélo" in texte and "Casque" not in texte and "Camille" in texte
    assert vers[1] == [vers[0]] and not d.ouvert() and ctx.db.param("assurance_identite") == "Camille"


def test_recherche_sans_perdre_le_choix(fenetre, ctx, appli):  # noqa: F811
    ids = [creer_achat(ctx.db, f"Objet {i}", i) for i in range(12)] + [creer_achat(ctx.db, "Élan bleu", 5)]
    d = dossiers.PanneauAssurance(fenetre, ctx)
    d.ouvrir()
    d.b_choisir.click()
    d._choisir(ids[0], True)
    d.recherche.champ.setText("elan")
    assert [i for i, (ligne, _) in d._lignes.items() if not ligne.isHidden()] == [ids[-1]]
    ctx.modifie.emit()
    assert "1 objet" in d.resume.text()
    achats.supprimer(ctx.db, ids[0])
    ctx.modifie.emit()
    assert not d.b_creer.isEnabled()
    d.reject()


def test_manques_a_jour_apres_correction(fenetre, ctx, appli):  # noqa: F811
    ident = creer_achat(ctx.db, "Casque", 100)
    d = dossiers.PanneauAssurance(fenetre, ctx)
    d.ouvrir()
    ligne, texte = d.lignes_manques["serie"]
    assert not ligne.isHidden() and texte.text().startswith("1 objet")
    d._voir("serie")
    liste = fenetre.hote.dessus()
    assert isinstance(liste, dossiers.PanneauManques) and liste.fini.isHidden()
    ctx.db.executer("UPDATE achats SET numero_serie = 'S1' WHERE id = ?", (ident,))
    ctx.modifie.emit()
    assert ligne.isHidden() and not liste.fini.isHidden()
    liste.reject()
    d.reject()


def test_protege_par_mot_de_passe(fenetre, ctx, appli, vers):  # noqa: F811
    creer_achat(ctx.db, "Casque", 100)
    d = dossiers.PanneauAssurance(fenetre, ctx)
    d.ouvrir()
    d.proteger.setChecked(True)
    for mdp, confirmation in (("court", "court"), (SECRET, "autre"), ("é" * 15 + SECRET, "é" * 15 + SECRET)):
        d.nouveau.mdp.setText(mdp)
        d.nouveau.confirmation.setText(confirmation)
        d._creer()
        assert d.resume.property("niveau") == "rouge" and not vers[0].exists()
    d.nouveau.mdp.setText(SECRET)
    assert "1 objet" in d.resume.text()                          # l'erreur s'efface dès qu'on corrige
    d.nouveau.confirmation.setText(SECRET)
    d._creer()
    finir(appli, ctx)
    p = pymupdf.open(vers[0])
    assert p.needs_pass and p.authenticate(SECRET) and vers[1] == []
    assert SECRET not in str([tuple(l) for l in ctx.db.tous("SELECT * FROM parametres")])


def test_erreur_d_ecriture_dite_et_panneau_garde(fenetre, ctx, appli, vers, monkeypatch):  # noqa: F811
    dits = []
    monkeypatch.setattr(dossiers, "informer", lambda *a, **k: dits.append((a[1:], k)))
    monkeypatch.setattr(dossiers_pdf, "ecrire",
                        lambda r, c: (_ for _ in ()).throw(achats.CopieImpossible("disque plein")))
    creer_achat(ctx.db, "Casque", 100)
    d = dossiers.PanneauAssurance(fenetre, ctx)
    d.ouvrir()
    d._creer()
    assert not d.b_creer.isEnabled()                              # pas de second clic pendant la création
    finir(appli, ctx)
    assert len(dits) == 1 and "disque plein" in dits[0][0][1] and d.ouvert() and d.b_creer.isEnabled()
    d.reject()


def test_annuler_l_emplacement_ne_fait_rien(fenetre, ctx, appli, monkeypatch):  # noqa: F811
    monkeypatch.setattr(dossiers, "demander_emplacement", lambda titre, nom: None)
    creer_achat(ctx.db, "Casque", 100)
    d = dossiers.PanneauAssurance(fenetre, ctx)
    d.ouvrir()
    d._creer()
    assert d.ouvert() and d.b_creer.isEnabled() and not ctx._taches
    d.reject()


def test_coffre_les_fichiers_chiffres_sont_lus(fenetre_securisee, appli, tmp_path):  # noqa: F811
    _, c = fenetre_securisee
    ident = creer_achat(c.db, "Casque", 100)
    achats.ajouter_photo(c.db, ident, image(tmp_path / "p.jpg"))
    lier(c.db, fichier_pdf(tmp_path / "f.pdf", ["SOUS COFFRE"]), ident)
    brut = chemins.absolu(achats.factures_liees(c.db, ident)[0]["fichier"]).read_bytes()
    assert not brut.startswith(b"%PDF")
    r = dossiers_pdf.assurance(tout(c.db))
    d = ouvrir(r)
    assert r.illisibles == 0 and "SOUS COFFRE" in d[-1].get_text() and d[1].get_images()


def test_panne_description_dans_le_message(fenetre, ctx, appli, vers):  # noqa: F811
    ident = creer_achat(ctx.db, "Aspirateur", 200, date.today().isoformat())
    d = DialoguePanne(fenetre, ctx, ident)
    d.ouvrir()
    d._creer_pdf()
    assert d.confirmation.property("niveau") == "orange" and not vers[0].exists()       # panne pas encore décrite
    d.message.setPlainText(d.message.toPlainText() + "\nAjout à la main")
    for texte in ("N", "Ne", "Ne marche plus"):
        d.panne.setText(texte)
        d._decrire(texte)
    m = d.message.toPlainText()
    assert m.count("Ne marche plus") == 1 and sav.panne_a_decrire() not in m and "Ajout à la main" in m
    d.panne.setText("")
    d._decrire("")
    assert sav.panne_a_decrire() in d.message.toPlainText()
    d._decrire("Ne marche plus")
    d.mon_nom.setText("Camille")
    d._creer_pdf()
    finir(appli, ctx)
    texte = "".join(p.get_text() for p in pymupdf.open(vers[0]))
    assert "Ne marche plus" in texte and "Ajout à la main" in texte and "Camille" in texte
    assert vers[1] == [vers[0]] and ctx.db.param("mon_nom") == "Camille" and d.b_pdf.isEnabled()
    d.reject()


def test_panne_message_reecrit_a_la_main_reste_intact(fenetre, ctx, appli):  # noqa: F811
    d = DialoguePanne(fenetre, ctx, creer_achat(ctx.db, "Aspirateur", 200))
    d.message.setPlainText("Mon propre texte")
    d._decrire("En panne")
    assert d.message.toPlainText() == "Mon propre texte"
