"""Résultats de l'appli habituelle, pour comparer la version Rust. Données inventées, dossiers temporaires seulement.
Depuis le dossier du projet : .venv\\Scripts\\python.exe -X utf8 rust\\essais\\attendus.py [nom...]"""
import json, os, pathlib, random, sys, tempfile
TMP = pathlib.Path(tempfile.gettempdir()) / "pk_rust_essais"; TMP.mkdir(exist_ok=True)
os.environ["INVENTAIRE_DOSSIER"] = str(TMP / "donnees"); sys.path.insert(0, ".")
from datetime import date
from inventaire import base, langues, outils, regles, securite
ICI = pathlib.Path(__file__).parent / "attendus"; ICI.mkdir(exist_ok=True)
ecrire = lambda nom, v: (ICI / f"{nom}.json").write_text(json.dumps(v, ensure_ascii=False, indent=0), "utf-8")

def f_outils():
    tout = {}
    for code in langues.LANGUES:
        langues.choisir(code); m = langues.module
        import importlib; importlib.reload(outils); importlib.reload(regles)
        c = []; a = lambda q, x, y: c.append([q, x, y])
        for x in (0, 1, -0.001, 12.5, 1234.5, -1234.567, 999999.995, 1234567.891, 2.675, 0.125, -5, None):
            a("euro", x, outils.euro(x)); a("euro0", x, outils.euro(x, False)); a("pourcent", x, outils.pourcent(x)); a("decimal", x, outils.decimal(x))
            if x is not None: a("g", x, outils.decimal(x, "g") if abs(x) < 1e6 else outils.decimal(x, ".7g") if False else outils.decimal(round(x), "g") if False else outils.decimal(x, "g") if abs(x) < 999999 else outils.decimal(1, "g")) if abs(x) < 999999 else None
        for t in ("12,50", "1.234,56", "1,234.56", "1 234,56 €", "1\u202f234,5", "1.234", "12.345", "1,234", "-5", "abc", "", "1,234,567", "1.234.567", "١٢٣٫٥", "１２", "3614 7825 1234", "99999999999999", "1,2,3", "0,5"):
            a("lire_montant", t, outils.lire_montant(t)); a("lire_saisie", t, outils.lire_saisie(t))
        for t in ("Été ŒUVRE œ Łódź ı İ ﬁ Ñandú", "ABC", "ÉÈ", "हिन्दी", "ไทย", "日本", "한국어", "Straße", "²"): a("sans_accents", t, outils.sans_accents(t))
        for t in ("12/03/2024", "le 6 janv.2026 et le 14 nov 2024", "1er sept. 2025", "March 5th, 2023", "2024-03-12", "31/02/2024", "12.3.24", "5 - 6 - 2025", "0001-01-01", "32 mai 2020", "12 août 2021, 3 fév 2020", "ref 12345678", "01/01/1980"):
            a("dates", t, [d.isoformat() for _, d in outils.trouver_dates(t)]); a("longue", t, outils.date_longue(t))
        for t in ("a<b>:c.pdf", " ..x. ", "x" * 100 + ".pdf", "\u2067nom\u2069.png", "", "é" * 90, "a/b\\c"): a("nom", t, outils.nom_fichier_sur(t))
        for mot in ("achat", "an", "jour", "facture", "article", "mois"):
            for n in (0, 1, 2, 3, 5, 11, 12, 21, 22, 25, 101, 103, 111): a("compter", [n, mot], outils.pluriel(n, mot))
        for t in ("Informatique", "Garantie", "İstanbul IĞDIR", "été"): a("suite", t, [langues.suite(t), langues.minuscules(t), langues.majuscule(t)])
        rng = random.Random(5); cles = list(m.TEXTES) if m else ["Achats", "Garantie jusqu'au {0} ({1})"]
        for t in rng.sample(cles, min(150, len(cles))):
            v = ["Sony (WH-1)", 12, "2026-1234", "ثلاجة", "{1}"][: 1 + max([int(x) for x in __import__("re").findall(r"\{(\d)\}", t)], default=-1)]
            a("tr", [t, *v], langues.tr(t, *v))
        for t in ("Bank card", "In use", "en panne", "Informática", "zzz"): a("partout", t, langues.origine_partout(t))
        for t in ("court", "azertyuiop", "motdepasselong", "Phrase de plusieurs mots 2026", "aaaaaaaaaaaaaaaaaaaaaaaaaaa", "Abcdef1234!x"): a("solidite", t, list(securite.solidite(t)))
        for x in (["2024-01-31", None, False, None, "2026-12-30"], ["2025-02-28", "2025-03-05", True, None, "2026-03-05"], ["2026-01-01", None, False, 60, "2026-12-30"], [None, None, False, None, "2026-12-30"], ["2024-02-29", None, True, 1, "2024-12-30"], ["2025-01-10", None, False, 99999999, "2026-12-30"]):
            i = regles.info_garantie(x[0], x[1], x[2], x[3], date.fromisoformat(x[4])); a("garantie", x, [i.fin and i.fin.isoformat(), i.jours_restants, i.niveau, i.texte])
        for x in ([100, "2024-01-01", 25, False], [100, "2024-01-01", 25, True], [50.5, "2000-01-01", 30, False], [None, "2024-01-01", 5, False], [10, "2024-01-01", 100, False]):
            a("revente", x, regles.valeur_revente(x[0], x[1], x[2], x[3], aujourd_hui=date(2026, 12, 30)))
        tout[code] = c
    ecrire("outils", tout); langues.choisir("fr")

