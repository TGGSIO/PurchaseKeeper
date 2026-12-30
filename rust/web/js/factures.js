"use strict";
// Factures : dépôt, file « À vérifier », vérification, découpage.

const montrerFacture = async l => { const f = await api("facture_fichier", {id: l.id}); f ? voirFichier(f, {titre: l.nom}) : informer(tr("Factures"), tr("Cette facture n'a pas de fichier enregistré.")); };

PAGES.factures = {titre: () => tr("Factures"), icone: "factures", construire(col) {
  let onglet = "factures";
  const alarme = h("p", {class: "bandeau rouge", hidden: true}), resume = h("p", {class: "gris retrait"}), corps = h("div"), attente = h("div");
  const onglets = segments([["factures", tr("Factures enregistrées")], ["attente", tr("À vérifier")]], onglet, v => { onglet = v; montrer(); });
  const tout = btn(tr("Tout vérifier"), () => verifierTout(), "go"), pageFactures = h("div", {class: "pile"}, resume, corps), pageAttente = h("div", {class: "pile"}, h("div", {class: "barre"}, h("p", {class: "aide"}, tr("Rien n'est enregistré tant que vous n'avez pas validé.")), h("span", {class: "fin"}), tout), attente);
  const depot = zone(h("div", {class: "carte depose"}, icone("depot"), h("h2", null, tr("Glissez vos factures ici")), h("p", null, tr("PDF, JPG ou PNG, un ou plusieurs fichiers. Vous pouvez aussi coller une image (Ctrl+V). Tout est lu sur ce PC, rien n'est envoyé sur Internet.")), btn(tr("Choisir des fichiers"), () => choisirFichiers(tr("Choisir des factures"), FACTURES, factureDeposee), "go")), null, factureDeposee);
  col.append(entete(tr("Factures")), alarme, depot, h("div", null, onglets), pageFactures, pageAttente);
  const montrer = () => { onglets.mettre(onglet); pageFactures.hidden = onglet !== "factures"; pageAttente.hidden = onglet !== "attente"; };
  return async arg => {
    if (arg?.onglet) onglet = arg.onglet;
    const d = await api("factures");
    alarme.hidden = !d.etat; alarme.textContent = d.etat;
    onglets.nommer(1, d.onglet);
    resume.textContent = d.resume; resume.hidden = !d.lignes.length;
    corps.replaceChildren(d.lignes.length ? liste(d.lignes, montrerFacture, l => [[tr("Ouvrir le fichier"), () => montrerFacture(l)], null, [tr("Supprimer"), () => api("facture_supprimer", {id: l.id}), {danger: true}]])
      : vide("factures", tr("Aucune facture enregistrée"), tr("Glissez un PDF ou une photo dans le cadre au-dessus : l'appli lit le magasin, la date et les articles.")));
    tout.hidden = !d.attente.length;
    attente.replaceChildren(d.attente.length ? liste(d.attente, l => verifier(l.id), l => [[tr("Vérifier"), () => verifier(l.id)], null, [tr("Retirer de la file"), () => api("attente_retirer", {id: l.id}), {danger: true}]]) : vide("factures", tr("Rien à vérifier"), tr("Toutes les factures déposées sont traitées.")));
    montrer();
  };
}};

/* ── Ouvrir une vérification ─────────────────────────────────────────── */

/** Page entière dans la page Factures. Rend « fini », « ignore » ou null (retour). */
async function ouvrirVerification(v) {
  if (!v) return "ignore";
  if (pageActuelle?.nom !== "factures") await aller("factures");
  return poser((fermer, couche) => (v.genre === "decoupage" ? pageDecoupage : pageVerification)(v, fermer, couche), {genre: "entiere"});
}
const verifier = async id => ouvrirVerification(await api("verifier", {id}));
async function verifierTout() {
  const vus2 = new Set();
  for (;;) {
    const id = (await api("attente_liste")).find(x => !vus2.has(x));
    if (id == null) break;
    vus2.add(id);
    if (!await verifier(id)) break;
  }
}
quand("verifier", id => { if (!$("#appli").hidden) verifier(id); });
ACTIONS.corriger_creation = async id => ouvrirVerification(await api("corriger_creation", {id}));
ACTIONS.annuler_creation = id => api("annuler_creation", {id});
ACTIONS.annuler_reanalyse = id => api("annuler_reanalyse", {id});

