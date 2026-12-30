"use strict";
// Fiche d'un achat, « Si ça tombe en panne », dossier SAV.

const sectionTitre = (titre, contenu) => h("section", {class: "groupe"}, h("header", null, h("h3", null, titre)), contenu);

async function ouvrirFiche(id) {
  const d = await api("fiche", id ? {id} : {});
  return feuille("w680", (fermer, couche) => {
    const c = structuredClone(d.champs), initiales = structuredClone(c), etiquettes = {}, poseurs = {};
    const attente = {photos: [], factures: [], lier: []};       // nouvel achat : gardé jusqu'à l'enregistrement
    const titre = () => couche.titrer(c.nom.trim() || (id ? tr("Achat") : tr("Nouvel achat")));

    /* Prix, garantie et retour, recalculés pendant la saisie */
    const prix = h("strong", {class: "num", style: {"font-size": "24px", "font-weight": 600}}), garantie = h("p", {class: "aide"}), part = h("div", {class: "jauge", style: {height: "5px"}});
    const garantie2 = texteDroite(""), retour = texteDroite("");
    let n = 0;
    const calculer = async () => {
      const moi = ++n, r = await api("fiche_infos", c);
      if (moi !== n) return;
      prix.textContent = r.prix;
      garantie.textContent = r.garantie[0]; garantie.className = `aide ${r.garantie[1] === "ok" ? "" : r.garantie[1]}`;
      garantie2.textContent = r.garantie[0]; garantie2.className = `droite copie pre ${r.garantie[1]}`;
      retour.textContent = r.retour[0]; retour.className = `droite copie pre ${r.retour[1]}`;
      part.replaceChildren(...jauge(r.part ?? 0, r.garantie[1]).childNodes);
      part.classList.toggle("orange", r.garantie[1] === "orange");
    };
    /* Un champ changé à la main n'est plus « supposé » */
    const change = cle => v => {
      c[cle] = v;
      if (etiquettes[cle]) garder(cle);
      if (cle === "nom") titre();
      if (cle === "prix_ttc" && c.montants_a_confirmer) confirmerMontants();
      if (cle === "date_reception") { c.reception_a_confirmer = false; aConfirmer.hidden = true; }
      if (["prix_ttc", "date_achat", "date_reception", "occasion", "en_ligne", "garantie_commerciale_mois"].includes(cle)) calculer();
    };
    const garder = cle => { etiquettes[cle].remove(); delete etiquettes[cle]; c.supposes = c.supposes.filter(x => x !== cle); };
    const supposable = (cle, element) => {
      poseurs[cle] = element.mettre || (v => { element.value = v; });
      if (!c.supposes.includes(cle)) return element;
      const e = etiquettes[cle] = h("button", {type: "button", class: "suppose", title: tr("Valeur devinée (IA ou réglage par défaut), pas lue sur la facture. Cliquez pour la garder ou l'effacer."), onclick: k => ouvrirMenu(e, [
        [tr("C'est bon, je garde"), () => garder(cle)],
        [cle === "nom" ? tr("Revenir au titre de la facture") : tr("Effacer cette valeur"), () => { const v = {nom: d.titre_facture || c.nom, quantite: "1", categorie_id: null}[cle]; c[cle] = v === undefined ? "" : v; poseurs[cle](c[cle]); garder(cle); titre(); }]], {clavier: !k.detail})}, tr("supposé"));
      return [element, e];
    };
    const texte = (cle, nom, options = {}) => champ(c[cle], change(cle), {nom, ...options});
    const aConfirmer = h("span", {class: "barre", hidden: !c.reception_a_confirmer}, h("span", {class: "orange aide"}, tr("à confirmer")), btn(tr("Confirmer"), () => { c.reception_a_confirmer = false; aConfirmer.hidden = true; }, "court", tr("La date est la bonne : elle n'est plus marquée « à confirmer »")));
    const montants = h("div", {class: "ligne", hidden: !c.montants_a_confirmer}, h("p", {class: "orange aide"}, c.montants_a_confirmer), btn(tr("C'est bon"), () => confirmerMontants(), "court", tr("Les montants sont les bons : ils ne sont plus marqués « à confirmer »")));
    const confirmerMontants = () => { c.montants_a_confirmer = ""; montants.hidden = true; };
    const quantite = entier(c.quantite, change("quantite"), {nom: tr("Quantité achetée")}), serie = texte("numero_serie", tr("Numéro de série"), {indication: tr("à saisir plus tard (rarement écrit sur la facture)")});
    const nom = texte("nom", tr("Nom *"));
    const listeNumeros = async () => {
      const l = await feuille("w460", fermerListe => {
        const zoneTexte = long(c.numero_serie.split(",").map(x => x.trim()).filter(Boolean).join("\n"), () => {}, {nom: tr("Numéros"), indication: tr("Un numéro par ligne"), hauteur: 200});
        zoneTexte.dataset.ici = "";
        return {titre: tr("Numéros de série du lot"), corps: [h("p", {class: "gris"}, tr("Collez la liste des numéros de série (un par ligne). Ils sont gardés ensemble sur la fiche.")), zoneTexte],
          pied: [h("span", {class: "fin"}), btn(tr("Annuler"), () => fermerListe()), btn(tr("Utiliser ces numéros"), () => fermerListe(zoneTexte.value.split(/[\n,;]+/).map(x => x.trim()).filter(Boolean)), "go")]};
      });
      if (!l) return;
      serie.value = l.join(", "); change("numero_serie")(serie.value);
      if (l.length > (+c.quantite || 1)) { quantite.value = String(l.length); change("quantite")(quantite.value); }
    };

    const ongletFiche = h("div", {class: "pile large"},
      groupe("", ligneChamp(tr("Nom *"), supposable("nom", nom)), ligneChamp(tr("Catégorie"), supposable("categorie_id", choix(d.choix.categories, c.categorie_id, change("categorie_id"), tr("Catégorie")))),
        ligneChamp(tr("Marque"), supposable("marque", texte("marque", tr("Marque")))), ligneChamp(tr("Modèle"), supposable("modele", texte("modele", tr("Modèle")))),
        ligneChamp(tr("Numéro de série"), [serie, btn(tr("Coller une liste…"), listeNumeros, "court", tr("Pour un lot : un numéro par ligne"))]),
        ligneChamp(tr("Quantité achetée"), [supposable("quantite", quantite), h("span", {class: "gris", title: tr("Nombre de pièces dans un lot (« lot de 30 », « coffret de 30 ») : ce n'est pas la quantité achetée")}, tr("pièces par lot")), entier(c.lot, change("lot"), {nom: tr("pièces par lot"), indication: "—"})])),
      groupe(tr("Prix et dates"), ligneChamp(tr("Prix TTC"), montant(c.prix_ttc, change("prix_ttc"), {nom: tr("Prix TTC")})), ligneChamp(tr("Dont TVA"), montant(c.tva, change("tva"), {nom: tr("Dont TVA"), indication: tr("facultatif")})),
        d.avant_remise && h("div", {class: "ligne"}, h("p", {class: "aide"}, d.avant_remise)), montants,
        ligneChamp(tr("Date d'achat"), date(c.date_achat, change("date_achat"), tr("Date d'achat"))), ligneChamp(tr("Date de réception"), [aConfirmer, date(c.date_reception, change("date_reception"), tr("Date de réception"))])),
      groupe(tr("Achat"), ligneChamp(tr("Magasin"), saisie(d.choix.magasins, c.magasin, change("magasin"), tr("Magasin"))), ligneChamp(tr("Numéro de commande"), texte("numero_commande", tr("Numéro de commande"))),
        ligneChamp(tr("Moyen de paiement"), supposable("moyen_paiement", saisie(d.choix.paiements.map(p => p[1]), c.moyen_paiement, change("moyen_paiement"), tr("Moyen de paiement")))),
        ligneChamp(tr("Neuf ou occasion"), choix([[0, tr("Neuf")], [1, tr("Occasion")]], c.occasion, change("occasion"), tr("Neuf ou occasion"))), ligneChamp(tr("État"), choix(d.choix.etats, c.etat, change("etat"), tr("État"))),
        ligne(tr("Achat en ligne ou à distance"), interrupteur(c.en_ligne, change("en_ligne"), tr("Achat en ligne ou à distance")), {aide: tr("Ouvre le droit de retour de 14 jours"), genre: "longue"})));
    const lienChamp = texte("lien", tr("Lien ou manuel"), {indication: tr("Lien vers la page du produit ou le manuel")});
    const ongletGarantie = h("div", {class: "pile large"},
      groupe(null, ligneChamp(tr("Garantie"), garantie2), ligneChamp(tr("Retour"), retour), ligne(tr("Garantie commerciale"), [entier(c.garantie_commerciale_mois, change("garantie_commerciale_mois"), {nom: tr("Garantie commerciale")}), tr("mois")], {aide: tr("En plus de la garantie légale"), genre: "longue"})),
      groupe(tr("Rangement et notes"), ligneChamp(tr("Lieu de stockage"), texte("lieu_stockage", tr("Lieu de stockage"), {indication: tr("Bureau, garage, carton n° 3...")})),
        ligneChamp(tr("Lien ou manuel"), [lienChamp, btn(tr("Ouvrir"), () => c.lien.trim() && api("ouvrir_adresse", {adresse: c.lien.trim()}), "court")]), ligneChamp(tr("Notes"), long(c.notes, change("notes"), {nom: tr("Notes"), hauteur: 150}), {genre: "dessous"})));

    /* Photos et factures */
    const photos = h("div", {class: "photos"}), factures = h("div");
    const garderPour = (cle, l) => { attente[cle].push(...l); l.forEach(f => dire(f.nom + tr(" : copie dans l'appli à l'enregistrement de l'achat"))); dessinerFichiers(); };
    const ajouterPhotos = l => id ? api("photos_ajouter", {id, fichiers: l.map(f => f.n)}) : garderPour("photos", l), ajouterFactures = l => id ? api("factures_joindre", {id, fichiers: l.map(f => f.n)}) : garderPour("factures", l);
    function dessinerFichiers(f = {photos: [], factures: []}) {
      const vignette = (p, retirer) => h("button", {type: "button", title: p.nom, onclick: () => voirFichier(p, {titre: tr("Photos"), retirer}), oncontextmenu: e => { e.preventDefault(); ouvrirMenu(e.currentTarget, [[tr("Ouvrir"), () => voirFichier(p, {titre: tr("Photos"), retirer})], null, [tr("Retirer"), retirer, {danger: true}]], {aGauche: true}); }},
        p.n ? h("img", {src: adresseImage(p.n, 0, 260), alt: ""}) : h("div", {class: "pic", style: {margin: "31px auto 36px"}}, icone("photo")), h("span", null, p.nom));
      photos.replaceChildren(...f.photos.map(p => vignette(p, () => api("photo_retirer", {photo: p.id}))), ...attente.photos.map(p => vignette(p, () => { attente.photos.splice(attente.photos.indexOf(p), 1); dessinerFichiers(f); })));
      photos.hidden = !photos.children.length;
      const ouvrir = l => l.fichier ? voirFichier(l.fichier, {titre: l.nom}) : informer(tr("Factures"), tr("Cette facture n'a pas de fichier enregistré."));
      const enAttente = (cle, x, nomLu, fichier) => ({icone: "factures", nom: tr("{0} (ajoutée à l'enregistrement)", nomLu), detail: "", fichier, retirer: () => { attente[cle].splice(attente[cle].indexOf(x), 1); dessinerFichiers(f); }});
      const l = [...f.factures.map(x => ({...x, retirer: () => api("facture_delier", {id, facture: x.id})})), ...attente.factures.map(x => enAttente("factures", x, x.nom, x)), ...attente.lier.map(x => enAttente("lier", x, x[1]))];
      factures.replaceChildren(...l.length ? [liste(l, ouvrir, x => [[tr("Ouvrir"), () => ouvrir(x)], null, [tr("Délier"), x.retirer, {danger: true}]])] : []);
      factures.hidden = !l.length;
    }
    const lier = async () => {
      const l = (await api("factures_a_lier", {id: id || 0})).filter(x => !attente.lier.some(y => y[0] === x[0]));
      const v = await feuille("w560", f => {
        if (!l.length) return {titre: tr("Lier une facture"), corps: h("p", {class: "gris"}, tr("Aucune autre facture enregistrée : ajoutez un fichier avec la zone « Factures ».")), pied: [btn(tr("Fermer"), () => f(), "go fin")]};
        const c2 = choix(l, l[0][0], () => {}, tr("Facture"));
        return {titre: tr("Lier une facture"), corps: groupe("", ligneChamp(tr("Facture"), c2)), pied: [h("span", {class: "fin"}), btn(tr("Annuler"), () => f()), btn(tr("Lier"), () => f(c2.choisi), "go")]};
      });
      if (!v) return;
      if (id) { await api("facture_lier", {id, facture: v}); return couche.rafraichir(); }
      attente.lier.push(l.find(x => x[0] === v));
      dire(tr("La facture sera liée à l'enregistrement de l'achat."));
      dessinerFichiers();
    };
    const ongletFichiers = h("div", {class: "pile large"},
      sectionTitre(tr("Photos"), h("div", {class: "pile"}, photos, zoneFichiers(tr("Photos : JPG ou PNG, plusieurs à la fois"), IMAGES, tr("Ajouter des photos…"), tr("Ajouter des photos"), ajouterPhotos))),
      bloc(h("header", null, h("h3", null, tr("Factures")), btn(tr("Lier une facture déjà enregistrée…"), lier, "court")), h("div", {class: "pile"}, factures, zoneFichiers(tr("Factures : PDF, JPG ou PNG, plusieurs à la fois"), FACTURES, tr("Ajouter une facture…"), tr("Ajouter des factures"), ajouterFactures),
        h("p", {class: "aide note"}, tr("Pour lire une facture automatiquement (magasin, articles, total), déposez-la plutôt dans la page Factures.")))));
    couche.rafraichir = async () => { if (id) dessinerFichiers(await api("fiche_fichiers", {id})); };
    dessinerFichiers(d.fichiers);

    const onglets = [ongletFiche, ongletGarantie, ongletFichiers], montrer = i => { onglets.forEach((o, j) => { o.hidden = i !== j; }); if (corps.parentElement) corps.parentElement.scrollTop = 0; };
    const barreOnglets = segments([[0, tr("Fiche")], [1, tr("Garantie et notes")], [2, tr("Photos et factures")]], 0, montrer);

    /* En bas : origine de l'achat */
    const annulerCreation = async () => { if (await confirmer(tr("Annuler la création automatique"), d.creation.question, tr("Annuler la création"), true)) { fermer(); api("fiche_annuler_creation", {id}); } };
    const annulerReanalyse = async () => { if (await confirmer(tr("Annuler la ré-analyse"), tr("Remettre la facture et ses achats exactement comme avant la ré-analyse ?"), tr("Annuler la ré-analyse"))) { fermer(); api("fiche_annuler_reanalyse", {id: d.reanalyse.id}); } };
    const origine = (d.creation || d.commande || d.reanalyser || d.reanalyse) && h("div", {class: "pile"}, d.creation && h("p", {class: "aide"}, d.creation.texte), d.commande && h("p", {class: "aide"}, d.commande),
      h("div", {class: "barre"}, d.reanalyser && btn(tr("Ré-analyser cette facture"), async () => { const v = await api("reanalyser", {id}); fermer(); ouvrirVerification(v); }, "court", tr("Relire la facture et la redécouper (plusieurs articles ou plusieurs factures) ; annulable ensuite")),
        d.reanalyse && btn(tr("Annuler la ré-analyse"), annulerReanalyse, "court", d.reanalyse.aide), d.creation && btn(tr("Annuler la création automatique"), annulerCreation, "court danger")));
    ongletFiche.append(...[origine].filter(Boolean));
    const corps = h("div", null, onglets);
    montrer(0);

    const modifie = () => JSON.stringify(c) !== JSON.stringify(initiales);
    const enregistrer = async () => {
      try { await api("fiche_enregistrer", {id, champs: c, initiales, photos: attente.photos.map(f => f.n), factures: attente.factures.map(f => f.n), lier: attente.lier.map(f => f[0])}); fermer(true); }
      catch (e) { if (e.genre !== "refus") throw e; await informer(tr("Achat"), e.message); if (!c.nom.trim()) { barreOnglets.mettre(0); montrer(0); nom.focus(); } }
    };
    const copier = async () => {
      if (modifie() && !await confirmer(tr("Saisie non enregistrée"), tr("La copie part de la fiche enregistrée : ce que vous venez de changer sera perdu. Pour le garder, annulez puis enregistrez d'abord."), tr("Dupliquer quand même"))) return;
      fermer(); dupliquer(id);
    };
    const panne = async () => { await ouvrirPanne(id); const f = await api("fiche", {id}); if (initiales.etat !== f.champs.etat) { if (c.etat === initiales.etat) { c.etat = f.champs.etat; ouvrirEtat(f.champs.etat); } initiales.etat = f.champs.etat; } };
    const choixEtat = [...ongletFiche.querySelectorAll(".choix")].find(e => e.options === d.choix.etats), ouvrirEtat = v => choixEtat.mettre(v);
    calculer();
    if (!id) nom.dataset.ici = "";
    couche.addEventListener("keydown", k => { if (k.ctrlKey && (k.key === "s" || k.key === "Enter")) { k.preventDefault(); enregistrer(); } });
    return {titre: c.nom || (id ? tr("Achat") : tr("Nouvel achat")), haut: [h("div", {class: "barre"}, prix, h("div", {class: "pile", style: {gap: "5px", flex: 1, "margin-inline-start": "18px"}}, garantie, part)), h("div", {class: "centre"}, barreOnglets)], corps,
      pied: [id && btn(tr("Supprimer"), () => { fermer(); api("fiche_supprimer", {id}); }, "danger", tr("Supprime l'achat ; « Annuler » reste possible quelques secondes")), id && btn(tr("Dupliquer"), copier, "", tr("Crée une copie de l'achat, à modifier ensuite")),
        id && btn(tr("Si ça tombe en panne"), panne, "", tr("Facture, numéro de série, garantie restante et message SAV prêt à copier")), h("span", {class: "fin"}), btn(tr("Annuler"), () => fermer()), btn(tr("Enregistrer"), enregistrer, "go")]};
  });
}

