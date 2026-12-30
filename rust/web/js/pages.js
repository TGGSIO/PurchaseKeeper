"use strict";
// Accueil, Achats, Garanties, Dépenses.

const PAGES = {};       // nom → {titre, icone, construire(col) → rafraichir(arg)}

const ajouterFacture = () => choisirFichiers(tr("Ajouter des factures"), FACTURES, factureDeposee);
const menuAjouter = () => [[tr("Ajouter un achat"), () => ouvrirFiche()], [tr("Ajouter une facture"), ajouterFacture]];
/** Titre de page, avec à droite les boutons de la page, la loupe et « + ». */
function entete(titre, boutons, {loupe = true} = {}) {
  const plus = btnIcone("plus", tr("Ajouter"), e => ouvrirMenu(plus, menuAjouter(), {clavier: !e.detail}));
  return h("div", {class: "entete"}, h("div", null, h("h1", null, titre)), boutons, loupe && btnIcone("loupe", tr("Rechercher un achat"), () => aller("achats", {chercher: true})), plus);
}
const titreGroupe = (titre, texteLien, f) => h("header", null, h("h3", null, titre), texteLien && lien(texteLien, f));
const bloc = (titre, contenu) => h("section", {class: "groupe"}, titre, contenu);

/* ── Accueil ─────────────────────────────────────────────────────────── */

PAGES.accueil = {titre: () => tr("Accueil"), icone: "accueil", construire(col) {
  const resume = h("p"), corps = h("div", {class: "pile", style: {gap: "22px"}});
  const cherche = recherche(tr("Rechercher un achat, un magasin, un numéro de série"), v => { if (v) { cherche.mettre(""); aller("achats", {texte: v}); } }, "grand");
  col.append(h("div", {class: "entete"}, h("div", null, h("h1", null, tr("Accueil")), resume), btn(tr("Ajouter un achat"), () => ouvrirFiche(), "", tr("Saisir un achat à la main")),
    btn(tr("Ajouter une facture"), ajouterFacture, "go", tr("Choisir un PDF ou une photo de facture : l'appli la lit et crée l'achat. Vous pouvez aussi la glisser n'importe où dans la fenêtre."))), cherche, corps);
  return async () => {
    const d = await api("accueil");
    resume.textContent = d.resume;
    cherche.hidden = !d.derniers.length;
    if (!d.derniers.length && !d.attente) return corps.replaceChildren(vide("achats", tr("Aucun achat pour l'instant"), tr("Ajoutez une facture ou un achat avec les boutons du haut, ou glissez une facture n'importe où dans la fenêtre.")));
    const ouvrir = l => ouvrirFiche(l.id);
    corps.replaceChildren(...[
      d.attente && h("section", {class: "groupe"}, titreGroupe(d.attente.titre, tr("Vérifier maintenant"), verifierTout), liste(d.attente.lignes, l => verifier(l.id)),
        h("p", {class: "aide note", style: {"margin-top": "8px"}}, tr("L'appli n'était pas sûre de sa lecture : rien n'a été enregistré pour ces factures."))),
      bloc(titreGroupe(tr("Garanties qui se terminent bientôt"), tr("Toutes les garanties"), () => aller("garanties")), h("div", {class: "pile"}, d.garanties.length > 0 && liste(d.garanties, ouvrir), d.autres && h("p", {class: "aide note"}, d.autres))),
      d.derniers.length > 0 && bloc(titreGroupe(tr("Derniers achats"), tr("Tous les achats"), () => aller("achats")), liste(d.derniers, ouvrir)),
      d.derniers.length > 0 && bloc(titreGroupe(d.titre_graphique, tr("Toutes les dépenses"), () => aller("depenses")), h("div", {class: "carte"}, graphique(d.graphique, 214, "accueil"))),
    ].filter(Boolean));
  };
}};

/* ── Achats ──────────────────────────────────────────────────────────── */

const menuAchat = l => [[tr("Ouvrir la fiche"), () => ouvrirFiche(l.id)], [tr("Si ça tombe en panne"), () => ouvrirPanne(l.id)], [tr("Dupliquer"), () => dupliquer(l.id)], null, [tr("Supprimer"), () => api("fiche_supprimer", {id: l.id}), {danger: true}]];
async function dupliquer(id) { ouvrirFiche(await api("fiche_dupliquer", {id})); }