/** Le fichier à droite, ou le texte qui y a été lu. */
function coteFacture(fichier, texte, nom) {
  const vue = h("div", {class: "cote", style: {flex: 1, "min-height": 0, display: "flex", "flex-direction": "column", gap: "10px"}}), lu = h("div", {class: "lu", hidden: true}, texte);
  vue.append(...visionneuse(fichier, fichier.n > 0 && btn(tr("Ouvrir le fichier"), () => voirFichier(fichier), "court", tr("Afficher la facture en grand, dans l'appli"))));
  return h("div", {class: "cote"}, h("div", {class: "centre"}, segments([["fichier", nom], ["texte", tr("Texte lu")]], "fichier", v => { vue.hidden = v !== "fichier"; vue.style.display = v === "fichier" ? "flex" : "none"; lu.hidden = v === "fichier"; })), vue, lu);
}
function pageEntiere(titre, corps, cote, {ignorer, texteIgnorer, valider, retour}) {
  return [h("header", {class: "drag"}, Object.assign(btn(tr("Retour"), retour, "court"), {}), h("h2", null, titre)), h("div", {class: "deux"}, h("div", {class: "corps"}, corps), cote),
    h("footer", null, h("p", {class: "aide"}, tr("Rien n'est enregistré avant de valider.")), h("span", {class: "fin"}), btn(texteIgnorer, ignorer), btn(tr("Valider et enregistrer"), valider, "go"))];
}
const fragment = l => { const f = document.createDocumentFragment(); f.append(...l); return f; };
/** Lignes choisies d'un tableau : clic, Ctrl + clic, Maj + clic. */
function selection(e, i, choisies, dessiner) {
  if (e.target.closest("button")) return;
  if (e.ctrlKey) choisies.has(i) ? choisies.delete(i) : choisies.add(i);
  else if (e.shiftKey && choisies.size) { const a = Math.min(...choisies), b = Math.max(...choisies, i); choisies.clear(); for (let n = Math.min(a, i); n <= b; n++) choisies.add(n); }
  else { choisies.clear(); choisies.add(i); }
  dessiner();
}
/** Montre l'erreur attendue sur place ; pose les questions du moteur, puis recommence. */
async function validerAvec(envoyer, titre, fermer) {
  let accord = 0;
  for (;;) {
    let r;
    try { r = await envoyer(accord); } catch (e) { if (e.genre !== "refus") throw e; return void informer(titre, e.message); }
    if (r.fini) return fermer("fini");
    if (!await confirmer(r.question.titre, r.question.texte, r.question.oui)) return;
    accord |= r.accord || 1;
  }
}

/* ── Vérification d'une facture ──────────────────────────────────────── */