/* ── Si ça tombe en panne ────────────────────────────────────────────── */

async function ouvrirPanne(id) {
  const d = await api("panne", {id});
  return feuille("w620", fermer => {
    let nomPersonne = d.mon_nom, phrase = d.a_decrire;
    const message = long(d.message, () => {}, {nom: tr("Message pour le SAV, prêt à copier"), hauteur: 190}), etat = h("p", {class: "aide dit"});
    // La phrase tapée prend sa place dans le message, sans toucher au reste ; une ligne réécrite à la main est laissée.
    const decrire = v => {
      const nouvelle = v.trim() || d.a_decrire, l = message.value.split("\n"), i = l.findIndex((x, n) => x === phrase && (n === 0 || l[n - 1].trim() === d.avant.trim() || l[n - 1] === ""));
      const ou = i >= 0 ? i : l.indexOf(phrase);
      if (ou < 0) return;
      l[ou] = phrase = nouvelle;
      message.value = l.join("\n");
    };
    const quoi = champ("", decrire, {nom: tr("Que se passe-t-il ?"), indication: tr("Par exemple : ne s'allume plus depuis lundi")});
    quoi.dataset.ici = "";
    const pdf = btn(tr("Créer le dossier PDF…"), async () => {
      pdf.disabled = true; etat.textContent = tr("Création du PDF…");
      try { const r = await api("panne_pdf", {id, message: message.value, nom: nomPersonne}); if (r?.voir) voirFichier(r.fichier, {titre: tr("Dossier de panne"), telQuel: true}); }
      catch (e) { if (muette(e)) throw e; informer(tr("Création impossible"), e.message); }
      finally { pdf.disabled = false; etat.textContent = ""; }
    }, "go");
    return {titre: tr("Si ça tombe en panne"), corps: [h("h2", null, d.nom), groupe("", ligneChamp(tr("Que se passe-t-il ?"), quoi), ligneChamp(tr("Votre nom"), champ(d.mon_nom, v => { nomPersonne = v; }, {nom: tr("Votre nom"), indication: tr("facultatif")}))),
      groupe("", d.lignes.map(([l, v, n]) => ligneChamp(l, texteDroite(v, n))), d.factures.length ? d.factures.map(([l, f]) => ligneChamp(l, f ? btn(tr("Ouvrir la facture"), () => voirFichier(f, {titre: l}), "court") : texteDroite(tr("Cette facture n'a pas de fichier enregistré."), "gris"))) : ligneChamp(tr("Facture"), texteDroite(tr("aucune facture liée à cet achat"), "gris"))),
      sectionTitre(tr("Message pour le SAV, prêt à copier"), message), h("p", {class: "aide"}, tr("Rappels indicatifs, pas des conseils juridiques."))],
      pied: [btn(tr("Ouvrir un dossier SAV"), () => ouvrirSav({achat: id})), etat, btn(tr("Copier le message"), async () => { await api("copier", {texte: message.value}); dire(tr("Message copié."), "ok"); }, "fin"), pdf]};
  });
}

