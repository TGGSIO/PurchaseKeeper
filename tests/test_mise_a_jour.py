"""Mises à jour : un faux GitHub sur ce PC, et des fichiers dans des dossiers temporaires."""

from __future__ import annotations

import hashlib
import json
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from inventaire import VERSION, chemins
from inventaire import mise_a_jour as maj

NEUF = b"MZ" + b"nouvelle version " * 40000


class FauxGitHub:
    def __init__(self):
        self.version, self.fichier, self.erreur, self.empreinte, self.taille, self.demandes = "v99.0.0", NEUF, 0, None, None, []
        faux = self

        class Reponse(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_GET(self):  # noqa: N802
                faux.demandes.append((self.path, dict(self.headers)))
                if faux.erreur:
                    self.send_error(faux.erreur)
                    return
                corps = faux.fichier if self.path.endswith(".exe") else json.dumps(faux.publiee()).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(corps)))
                self.end_headers()
                self.wfile.write(corps)

        self.serveur = ThreadingHTTPServer(("127.0.0.1", 0), Reponse)
        self.adresse = f"http://127.0.0.1:{self.serveur.server_port}"
        self.autre_adresse = ""
        threading.Thread(target=self.serveur.serve_forever, daemon=True).start()

    def publiee(self) -> dict:
        lien = self.autre_adresse or f"{self.adresse}/{maj.DEPOT}/releases/download/{self.version}/PurchaseKeeper.exe"
        return {"tag_name": self.version, "assets": [
            {"name": "autre.zip", "browser_download_url": lien, "size": 3, "digest": "sha256:" + "0" * 64},
            {"name": "PurchaseKeeper.exe", "browser_download_url": lien, "size": self.taille or len(NEUF),
             "digest": self.empreinte if self.empreinte is not None else "sha256:" + hashlib.sha256(NEUF).hexdigest()}]}


@pytest.fixture
def github(dossier, monkeypatch, comme_windows):
    faux = FauxGitHub()
    monkeypatch.setenv(maj.VAR_ESSAI, faux.adresse)
    yield faux
    faux.serveur.shutdown()
    faux.serveur.server_close()


@pytest.fixture
def exe(tmp_path):
    d = tmp_path / "programme é"
    d.mkdir()
    f = d / "PurchaseKeeper.exe"
    f.write_bytes(b"MZ ancienne version")
    return f


def test_comparaison_des_versions():
    assert maj.nombres("v3.10.0") > maj.nombres("3.9.9") and maj.nombres("3.3") == maj.nombres("3.3.0")


def test_cherche_seulement_plus_recent(github):
    n = maj.chercher()
    assert (n.version, n.taille, n.empreinte) == ("99.0.0", len(NEUF), hashlib.sha256(NEUF).hexdigest())
    assert n.page.endswith("/releases/tag/v99.0.0")
    for version in ("v" + VERSION, "v0.1.0", "", "nouvelle", "v99.0.0-essai"):
        github.version = version
        assert maj.chercher() is None, version


def test_rien_de_personnel_dans_la_demande(github):
    maj.chercher()
    chemin, entetes = github.demandes[0]
    assert chemin == f"/repos/{maj.DEPOT}/releases/latest"
    assert set(entetes) <= {"Accept-Encoding", "Host", "User-Agent", "Accept", "Connection"}
    assert entetes["User-Agent"] == "PurchaseKeeper"


def test_fichier_sans_empreinte_ou_venu_d_ailleurs_jamais_installe(github, exe):
    github.empreinte = ""
    assert not maj.peut_installer(maj.chercher(), exe)
    github.empreinte, github.autre_adresse = None, "http://127.0.0.1:1/PurchaseKeeper.exe"
    assert not maj.peut_installer(maj.chercher(), exe)
    github.autre_adresse = ""
    assert maj.peut_installer(maj.chercher(), exe) and not maj.peut_installer(maj.chercher())     # depuis le code : non
    assert os.listdir(exe.parent) == [exe.name]