function pageVerification({s, vue: d}, fermer, couche) {
  const c = {...d.champs, occasion: d.champs.occasion || 0}, choisies = new Set();
  let lignes = d.lignes, parLigne = true, repartir = false, nomUnique = d.nom_unique || "", n = 0;
  const doute = x => d.douteux.includes(x) ? "douteux" : "";
  const doublon = h("p", {class: "bandeau orange", hidden: true}), ecart = h("p", {class: "aide"}), corpsTable = h("tbody");
  const caseRepartir = h("div", {hidden: true}, interrupteurNomme(tr("Répartir l'écart sur les articles (frais de port, remise...)"), false, v => { repartir = v; }));
  let att;
  const recalculer = () => { clearTimeout(att); att = setTimeout(async () => {
    const moi = ++n, [e, t] = await Promise.all([api("verif_ecart", {s, lignes, total: c.total, par_ligne: parLigne}), api("verif_doublons", {s, numero_facture: c.numero_facture, total: c.total, date: c.date})]);
    if (moi !== n) return;
    ecart.textContent = e.texte; caseRepartir.hidden = !e.repartir; doublon.hidden = !t; doublon.textContent = t || "";
  }, 120); };
  const change = cle => v => { c[cle] = v; if (["total", "date", "numero_facture"].includes(cle)) recalculer(); };
  const t = (cle, nom, options = {}) => ligneChamp(nom, champ(c[cle], change(cle), {nom, ...options}));
  const marque = (e, x) => { if (doute(x)) e.classList.add("douteux"); return e; };

  const boutons = {};
  const dessinerLignes = () => {
    const marquer = () => { [...corpsTable.children].forEach((e, i) => e.classList.toggle("on", choisies.has(i))); boutons.retirer.disabled = !choisies.size; boutons.fusionner.disabled = choisies.size < 2; boutons.separer.disabled = choisies.size !== 1; };
    corpsTable.replaceChildren(...lignes.map((l, i) => { const m = cle => v => { l[cle] = v; if (cle !== "nom") recalculer(); };
      return h("tr", {onclick: e => selection(e, i, choisies, marquer)}, h("td", null, champ(l.nom, m("nom"), {nom: tr("Article"), title: l.nom})), h("td", null, champ(l.quantite, m("quantite"), {nom: tr("Qté"), genre: "d", maxlength: 6})),
        h("td", null, Object.assign(montant(l.prix, m("prix"), {nom: tr("Prix TTC")}), {className: "txt d"})), h("td", null, choix(d.choix.categories, l.categorie_id, v => { l.categorie_id = v; }, tr("Catégorie")))); }));
    marquer();
  };
  const liste2 = () => [...choisies].sort((a, b) => a - b), refaire = () => { choisies.clear(); dessinerLignes(); recalculer(); };
  boutons.ajouter = btn(tr("Ajouter"), () => { lignes.push({nom: "", quantite: "1", prix: "", categorie_id: null}); refaire(); $("input", corpsTable.lastChild).focus(); }, "court", tr("Ajouter une ligne d'article"));
  boutons.retirer = btn(tr("Retirer"), () => { lignes = lignes.filter((_, i) => !choisies.has(i)); refaire(); }, "court", tr("Retirer les lignes choisies"));
  boutons.fusionner = btn(tr("Fusionner"), async () => { const l = liste2(), x = await api("verif_fusionner", {lignes: l.map(i => lignes[i])}); lignes = lignes.map((y, i) => i === l[0] ? x : y).filter((_, i) => !l.slice(1).includes(i)); refaire(); }, "court", tr("Lignes choisies (Ctrl + clic) réunies en une seule"));
  boutons.separer = btn(tr("Séparer"), async () => { const [i] = liste2(); lignes.splice(i, 1, ...await api("verif_separer", {lignes: [lignes[i]]})); refaire(); }, "court", tr("Une ligne de quantité 3 devient 3 objets"));

  const unique = champ(nomUnique, v => { nomUnique = v; }, {nom: tr("Un seul achat pour toute la facture, nommé :"), indication: d.indication_nom});
  unique.hidden = true;
  const commeAchat = choix([[true, tr("Un achat par ligne")], [false, tr("Un seul achat pour toute la facture, nommé :")]], true, v => { parLigne = v; unique.hidden = v; recalculer(); }, tr("Articles"));
  const ignorer = async () => { await api("verif_fermer", {s, ignorer: true}); fermer("ignore"); }, retour = async () => { await api("verif_fermer", {s, ignorer: false}); fermer(null); };
  couche.retour = retour;
  const valider = () => validerAvec(accord => api("verif_valider", {s, champs: c, lignes, par_ligne: parLigne, repartir: repartir && !caseRepartir.hidden, nom_unique: nomUnique, accord: !!accord}), d.titre, fermer);
  dessinerLignes();
  recalculer();
  return fragment(pageEntiere(d.titre, [d.bandeaux.map(([x, g]) => h("p", {class: `bandeau ${g}`}, x)), doublon,
    groupe(tr("Facture"), ligneChamp(tr("Magasin"), marque(saisie(d.choix.magasins, c.magasin, change("magasin"), tr("Magasin")), "magasin")), ligneChamp(tr("Date"), marque(date(c.date, change("date"), tr("Date")), "date")),
      ligneChamp(tr("Total TTC"), marque(montant(c.total, change("total"), {nom: tr("Total TTC")}), "total")), ligneChamp(tr("Dont TVA"), montant(c.tva, change("tva"), {nom: tr("Dont TVA"), indication: tr("facultatif")})),
      t("numero_facture", tr("N° de facture")), t("numero_commande", tr("N° de commande")), ligneChamp(tr("Moyen de paiement"), saisie(d.choix.paiements.map(p => Array.isArray(p) ? p[1] : p), c.paiement, change("paiement"), tr("Moyen de paiement"))),
      ligneChamp(tr("Neuf ou occasion"), choix([[0, tr("Neuf")], [1, tr("Occasion")]], c.occasion, change("occasion"), tr("Neuf ou occasion"))), ligne(tr("Achat en ligne ou à distance"), interrupteur(c.en_ligne, change("en_ligne"), tr("Achat en ligne ou à distance")), {genre: "longue"}),
      t("suivi", tr("N° de suivi"), {indication: tr("aucun numéro de suivi trouvé")}), ligne(tr("Suivre ce colis"), interrupteur(c.suivre, change("suivre"), tr("Suivre ce colis")), {genre: "longue"})),
    sectionTitre(tr("Articles"), h("div", {class: "pile"}, h("div", {class: `carte ${doute("articles") ? "txt-doute" : ""}`}, h("table", {class: "saisies"}, h("colgroup", null, h("col"), h("col", {style: {width: "58px"}}), h("col", {style: {width: "98px"}}), h("col", {style: {width: "150px"}})),
      h("thead", null, h("tr", null, h("th", null, tr("Article")), h("th", {class: "d"}, tr("Qté")), h("th", {class: "d"}, tr("Prix TTC")), h("th", null, tr("Catégorie")))), corpsTable)),
      h("div", {class: "barre"}, boutons.ajouter, boutons.retirer, boutons.fusionner, boutons.separer), ecart, caseRepartir, h("div", {class: "barre"}, commeAchat, unique))),
    repli(tr("Coordonnées du magasin"), groupe("", t("adresse", tr("Adresse")), t("telephone", tr("Téléphone")), t("email", tr("E-mail")), t("site", tr("Site"))))].flat(),
    coteFacture(d.fichier, d.texte, tr("Facture")), {ignorer, texteIgnorer: tr("Ignorer cette facture"), valider, retour}));
}

