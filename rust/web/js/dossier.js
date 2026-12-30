"use strict";
// Mise en page des dossiers PDF (assurance, panne). Positions en points, comme sur une feuille A4 de 595 × 842.

const LARGEUR = 595, HAUTEUR = 842, MARGE = 48, UTILE = LARGEUR - 2 * MARGE, BAS = HAUTEUR - 54, HAUT_FACTURE = 74, GRIS = "#5f5f65", TRAIT = "#d9d9de", BLEU = "#0066cc";
const api = async (nom, p = {}) => { const r = await (await fetch("/api", {method: "POST", body: JSON.stringify([nom, p])})).json(); if ("erreur" in r) throw new Error(r.erreur); return r.v; };
let L, page, numero, total, y, titreBas, places;
const tr = (k, ...v) => (L.textes[k] ?? k).replace(/\{(\d)\}/g, (_, n) => v[n]);

function poser(e, x, haut, l, h) {
  Object.assign(e.style, {top: `${haut}pt`, width: `${l}pt`, [L.envers ? "right" : "left"]: `${x}pt`}, h == null ? {} : {height: `${h}pt`});
  page.append(e);
  return e;
}
/** Écrit à partir du haut `haut`, en allant à la ligne si besoin. Renvoie le bas du texte. */
function texte(t, x, haut, l, {taille = 10, poids = 400, couleur, droite = false, une = false} = {}) {
  const e = document.createElement("div");
  e.className = une ? "t une" : "t";
  e.dir = "auto";
  e.textContent = t;
  Object.assign(e.style, {fontSize: `${taille}pt`, fontWeight: poids, textAlign: droite !== L.envers ? "right" : "left"}, couleur ? {color: couleur} : {});
  poser(e, x, haut, l);
  return haut + e.getBoundingClientRect().height * .75;
}
const largeur = (t, options) => { const e = document.createElement("span"); e.className = "t"; e.textContent = t; Object.assign(e.style, {fontSize: `${options.taille}pt`, fontWeight: options.poids, whiteSpace: "nowrap"}); page.append(e); const l = e.getBoundingClientRect().width * .75; e.remove(); return l; };
function trait(haut, couleur = TRAIT, epaisseur = .6) { poser(document.createElement("div"), MARGE, haut, UTILE, epaisseur).style.background = couleur; }
function photo(im, x, haut, l, h) { poser(im.cloneNode(), x, haut, l, h); }

function neuve(titre) {
  page = document.createElement("div");
  page.className = "p";
  document.body.append(page);
  numero++;
  texte(titreBas, MARGE, HAUTEUR - 34, 380, {taille: 7.5, couleur: GRIS, une: true});
  texte(tr("Page {0} sur {1}", numero, total), LARGEUR - MARGE - 110, HAUTEUR - 34, 110, {taille: 7.5, couleur: GRIS, droite: true});
  y = titre ? texte(titre, MARGE, MARGE, UTILE, {taille: 16, poids: 700}) + 20 : MARGE;
}
/** Texte libre : il passe sur la page suivante s'il le faut. */
function paragraphe(t, options = {}) {
  for (const bout of t.split("\n")) {
    if (!bout.trim()) { y += texte("x", MARGE, -100, UTILE, {taille: 10.5, ...options}) + 100; page.lastChild.remove(); continue; }
    const bas = texte(bout, MARGE, y, UTILE, {taille: 10.5, ...options});
    if (bas <= BAS) { y = bas; continue; }
    // Trop long pour cette page : mot par mot, tant que ça tient.
    page.lastChild.remove();
    const mots = bout.split(/(?<= )/);
    let n = mots.length;
    while (n && texte(mots.slice(0, n).join(""), MARGE, y, UTILE, {taille: 10.5, ...options}) > BAS) { page.lastChild.remove(); n--; }
    neuve();
    if (n < mots.length) paragraphe(mots.slice(n).join(""), options);
  }
}
const pages = (o, debuts) => [...new Set(o.factures.map(i => debuts[i] || 0))].sort((a, b) => a - b).map(n => tr("page {0}", n)).join(", ");

