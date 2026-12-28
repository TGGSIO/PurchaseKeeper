"""Essai automatique de l'appli complète (option --autotest <dossier>).

Sert à vérifier le .exe : ouvre chaque page, les principales boîtes de dialogue, lit une
fausse facture en PDF puis en image (OCR), enregistre une capture de chaque écran et un
rapport JSON, puis quitte avec le code 0 si tout s'est bien passé.
"""

from __future__ import annotations

import faulthandler
import json
import tempfile
import time
import traceback
from datetime import date, timedelta
from pathlib import Path

import pymupdf
from PySide6.QtWidgets import QApplication

RANGEES_FACTURE = [
    [(40, "BOULANGER"), (330, "FACTURE N° BL-2024-88771")],
    [(40, "Avenue de la Motte 59810 Lesquin"), (330, "Date de facture : 21/06/2024")],
    [(40, "Tél : 03 20 49 47 47"), (330, "Commande n° 9900112233")],
    [],
    [(40, "Désignation"), (330, "Qté"), (390, "P.U. TTC"), (480, "Total TTC")],
    [(40, "Aspirateur Dyson V11"), (330, "1"), (390, "399,00"), (480, "399,00")],
    [(40, "Lot de filtres"), (330, "2"), (390, "12,50"), (480, "25,00")],
    [],
    [(390, "Total HT"), (480, "353,33")],
    [(390, "TVA 20 %"), (480, "70,67")],
    [(390, "Total TTC"), (480, "424,00")],
    [],
    [(40, "Paiement par carte bancaire - Livraison Chronopost")],
]


def creer_fausse_facture(dossier: Path) -> tuple[Path, Path]:
    """Fabrique une fausse facture en PDF, et la même en image pour l'OCR."""
    pdf, image = dossier / "fausse_facture.pdf", dossier / "fausse_facture.png"
    document = pymupdf.open()
    page = document.new_page()
    police = {"fontname": "arial", "fontfile": r"C:\Windows\Fonts\arial.ttf"} \
        if Path(r"C:\Windows\Fonts\arial.ttf").is_file() else {"fontname": "helv"}
    y = 60
    for rangee in RANGEES_FACTURE:
        for x, texte in rangee:
            page.insert_text((x, y), texte, fontsize=10, **police)
        y += 20
    document.save(str(pdf))
    page.get_pixmap(dpi=200).save(str(image))
    document.close()
    return pdf, image


def fenetres_separees(fenetre) -> list[str]:
    """Fenêtres visibles autres que la fenêtre principale (il ne doit y en avoir aucune)."""
    from PySide6.QtCore import Qt
    return [f"{type(w).__name__} « {w.windowTitle()} »" for w in QApplication.topLevelWidgets()
            if w is not fenetre and w.isVisible() and not w.inherits("QMenu")
            and w.windowType() != Qt.WindowType.ToolTip]