def f_coffre():
    d = TMP / "coffre"; d.mkdir(exist_ok=True); (d / "inventaire.db").unlink(missing_ok=True)
    config, cle, secours = securite.preparer("Un mot de passe python"); securite.ecrire_config(d, config); c = securite.Coffre(cle)
    b = base.Base(d / "inventaire.db", c); b.inserer("achats", {"nom": "Écran 27″", "prix_ttc": 199.9}); b.inserer("achats", {"nom": "B"})
    schema = [dict(x) for x in b.tous("SELECT type, name, sql FROM sqlite_master ORDER BY name")]; b.fermer()
    (d / "piece.bin").write_bytes(c.chiffreur().chiffrer(b"bonjour \x00 facture"))
    ecrire("coffre", {"dossier": str(d), "mdp": "Un mot de passe python", "secours": secours.lower().replace("-", " "), "texte": c.chiffreur().chiffrer_texte("é € texte"), "empreinte": c.chiffreur("ia").empreinte("abc"), "schema": schema})

def f_relire():
    """Après les essais Rust : l'appli habituelle ouvre ce que la version Rust a écrit."""
    r = TMP / "coffre" / "rust"; c = securite.deverrouiller(r, "Un mot de passe rust"); assert securite.deverrouiller_secours(r, (r / "secours.txt").read_text()).cle_brute() == c.cle_brute()
    b = base.Base(r / "inventaire.db", c); assert b.valeur("SELECT nom FROM achats") == "Fait en Rust é"; assert c.chiffreur().dechiffrer((r / "piece.bin").read_bytes()) == b"piece rust"; b.fermer(); relire_echanges(); print("relu par l'appli habituelle : bon")