PAGES.achats = {titre: () => tr("Achats"), icone: "achats", construire(col) {
  let f = {recherche: "", categorie_id: null, magasin_id: null, annee: null}, tri = "", vue = "", moi = 0, attente;
  const cherche = recherche(tr("Rechercher : nom, marque, modèle, numéro de série, magasin, notes…"), v => { f.recherche = v; clearTimeout(attente); attente = setTimeout(charger, 90); }, "grand");
  const filtre = (cle, nom) => choix([[null, nom]], null, v => { f[cle] = v; charger(); }, nom);
  const filtres = {categories: filtre("categorie_id", tr("Toutes les catégories")), magasins: filtre("magasin_id", tr("Tous les magasins")), annees: filtre("annee", tr("Toutes les années"))};
  const effacer = lien(tr("Effacer les filtres"), () => { f = {recherche: "", categorie_id: null, magasin_id: null, annee: null}; cherche.mettre(""); Object.values(filtres).forEach(c => c.mettre(null)); charger(); });
  const resume = h("p", {class: "gris retrait"}), corps = h("div");
  const ordre = choix([["", tr("Plus récents")], ["nom", tr("Nom")], ["categorie", tr("Catégorie")], ["magasin", tr("Magasin")], ["date", tr("Date d'achat")], ["prix", tr("Prix TTC")], ["garantie", tr("Garantie")]], "", v => { tri = v; charger(); }, tr("Ordre de la liste"));
  const bascule = segments([["liste", tr("Liste")], ["etiquettes", tr("Étiquettes")]], "liste", v => { vue = v; api("achats_vue", {vue: v}); charger(); });
  const assurance = btn(tr("Dossier d'assurance"), () => ouvrirAssurance(), "", tr("Un PDF de vos objets, avec photos et factures"));
  const ligneFiltres = h("div", {class: "barre"}, Object.values(filtres), effacer), ligneResume = h("div", {class: "barre"}, resume, h("span", {class: "gris fin"}, tr("Trier par")), ordre, bascule);
  col.append(entete(tr("Achats"), assurance, {loupe: false}), cherche, ligneFiltres, ligneResume, corps);
  const etiquette = a => {
    const points = btnIcone("points", a.nom, e => { e.stopPropagation(); ouvrirMenu(points, menuAchat(a), {clavier: !e.detail}); }, "petit");
    const e = h("div", {class: "carte eti", tabindex: "0", onclick: () => ouvrirFiche(a.id), onkeydown: k => { if (k.key === "Enter" && k.target === e) ouvrirFiche(a.id); }, oncontextmenu: c => { c.preventDefault(); ouvrirMenu(points, menuAchat(a)); }},
      h("div", {class: "t"}, h("div", {class: "pic"}, icone(a.icone)), h("span", null, a.categorie)), h("b", {dir: "auto", title: a.nom}, a.nom), h("strong", {class: "num"}, a.prix), h("small", null, a.origine),
      jauge(a.part ?? 0, a.niveau), h("small", {class: a.niveau === "orange" ? "orange" : ""}, a.garantie), points);
    return e;
  };
  async function charger(arg) {
    const n = ++moi;
    if (arg?.texte != null) { f.recherche = arg.texte; cherche.mettre(arg.texte); }
    if (arg?.texte != null || arg?.chercher) { cherche.champ.focus(); cherche.champ.setSelectionRange(99, 99); }
    const d = await api("achats", {filtres: f, tri, vue});
    if (n !== moi) return;
    vue = d.vue;
    bascule.mettre(vue);
    for (const k in filtres) { filtres[k].options = d[k]; filtres[k].mettre(filtres[k].choisi); }
    [cherche, ligneFiltres, ligneResume, assurance].forEach(e => { e.hidden = d.aucun; });
    effacer.hidden = !(f.recherche || f.categorie_id || f.magasin_id || f.annee);
    resume.textContent = d.resume;
    corps.replaceChildren(d.aucun ? vide("achats", tr("Aucun achat pour l'instant"), tr("Ajoutez un achat ou une facture avec le « + » en haut.")) : !d.lignes.length ? vide("recherche", tr("Aucun résultat"), tr("Aucun achat ne correspond à la recherche."))
      : vue === "etiquettes" ? h("div", {class: "voisin"}, d.lignes.map(etiquette)) : liste(d.lignes, l => ouvrirFiche(l.id), menuAchat));
  }
  return charger;
}};

/* ── Garanties et SAV ────────────────────────────────────────────────── */

PAGES.garanties = {titre: () => tr("Garanties"), icone: "garanties", construire(col) {
  let filtre = "en_cours", termines = false, onglet = "garanties";
  const resume = h("p", {class: "gris retrait"}), corps = h("div"), corpsSav = h("div");
  const onglets = segments([["garanties", tr("Garanties")], ["sav", tr("Dossiers SAV")]], onglet, v => { onglet = v; charger(); });
  const pageGaranties = h("div", {class: "pile large"}, h("div", {class: "barre"}, resume, h("span", {class: "fin"}), choix([["en_cours", tr("Garanties en cours")], ["bientot", tr("Se terminent dans moins de 3 mois")], ["expirees", tr("Garanties terminées")], ["toutes", tr("Toutes")]], filtre, v => { filtre = v; charger(); }, tr("Garanties"))), corps,
    h("p", {class: "aide note"}, tr("Garantie légale de conformité : 2 ans à partir de la réception pour du neuf, 1 an pour de l'occasion. Rappels indicatifs, pas des conseils juridiques.")));
  const pageSav = h("div", {class: "pile large"}, h("div", {class: "barre"}, h("div", {class: "inter"}, interrupteur(false, v => { termines = v; charger(); }, tr("Afficher aussi les dossiers terminés")), tr("Afficher aussi les dossiers terminés")), h("span", {class: "fin"}), btn(tr("Nouveau dossier"), () => ouvrirSav({}), "go")), corpsSav);
  col.append(entete(tr("Garanties")), h("div", null, onglets), pageGaranties, pageSav);
  async function charger() {
    pageGaranties.hidden = onglet !== "garanties";
    pageSav.hidden = onglet !== "sav";
    const [d, s] = await Promise.all([api("garanties", {filtre}), onglet === "sav" ? api("sav", {termines}) : null]);
    onglets.nommer(1, d.onglet_sav);
    resume.textContent = d.resume;
    corps.replaceChildren(d.lignes.length ? liste(d.lignes, l => ouvrirFiche(l.id), l => [[tr("Ouvrir la fiche"), () => ouvrirFiche(l.id)], [tr("Si ça tombe en panne"), () => ouvrirPanne(l.id)], [tr("Ouvrir un dossier SAV"), () => ouvrirSav({achat: l.id})]]) : vide("garanties", ...d.vide));
    if (s) corpsSav.replaceChildren(s.lignes.length ? liste(s.lignes, l => ouvrirSav({id: l.id}), l => [[tr("Ouvrir"), () => ouvrirSav({id: l.id})], null, [tr("Supprimer"), () => api("sav_supprimer", {id: l.id}), {danger: true}]]) : vide("garanties", ...s.vide));
  }
  return charger;
}};