def test_faux_github_refuse_hors_des_tests(monkeypatch):
    monkeypatch.setenv(maj.VAR_ESSAI, "http://127.0.0.1:9")
    monkeypatch.delenv(chemins.VAR_DOSSIER_TEST, raising=False)
    assert maj._serveurs()[0] == "https://api.github.com"
    monkeypatch.setenv(chemins.VAR_DOSSIER_TEST, "x")
    monkeypatch.setenv(maj.VAR_ESSAI, "http://exemple.fr:80")
    assert maj._serveurs()[0] == "https://api.github.com"


def test_telecharge_puis_remplace(github, exe):
    avance = []
    f = maj.telecharger(maj.chercher(), exe, avance.append)
    assert f.read_bytes() == NEUF and avance[-1] == 100 and exe.read_bytes() == b"MZ ancienne version"
    maj.remplacer(exe)
    assert exe.read_bytes() == NEUF and maj.ancien(exe).read_bytes() == b"MZ ancienne version" and not f.exists()


@pytest.mark.parametrize("fichier", [NEUF[:-1], NEUF + b"x", b"XX" + NEUF[2:], b""])
def test_fichier_abime_efface(github, exe, fichier):
    n = maj.chercher()
    github.fichier = fichier
    with pytest.raises(Exception):
        maj.telecharger(n, exe)
    assert os.listdir(exe.parent) == [exe.name] and exe.read_bytes() == b"MZ ancienne version"


def test_arret_pendant_le_telechargement(github, exe):
    arret = threading.Event()
    arret.set()
    with pytest.raises(maj.Arrete):
        maj.telecharger(maj.chercher(), exe, None, arret)
    assert os.listdir(exe.parent) == [exe.name]


def test_remplacement_rate_l_ancien_est_remis(github, exe, monkeypatch):
    maj.telecharger(maj.chercher(), exe)
    vrai = os.replace

    def bloque(de, vers):
        if str(de).endswith(".nouveau"):
            raise PermissionError("retenu par un antivirus")
        vrai(de, vers)
    monkeypatch.setattr(maj.os, "replace", bloque)
    with pytest.raises(OSError):
        maj.remplacer(exe, essais=1)
    assert exe.read_bytes() == b"MZ ancienne version" and not maj.ancien(exe).exists()


def test_remplacement_sans_nouveau_fichier(exe):
    with pytest.raises(OSError):
        maj.remplacer(exe, essais=1)
    assert exe.read_bytes() == b"MZ ancienne version"


def test_plus_tard_une_semaine(dossier):
    chemins.ecrire_config({"theme": "clair"})
    maj.plus_tard("99.0.0")
    assert maj.refusee_recemment("99.0.0") and not maj.refusee_recemment("99.0.1")
    config = chemins.lire_config()
    assert config["theme"] == "clair"
    config["maj_plus_tard"]["date"] = time.time() - 8 * 86400
    chemins.ecrire_config(config)
    assert not maj.refusee_recemment("99.0.0")
    assert maj.automatique()
    maj.definir_automatique(False)
    assert not maj.automatique() and chemins.lire_config()["theme"] == "clair"


# --- interface ------------------------------------------------------------------------------

@pytest.fixture
def appli(db, exe):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication(sys.argv[:1])
    from inventaire.ui import theme
    from inventaire.ui.contexte import Contexte
    from inventaire.ui.fenetre import Fenetre
    from inventaire.ui.ia import ServiceIA
    from inventaire.ui.maj import ServiceMaj
    from inventaire.ui.traitement import TraitementFactures
    theme.appliquer(app, "clair")
    ctx = Contexte(db)
    ctx.ia, ctx.traitement = ServiceIA(ctx), TraitementFactures(ctx)
    ctx.maj = ServiceMaj(ctx, exe)
    fenetre = Fenetre(ctx)
    fenetre.resize(1160, 760)
    fenetre.show()

    def attendre(condition, delai=8):
        fin = time.time() + delai
        while not condition() and time.time() < fin:
            app.processEvents()
            time.sleep(0.01)
        assert condition()
    yield ctx, fenetre, attendre
    ctx.maj._arret.set()
    fenetre.hote.tout_effacer()
    fenetre.hide()
    fenetre.deleteLater()
    app.processEvents()