/** Une page par page de facture ; le moteur y recopie ensuite l'original. Renvoie la page où commence chacune. */
function factures(pieces) {
  return pieces.map((f, i) => {
    const debut = numero + 1, combien = Math.max(1, f.pages?.length || 0);
    for (let n = 0; n < combien; n++) {
      neuve();
      texte(tr("Facture : {0}", f.objets.join(", ")), MARGE, 34, UTILE, {taille: 12, poids: 600, une: true});
      texte([f.detail, combien > 1 && tr("Page {0} sur {1}", n + 1, combien)].filter(Boolean).join(", "), MARGE, 52, UTILE, {taille: 9, couleur: GRIS, une: true});
      if (!f.pages?.length) { texte(tr("Ce fichier n'a pas pu être lu."), MARGE, HAUT_FACTURE + 10, UTILE, {taille: 10.5}); continue; }
      const [l, h] = f.pages[n], k = Math.min(UTILE / Math.max(1, l), (BAS + 6 - HAUT_FACTURE) / Math.max(1, h)), x = (LARGEUR - l * k) / 2;
      poser(document.createElement("div"), x, HAUT_FACTURE, l * k, h * k).style.border = `.6pt solid ${TRAIT}`;
      places.push([numero - 1, i, n, x, HAUT_FACTURE, l * k, h * k]);
    }
    return debut;
  });
}

/* ── Assurance ───────────────────────────────────────────────────────── */

function resume(d, images) {
  const o = d.objets, somme = l => l.reduce((t, x) => t + (x.prix || 0), 0);
  let haut = texte(d.titre, MARGE, 64, UTILE, {taille: 26, poids: 700});
  haut = texte(tr("Établi le {0}", d.date), MARGE, haut + 4, UTILE, {taille: 11, couleur: GRIS});
  if (d.identite) haut = texte(d.identite, MARGE, haut + 2, UTILE, {taille: 11, couleur: GRIS});
  haut += 30;
  texte(d.total, MARGE, haut, 250, {taille: 28, poids: 700, une: true});
  [[o.length, tr("objets")], [o.filter(x => images[x.photo]).length, tr("avec photo")], [o.filter(x => x.factures.length || x.mention).length, tr("avec facture")]].forEach(([n, mot], i) => {
    texte(String(n), 306 + i * 82, haut + 10, 80, {taille: 18, poids: 600});
    texte(mot, 306 + i * 82, haut + 40, 80, {couleur: GRIS});
  });
  y = texte(tr("Total des prix payés, TTC"), MARGE, haut + 40, 250, {couleur: GRIS}) + 32;
  const ligne = (nom, nombre, prix, options = {taille: 10.5}) => { const bas = texte(nom, MARGE, y, 280, options); texte(nombre, 340, y, 70, {...options, droite: true}); texte(prix, 420, y, LARGEUR - MARGE - 420, {...options, droite: true}); return bas; };
  y = ligne(tr("Catégorie"), tr("Objets"), tr("Prix payé"), {taille: 9, couleur: GRIS}) + 6;
  const groupes = new Map();
  for (const x of o) groupes.set(x.categorie, [...groupes.get(x.categorie) || [], x]);
  for (const [nom, l] of [...groupes].sort((a, b) => somme(b[1]) - somme(a[1]))) {
    if (y + 30 > BAS) neuve();
    trait(y); y += 7;
    y = ligne(nom, String(l.length), d.categories[nom]) + 6;
  }
  if (y + 70 > BAS) neuve();
  trait(y, "#1d1d1f", .9); y += 8;
  y = ligne(tr("Total"), String(o.length), d.total, {taille: 10.5, poids: 600}) + 18;
  texte(tr("Les prix sont ceux payés à l'achat. L'assureur applique ses propres règles pour calculer un remboursement."), MARGE, y, UTILE, {taille: 9, couleur: GRIS});
}
function fiche(o, debuts, im) {
  const droite = LARGEUR - MARGE - (im ? 128 : 0), haut = y, gros = {taille: 11, poids: 600}, l = largeur(o.prix_texte, gros) + 4;
  let bas = texte(o.nom, MARGE, haut, droite - MARGE - l - 12, gros) + 5;
  texte(o.prix_texte, droite - l, haut, l, {...gros, droite: true});
  for (const [libelle, valeur] of [...o.details, [tr("Facture"), o.factures.length ? pages(o, debuts) : o.mention || tr("aucune")]])
    bas = Math.max(texte(libelle, MARGE, bas, 112, {taille: 9, couleur: GRIS}), texte(valeur, MARGE + 118, bas, droite - MARGE - 118, {taille: 9})) + 1.5;
  if (im) { photo(im, LARGEUR - MARGE - 112, haut, 112, 84); bas = Math.max(bas, haut + 84); }
  y = bas;
}
function assurance(d, images, debuts) {
  resume(d, images);
  neuve(tr("Objets"));
  let premiere = true, avant = null;
  for (const o of d.objets) {
    const essayer = () => { // un objet n'est jamais coupé en deux
      const deja = page.childNodes.length;
      if (o.categorie !== avant || premiere) y = texte(o.categorie, MARGE, y, UTILE, {taille: 11, poids: 600, couleur: BLEU}) + 8; else trait(y - 11);
      fiche(o, debuts, images[o.photo]);
      return deja;
    };
    const deja = essayer();
    if (y > BAS && !premiere) { while (page.childNodes.length > deja) page.lastChild.remove(); neuve(tr("Objets")); premiere = true; essayer(); }
    y += 22;
    premiere = false; avant = o.categorie;
  }
  return factures(d.factures);
}