/* ── Dépenses ────────────────────────────────────────────────────────── */

PAGES.depenses = {titre: () => tr("Dépenses"), icone: "depenses", construire(col) {
  let annee = null, detailOuvert = false;
  const exporter = btn([tr("Exporter"), icone("choix")], e => ouvrirMenu(exporter, [[tr("Exporter en CSV"), () => ouvrirExport("csv", annee)], [tr("Exporter en Excel"), () => ouvrirExport("xlsx", annee)]], {clavier: !e.detail}), "deroule");
  const corps = h("div", {class: "pile", style: {gap: "22px"}});
  col.append(entete(tr("Dépenses"), exporter), corps);
  return async () => {
    const d = await api("depenses", {annee});
    annee = d.annee;
    exporter.hidden = d.vide;
    if (d.vide) return corps.replaceChildren(vide("depenses", tr("Aucune dépense pour l'instant"), tr("Les totaux apparaissent ici dès le premier achat.")));
    const annees = choix(d.annees, d.annee, v => { annee = v; PAGES.depenses.rafraichir(); }, tr("Année"));
    const detail = repli(tr("Détail de l'année"), h("div", {class: "carte"}, tableau([tr("Mois"), tr("Dépenses"), tr("Année d'avant")], d.mois, true)), detailOuvert);
    $("button", detail).addEventListener("click", () => { detailOuvert = !detailOuvert; });
    corps.replaceChildren(h("div", {class: "barre"}, h("div", null, h("h2", {style: {"font-size": "24px"}}, d.resume), d.comparaison && h("p", {class: "gris"}, d.comparaison)), h("span", {class: "fin"}), annees),
      groupe(tr("Mois par mois"), graphique(d.graphique, 230, "depenses")), groupe(tr("Par catégorie"), repartition(d.categories)), detail,
      bloc(titreGroupe(tr("Toutes les années")), h("div", {class: "carte"}, tableau([tr("Année"), tr("Dépenses"), tr("Achats"), tr("Moyenne par mois")], d.toutes))));
  };
}};
function ouvrirExport(format, annee) {
  let chiffrer = false;
  return feuille("w560", fermer => {
    const erreur = h("p", {class: "rouge", hidden: true}), nouveau = nouveauMdp(tr("Mot de passe de l'export (10 caractères au moins)"));
    const explication = h("p", {class: "aide"}, format === "xlsx" ? tr("Le classeur sera protégé par Excel lui-même : Excel demandera ce mot de passe à l'ouverture.")
      : tr("Le CSV sera rangé dans un fichier ZIP protégé (chiffrement AES-256) : il s'ouvre avec 7-Zip, WinRAR ou l'Explorateur de Windows 11 récent, qui demandent le mot de passe."));
    nouveau.hidden = true;
    const valider = async () => {
      try {
        const a = await api("exporter", {format, annee, ...(chiffrer ? {chiffrer: true, ...nouveau.valeurs()} : {})});
        if (a) { fermer(); montrerAvis(a); }
      } catch (e) { if (e.genre !== "refus") throw e; erreur.hidden = false; erreur.textContent = e.message; }
    };
    return {titre: tr("Exporter les dépenses"), corps: [h("p", {class: "bandeau orange"}, tr("Le fichier exporté n'est PAS protégé par le mot de passe de l'appli : quiconque y a accès peut lire vos achats, prix et magasins. Gardez-le pour vous, ou chiffrez-le ci-dessous.")),
      interrupteurNomme(tr("Chiffrer l'export avec un mot de passe"), false, v => { chiffrer = v; nouveau.hidden = !v; }), nouveau, explication, erreur],
      pied: [h("span", {class: "fin"}), btn(tr("Annuler"), () => fermer()), btn(tr("Choisir l'emplacement…"), valider, "go")]};
  });
}