def _repondre(fenetre, oui):
    """Répond à la question dès qu'elle s'affiche."""
    from PySide6.QtCore import QTimer
    vues = []

    def voir():
        if fenetre.hote.barre is None:
            QTimer.singleShot(30, voir)
            return
        vues.append(fenetre.hote.barre)
        fenetre.hote.barre.repondre(oui)
    QTimer.singleShot(0, voir)
    return vues


def test_proposee_puis_installee(github, appli, exe):
    ctx, fenetre, attendre = appli
    prets = []
    ctx.maj.pret.connect(lambda: prets.append(1))
    vues = _repondre(fenetre, True)
    ctx.maj.au_demarrage()
    attendre(lambda: prets)
    assert vues and maj.nouveau(exe).read_bytes() == NEUF


def test_plus_tard_puis_encore_dans_les_reglages(github, appli, exe):
    ctx, fenetre, attendre = appli
    vues = _repondre(fenetre, False)
    ctx.maj.au_demarrage()
    attendre(lambda: vues and maj.refusee_recemment("99.0.0"))
    ctx.maj._proposee = ""                        # comme au démarrage suivant
    ctx.maj.au_demarrage()
    attendre(lambda: not ctx.maj.occupe)
    assert fenetre.hote.barre is None and ctx.maj.nouveaute.version == "99.0.0"
    assert os.listdir(exe.parent) == [exe.name]


def test_reglage_coupe_aucune_demande(github, appli):
    ctx, _, _ = appli
    maj.definir_automatique(False)
    ctx.maj.au_demarrage()
    assert not ctx.maj.occupe and not github.demandes


def test_sans_internet_silencieux(github, appli):
    ctx, fenetre, attendre = appli
    github.erreur = 503
    ctx.maj.au_demarrage()
    attendre(lambda: not ctx.maj.occupe)
    assert ctx.maj.niveau == "orange" and fenetre.hote.barre is None and not fenetre.hote.historique


def test_attend_la_fermeture_de_la_fiche(github, appli):
    """Une fiche en cours de saisie n'est jamais perdue : pas de question ni de fermeture avant qu'elle soit fermée."""
    from inventaire.ui.hote import Panneau
    ctx, fenetre, attendre = appli
    prets = []
    ctx.maj.pret.connect(lambda: prets.append(1))
    panneau = Panneau(fenetre)
    panneau.ouvrir()
    ctx.maj.chercher()
    attendre(lambda: ctx.maj.nouveaute)
    ctx.maj._proposer()
    assert fenetre.hote.barre is None
    ctx.maj.accepter()
    attendre(lambda: "prête" in ctx.maj.texte)
    assert not prets
    panneau.reject()
    attendre(lambda: prets)


def test_echec_du_telechargement_on_peut_reessayer(github, appli, exe):
    ctx, _, attendre = appli
    ctx.maj.chercher()
    attendre(lambda: ctx.maj.nouveaute)
    github.fichier = b"abime"
    ctx.maj.accepter()
    attendre(lambda: ctx.maj.niveau == "rouge")
    assert not ctx.maj.installation and os.listdir(exe.parent) == [exe.name]
    github.fichier = NEUF
    prets = []
    ctx.maj.pret.connect(lambda: prets.append(1))
    ctx.maj.accepter()
    attendre(lambda: prets)


def test_groupe_dans_les_reglages(github, appli):
    ctx, fenetre, attendre = appli
    ctx.aller.emit("parametres")
    from inventaire.ui.pages.parametres import PageParametres
    page = PageParametres(ctx)
    page.rafraichir()
    assert page.maj_auto.isChecked() and page.maj_installer.isHidden() and not page.maj_chercher.isHidden()
    page.maj_chercher.click()
    attendre(lambda: ctx.maj.nouveaute)
    assert "99.0.0" in page.maj_etat.text() and page.maj_chercher.isHidden() and not page.maj_installer.isHidden()
    page.maj_auto.setChecked(False)
    assert not maj.automatique()