/* ── Dossier SAV ─────────────────────────────────────────────────────── */

async function ouvrirSav({id, achat}) {
  let d = await api("sav_fiche", id ? {id} : achat ? {achat} : {});
  return feuille("w620", (fermer, couche) => {
    const c = d.champs, mettre = cle => v => { c[cle] = v; }, historique = h("div", {class: "lu copie", style: {height: "130px"}}), pieces = h("div");
    const objet = choix(d.objets, c.achat_id, mettre("achat_id"), tr("Objet *"));
    objet.disabled = !!id;
    c.achat_id = objet.choisi;
    const dessiner = () => {
      historique.textContent = d.historique.map(([q, t]) => `${q}  ${t}`).join("\n");
      historique.scrollTop = historique.scrollHeight;
      const ouvrir = p => voirFichier(p, {retirer: () => retirer(p)}), retirer = p => api("sav_piece_retirer", {piece: p.id});
      pieces.replaceChildren(...d.pieces.length ? [liste(d.pieces.map(p => ({...p, icone: p.image ? "photo" : "factures"})), ouvrir, p => [[tr("Ouvrir"), () => ouvrir(p)], null, [tr("Retirer"), () => retirer(p), {danger: true}]])] : []);
    };
    couche.rafraichir = async () => { if (id) { d = await api("sav_fiche", {id}); dessiner(); } };
    const note = champ("", () => {}, {nom: tr("Ajouter une note à l'historique (appel, courrier, réponse du SAV...)"), indication: tr("Ajouter une note à l'historique (appel, courrier, réponse du SAV...)"), onkeydown: k => { if (k.key === "Enter") ajouter(); }});
    const ajouter = async () => { if (!note.value.trim()) return; await api("sav_note", {id, texte: note.value.trim()}); note.value = ""; couche.rafraichir(); };
    const joindre = l => api("sav_joindre", {id, fichiers: l.map(f => f.n)});
    if (id) dessiner();
    const enregistrer = async () => {
      try { const x = await api("sav_enregistrer", {id, champs: c}); fermer(); if (!id && x) ouvrirSav({id: x}); }
      catch (e) { if (e.genre !== "refus") throw e; informer(tr("Dossier SAV"), e.message); }
    };
    return {titre: id ? tr("Dossier SAV") : tr("Nouveau dossier SAV"), corps: [groupe("", ligneChamp(tr("Objet *"), objet), ligneChamp(tr("Statut"), choix(d.statuts, c.statut, mettre("statut"), tr("Statut"))), ligneChamp(tr("Date de la panne"), date(c.date_panne, mettre("date_panne"), tr("Date de la panne"))),
      ligneChamp(tr("Date d'envoi"), date(c.date_envoi, mettre("date_envoi"), tr("Date d'envoi"))), ligneChamp(tr("Numéro de dossier"), champ(c.numero_dossier, mettre("numero_dossier"), {nom: tr("Numéro de dossier")})), ligneChamp(tr("Description"), long(c.description, mettre("description"), {nom: tr("Description")}), {genre: "dessous"})),
      id ? sectionTitre(tr("Historique"), h("div", {class: "pile"}, historique, h("div", {class: "barre"}, note, btn(tr("Ajouter"), ajouter)))) : h("p", {class: "aide note"}, tr("L'historique et les pièces jointes seront disponibles après la création.")),
      id && sectionTitre(tr("Pièces jointes"), h("div", {class: "pile"}, pieces, zoneFichiers(tr("Pièces jointes : tout type de fichier, plusieurs à la fois"), [], tr("Joindre des fichiers…"), tr("Joindre des fichiers"), joindre)))].filter(Boolean),
      pied: [h("span", {class: "fin"}), btn(id ? tr("Fermer") : tr("Annuler"), () => fermer()), btn(tr("Enregistrer"), enregistrer, "go")]};
  });
}