/* ── Panne ───────────────────────────────────────────────────────────── */

function panne(d, images, debuts) {
  const o = d.objets[0], im = images[o.photo], x = im ? MARGE + 170 : MARGE;
  let haut = texte(d.titre, MARGE, 60, UTILE, {taille: 20, poids: 700});
  haut = texte(d.date.charAt(0).toUpperCase() + d.date.slice(1) + (d.nom ? `, ${d.nom}` : ""), MARGE, haut + 3, UTILE, {taille: 10.5, couleur: GRIS}) + 22;
  if (im) photo(im, MARGE, haut, 150, 112);
  let bas = texte(o.nom, x, haut - 2, LARGEUR - MARGE - x, {taille: 13, poids: 600}) + 6;
  for (const [libelle, valeur] of [...o.details, ...o.factures.length ? [[tr("Facture"), pages(o, debuts)]] : []])
    bas = Math.max(texte(libelle, x, bas, 104, {taille: 9.5, couleur: GRIS}), texte(valeur, x + 110, bas, LARGEUR - MARGE - x - 110, {taille: 9.5})) + 3;
  bas = Math.max(bas, im ? haut + 112 : 0) + 18;
  trait(bas);
  y = bas + 18;
  const i = d.message.indexOf("\n\n"), objet = d.message.slice(0, Math.max(i, 0));
  if (i > 0 && !objet.includes("\n")) { paragraphe(objet, {poids: 600}); y += 12; paragraphe(d.message.slice(i + 2).replace(/^\n+|\n+$/g, "")); }
  else paragraphe(d.message.replace(/^\n+|\n+$/g, ""));
  if (d.nom && !d.message.trimEnd().endsWith(d.nom)) paragraphe(d.nom);
  return factures(d.factures);
}

(async () => {
  const [d, boot] = await Promise.all([api("dossier_page"), api("demarrage")]);
  L = boot.langue;
  document.documentElement.lang = L.code;
  document.title = titreBas = d.titre;
  const images = await Promise.all(d.photos.map(async n => { const im = new Image(); im.src = `/image/${n}?p=0&l=720`; try { await im.decode(); return im; } catch { return null; } }));       // abîmée : l'objet est montré sans elle
  await Promise.all([400, 600, 700].flatMap(p => [document.fonts.load(`${p} 12px Inter`, "Aé€"), document.fonts.load(`${p} 12px Inter`, "ąłş")]));
  // Le numéro de page d'une facture est écrit avant elle : on recommence tant qu'il change.
  let debuts = [];
  total = 0;
  for (let n = 0; n < 5; n++) {
    document.querySelectorAll(".p").forEach(p => p.remove());
    [numero, places] = [0, []];
    neuve();
    const trouves = (d.genre === "panne" ? panne : assurance)(d, images, debuts), stable = String(trouves) === String(debuts) && total === numero;
    [debuts, total] = [trouves, numero];
    if (stable) break;
  }
  await Promise.all([...document.images].map(i => i.decode().catch(() => 0)));
  await new Promise(f => setTimeout(f, 60));
  await api("dossier_pret", {places});
})();