def f_lecture():
    """Factures d'exemple inventées, et des fichiers difficiles : tournés, scannés, abîmés, protégés."""
    import pymupdf
    from inventaire.factures import lecture
    d = TMP / "factures"; d.mkdir(exist_ok=True); fichiers = sorted(pathlib.Path("factures_exemple_1_7").glob("*.*"))
    src = str(fichiers[0])
    def doc(nom, faire, **o):
        x = pymupdf.open(src); faire(x); x.save(str(d / nom), **o); return d / nom
    for r in (90, 180, 270): fichiers.append(doc(f"tourne_{r}.pdf", lambda x: [p.set_rotation(r) for p in x]))
    fichiers.append(doc("protege.pdf", lambda x: None, encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="a", owner_pw="a"))
    x = pymupdf.open(src); pix = x[0].get_pixmap(dpi=150); pix.save(str(d / "photo.png")); pix.save(str(d / "photo.jpg"))
    y = pymupdf.open(); q = y.new_page(width=595, height=842); q.insert_image(q.rect, filename=str(d / "photo.png"), rotate=90); y.save(str(d / "scan_couche.pdf"))
    fichiers += [d / n for n in ("photo.png", "photo.jpg", "scan_couche.pdf")]
    o = pathlib.Path(src).read_bytes(); (d / "coupe.pdf").write_bytes(o[: len(o) * 2 // 3]); (d / "faux.pdf").write_bytes(b"pas un pdf"); (d / "vide.png").write_bytes(b""); (d / "note.txt").write_text("x"); (d / "faux.jpg").write_bytes(b"\xff\xd8\xff0000")
    fichiers += [d / n for n in ("coupe.pdf", "faux.pdf", "vide.png", "note.txt", "faux.jpg")]
    z = pymupdf.open(); q = z.new_page(); [q.insert_text((50, 60 + 30 * i), t, fontname="helv", fontsize=9 + i) for i, t in enumerate(["Réf. 123   Prix 12,50 €", "Ligne penchée", "très petit", "Total TTC 1 234,56 EUR payé le 12/03/2024"])]
    q.insert_text((300, 400), "texte vertical", rotate=90); q.insert_htmlbox(pymupdf.Rect(50, 500, 500, 700), "<p>فاتورة رقم 123 المجموع</p><p>발행 영수증 日本語 ไทย</p>"); z.save(str(d / "ecritures.pdf")); fichiers.append(d / "ecritures.pdf")
    sortie = []
    for f in fichiers:
        l = lecture.lire_fichier(f); r = lecture.relire_capture(f) if f.suffix == ".png" and "ali" in f.name else None
        sortie.append({"fichier": str(f.resolve()), "texte": l.texte, "infos": [l.methode, l.pages, not l.avertissement], "relecture": r and [r.montants, r.articles]})
    ecrire("lecture", sortie)

def textes_de_factures():
    """Textes d'exemple de l'appli et de ses essais, puis des milliers de variantes abîmées (lignes mêlées, chiffres changés)."""
    import ast, random, re
    base = [x["texte"] for x in json.loads((ICI / "lecture.json").read_text("utf8")) if x["texte"]]
    for f in [*pathlib.Path("tests").glob("*.py"), *pathlib.Path("inventaire/simulateurs").glob("*.py")]:
        for n in ast.walk(ast.parse(f.read_text("utf8"))):
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and "\n" in n.value and re.search(r"\d[,.]\d\d", n.value) and len(n.value) < 6000: base.append(n.value)
    base = list(dict.fromkeys(base)); alea = random.Random(7); sortie = list(base); lignes = [l for b in base for l in b.splitlines()]
    for _ in range(2600):
        l = alea.choice(base).splitlines()
        for _ in range(alea.randint(1, 5)):
            k = alea.randrange(len(l) + 1); q = alea.random()
            if q < .25 and l: l.pop(min(k, len(l) - 1))
            elif q < .5: l.insert(k, alea.choice(lignes))
            elif q < .65 and l: j = min(k, len(l) - 1); l[j] = re.sub(r"\d", lambda m: alea.choice("0123456789") if alea.random() < .2 else m.group(0), l[j])
            elif q < .75 and l: j = min(k, len(l) - 1); l[j] = re.sub(r" +", lambda m: " " * alea.randint(1, 4), l[j])
            elif q < .85 and l: j = min(k, len(l) - 1); l[j] = alea.choice([str.upper, str.lower, str.title, lambda x: x.replace(",", "."), lambda x: x.replace(" ", "\xa0"), lambda x: "½ œ ﬁ " + x])(l[j])
            elif q < .93: l.insert(k, "\f")
            else: l = l + alea.choice(base).splitlines()
        sortie.append("\n".join(l))
    return sortie

def f_extraction():
    from datetime import date
    from inventaire import colis, suggestions
    from inventaire.factures import decoupage as dc, resume_commande as rc, extraction as ex
    jour = date(2026, 12, 30); iso = lambda d: d and d.isoformat()
    def doc(d):
        e = d.extraction
        return [d.nature, d.pages, d.texte, [e.magasin, e.magasin_connu, e.adresse, e.telephone, e.email, e.site, iso(e.date), e.numero_facture, e.numero_commande, [[l.nom, l.quantite, l.prix] for l in e.lignes],
                e.total, e.tva, e.moyen_paiement, e.carte, e.numero_suivi, e.en_ligne], [[a.nom, a.quantite, a.prix, a.prix_unitaire, a.date_achat, a.date_reception, a.reception_a_confirmer, a.illisible] for a in d.articles],
                d.port, d.remise, iso(d.date_commande), iso(d.date_livraison), d.sous_total, [[c, *v] for c, v in d.corrections.items()], [[[c, x] for c, x in p.items()] for p in d.possibles],
                d.libelle(), d.explication_total(), d.note_corrections(), rc.note_possibles(d.possibles), dc.signature(d), dc.repartir(d.articles, d.port, d.remise)]
    sortie = []
    for t in textes_de_factures():
        a = dc.decouper(t, jour); r = rc.lire(t, jour)
        sortie.append([t, [doc(d) for d in a.documents], a.resume(), a.multiple,
                       [rc.est_resume(t), r.marketplace, r.numero, iso(r.date_commande), iso(r.date_livraison), r.vendeur, [[x.nom, x.quantite, x.prix_unitaire, x.illisible] for x in r.articles], r.sous_total, r.rabais, r.port, r.total, r.paiement],
                       [suggestions.categorie_probable(x) for x in t.splitlines()]])
    ecrire("extraction", sortie)

TABLES = ("achats", "factures", "achat_factures", "magasins", "commandes", "colis", "creations_auto", "reanalyses", "factures_attente", "photos", "sav_dossiers", "sav_historique", "sav_pieces", "achat_projets", "propositions_projet")
QUAND = ("cree_le", "modifie_le", "annule_le", "ajoute_le", "texte", "avant", "apres")

def f_base():
    """Le même scénario des deux côtés : la liste des gestes, ce que chacun renvoie, et le contenu des tables de temps en temps."""
    import random, shutil
    from datetime import date
    from inventaire import achats, colis, projets, sav, stats
    from inventaire.factures import automatique as au, commandes as cm, decoupage as dc, enregistrement as en, lecture, extraction as ex
    jour = date(2026, 12, 30); alea = random.Random(11); d = TMP / "base"; shutil.rmtree(d, ignore_errors=True); (d / "f").mkdir(parents=True)
    os.environ["INVENTAIRE_DOSSIER"] = str(d / "python"); (d / "python").mkdir()
    b = base.Base(d / "python" / "inventaire.db"); auj = date.today().strftime("%d/%m/%Y")
    textes = [t for t in textes_de_factures()[:900] if dc.decouper(t, jour).documents]
    for n in ("Ma Clio", "Mon PC", "Cuisine Noël"): b.inserer("projets", {"nom": n, "description": "", "cree_le": "x"})
    gestes = []
    def un(sql, *a): r = [x[0] for x in b.tous(sql, a)]; return alea.choice(r) if r else None
    def propre(v): return json.loads(json.dumps(v, ensure_ascii=False, default=str).replace(auj, "<JOUR>"))
    def tables():
        r = {}
        for t in TABLES:
            r[t] = []
            for l in b.tous(f"SELECT * FROM {t} ORDER BY rowid"):
                l = {k: v for k, v in dict(l).items() if k not in QUAND and not (k == "date" and t in ("creations_auto", "reanalyses", "sav_historique"))}
                for k in ("achats", "factures", "commandes", "retours", "raisons", "fichiers_joints"):
                    if isinstance(l.get(k), str): l[k] = json.loads(l[k])
                r[t].append(l)
        return r
    def docs(t): return dc.decouper(t, jour).documents
    for n in range(520):
        fichier = d / "f" / f"Facture n° {n} é.pdf"; fichier.write_bytes(b"contenu %d" % (n if alea.random() < .95 else 1)); q = alea.random(); g = None
        if q < .42:
            t = alea.choice(textes) if alea.random() < .7 or n < 40 else alea.choice(textes[:25]); g = ["docs", t, str(fichier)]
            def faire():
                e = en.empreinte(fichier); lu = lecture.Lecture(t, "texte", 1); ds = docs(t); ev = [au.evaluer_document(b, lu, x, e, jour) for x in ds]
                nou = [x for x, v in zip(ds, ev) if "doublon" not in v.douteux]; r = [[[list(c) for c in v.controles], x.confirmations] for x, v in zip(ds, ev)]
                nou = [x for x in nou if x.articles]
                if not nou: return [r, None]
                c = au.creer_documents(b, fichier, nou, "", ["x"] * (len(ds) - len(nou))); return [r, c]
        elif q < .5: x = un("SELECT id FROM creations_auto"); g = ["annuler", x]; faire = lambda: au.annuler(b, x)
        elif q < .6:
            x = un("SELECT id FROM factures WHERE nature != 'avoir'"); t = alea.choice(textes[:60]); g = ["reanalyser", x, t]
            def faire():
                ds = docs(t); e = ds[0].extraction; return cm.reanalyser(b, x, None, ds, cm.Commun(magasin=e.magasin, site=e.site, moyen_paiement="PayPal", numero_suivi="1Z999AA10123456784"))
        elif q < .66: x = un("SELECT id FROM reanalyses"); g = ["annuler_reanalyse", x]; faire = lambda: cm.annuler_reanalyse(b, x)
        elif q < .7:
            t = alea.choice(textes); num = un("SELECT numero FROM commandes WHERE numero != ''") or "1"; g = ["completer", t, num, str(fichier)]
            def faire():
                x = docs(t)[0]; x.extraction.numero_commande = num; x.date_livraison = date(2026, 1, 2); return cm.completer_commande(b, x, fichier)
        elif q < .76:
            t = alea.choice(textes); seul = alea.random() < .5; g = ["saisie", t, seul, str(fichier)]
            def faire():
                e = ex.extraire(t, jour); s = au.saisie_automatique(b, fichier, e); s.un_achat_par_ligne = not seul; s.nom_achat = "Mon achat" if n % 3 == 0 else ""; r = en.enregistrer(b, s)
                return [r.facture_id, r.achat_ids, r.colis_id, r.colis_cree, en.chercher_doublons(b, e.numero_facture, e.total, e.date and e.date.isoformat(), en.empreinte(fichier))]
        elif q < .79: x = un("SELECT id FROM achats"); g = ["dupliquer", x]; faire = lambda: achats.dupliquer(b, x)
        elif q < .82: x = un("SELECT id FROM achats"); g = ["supprimer", x]; faire = lambda: achats.supprimer(b, x)
        elif q < .84: x = un("SELECT id FROM factures"); g = ["supprimer_facture", x]; faire = lambda: en.supprimer_facture(b, x)
        elif q < .87: x = un("SELECT id FROM achats"); g = ["joindre", x, str(fichier)]; faire = lambda: [en.joindre_fichier(b, x, fichier), achats.ajouter_photo(b, x, fichier)]
        elif q < .9:
            x = un("SELECT id FROM achats"); st = alea.choice(sav.STATUTS); g = ["sav", x, st, str(fichier)]
            def faire():
                k = sav.creer(b, x, "2026-05-04", " ne marche plus "); sav.modifier(b, k, {"statut": st, "numero_dossier": "AB"}); sav.ajouter_note(b, k, " vu "); i = sav.ajouter_piece(b, k, fichier)
                if n % 2: sav.supprimer_piece(b, i)
                return [k, len(sav.lister(b)), len(sav.lister(b, True)), len(sav.lister(b, False)), sav.fiche_panne(b, x, jour)["message"]]
        elif q < .93:
            t = alea.choice(textes); g = ["attente", t, str(fichier)]
            def faire(): k = au.mettre_en_attente(b, fichier, lecture.Lecture(t, "ocr", 2, "flou"), en.empreinte(fichier), [("total", "raison é")], joints=[fichier]); r = [k, au.nombre_en_attente(b)]; (n % 2 and au.retirer_attente(b, k)); return r
        elif q < .96:
            x = un("SELECT id FROM achats"); g = ["modifier", x]
            def faire(): achats.enregistrer(b, {"nom": "Renommé", "occasion": True, "inconnu": 3, "pret_a": "Léa", "etat": "prêté"}, x); (projets.projet_evident(b, "Pneu pour Clio") and projets.rattacher(b, [x], 1, automatique=True)); return cm.de_l_achat(b, x) and round(cm.de_l_achat(b, x)["total"], 2)
        else:
            mot = alea.choice(["", "amazon", "écran", "projet:Clio", "projet:sans cable", "CABLE usb", "en service"]); an = alea.choice([None, 2025, 2026, 2024]); g = ["lire", mot, an]
            faire = lambda: [[a["id"] for a in achats.lister(b, mot, annee=an)], achats.annees(b), stats.par_mois(b, an or 2026), stats.total_annee(b, an or 2026), [list(c) for c in stats.par_categorie(b, *stats.bornes_annee(an or 2026))], [list(c) for c in stats.par_annee(b)], [a["id"] for a in achats.possedes(b)], [[f["id"], f["achats"], f["nb_achats"]] for f in en.lister(b)]]
        if len(g) > 1 and g[0] != "docs" and g[0] != "lire" and g[1] is None: continue
        try: r = propre(faire())
        except __import__("sqlite3").IntegrityError as e: r = {"erreur": "FOREIGN KEY" in str(e)}
        gestes.append({"n": n, "geste": g, "resultat": r, "tables": tables() if n % 40 == 39 or n > 516 else None})
    b.fermer(); ecrire("base", {"dossier": str(d), "gestes": gestes, "fichiers": sorted(str(f.relative_to(d / "python")).replace("\\", "/") for f in (d / "python").rglob("*") if f.is_file())})

def f_controles():
    import random
    from datetime import date
    from inventaire import colis
    from inventaire.ia import controles as c
    alea = random.Random(3); jour = date(2026, 12, 30); textes = textes_de_factures()[:700]; s = []
    for t in textes:
        l = alea.choice(t.splitlines() or [""]); m = [w for w in t.split() if len(w) > 2] or ["x"]; a = alea.randrange(len(m)); f = " ".join(m[a:a + alea.randint(1, 9)]); f2 = f.replace("e", "é").replace("-", " ") if alea.random() < .5 else f + " intrus"
        v = alea.choice([alea.choice(m), alea.choice(m), 12.5, "12,50 €", "12/03/2025", "2025-03-12", None, 0, "TBA123456789012", "é", "1Z999AA10123456784", "12.50", "AB-12", True]); q, u = alea.randint(0, 5), alea.choice([10.0, 19.99, None]); tot = alea.choice([None, 20.0, 100.0])
        ms = [round(alea.random() * 50, 2) for _ in range(alea.randint(0, 3))]; tt = alea.choice([None, round(sum(ms), 2), round(sum(ms) + 5, 2), 12.0])
        s.append([[t, l, f, f2, v, q, u, tot, ms, tt], [c.nombres(t.replace("\xa0", " ")), c.lire_nombre(v), c.nombre_present(12.5, t.replace("\xa0", " ")), [x.isoformat() for x in c.dates_du_texte(t)], c.controler_date(v, t, jour), c.controler_date(v, None, jour), c.texte_present(f2, t), c.texte_present(f, l, .6),
            c.identifiant_present(str(v), t), [c.controler_format(k, str(v or "")) or None for k in ("facture", "commande", "suivi", "serie")], c.localiser(f, t), c.localiser(f2, t), c.localiser(l, t), [c.phrase_contient(l, v, k) for k in ("nombre", "date", "identifiant", "texte")],
            c.controler_ligne(2, q, u, tot), c.controler_total(ms, tt, 1.5, 5.0, None), c.controler_total(ms, tt, None, None, 2.0), colis.numero_plausible(str(v)), colis.transporteur_probable(str(v))]])
    ecrire("controles", json.loads(json.dumps(s)))

def f_ia():
    """Un faux modèle, qui répond la même chose des deux côtés : juste, faux, hésitant, illisible."""
    import random, re
    from datetime import date
    from inventaire import achats
    from inventaire.ia import client as cl, decoupage as idc, enrichissement as en, factures as fa, resume_commande as ir
    from inventaire.factures import decoupage as dc, extraction as ex, resume_commande as rc
    alea = random.Random(5); jour = date(2026, 12, 30); envois, reponses = [], []
    class Faux(cl.Client):
        def discuter(self, messages, images=None, format_json=True):
            if not reponses: raise cl.IAIndisponible("scénario fini")
            envois.append(json.dumps(messages, ensure_ascii=False)); return reponses.pop(0)
    c = Faux(cl.Reglages()); iso = lambda d: d and d.isoformat(); sortie = []
    textes = textes_de_factures(); textes = textes[:420] + [t for t in textes[420:] if rc.est_resume(t)][:120]
    def champ(v, t):
        q = alea.random(); l = next((x for x in t.splitlines() if v is not None and str(v)[:8] in x), "") if q < .8 else alea.choice(t.splitlines() or [""])
        if isinstance(v, float) and alea.random() < .3: v = str(v).replace(".", ",") + " €"
        if alea.random() < .08: v = alea.choice([None, "", "inconnu", "12/13/2025", 7.77, "ZZ-404", "12/03/2031"])
        return alea.choice([{"valeur": v, "phrase": l, "sur": alea.random() < .95}, {"value": v, "source": l}, {"valeur": v, "phrase": l or "phrase inventée", "sûr": True}, v if alea.random() < .3 else {"valeur": v, "phrase": l}])
    def brut(d):
        q = alea.random(); j = json.dumps(d, ensure_ascii=False)
        return "désolé, je ne sais pas" if q < .04 else "[1, 2]" if q < .06 else "```json\n" + j + "\n```" if q < .2 else "Voici : " + j + " voilà" if q < .3 else j[:-3] if q < .33 else j
    def facture(t):
        e = ex.extraire(t, jour); d = e.date and e.date.strftime("%d/%m/%Y")
        a = [{"nom": l.nom if alea.random() < .95 else "Article inventé", "quantite": l.quantite if alea.random() < .95 else alea.choice([0, 2.5, 5000, "x", None]), "prix_unitaire": alea.choice([None, l.prix, l.prix and round(l.prix / (l.quantite or 1), 2)]),
              "montant": l.prix if alea.random() < .92 else alea.choice([None, 3.33]), "phrase": alea.choice([l.nom, "", "rien de tel"]) if alea.random() < .4 else l.nom, "sur": alea.random() < .96} for l in e.lignes]
        return {"magasin": champ(e.magasin or None, t), "date": champ(d, t), "numero_facture": champ(e.numero_facture or None, t), "numero_commande": champ(e.numero_commande or None, t), "numero_suivi": champ(e.numero_suivi or None, t),
                "total": champ(e.total, t), "tva": champ(e.tva, t), "frais_port": champ(ex.frais_de_port(t), t) if hasattr(ex, "frais_de_port") else None, "remise": None if alea.random() < .9 else champ(1.0, t), "articles": a}
    def resume(t):
        r = rc.lire(t, jour); f = lambda d: d and d.strftime("%d/%m/%Y"); k = lambda v: v if alea.random() < .94 else alea.choice([None, 4.04, "AliExpress", "x"])
        return {"numero_commande": k(r.numero), "date_commande": k(f(r.date_commande)), "date_livraison": k(f(r.date_livraison)), "vendeur": k(r.vendeur), "articles": [{"nom": k(a.nom), "quantite": k(a.quantite), "prix_unitaire": k(a.prix_unitaire)} for a in r.articles],
                "sous_total": k(r.sous_total), "rabais": k(r.rabais), "frais_expedition": k(r.port), "total": k(r.total), "moyen_paiement": alea.choice([r.paiement, "apple pay", "troc", ""])}
    prop = lambda p: [p.cle, p.libelle, p.valeur, p.position, p.statut, p.raison, p.corrections, p.utilisable, p.texte_statut]
    res = lambda r: [[prop(p) for p in r.propositions.values()], [[prop(l["nom"]), prop(l["quantite"]), prop(l["montant"])] for l in r.lignes], r.corrections, r.erreurs, r.message]
    resu = lambda r: r and [r.marketplace, r.numero, iso(r.date_commande), iso(r.date_livraison), r.vendeur, [[x.nom, x.quantite, x.prix_unitaire, x.illisible] for x in r.articles], r.sous_total, r.rabais, r.port, r.total, r.paiement]
    def noter(genre, entree, faites, action):
        envois.clear(); reponses[:] = faites; r = action(); sortie.append(json.loads(json.dumps([genre, entree, faites, list(envois), r], ensure_ascii=False)))
    categories = [(n + 1, x) for n, x in enumerate(["Informatique", "Téléphonie", "Maison", "Électroménager", "Bricolage"])]
    for t in textes:
        if rc.est_resume(t):
            def lire(): r, e = ir.lire(c, [b"image"], t, 2, jour); return [resu(r), e, resu(ir.completer(rc.lire(t, jour), r))]
            noter("resume", t, [brut(resume(t)) for _ in range(3)], lire)
        doutes = fa.champs_incertains(ex.extraire(t, jour)); noter("texte", t, [brut(facture(t)) for _ in range(3)], lambda: [doutes, res(fa.relire_texte(c, t, jour, 2, doutes))])
        lu = t if alea.random() < .7 else t[:30]; noter("image", lu, [brut(facture(t)) for _ in range(3)], lambda: res(fa.lire_image(c, [b"image"], lu, jour)))
        docs = dc.decouper(t, jour).documents
        if docs:
            def corriger(): d, e = idc.corriger(c, docs[0], 2, jour); return [d and [[[a.nom, a.quantite, a.prix, a.date_achat, a.date_reception, a.reception_a_confirmer] for a in d.articles], d.port, d.remise, d.total, d.origine], e]
            noter("corriger", t, [brut(facture(docs[0].texte)) for _ in range(3)], corriger)
    titres = list(dict.fromkeys([l.nom for t in textes for l in ex.extraire(t, jour).lignes if l.nom]))[:260] + ["UGREEN FineTrack Duo Tag lot de 4", "Câbles USB-C pack de 3", "Coffret de 30 embouts", "iPhone 12 reconditionné 128 Go", "Vis 6 pièces d'occasion", "Livre pour toute occasion", "Lot x2 piles"]
    for t in titres:
        m = t.split(); k = lambda v: v if alea.random() < .93 else None
        f = lambda: {"nom_court": k(" ".join(m[:alea.randint(1, 5)]) + alea.choice(["", "", " (lot de 4)", " neuf"])), "marque": k(alea.choice([m[0], "Sony"])), "modele": k(" ".join(m[1:3])), "categorie": alea.choice(["informatique", "Maison", "Jardin", None]), "raison": "x", "sur": {"marque": alea.random() < .9, "nom_court": True}}
        noter("fiche", t, [brut(f()) for _ in range(3)], lambda: [en.quantite_du_titre(t), [[s.champ, s.valeur, s.suppose] for s in en.proposer(c, 0, t, categories, 2)]])
    for i in range(0, len(titres), 14):
        lot = titres[i:i + 14]
        f = lambda lot: {"articles": [{"n": n + 1 if alea.random() < .9 else str(n + 1), "nom": x.title() + alea.choice(["", "", "", " 99"]), "marque": alea.choice([x.split()[0], "Sony", None]), "modele": alea.choice([None, x[:9]]), "capacite": None, "couleur": alea.choice(["", "noir"])} for n, x in enumerate(lot) if alea.random() < .95]}
        noter("noms", lot, [json.dumps(f(lot[:12]), ensure_ascii=False) for _ in range(6)], lambda: fa.nettoyer_noms(c, lot, 2))
    d = TMP / "ia"; d.mkdir(parents=True, exist_ok=True); os.environ["INVENTAIRE_DOSSIER"] = str(d); [f.unlink() for f in d.glob("ia.db")]; [f.unlink() for f in d.glob("inventaire.db*")]
    b = base.Base(d / "inventaire.db"); gestes = []; b.definir_param("paiement_defaut", "Carte bancaire")
    for n, t in enumerate(titres):
        nom = alea.choice([t, f"2 × {t}", "Mon objet"]); a = {"nom": nom, "titre_facture": alea.choice([t, t, ""]), "prix_ttc": alea.choice([None, 19.99, 100.0]), "quantite": alea.choice([1, 1, 2]), "moyen_paiement": alea.choice(["", "PayPal"]), "notes": alea.choice(["", "à moi"]), "marque": alea.choice(["", "X"])}
        s = [["nom", t[:20], True], ["marque", "Y", False], ["modele", "Z", False], ["categorie_id", 2, True]]; s = alea.sample(s, alea.randint(0, 4)); carte = alea.choice(["", "Visa •• 1234"])
        b.definir_param("lots_mode", "objets" if n % 2 else "quantite"); x = achats.enregistrer(b, dict(a)); en.completer_sans_ia(b, x, carte); nb = en.appliquer(b, [en.Suggestion(x, y[0], y[1], "", "", y[2]) for y in s]); gestes.append([a, n % 2, carte, s, nb])
    sortie.append(["base", gestes, [], [], [{k: v for k, v in dict(l).items() if k not in ("cree_le", "modifie_le")} for l in b.tous("SELECT * FROM achats ORDER BY id")]]); b.fermer(); ecrire("ia", sortie)

def f_echanges():
    """Import, exports et sauvegardes : mêmes fichiers donnés aux deux applis, puis chacune relit les sauvegardes de l'autre."""
    import importlib, io, random, shutil, zipfile
    from datetime import date, timedelta
    from inventaire import alerte_garantie as al, chemins, echanges as ec
    alea = random.Random(9); racine = TMP / "echanges"; shutil.rmtree(racine, ignore_errors=True); d = racine / "python"; d.mkdir(parents=True); os.environ["INVENTAIRE_DOSSIER"] = str(d)
    config, cle, secours = securite.preparer("Un mot de passe python"); securite.ecrire_config(d, config); c = securite.Coffre(cle); securite.activer(c); b = base.Base(d / "inventaire.db", c)
    mots = {"nom": ["Écran 27″", "=1+1", "Câble; long", 'Vis "inox"', "a\x01b", "Souris\nsans fil", "", "ثلاجة"], "categorie": ["Informatique", "Computing", "Jardin secret", ""], "marque": ["Sony", ""], "date_achat": ["12/03/2025", "2026-01-05", "3 mai 2026", "hier", "", "31/12/2025"],
            "prix_ttc": ["12,50", "1 234,56 €", "1.234,56", "gratuit", "", "-5", "0"], "tva": ["2,5", "", "x"], "magasin": ["Amazon", "FNAC", ""], "en_ligne": ["oui", "Yes", "non", "x", ""], "occasion": ["Used - good", "neuf", "oui", "Occasion", ""], "garantie_commerciale_mois": ["12", "0", "5000", "abc", ""],
            "etat": ["en panne", "In use", "zzz", "Stocké", ""], "moyen_paiement": ["PayPal", "Bank card", ""], "notes": ["une\r\nnote", "", "x"], "numero_serie": ["S1", ""], "lien": ["http://x", ""], "date_reception": ["13/03/2025", ""]}
    fichiers, entetes = {}, {k: list(v) for k, v in ec._COLONNES.items() if k in mots}
    for m in langues.modules():
        for champ, t in ec._EXPORT.items(): entetes.setdefault(champ, []).append(m.TEXTES[t])
    for n in range(36):
        champs = alea.sample(list(mots), alea.randint(3, len(mots))); champs = champs if n % 9 == 0 or "nom" in champs else ["nom", *champs]; sep = alea.choice(";,\t|")
        def q(x): return '"' + x.replace('"', '""') + '"' if any(k in x for k in (sep, '"', "\n", "\r")) or alea.random() < .1 else x
        l = [[alea.choice(entetes[k]).capitalize() if alea.random() < .9 else "Colonne " + k for k in champs] + (["Prix"] if n % 5 == 0 else [])] + [[alea.choice(mots[k]) for k in champs][: None if alea.random() < .9 else -1] for _ in range(12)]
        t = "\r\n".join(sep.join(q(x) for x in x) for x in l) + ("\n\n" if n % 2 else ""); fichiers[f"{n}.csv"] = t.encode("utf-8-sig") if n % 3 == 0 else t.encode("cp1252", "replace") if n % 3 == 1 else t.encode("utf-8")
    fichiers |= {"vide.csv": b"", "blanc.csv": b" \r\n ", "latin.csv": "Nom;Prix\r\né\x81;3".encode("latin-1"), "seul.csv": b'Nom\r\n"a""b" c\r\nx"y"\r\n"non ferme', "retours.csv": b"Nom,Prix\rA,1\rB,2"}
    rapports = {}
    for nom, o in fichiers.items(): (racine / nom).write_bytes(o); rapports[nom] = ec.importer_achats(b, racine / nom).__dict__
    dump = lambda b: [{k: v for k, v in dict(l).items() if k not in ("cree_le", "modifie_le")} for l in b.tous("SELECT a.*, c.nom AS cat, m.nom AS mag FROM achats a LEFT JOIN categories c ON c.id = a.categorie_id LEFT JOIN magasins m ON m.id = a.magasin_id ORDER BY a.id")]
    achats_ = dump(b); retours = [(3, None), (5, 4.5), (8, 0), (20, 1.0)]
    for i, m in retours: b.modifier("achats", i, {"retour_statut": "rembourse", "retour_montant": m})
    exports = {}
    for code in ("fr", "en", "de", "ar"):
        langues.choisir(code); importlib.reload(outils); importlib.reload(ec)
        for an in (2025, 2026): p = racine / f"p_{code}_{an}"; n = ec.exporter_csv(b, an, p); ec.exporter_excel(b, an, p.with_suffix(".xlsx")); exports[f"{code}_{an}"] = [n, p.read_bytes().decode("utf-8")]
    langues.choisir("fr"); importlib.reload(outils); importlib.reload(ec)
    (d / "factures").mkdir(exist_ok=True); securite.ecrire_octets(d / "factures" / "Facture é.pdf", b"contenu"); (d / "photos").mkdir(exist_ok=True); securite.ecrire_octets(d / "photos" / "1" / "p.jpg", b"photo"); (d / "factures" / "abime.pdf").write_bytes(b"IDE1pas bon")
    ec.sauvegarde_zip(racine / "python.zip", b); clair = b.cx.serialize(); b.fermer(); securite.verrouiller()
    with zipfile.ZipFile(racine / "ancienne.zip", "w") as z: z.writestr("inventaire.db", clair); z.writestr("factures/a.pdf", b"ancien"); z.writestr("../dehors.txt", b"non"); z.writestr("factures/../../dehors.txt", b"non"); z.writestr("autre/x.txt", b"non")
    (racine / "faux.zip").write_bytes(b"pas un zip"); (racine / "sans_base.zip").write_bytes(b""); z = zipfile.ZipFile(racine / "sans_base.zip", "w"); z.writestr("a.txt", b"a"); z.close()
    o = (racine / "python.zip").read_bytes(); (racine / "modifiee.zip").write_bytes(o[:-20] + b"x" * 20); (racine / "coupee.zip").write_bytes(o[:30])
    f = racine / "alertes"; f.mkdir(); os.environ["INVENTAIRE_DOSSIER"] = str(f); jour = date(2026, 12, 30); suite = []; fins = [jour + timedelta(x) for x in (-3, 0, 1, 6, 7, 8, 29, 30, 31, 89, 90, 400)]
    for _ in range(160):
        q = alea.random(); j = jour + timedelta(alea.randint(0, 60)); g = alea.sample(fins, alea.randint(0, 8)); v = alea.random() < .5; k = alea.choice([0, 7, 30, 30, 90, 90]); isos = [x.isoformat() for x in g]
        if q < .12: x = ["delai", k, isos]; al.definir_delai(k, g); r = al.delai()
        elif q < .4: x = ["fins", isos]; r = al.noter_fins(g)
        elif q < .75: x = ["prevenir", j.isoformat(), v]; r = [y.isoformat() for y in al.a_prevenir(j, v)]
        elif g and q < .9: x = ["faites", j.isoformat(), v, isos]; r = al.noter_faites(g, j, v)
        elif g: x = ["texte", j.isoformat(), isos]; r = list(al.texte(g, j))
        else: continue
        suite.append([x, r, chemins.lire_config()])
    ecrire("echanges", {"dossier": str(racine), "fichiers": list(fichiers), "rapports": rapports, "achats": achats_, "retours": retours, "exports": exports, "alertes": suite, "mdp": "Un mot de passe python"})

def relire_echanges():
    """Ce que la version Rust a exporté et sauvegardé, ouvert par l'appli habituelle et par les bibliothèques d'Excel."""
    import io, msoffcrypto, openpyxl, pyzipper, olefile
    from inventaire import echanges as ec
    d = TMP / "echanges"; a = json.loads((ICI / "echanges.json").read_text("utf8")); ec.verifier_zip(d / "rust.zip", "Un mot de passe rust")
    def lire(o):
        return [[f.title, f.freeze_panes, [[(c.value, c.data_type if c.value is not None else '', c.number_format, bool(c.font.b)) for c in l] for l in f.iter_rows()], [round(x.width) for x in sorted(f.column_dimensions.values(), key=lambda x: x.min or openpyxl.utils.column_index_from_string(x.index)) for _ in range((x.max or 1) - (x.min or 1) + 1)]] for f in openpyxl.load_workbook(o)]
    for nom in a["exports"]:
        p, r = lire(d / f"p_{nom}.xlsx"), lire(d / f"r_{nom}.xlsx")
        for x, y in zip(p, r, strict=True):
            assert x[:2] == y[:2], (nom, x[:2], y[:2]); assert all(abs(i - j) <= 1 for i, j in zip(x[3], y[3], strict=True)), (nom, x[3], y[3])
            for i, j in zip(x[2], y[2], strict=True): assert [(str(v[0]) if isinstance(v[0], str) else v[0], *v[1:]) for v in i] == [(str(v[0]) if isinstance(v[0], str) else v[0], *v[1:]) for v in j], (nom, i, j)
    o = io.BytesIO(); f = msoffcrypto.OfficeFile(open(d / "r_protege.xlsx", "rb")); f.load_key(password="motdepasse é", verify_password=True); f.decrypt(o, verify_integrity=True); assert len(lire(o)) == 4
    ec.exporter_excel(base.Base(d / "vide.db"), 2026, d / "p_protege.xlsx", "motdepasse é"); x, y = olefile.OleFileIO(d / "p_protege.xlsx"), olefile.OleFileIO(d / "r_protege.xlsx")
    for e in x.listdir():
        if e[0].startswith("\x06"): assert x.openstream(e).read() == y.openstream(e).read(), e
    assert sorted(x.listdir()) == sorted(y.listdir())
    with pyzipper.AESZipFile(d / "r_protege.zip") as z: z.setpassword("motdepasse é".encode()); assert z.read("depenses_2026.csv").decode("utf-8") == a["exports"]["fr_2026"][1]

if __name__ == "__main__":
    for n in sys.argv[1:] or ["outils", "coffre", "lecture", "extraction", "base", "controles", "ia", "echanges"]: globals()["f_" + n]()