def essai_version_1_3(appli: QApplication, ctx, fenetre, rapport: dict, capturer, dossier: Path) -> None:
    """Tout dans la fenêtre principale : fiche d'un achat avec photo et facture ajoutées (copiées et liées),
    visionneuse intégrée, écran de vérification en page entière, confirmation en ligne, messages."""
    from . import achats, chemins
    from .ui import composants
    from .ui.dialogues import DialogueAchat
    from .ui.fichiers import PanneauFichier
    from .ui.hote import PanneauPage
    from .ui.pages.factures import DialogueVerification, analyser

    erreurs = rapport["erreurs"]
    pdf, image = creer_fausse_facture(dossier)
    fenetre.aller("achats")
    fiche = DialogueAchat(fenetre, ctx)
    fiche.ouvrir()
    fiche.nom.setText("Aspirateur (essai 1.3)")
    fiche.depot_photos.fichiers.emit([image])
    fiche.depot_factures.fichiers.emit([pdf])
    fiche._ouvrir_facture(fiche.factures.item(0, 0).data(256))
    visionneuse = fenetre.hote.dessus()
    if not isinstance(visionneuse, PanneauFichier) or visionneuse.visionneuse.image.isNull():
        erreurs.append("la visionneuse intégrée n'a pas affiché la facture")
    capturer(fenetre, "v13_visionneuse_facture")
    visionneuse.reject()
    onglets = fiche.onglets
    onglets.setCurrentIndex(onglets.count() - 1)
    capturer(fenetre, "v13_fiche_achat_photos_factures")
    onglets.setCurrentIndex(0)
    capturer(fenetre, "v13_fiche_achat_panneau")
    fiche._enregistrer()
    achat = next(a for a in achats.lister(ctx.db) if a["nom"] == "Aspirateur (essai 1.3)")
    liees = achats.factures_liees(ctx.db, achat["id"])
    photos = achats.photos(ctx.db, achat["id"])
    rapport["v13_fichiers_lies"] = {"factures": len(liees), "photos": len(photos)}
    if len(liees) != 1 or not chemins.absolu(liees[0]["fichier"]).is_file() or len(photos) != 1:
        erreurs.append(f"fiche d'achat : facture ou photo non copiée/liée ({rapport['v13_fichiers_lies']})")

    fenetre.aller("factures")
    chemin, lu, extraction, empreinte = analyser(pdf)
    page = DialogueVerification(fenetre, ctx, chemin, lu, extraction, empreinte)
    page.ouvrir()
    if not isinstance(page, PanneauPage) or page.geometry() != fenetre.zone.rect():
        erreurs.append("l'écran de vérification n'occupe pas la page")
    capturer(fenetre, "v13_verification_en_page")
    page.b_retour.click()

    from PySide6.QtCore import QTimer
    QTimer.singleShot(300, lambda: (capturer(fenetre, "v13_confirmation_en_ligne"), fenetre.hote.barre.b_non.click()))
    composants.confirmer(fenetre, "Restaurer une sauvegarde", "Les données actuelles seront remplacées. Continuer ?",
                         "Restaurer")
    composants.informer(fenetre, "Essai", "Message discret affiché dans l'appli.")
    capturer(fenetre, "v13_message")
    autres = fenetres_separees(fenetre)
    rapport["v13_fenetres_separees"] = autres
    if autres:
        erreurs.append(f"fenêtres séparées encore ouvertes : {autres}")
    if fenetre.hote.panneaux:
        erreurs.append(f"panneaux restés ouverts : {[p.windowTitle() for p in fenetre.hote.panneaux]}")