/* ── Découpage : plusieurs articles ou plusieurs factures ────────────── */

function pageDecoupage({s, fixe: f, vue: d}, fermer, couche) {
  const c = {...f.commun, occasion: f.commun.occasion || 0}, choisies = new Set(), documents = h("div", {class: "carte"}), titreDocuments = h("h3"), corpsTable = h("tbody");
  let magasinTouche = false, enCours = Promise.resolve();
  const magasin = saisie(f.choix.magasins, c.magasin, v => { c.magasin = v; magasinTouche = true; }, tr("Magasin"));
  const modifier = (quoi, p) => { enCours = enCours.then(async () => { try { d = await api("decoupage_modifier", {s, quoi, ...p}); } catch (e) { if (e.genre !== "refus") throw e; informer(f.titre, e.message); } dessiner(); }); return enCours; };
  const actes = {};
  function dessiner() {
    const actif = document.activeElement?.dataset?.case;
    titreDocuments.textContent = d.titre_documents;
    if (d.vendeur && !magasinTouche) { c.magasin = d.vendeur; magasin.mettre(d.vendeur); }
    const somme = (x, i, cle, nom) => h("label", null, nom, h("input", {class: "txt d", value: x[cle], "data-case": `m${i}${cle}`, "aria-label": nom, onchange: e => modifier("montant", {d: i, champ: cle, valeur: e.target.value})}));
    documents.replaceChildren(...d.documents.map((x, i) => h("div", {class: "doc-t"}, h("div", {class: "inter"}, h("span", null, x.libelle), d.documents.length > 1 && interrupteur(x.coche, oui => modifier("coche", {d: i, oui}), x.libelle)),
      h("div", {class: "montants"}, somme(x, i, "port", tr("Port")), somme(x, i, "remise", x.nom_remise), somme(x, i, "total", tr("Total"))), h("p", {class: `aide ${x.verdict[1]}`}, x.verdict[0]),
      x.livraison && h("div", {class: "montants"}, tr("Date de livraison"), dateCase(x.livraison.valeur, v => modifier("livraison", {d: i, valeur: v}), tr("Date de livraison")), h("span", {class: `aide ${x.livraison.note[1]}`}, x.livraison.note[0])))));
    const marquer = () => { [...corpsTable.children].forEach((e, i) => e.classList.toggle("on", choisies.has(i))); actes.retirer.disabled = actes.separer.disabled = !choisies.size; actes.fusionner.disabled = choisies.size < 2; };
    corpsTable.replaceChildren(...d.lignes.map((l, i) => {
      const cellule = (cle, options = {}) => h("input", {class: `txt ${options.genre || ""}`, value: l[cle], "data-case": `${i}${cle}`, "aria-label": options.nom, title: options.aide, placeholder: options.indication, onchange: e => modifier("case", {d: l.d, a: l.a, champ: cle, valeur: e.target.value})});
      const categories = l.categorie_id == null && l.suggeree ? [[null, l.suggeree], ...f.choix.categories.slice(1)] : f.choix.categories, cat = choix(categories, l.categorie_id, v => modifier("case", {d: l.d, a: l.a, champ: "categorie", valeur: v}), tr("Catégorie"));
      if (l.suggeree) cat.firstChild.classList.add("orange");
      return h("tr", {onclick: e => selection(e, i, choisies, marquer)}, h("td", {class: "doc", title: l.aide}, l.document), h("td", null, cellule("nom", {nom: tr("Article"), genre: l.illisible ? "douteux" : "", aide: l.illisible ? tr("Nom illisible sur la capture : double-cliquez pour le saisir") : l.nom})),
        h("td", null, cellule("quantite", {nom: tr("Qté"), genre: "d"})), h("td", null, cellule("unitaire", {nom: tr("Prix unitaire"), genre: "d"})), h("td", null, cellule("prix", {nom: tr("Prix avant remise"), genre: "d"})),
        h("td", {class: "d calcule", title: tr("Prix réellement payé pour cet article : remise (ou rabais) et port répartis au prorata des prix. C'est ce prix qui sera enregistré.")}, l.paye), h("td", null, cellule("achat", {nom: tr("Date d'achat"), indication: "—"})), h("td", null, cellule("reception", {nom: tr("Réception"), indication: "—"})), h("td", null, cat));
    }));
    marquer();
    if (actif) document.querySelector(`[data-case="${CSS.escape(actif)}"]`)?.focus();
  }
  const dateCase = (v, changer, nom) => { let t; return date(v, x => { clearTimeout(t); if (!x || lireDate(x)) t = setTimeout(() => changer(x), 300); }, nom); };
  const agir = quoi => async () => { const l = [...choisies].sort((a, b) => a - b).map(i => [d.lignes[i].d, d.lignes[i].a]); choisies.clear(); await modifier(quoi, {lignes: l}); };
  actes.fusionner = btn(tr("Fusionner"), agir("fusionner"), "court", tr("Réunir les lignes choisies (Ctrl + clic) : deux lignes pour un même objet, ou une désignation coupée en deux"));
  actes.separer = btn(tr("Séparer"), agir("separer"), "court", tr("Une ligne de quantité 3 devient 3 objets"));
  actes.ajouter = btn(tr("Ajouter"), agir("ajouter"), "court", tr("Ajouter une ligne d'article"));
  actes.retirer = btn(tr("Retirer"), agir("retirer"), "court", tr("Retirer les lignes choisies"));
  const change = cle => v => { c[cle] = v; };
  couche.decoupage = s;
  couche.redessiner = async () => { await enCours; d = await api("decoupage", {s}); dessiner(); };
  const ignorer = async () => { await api("verif_fermer", {s, ignorer: true}); fermer("ignore"); }, retour = async () => { await api("verif_fermer", {s, ignorer: false}); fermer(null); };
  couche.retour = retour;
  const valider = async () => { document.activeElement?.blur(); await enCours; await validerAvec(accords => api("decoupage_valider", {s, commun: c, accords}), f.titre, fermer); };
  dessiner();
  api("decoupage_relire", {s});
  const largeurs = [104, 210, 50, 92, 104, 92, 98, 98, 160], titres = [tr("Document"), tr("Article"), tr("Qté"), tr("Prix unitaire"), tr("Prix avant remise"), tr("Prix payé"), tr("Date d'achat"), tr("Réception"), tr("Catégorie")];
  return fragment(pageEntiere(f.titre, [f.bandeau && h("p", {class: `bandeau ${f.bandeau[1]}`}, f.bandeau[0]), h("section", {class: "groupe"}, h("header", null, titreDocuments), documents),
    sectionTitre(tr("Articles détectés"), h("div", {class: "pile"}, h("div", {class: "carte roule"}, h("table", {class: "saisies", style: {"min-width": "1008px"}}, h("colgroup", null, largeurs.map(x => h("col", {style: {width: `${x}px`}}))), h("thead", null, h("tr", null, titres.map((x, i) => h("th", {class: i > 1 && i < 6 ? "d" : ""}, x)))), corpsTable)),
      h("div", {class: "barre"}, actes.fusionner, actes.separer, actes.ajouter, actes.retirer), h("p", {class: "aide note"}, tr("Double-clic sur une case pour la modifier ; Ctrl + clic pour choisir plusieurs lignes. Le port et la remise sont répartis sur les articles au prorata de leur prix (la commande garde aussi leur montant).")))),
    groupe(tr("Commun à tout le fichier"), ligneChamp(tr("Magasin"), magasin), ligneChamp(tr("Moyen de paiement"), saisie(f.choix.paiements.map(p => Array.isArray(p) ? p[1] : p), c.paiement, change("paiement"), tr("Moyen de paiement"))),
      ligneChamp(tr("Neuf ou occasion"), choix([[0, tr("Neuf")], [1, tr("Occasion")]], c.occasion, change("occasion"), tr("Neuf ou occasion"))), ligne(tr("Achat en ligne ou à distance"), interrupteur(c.en_ligne, change("en_ligne"), tr("Achat en ligne ou à distance")), {aide: tr("Ouvre le droit de retour de 14 jours, compté depuis la réception de chaque article"), genre: "longue"}),
      ligneChamp(tr("N° de suivi"), champ(c.suivi, change("suivi"), {nom: tr("N° de suivi"), indication: tr("aucun numéro de suivi trouvé")})), ligne(tr("Suivre ce colis"), interrupteur(c.suivre, change("suivre"), tr("Suivre ce colis")), {genre: "longue"}))].filter(Boolean),
    coteFacture(f.fichier, f.texte, tr("Fichier")), {ignorer, texteIgnorer: tr("Ignorer ce fichier"), valider, retour}));
}
quand("decoupage", s => PAGES.factures.element?.couches.find(c => c.decoupage === s)?.redessiner());

