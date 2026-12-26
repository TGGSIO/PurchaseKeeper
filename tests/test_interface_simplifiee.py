"""Interface simplifiée (décembre 2026) : 6 pages, en-tête avec les chiffres clés, tout dans la fenêtre,
et les données des fonctions retirées restent intactes."""

import os
from datetime import date, timedelta

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from conftest import creer_achat  # noqa: E402
from test_interface import appli, attendre, ctx  # noqa: E402, F401 - fixtures partagées

from inventaire import achats, demo, stats  # noqa: E402
from inventaire.autotest import fenetres_separees  # noqa: E402
from inventaire.outils import euro  # noqa: E402
from inventaire.ui.dialogues import DialogueAchat  # noqa: E402
from inventaire.ui.fenetre import MENU, Fenetre, garanties_bientot  # noqa: E402


def test_six_pages_et_rien_dans_des_fenetres_separees(appli, ctx):
    demo.remplir(ctx.db)
    fenetre = Fenetre(ctx)
    fenetre.show()
    assert [libelle for _, libelle, _, _ in MENU] == ["Accueil", "Achats", "Factures", "Garanties", "Dépenses",
                                                      "Réglages"]
    for nom, *_ in MENU:
        fenetre.aller(nom)
        fenetre.pages[nom].rafraichir()
        assert fenetre.pile.currentWidget() is fenetre.pages[nom]
    assert fenetres_separees(fenetre) == []
    assert ctx.icone_systeme is None                     # plus d'icône près de l'horloge


def test_en_tete_chiffres_et_alerte_garanties(appli, ctx):
    demo.remplir(ctx.db)
    fenetre = Fenetre(ctx)
    fenetre.entete.rafraichir()
    nombre = ctx.db.valeur("SELECT COUNT(*) FROM achats")
    assert fenetre.entete.resume.text().startswith(f"{nombre} objets, ")
    assert euro(stats.total_annee(ctx.db, date.today().year)) in fenetre.entete.resume.text()
    bientot = garanties_bientot(ctx.db)
    ligne = fenetre.boutons["garanties"]
    assert bientot and ligne.nombre == len(bientot) and bientot[0][0]["nom"] in ligne.toolTip()
    ligne.click()
    assert fenetre.page_courante() == "garanties"


def test_alerte_discrete_quand_rien_ne_se_termine(appli, ctx):
    creer_achat(ctx.db, "Neuf", 50, date.today().isoformat())
    fenetre = Fenetre(ctx)
    fenetre.entete.rafraichir()
    assert fenetre.boutons["garanties"].nombre == 0 and fenetre.boutons["garanties"].toolTip() == ""


def test_recherche_de_l_en_tete_ouvre_les_achats(appli, ctx):
    demo.remplir(ctx.db)
    fenetre = Fenetre(ctx)
    fenetre.aller("accueil")
    fenetre.entete.recherche.setText("ecran dell")              # sans accent
    page = fenetre.pages["achats"]
    assert fenetre.page_courante() == "achats"
    assert page.tableau.rowCount() == 1 and "Écran Dell" in page.tableau.item(0, 0).text()
    fenetre.entete.recherche.setText("")
    assert page.tableau.rowCount() == ctx.db.valeur("SELECT COUNT(*) FROM achats")


def test_total_des_depenses_identique_au_calcul(appli, ctx):
    demo.remplir(ctx.db)
    fenetre = Fenetre(ctx)
    fenetre.aller("depenses")
    page = fenetre.pages["depenses"]
    page.rafraichir()
    annee = date.today().year
    assert page.resume_annee.text() == f"{euro(round(sum(stats.par_mois(ctx.db, annee)), 2))} en {annee}"


def test_la_fiche_ne_touche_pas_aux_champs_retires(appli, ctx):
    """Prêté à, prix réel, état de l'objet : plus dans la fiche, mais leurs valeurs restent en base."""
    ident = creer_achat(ctx.db, "Perceuse", 120, (date.today() - timedelta(days=30)).isoformat(),
                        pret_a="Paul", valeur_manuelle=80.0, etat_physique="bon")
    avant = dict(achats.lire(ctx.db, ident))
    fenetre = Fenetre(ctx)
    fiche = DialogueAchat(fenetre, ctx, ident)
    fiche.notes.setPlainText("Rangée au garage")
    fiche._enregistrer()
    apres = dict(achats.lire(ctx.db, ident))
    assert apres["notes"] == "Rangée au garage"
    for champ in ("pret_a", "valeur_manuelle", "etat_physique", "prix_ttc", "date_achat", "nom"):
        assert apres[champ] == avant[champ], champ