def essai_version_1_4(appli: QApplication, ctx, fenetre, rapport: dict, capturer, dossier: Path) -> None:
    """« Je glisse une facture et l'appli fait tout » : facture parfaite créée puis annulée, facture douteuse
    mise dans la file « À vérifier » (page de vérification ouverte), tableau de bord avec la file."""
    from PySide6.QtCore import QTimer
    from . import achats
    from .factures import automatique
    from .ui.pages.factures import DialogueVerification

    erreurs = rapport["erreurs"]
    parfaite = dossier / "parfaite.pdf"
    document = pymupdf.open()
    page = document.new_page()
    police = {"fontname": "arial", "fontfile": r"C:\Windows\Fonts\arial.ttf"} \
        if Path(r"C:\Windows\Fonts\arial.ttf").is_file() else {"fontname": "helv"}
    y = 60
    for rangee in RANGEES_FACTURE:
        for x, texte in rangee:
            texte = texte.replace("BL-2024-88771", "BL-2026-00042").replace("21/06/2024", "02/11/2026")
            page.insert_text((x, y), texte, fontsize=10, **police)
        y += 20
    document.save(str(parfaite))
    document.close()
    avant = len(achats.lister(ctx.db))
    fenetre.aller("tableau")
    ctx.traitement.deposer([parfaite])
    _attendre(appli, lambda: not ctx.traitement.en_cours(), 60)
    creations = automatique.historique(ctx.db)
    rapport["v14_creation"] = dict(creations[0]) if creations else None
    if not creations or creations[0]["statut"] != "créé" or len(achats.lister(ctx.db)) != avant + 2:
        erreurs.append(f"facture parfaite non créée automatiquement : {rapport['v14_creation']}")
    capturer(fenetre, "v14_achat_cree_automatiquement")
    if creations:
        automatique.annuler(ctx.db, creations[0]["id"])
        ctx.modifie.emit()
        if len(achats.lister(ctx.db)) != avant:
            erreurs.append("l'annulation de la création automatique n'a pas tout supprimé")

    # Facture douteuse (total faux) : rien n'est créé, elle va dans « À vérifier » et sa page s'ouvre.
    douteuse = dossier / "douteuse.pdf"
    document = pymupdf.open(str(parfaite))
    document[0].add_redact_annot(document[0].search_for("424,00")[-1], text="")
    document[0].apply_redactions()
    document[0].insert_text((480, 260), "430,00", fontsize=10, **police)
    document.save(str(douteuse))
    document.close()
    vu = {}
    minuteur = QTimer()
    minuteur.setInterval(150)

    def regarder():
        dessus = fenetre.hote.dessus()
        if isinstance(dessus, DialogueVerification):
            minuteur.stop()
            vu["raisons"] = dessus.raisons
            capturer(fenetre, "v14_verification_champs_douteux")
            dessus.b_retour.click()

    minuteur.timeout.connect(regarder)
    minuteur.start()
    ctx.traitement.deposer([douteuse])
    _attendre(appli, lambda: not ctx.traitement.en_cours() and "raisons" in vu, 60)
    minuteur.stop()
    rapport["v14_a_verifier"] = [list(r) for r in vu.get("raisons", [])]
    if automatique.nombre_en_attente(ctx.db) != 1 or len(achats.lister(ctx.db)) != avant:
        erreurs.append(f"facture douteuse mal traitée : {rapport['v14_a_verifier']}")
    fenetre.aller("tableau")
    capturer(fenetre, "v14_tableau_de_bord_a_verifier")
    fenetre.aller("factures")
    fenetre.pages["factures"].onglets.setCurrentIndex(1)
    capturer(fenetre, "v14_factures_a_verifier")
    fenetre.pages["factures"].onglets.setCurrentIndex(0)