/* ── Résumé après un lot ─────────────────────────────────────────────── */

const majuscule = t => t.charAt(0).toUpperCase() + t.slice(1), donnee = t => L.donnees[t] ?? t;
quand("resume_factures", r => {
  if ($("#appli").hidden) return;
  const attente = r.resultats.filter(x => x.attente_id).length;
  feuille("w760", fermer => {
    let choisi = null;
    const voir = btn(tr("Voir l'achat"), async () => { const [id] = choisi.creation.achat_ids; fermer(); ouvrirFiche(id); }), annuler = btn(tr("Annuler cette création"), async () => {
      if (await api("annuler_creation", {id: choisi.creation.id})) { choisi.creation = null; choisi.cases[1].textContent = majuscule(donnee("annulé")); choisi.cases[2].textContent += tr(" (annulé)"); choisir(choisi); } });
    const choisir = x => { choisi = x; for (const y of r.resultats) y.ligne.classList.toggle("on", y === x); voir.disabled = !x?.creation?.achat_ids.length; annuler.disabled = !x?.creation; };
    const lignes = r.resultats.map(x => { x.cases = [x.fichier, majuscule(donnee(x.statut)), x.resume].map((t, i) => h("td", {style: {"text-align": "start"}, class: i === 1 ? ({"créé": "ok", "à vérifier": "orange", "erreur": "rouge"}[x.statut] || "") : "pre"}, t)); x.ligne = h("tr", {onclick: () => choisir(x)}, x.cases); return x.ligne; });
    choisir(r.resultats.find(x => x.creation) || null);
    return {titre: tr("Factures traitées"), corps: [h("p", {class: "gris"}, r.titre), h("div", {class: "carte"}, h("table", {class: "table saisies"}, h("colgroup", null, h("col", {style: {width: "220px"}}), h("col", {style: {width: "120px"}}), h("col")), h("thead", null, h("tr", null, [tr("Fichier"), tr("Résultat"), tr("Détail")].map(t => h("th", {style: {"text-align": "start"}}, t)))), h("tbody", null, lignes)))],
      pied: [voir, annuler, h("span", {class: "fin"}), btn(tr("Fermer"), () => fermer(), attente ? "" : "go"), attente > 0 && btn(tr("Tout vérifier ({0})", attente), () => { fermer(); verifierTout(); }, "go")]};
  });
});
