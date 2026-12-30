"use strict";
// Démarrage, barre de gauche, pages, clavier.

let BOOT = null;

function aller(nom, arg) {
  const p = PAGES[nom];
  fermerMenu();
  for (const b of $("#nav").children) { b.classList.toggle("on", b.dataset.page === nom); b.toggleAttribute("aria-current", b.dataset.page === nom); }
  if (!p.element) {
    const haut = h("div", {class: "haut drag"}), col = h("div", {class: "col"}), fond = h("div", {class: "defile"}, haut, col);
    fond.addEventListener("scroll", () => haut.classList.toggle("on", fond.scrollTop > 6));
    p.element = Object.assign(h("section", {class: "page", id: `p-${nom}`}, fond), {fond, couches: [], nom});
    p.rafraichir = p.construire(col);
    $("#main").append(p.element);
  }
  for (const q of Object.values(PAGES)) if (q.element) q.element.hidden = q !== p;
  if (pageActuelle !== p.element) { pageActuelle = p.element; if (!p.element.couches.length) p.element.fond.scrollTop = 0; }
  return p.rafraichir(arg);
}
/** Les données ont changé : la page affichée et ses feuilles se mettent à jour (les autres, quand on y revient). */
async function toutRafraichir() {
  if ($("#appli").hidden) return;
  await Promise.all([PAGES[pageActuelle.nom].rafraichir(), coquille(), ...Object.values(PAGES).flatMap(p => p.element?.couches || []).map(c => c.rafraichir?.())]);
}
let demande;
quand("modifie", () => { clearTimeout(demande); demande = setTimeout(toutRafraichir, 30); });

async function coquille() {
  const d = await api("coquille"), b = $("#nav [data-page=garanties]");
  $("em", b)?.remove();
  if (d.garanties) b.append(h("em", null, d.garanties));
  b.title = d.aide || "";
}
function construireBarre() {
  $("#nav").replaceChildren(...["accueil", "achats", "factures", "garanties", "depenses", "reglages"].map(nom => h("button", {type: "button", "data-page": nom, onclick: () => aller(nom)}, icone(PAGES[nom].icone), PAGES[nom].titre())));
  const theme = btnIcone("lune", tr("Thème"), e => ouvrirMenu(theme, THEMES().map(([v, t]) => [t, () => api("theme", {nom: v}), {coche: v === BOOT.theme.choisi}]), {aGauche: true, avecCoche: true, clavier: !e.detail}), "theme");
  const langue = h("button", {type: "button", class: "choix a-gauche", nom: tr("Langue"), onclick: e => ouvrirMenu(langue, L.langues.map(([v, t]) => [t, () => changerLangue(v), {coche: v === L.code}]), {aGauche: true, avecCoche: true, clavier: !e.detail})}, L.code.toUpperCase(), icone("choix"));
  $("#bas").replaceChildren(theme, langue, btnIcone("cadenas", tr("Verrouiller : cache tout et demande le mot de passe"), () => api("verrouiller"), "fin"));
  montrerTheme();
}
function montrerTheme() {
  racine.dataset.theme = BOOT.theme.sombre ? "dark" : "light";
  const u = $("#bas .theme use");
  if (u) u.setAttribute("href", BOOT.theme.sombre ? "#i-soleil" : "#i-lune");
}
quand("theme", t => { BOOT.theme = t; montrerTheme(); if (pageActuelle?.nom === "reglages") PAGES.reglages.rafraichir(); });

/** Appli déverrouillée : tout est reconstruit, rien n'a été gardé. */
async function entrer() {
  $("#ecran").hidden = true;
  $("#ecran").replaceChildren();
  construireBarre();
  $("#appli").hidden = false;
  await Promise.all([aller("accueil"), coquille()]);
}
quand("verrouille", () => {
  fermerMenu();
  $("#appli").hidden = true;
  for (const p of Object.values(PAGES)) { p.element?.remove(); p.element = null; }
  pageActuelle = null;
  $("#main").replaceChildren();
  $("#messages").replaceChildren();
  getSelection().removeAllRanges();
  ecranVerrou();
});

/* ── Lecture des factures en cours ───────────────────────────────────── */

let suivi = null;
function montrerSuivi(t) {
  if (!t || $("#appli").hidden) { suivi?.remove(); suivi = null; return; }
  if (!suivi) { suivi = h("div", {class: "msg suivi"}, h("div", null, h("p"), h("div", {class: "jauge"}, h("i")))); $("#messages").prepend(suivi); }
  $("p", suivi).textContent = t.texte;
  $("i", suivi).style.width = `${Math.max(4, 100 * t.fait / Math.max(t.total, 1))}%`;
}
quand("traitement", montrerSuivi);

/* ── Fenêtre, clavier, activité ──────────────────────────────────────── */

ACTIONS.voir_achat = id => ouvrirFiche(id);
ACTIONS.annuler_suppression = id => api("annuler_suppression", {id});
ACTIONS.detacher_projets = p => api("detacher_projets", {creation: p});
ACTIONS.page = nom => aller(nom);

[["fen_reduire", 0], ["fen_agrandir", 1], ["fen_fermer", 2]].forEach(([nom, n]) => { $("#ctl").children[n].onclick = () => api(nom); });
addEventListener("resize", () => $("#w-taille").setAttribute("href", outerWidth >= screen.availWidth && outerHeight >= screen.availHeight ? "#w-restore" : "#w-max"));
addEventListener("contextmenu", e => { if (!e.target.closest("input,textarea,.copie,.lu,.cle")) e.preventDefault(); });
let dernier = 0;
for (const g of ["pointermove", "pointerdown", "keydown", "wheel"]) addEventListener(g, () => { if (Date.now() - dernier > 10000) { dernier = Date.now(); api("actif").catch(() => {}); } }, {passive: true, capture: true});
addEventListener("keydown", e => {
  if (!e.ctrlKey || e.altKey || $("#appli").hidden) return;
  if (e.key === "f" && !dessus()) { e.preventDefault(); aller("achats", {chercher: true}); }
});

(async () => {
  BOOT = await api("demarrage");
  L = BOOT.langue;
  racine.lang = L.code;
  racine.dir = L.envers ? "rtl" : "ltr";
  [tr("Réduire"), tr("Agrandir"), tr("Fermer")].forEach((t, n) => $("#ctl").children[n].setAttribute("aria-label", t));
  $("#depot b").textContent = tr("Déposez la facture");
  $("#depot p").textContent = tr("PDF, JPG ou PNG, un ou plusieurs fichiers : l'appli crée l'achat");
  montrerTheme();
  const e = BOOT.etat;
  if (e.ecran === "appli") await entrer(); else if (e.ecran === "verrou") ecranVerrou(e.attente); else if (e.ecran === "creation") ecranCreation(); else ecranErreur(e);
  montrerSuivi(BOOT.traitement);
  await document.fonts.ready;
  requestAnimationFrame(() => api("page_prete"));
})();