def essai_version_1_5(appli: QApplication, ctx, fenetre, rapport: dict, capturer, dossier: Path) -> None:
    """Fiche complétée après une facture : quantité (lot de 4), paiement lu, puis nom court, marque, modèle par
    l'IA locale (Ollama simulé) ; étiquettes « supposé » dans la fiche."""
    from . import achats
    from .simulateurs.faux_services import FauxServices
    from .ui.dialogues import DialogueAchat

    erreurs = rapport["erreurs"]
    titre = "UGREEN FineTrack Duo Tag avec iOS Find My et Android Find Hub Lot de 4"
    chemin = dossier / "ugreen.pdf"
    document = pymupdf.open()
    page = document.new_page()
    police = {"fontname": "arial", "fontfile": r"C:\Windows\Fonts\arial.ttf"} \
        if Path(r"C:\Windows\Fonts\arial.ttf").is_file() else {"fontname": "helv"}
    for y, rangee in enumerate([
            [(40, "amazon.fr"), (330, "Facture")],
            [(40, "Vendu par Amazon EU S.à r.l."), (330, "Numéro de la facture FR5B8C3D1ABUI")],
            [(40, "67 Boulevard du Général Leclerc, Clichy, 92110, France"), (330, "Date de la facture 10.11.2026")],
            [(330, "Numéro de la commande 405-7654321-1234567")],
            [(40, "Description"), (400, "Qté"), (450, "Prix total (TTC)")],
            [(40, titre), (400, "1"), (450, "39,99 €")],
            [(40, "Total à payer"), (450, "39,99 €")],
            [(40, "Mode de paiement : Visa se terminant par 4321")]], start=3):
        for x, texte in rangee:
            page.insert_text((x, y * 20), texte, fontsize=10, **police)
    document.save(str(chemin))
    document.close()
    services = FauxServices()
    try:
        ctx.db.definir_param("ollama_url", services.url)
        ctx.traitement.deposer([chemin])
        _attendre(appli, lambda: not ctx.traitement.en_cours(), 60)
        _attendre(appli, lambda: any(a["marque"] == "UGREEN" for a in achats.lister(ctx.db)), 60)
        achat = next((a for a in achats.lister(ctx.db) if a["titre_facture"] == titre), None)
        rapport["v15_fiche"] = None if achat is None else {
            c: achat[c] for c in ("nom", "marque", "modele", "quantite", "lot", "moyen_paiement", "champs_supposes")}
        if achat is None or achat["nom"] != "UGREEN FineTrack Duo Tag (lot de 4)" or achat["lot"] != 4 \
                or achat["marque"] != "UGREEN" or achat["moyen_paiement"] != "Carte bancaire":
            erreurs.append(f"fiche après facture incomplète : {rapport['v15_fiche']}")
        if achat is not None:
            fenetre.aller("achats")
            fiche = DialogueAchat(fenetre, ctx, achat["id"])
            fiche.ouvrir()
            capturer(fenetre, "v15_fiche_completee")
            fiche.reject()
    finally:
        services.arreter()
        from .ia import client as client_ia
        ctx.db.definir_param("ollama_url", client_ia.URL)


def _attendre(appli: QApplication, condition, delai: float) -> bool:
    fin = time.time() + delai
    while time.time() < fin:
        appli.processEvents()
        if condition():
            return True
        time.sleep(0.05)
    return False


MDP_ESSAI = "Essai automatique 1.6 !"


def creer_coffre_essai(dossier: Path) -> None:
    """Dossier de test : mot de passe d'essai créé et données existantes chiffrées (même chemin que l'appli)."""
    from . import migration_securite, securite
    config, cle, _ = securite.preparer(MDP_ESSAI)
    securite.ecrire_config(dossier, config)
    migration_securite.migrer(dossier, securite.Coffre(cle))


def essai_deverrouillage(appli: QApplication, ctx, fenetre, rapport: dict, capturer) -> None:
    """Démarrage verrouillé : rien n'est affiché, un mauvais mot de passe est refusé, le bon ouvre l'appli."""
    ecran = fenetre.ecran_verrou
    if ecran is None or fenetre.coque.currentWidget() is not ecran or ctx.db.ouverte:
        rapport["erreurs"].append("1.6 : l'appli n'a pas démarré verrouillée")
        return
    capturer(fenetre, "v16_ecran_verrouillage")
    ecran.mdp.setText("mauvais mot de passe")
    ecran._essayer()
    if ctx.db.ouverte or "Incorrect" not in ecran.etat.text():
        rapport["erreurs"].append(f"1.6 : mauvais mot de passe mal géré ({ecran.etat.text()!r})")
    capturer(fenetre, "v16_mauvais_mot_de_passe")
    ecran.mdp.setText(MDP_ESSAI)
    ecran._essayer()
    if not ctx.db.ouverte or fenetre.coque.currentWidget() is not fenetre.contenu:
        rapport["erreurs"].append(f"1.6 : le bon mot de passe n'a pas déverrouillé ({ecran.etat.text()!r})")
    rapport["deverrouillage"] = ctx.db.ouverte


