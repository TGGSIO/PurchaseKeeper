"use strict";
// Lien avec le moteur, textes, fabrique d'éléments, feuilles et messages.

const $ = (s, r = document) => r.querySelector(s);
const racine = document.documentElement;
const pont = window.chrome?.webview;

/* ── Lien avec le moteur ─────────────────────────────────────────────── */

async function api(nom, p = {}) {
  const r = await (await fetch("/api", {method: "POST", body: JSON.stringify([nom, p])})).json();
  if ("erreur" in r) throw Object.assign(new Error(r.erreur), r);
  return r.v;
}
const evenements = {};
const quand = (nom, f) => (evenements[nom] ??= []).push(f);
function recevoir([nom, d]) { for (const f of evenements[nom] || []) f(d); }
if (pont) pont.addEventListener("message", e => recevoir(e.data));
else setInterval(async () => (await (await fetch("/evenements")).json()).forEach(recevoir), 400);       // essais dans un navigateur

const muette = e => e?.genre === "verrouille" || e?.genre === "annule";
addEventListener("unhandledrejection", e => {
  e.preventDefault();
  if (muette(e.reason)) return;
  console.error(e.reason);
  informer("", e.reason?.message || String(e.reason));
});

/* ── Textes ──────────────────────────────────────────────────────────── */

let L = null;
const tr = (k, ...v) => (L.textes[k] ?? k).replace(/\{(\d)\}/g, (_, n) => v[n]);

/* ── Fabrique d'éléments : tout texte passe par textContent ──────────── */

function h(tag, props, ...enfants) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (v == null || v === false) continue;
    if (k === "class") e.className = v;
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (k === "nom") { e.setAttribute("aria-label", v); if (tag === "button") e.title = v; }
    else if (k === "value") e.value = v;
    else if (k === "style") for (const [a, b] of Object.entries(v)) e.style.setProperty(a, b);
    else e.setAttribute(k, v === true ? "" : v);
  }
  e.append(...enfants.flat(2).filter(x => x != null && x !== false));
  return e;
}
const SVG = "http://www.w3.org/2000/svg";
function svg(tag, props, ...enfants) {
  const e = document.createElementNS(SVG, tag);
  for (const [k, v] of Object.entries(props || {})) if (v != null) e.setAttribute(k, v);
  e.append(...enfants.flat().filter(x => x != null));
  return e;
}
const icone = id => svg("svg", {"aria-hidden": "true"}, svg("use", {href: "#i-" + id}));
const btn = (texte, f, genre = "", aide) => h("button", {class: `btn ${genre}`, type: "button", onclick: f, title: aide}, texte);
const btnIcone = (id, nom, f, genre = "") => h("button", {class: `ic ${genre}`, type: "button", nom, onclick: f}, icone(id));
const lien = (texte, f) => h("button", {class: "lien", type: "button", onclick: f}, texte);

/* ── Feuilles : attachées à leur page, elles réapparaissent avec elle ── */

let pageActuelle = null;       // élément de la page affichée
const dessus = () => pageActuelle?.couches.at(-1);
/** Pose une couche sur la page affichée. `faire(fermer)` rend son contenu ; la promesse rend ce que `fermer` a reçu. */
function poser(faire, {genre = "voile", echap = true} = {}) {
  const page = pageActuelle;
  return new Promise(rendre => {
    const avant = document.activeElement;
    let ouverte = true;
    const fermer = v => {
      if (!ouverte) return;
      ouverte = false;
      couche.fermee?.();
      page.couches.splice(page.couches.indexOf(couche), 1);
      couche.remove();
      gerer(page);
      if (page === pageActuelle && avant?.isConnected) avant.focus?.({preventScroll: true});
      rendre(v);
    };
    const couche = h("div", {class: genre});
    couche.fermer = fermer;
    couche.echap = echap;
    page.couches.push(couche);
    page.append(couche);
    couche.append(faire(fermer, couche));
    gerer(page);
    fermerMenu();
    ($("[data-ici]", couche) || $(".feuille", couche) || couche).focus?.();
  });
}
const gerer = page => { [page.fond, ...page.couches].forEach((c, n, l) => { c.inert = n < l.length - 1; }); };

/** Une feuille avec titre et bouton de fermeture. `faire(fermer, couche)` rend {titre, corps, haut, pied}. */
const feuille = (largeur, faire, options) => poser((fermer, couche) => {
  const {titre, corps, haut, pied} = faire(fermer, couche);
  const t = h("h2", null, titre);
  couche.titrer = x => { t.textContent = x; };
  return h("div", {class: `feuille ${largeur}`, tabindex: "-1", role: "dialog", "aria-label": titre},
    h("header", null, t, btnIcone("croix", tr("Fermer (Échap)"), () => fermer(null), "plein")),
    haut && h("div", {class: "dessus"}, haut), h("div", {class: "corps"}, corps), pied && h("footer", null, pied));
}, options);

function alerte(titre, texte, boutons) {
  return poser(fermer => h("div", {class: "feuille alerte", tabindex: "-1", role: "alertdialog", "aria-label": titre || texte},
    titre && h("h2", null, titre), h("p", null, texte), h("div", {class: "actes"}, boutons(fermer))));
}
/** Question : vrai si la personne confirme. */
const confirmer = async (titre, texte, oui = tr("Confirmer"), danger) => !!await alerte(titre, texte, fermer => [
  btn(tr("Annuler"), () => fermer(false)), Object.assign(btn(oui, () => fermer(true), danger ? "red" : "go"), {})]);
function informer(titre, texte) {
  if (!pageActuelle || $("#appli").hidden) return dire(texte, "rouge");
  return alerte(titre, texte, fermer => { const b = btn("OK", () => fermer(), "go"); b.dataset.ici = ""; return b; });
}
const montrerAvis = a => a && informer(a.titre, a.texte);

addEventListener("keydown", e => {
  if (e.key !== "Escape") return;
  if (menuOuvert) return fermerMenu(true);
  const c = dessus();
  if (c?.echap) { e.preventDefault(); (c.retour || c.fermer)(null); }
});

/* ── Messages en bas de la fenêtre ───────────────────────────────────── */

const ACTIONS = {};       // nom → fonction ; complété par les pages
function dire(texte, niveau = "info", duree = 0, actions) {
  const boite = $("#messages"), l = actions || [];
  const image = {ok: "okc", orange: "attention", rouge: "attention"}[niveau];
  const m = h("div", {class: "msg" + (l.length || texte.length > 62 || texte.includes("\n") ? "" : " pastille")},
    image && Object.assign(icone(image), {}), h("div", null, h("p", null, texte),
      l.length > 0 && h("div", {class: "actes"}, l.map(([nom, action, p]) => btn(nom, () => { m.remove(); ACTIONS[action](p); }, "court")))),
    btnIcone("croix", tr("Fermer"), () => m.remove()));
  image && m.firstChild.classList.add(niveau);
  boite.append(m);
  while (boite.querySelectorAll(".msg:not(.suivi)").length > 4) boite.querySelector(".msg:not(.suivi)").remove();
  const attendre = duree || (l.length || niveau === "rouge" ? 9000 : 6000);
  let minuterie = setTimeout(() => m.remove(), attendre);
  m.onmouseenter = () => clearTimeout(minuterie);
  m.onmouseleave = () => { minuterie = setTimeout(() => m.remove(), 2500); };
}
quand("message", m => dire(m.texte, m.niveau, m.duree, m.actions));