def essai_version_1_6(appli: QApplication, ctx, fenetre, rapport: dict, capturer, dossier: Path) -> None:
    from . import chemins, echanges, securite
    donnees = chemins.dossier_donnees()
    # Sur le disque : base et fichiers chiffrés, aucun nom d'achat lisible.
    ctx.db.sauver()
    base = chemins.chemin_base().read_bytes()
    noms = [r["nom"] for r in ctx.db.tous("SELECT nom FROM achats LIMIT 20")]
    if not base.startswith(securite.MAGIC) or any(n.encode("utf-8") in base for n in noms if len(n) > 4):
        rapport["erreurs"].append("1.6 : base lisible en clair sur le disque")
    clairs = [f.name for nom in ("factures", "photos", "pieces") for f in (donnees / nom).rglob("*")
              if f.is_file() and not securite.est_chiffre(f)]
    if clairs:
        rapport["erreurs"].append(f"1.6 : fichiers non chiffrés : {clairs[:5]}")
    # Une facture s'ouvre dans l'aperçu (déchiffrée en mémoire) ; « Ouvrir dans Windows » passe par une copie temporaire.
    facture = next((f for f in (donnees / "factures").rglob("*") if f.is_file()), None)
    temporaire = securite.fichier_clair(facture) if facture else None
    # Sauvegarde complète chiffrée + vérification.
    zip_ = dossier / "sauvegarde.zip"
    echanges.sauvegarde_zip(zip_, ctx.db)
    if not echanges.est_sauvegarde_chiffree(zip_):
        rapport["erreurs"].append("1.6 : sauvegarde complète non chiffrée")
    echanges.verifier_zip(zip_, MDP_ESSAI)
    # Verrouillage : tout disparaît, la clé et les copies temporaires aussi.
    fenetre.verrouiller()
    capturer(fenetre, "v16_verrouillee")
    if ctx.db.ouverte or securite.coffre() is not None or fenetre.coque.currentWidget() is not fenetre.ecran_verrou:
        rapport["erreurs"].append("1.6 : le verrouillage n'a pas tout fermé")
    if temporaire is not None and temporaire.exists():
        rapport["erreurs"].append("1.6 : copie temporaire déchiffrée restée après le verrouillage")
    fenetre.ecran_verrou.mdp.setText(MDP_ESSAI)
    fenetre.ecran_verrou._essayer()
    if not ctx.db.ouverte:
        rapport["erreurs"].append("1.6 : déverrouillage après verrouillage impossible")
    fenetre.aller("parametres")
    capturer(fenetre, "v16_parametres")
    rapport["v16"] = {"base_chiffree": base.startswith(securite.MAGIC), "sauvegarde_ko": zip_.stat().st_size // 1024}


def essai_version_1_7(appli: QApplication, ctx, fenetre, rapport: dict, capturer, dossier: Path) -> None:
    """Un PDF de 2 factures (même commande, envois différés) créé tout seul puis annulé ; le même fichier
    renvoyé est signalé comme doublon sans rien créer ; un total faux ouvre l'écran de découpage ; onglet
    « Commandes ». Factures fictives, IA locale coupée (règles seules)."""
    from PySide6.QtCore import QTimer
    from . import achats
    from .factures import automatique, commandes
    from .ia import client as client_ia
    from .simulateurs import factures_exemples as exemples
    from .ui.decoupage import PageDecoupage

    erreurs = rapport["erreurs"]
    ctx.db.definir_param("ollama_url", "http://127.0.0.1:9")
    try:
        avant = len(achats.lister(ctx.db))
        fenetre.aller("tableau")
        ctx.traitement.deposer([exemples.pdf_depuis_texte(dossier / "amazon_envois.pdf", exemples.AMAZON_DEUX_ENVOIS)])
        _attendre(appli, lambda: not ctx.traitement.en_cours(), 60)
        creation = automatique.historique(ctx.db)[0]
        rapport["v17_creation"] = {"resume": creation["resume"], "achats": len(achats.lister(ctx.db)) - avant,
                                   "commandes": len(commandes.lister(ctx.db))}
        if rapport["v17_creation"]["achats"] != 3 or "2 factures" not in (creation["resume"] or ""):
            erreurs.append(f"1.7 : PDF de 2 factures mal créé : {rapport['v17_creation']}")
        capturer(fenetre, "v17_deux_factures_creees")

        ctx.traitement.deposer([exemples.pdf_depuis_texte(dossier / "copie.pdf", exemples.AMAZON_DEUX_ENVOIS)])
        _attendre(appli, lambda: not ctx.traitement.en_cours(), 60)
        dernier = fenetre.hote.historique[-1][2] if fenetre.hote.historique else ""
        rapport["v17_doublon"] = dernier
        if len(achats.lister(ctx.db)) != avant + 3 or "rien n'a été créé en double" not in dernier:
            erreurs.append(f"1.7 : doublon mal signalé ({dernier!r})")
        capturer(fenetre, "v17_doublon_signale")

        fenetre.aller("factures")
        page = fenetre.pages["factures"]
        page.rafraichir()
        # (onglet « Commandes » retiré : simplification 2026-12)

        vu = {}
        minuteur = QTimer()
        minuteur.setInterval(150)

        def regarder():
            dessus = fenetre.hote.dessus()
            if isinstance(dessus, PageDecoupage):
                minuteur.stop()
                vu["documents"] = [d.libelle() for d in dessus.documents]
                vu["lignes"] = dessus.tableau.rowCount()
                capturer(fenetre, "v17_ecran_de_decoupage")
                dessus.b_retour.click()

        minuteur.timeout.connect(regarder)
        minuteur.start()
        faux = exemples.BOULANGER_AVEC_AVOIR.replace("TOTAL TTC   239,97 €", "TOTAL TTC   249,97 €")
        ctx.traitement.deposer([exemples.pdf_depuis_texte(dossier / "boulanger_total_faux.pdf", faux)])
        _attendre(appli, lambda: not ctx.traitement.en_cours() and "lignes" in vu, 60)
        minuteur.stop()
        rapport["v17_decoupage"] = vu
        if vu.get("lignes") != 4 or len(vu.get("documents", [])) != 2:
            erreurs.append(f"1.7 : écran de découpage : {vu}")
        if not automatique.annuler(ctx.db, creation["id"]) or len(achats.lister(ctx.db)) != avant:
            erreurs.append("1.7 : l'annulation en un clic n'a pas tout supprimé")
        ctx.modifie.emit()

        # Résumé de commande AliExpress sur 2 captures d'écran (images lues par OCR), glissées ensemble.
        captures = [exemples.capture_png(dossier / nom, texte) for nom, texte in exemples.EXEMPLES_CAPTURES]
        ctx.traitement.deposer(captures)
        _attendre(appli, lambda: not ctx.traitement.en_cours(), 120)
        cree = [a for a in achats.lister(ctx.db) if a["numero_commande"] == "3012345678901234"]
        rapport["v17_aliexpress"] = None if not cree else {
            "magasin": cree[0]["magasin"], "prix": cree[0]["prix_ttc"], "a_confirmer": cree[0]["reception_a_confirmer"],
            "pieces": len(achats.factures_liees(ctx.db, cree[0]["id"]))}
        if rapport["v17_aliexpress"] != {"magasin": "Boutique Lutin blocs jouets (AliExpress)", "prix": 57.83,
                                         "a_confirmer": 1, "pieces": 2}:
            erreurs.append(f"1.7 : captures AliExpress mal importées : {rapport['v17_aliexpress']}")
        capturer(fenetre, "v17_captures_aliexpress")
    finally:
        ctx.db.definir_param("ollama_url", client_ia.URL)


def lancer(appli: QApplication, ctx, fenetre, sortie: Path) -> int:
    """Si l'essai reste bloqué, « blocage.txt » dit à quelle ligne (réécrit toutes les 60 secondes)."""
    sortie.mkdir(parents=True, exist_ok=True)
    trace = sortie / "blocage.txt"
    with open(trace, "w", encoding="utf-8") as f:
        faulthandler.dump_traceback_later(60, repeat=True, file=f)
        try:
            code = _lancer(appli, ctx, fenetre, sortie)
        finally:
            faulthandler.cancel_dump_traceback_later()
    trace.unlink(missing_ok=True)
    return code


def essai_dossiers_pdf(ctx, rapport, achat_id: int) -> None:
    """Dossier pour l'assurance (protégé) et dossier de panne, relus après leur création."""
    from . import achats, dossiers_pdf, sav
    from .paresseux import pymupdf
    secret = "essai du dossier"
    message = sav.fiche_panne(ctx.db, achat_id)["message"]
    faits = {"assurance": (dossiers_pdf.assurance(dossiers_pdf.preparer(ctx.db, achats.possedes(ctx.db)), "", secret), secret),
             "panne": (dossiers_pdf.panne(dossiers_pdf.preparer_panne(ctx.db, achat_id, message, "Essai")), "")}
    for nom, (resultat, mot_de_passe) in faits.items():
        with pymupdf.open(stream=resultat.octets, filetype="pdf") as pdf:
            lisible = (not mot_de_passe or pdf.needs_pass and pdf.authenticate(mot_de_passe)) and pdf[0].get_text().strip()
        rapport[f"dossier_{nom}"] = {"pages": resultat.pages, "illisibles": resultat.illisibles}
        if not lisible:
            rapport["erreurs"].append(f"dossier {nom} : PDF illisible")


def _lancer(appli: QApplication, ctx, fenetre, sortie: Path) -> int:
    from .factures import lecture
    from .ui.dialogues import DialogueAchat, DialoguePanne, DialogueSAV
    from .ui import mouvement
    from .ui.fenetre import MENU
    from .ui.pages.factures import DialogueVerification, analyser

    rapport: dict = {"pages": [], "dialogues": [], "erreurs": [], "ocr": list(lecture.etat_ocr())}

    def capturer(widget, nom: str) -> None:
        _attendre(appli, lambda: False, 0.1)
        _attendre(appli, lambda: mouvement.en_cours() == 0, 3)       # fin des animations
        widget.grab().save(str(sortie / f"{nom}.png"))

    def essayer(nom: str, action) -> None:
        try:
            action()
        except Exception:  # noqa: BLE001 - tout est noté dans le rapport
            rapport["erreurs"].append(f"{nom} : {traceback.format_exc()}")

    fenetre.show()
    from .ui import echelle
    rapport["agrandissement"] = echelle.disponible()
    if fenetre.maison and not rapport["agrandissement"]:
        rapport["erreurs"].append("L'interface ne peut pas grossir avec la fenêtre (fonction de Qt introuvable)")
    essayer("déverrouillage", lambda: essai_deverrouillage(appli, ctx, fenetre, rapport, capturer))
    if not ctx.db.ouverte:
        (sortie / "rapport.json").write_text(json.dumps(rapport, ensure_ascii=False, indent=2), encoding="utf-8")
        return 1
    for numero, (nom, libelle, _, _) in enumerate(MENU, start=1):
        def page(nom=nom, numero=numero):
            fenetre.aller(nom)
            capturer(fenetre, f"{numero:02d}_{nom}")
            rapport["pages"].append(nom)
        essayer(f"page {libelle}", page)

    # Onglets secondaires
    def onglets():
        for nom in ("garanties", "factures"):
            fenetre.aller(nom)
            widget = fenetre.pages[nom].onglets
            for index in range(1, widget.count()):
                widget.setCurrentIndex(index)
                capturer(fenetre, f"onglet_{nom}_{index}")
            widget.setCurrentIndex(0)
    essayer("onglets", onglets)

    premier = ctx.db.valeur("SELECT id FROM achats ORDER BY id LIMIT 1")

    def dialogue(nom: str, fabrique) -> None:
        def ouvrir():
            d = fabrique()
            d.ouvrir()                        # panneau dans la fenêtre principale
            capturer(fenetre, f"dialogue_{nom}")
            autres = fenetres_separees(fenetre)
            if autres:
                rapport["erreurs"].append(f"{nom} : fenêtre séparée ouverte ({autres})")
            d.close()
            rapport["dialogues"].append(nom)
        essayer(f"dialogue {nom}", ouvrir)

    dialogue("achat_nouveau", lambda: DialogueAchat(fenetre, ctx))
    if premier:
        dialogue("achat", lambda: DialogueAchat(fenetre, ctx, premier))
        dialogue("panne", lambda: DialoguePanne(fenetre, ctx, premier))
        dialogue("sav", lambda: DialogueSAV(fenetre, ctx, achat_id=premier))
        from .ui.dossiers import PanneauAssurance
        dialogue("assurance", lambda: PanneauAssurance(fenetre, ctx))
        essayer("dossiers PDF", lambda: essai_dossiers_pdf(ctx, rapport, premier))

    # Lecture d'une facture : PDF (texte direct) puis image (OCR)
    with tempfile.TemporaryDirectory() as tmp:
        def factures():
            pdf, image = creer_fausse_facture(Path(tmp))
            for nom, fichier, methode in (("pdf", pdf, "texte"), ("image", image, "ocr")):
                chemin, lu, extraction, empreinte = analyser(fichier)
                resultat = {
                    "methode": lu.methode, "avertissement": lu.avertissement, "magasin": extraction.magasin,
                    "total": extraction.total, "date": extraction.date.isoformat() if extraction.date else None,
                    "numero": extraction.numero_facture, "articles": [l.nom for l in extraction.lignes]}
                rapport[f"facture_{nom}"] = resultat
                attendu = (lu.methode == methode and extraction.magasin == "Boulanger" and extraction.total == 424.0
                           and extraction.date == date(2024, 6, 21) and len(extraction.lignes) == 2)
                if not attendu:
                    rapport["erreurs"].append(f"facture {nom} mal lue : {resultat}")
                d = DialogueVerification(fenetre, ctx, chemin, lu, extraction, empreinte)
                d.show()
                capturer(d, f"dialogue_verification_{nom}")
                if nom == "pdf":
                    d._valider()       # enregistre vraiment la facture, comme un clic sur « Valider »
                    if d.resultat is None or len(d.resultat.achat_ids) != 2:
                        rapport["erreurs"].append("la validation de la facture n'a pas créé 2 achats")
                d.close()
        essayer("factures", factures)

    fenetre.aller("factures")
    capturer(fenetre, "apres_facture")
    with tempfile.TemporaryDirectory() as tmp:
        essayer("version 1.3", lambda: essai_version_1_3(appli, ctx, fenetre, rapport, capturer, Path(tmp)))
    with tempfile.TemporaryDirectory() as tmp:
        essayer("version 1.4", lambda: essai_version_1_4(appli, ctx, fenetre, rapport, capturer, Path(tmp)))
    with tempfile.TemporaryDirectory() as tmp:
        essayer("version 1.5", lambda: essai_version_1_5(appli, ctx, fenetre, rapport, capturer, Path(tmp)))
    with tempfile.TemporaryDirectory() as tmp:
        essayer("version 1.6", lambda: essai_version_1_6(appli, ctx, fenetre, rapport, capturer, Path(tmp)))
    with tempfile.TemporaryDirectory() as tmp:
        essayer("version 1.7", lambda: essai_version_1_7(appli, ctx, fenetre, rapport, capturer, Path(tmp)))
    rapport["achats"] = ctx.db.valeur("SELECT COUNT(*) FROM achats", defaut=0)
    rapport["factures"] = ctx.db.valeur("SELECT COUNT(*) FROM factures", defaut=0)
    rapport["reussi"] = not rapport["erreurs"]
    (sortie / "rapport.json").write_text(json.dumps(rapport, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if rapport["reussi"] else 1
