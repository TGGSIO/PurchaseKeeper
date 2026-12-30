"use strict";
// Menus, champs, listes, graphique.

/* ── Menus ───────────────────────────────────────────────────────────── */

let menuOuvert = null;
function fermerMenu(rendre) {
  if (!menuOuvert) return;
  const {menu, de} = menuOuvert;
  menuOuvert = null;
  menu.remove();
  de.removeAttribute?.("aria-expanded");
  if (rendre) (de.matches("button") ? de : $("input,button", de) || de).focus();
}
/** Pose `menu` sous (ou au-dessus de) l'élément `de`, dans la fenêtre. */
function placerMenu(menu, de, aGauche) {
  const deja = menuOuvert?.de === de;
  fermerMenu();
  if (deja && !de.matches(".saisie")) return false;
  document.body.append(menu);
  menuOuvert = {menu, de};
  de.setAttribute("aria-expanded", "true");
  const r = de.getBoundingClientRect(), haut = r.bottom + menu.offsetHeight + 12 > innerHeight && r.top > menu.offsetHeight + 12;
  const gauche = aGauche !== L.envers;
  menu.style.left = `${Math.max(8, Math.min(gauche ? r.left : r.right - menu.offsetWidth, innerWidth - menu.offsetWidth - 8))}px`;
  menu.style.top = `${Math.max(8, Math.min(haut ? r.top - menu.offsetHeight - 4 : r.bottom + 4, innerHeight - menu.offsetHeight - 8))}px`;
  menu.style.transformOrigin = `${gauche ? "20%" : "80%"} ${haut ? "100%" : "0"}`;
  return true;
}
/** Entrées : [texte, action, {coche, danger}] ou null pour un trait. */
function ouvrirMenu(de, entrees, {aGauche = false, clavier = false, avecCoche = false} = {}) {
  const menu = h("div", {class: "menu", role: "menu"}, entrees.map(e => e ? h("button", {type: "button", role: avecCoche ? "menuitemradio" : "menuitem", "aria-checked": avecCoche ? String(!!e[2]?.coche) : null,
    class: e[2]?.danger ? "danger" : "", onclick: () => { fermerMenu(!de.matches(".saisie")); e[1](); }}, avecCoche && icone("coche"), h("span", null, e[0])) : h("hr")));
  if (de.matches(".choix")) menu.style.minWidth = `${de.offsetWidth}px`;
  if (!placerMenu(menu, de, aGauche)) return;
  const la = $("[aria-checked=true]", menu);
  la?.scrollIntoView({block: "nearest"});
  if (clavier) (la || $("button", menu))?.focus();
  menu.addEventListener("keydown", k => {
    const l = [...menu.querySelectorAll("button")], i = l.indexOf(document.activeElement);
    const vers = {ArrowDown: (i + 1) % l.length, ArrowUp: (i - 1 + l.length) % l.length, Home: 0, End: l.length - 1}[k.key];
    if (vers != null) l[vers].focus(); else if (k.key === "Tab") fermerMenu(true);
    else if (k.key.length === 1) l.slice(i + 1).concat(l).find(b => b.textContent.trim().toLowerCase().startsWith(k.key.toLowerCase()))?.focus();
    else return;
    k.preventDefault();
  });
}
addEventListener("pointerdown", e => { if (menuOuvert && !menuOuvert.menu.contains(e.target) && !menuOuvert.de.contains(e.target)) fermerMenu(); }, true);
addEventListener("resize", () => fermerMenu());
addEventListener("scroll", e => { if (menuOuvert && !menuOuvert.menu.contains(e.target)) fermerMenu(); }, true);

/* ── Champs ──────────────────────────────────────────────────────────── */

/** Liste de choix [[valeur, texte], …]. */
function choix(options, valeur, choisir, nom, genre = "") {
  const texte = h("span"), e = h("button", {type: "button", class: `choix ${genre}`, "aria-haspopup": "menu"}, texte, icone("choix"));
  e.options = options;
  e.mettre = v => {
    const o = e.options.find(o => o[0] === v) || e.options[0];
    e.choisi = o ? o[0] : null;       // pas « value » : un bouton en fait du texte
    texte.textContent = o ? o[1] : "";
    e.setAttribute("aria-label", `${nom || ""} : ${texte.textContent}`);
  };
  const ouvrir = clavier => ouvrirMenu(e, e.options.map(o => [o[1] || "—", () => { if (o[0] !== e.choisi) { e.mettre(o[0]); choisir(o[0]); } }, {coche: o[0] === e.choisi}]), {avecCoche: true, clavier, aGauche: genre.includes("a-gauche")});
  e.addEventListener("click", c => ouvrir(!c.detail));
  e.addEventListener("keydown", k => { if (k.key === "ArrowDown") { k.preventDefault(); ouvrir(true); } });
  e.mettre(valeur);
  return e;
}
/** Champ libre avec des propositions : magasin, moyen de paiement. */
function saisie(propositions, valeur, changer, nom) {
  const champ = h("input", {value: valeur ?? "", "aria-label": nom, spellcheck: "false"});
  const e = h("div", {class: "choix saisie"}, champ, h("button", {type: "button", tabindex: "-1", nom, onclick: () => montrer("")}, icone("choix")));
  const montrer = filtre => {
    const l = propositions.filter(p => p && p.toLowerCase().includes(filtre.toLowerCase()) && p !== champ.value);
    fermerMenu();
    if (l.length) ouvrirMenu(e, l.map(p => [p, () => { champ.value = p; changer(p); champ.focus(); }]), {aGauche: true});
  };
  champ.addEventListener("input", () => { changer(champ.value); if (champ.value) montrer(champ.value); else fermerMenu(); });
  champ.addEventListener("keydown", k => {
    if (k.key === "ArrowDown") { k.preventDefault(); if (!menuOuvert) montrer(""); menuOuvert && $("button", menuOuvert.menu)?.focus(); }
    else if (k.key === "Tab" || k.key === "Enter") fermerMenu();
  });
  e.mettre = v => { champ.value = v; };
  return e;
}
const champ = (valeur, changer, {indication, nom, genre = "", ...reste} = {}) =>
  h("input", {class: `txt ${genre}`, value: valeur ?? "", placeholder: indication, "aria-label": nom, spellcheck: "false", oninput: e => changer(e.target.value), ...reste});
const long = (valeur, changer, {indication, nom, hauteur = 80} = {}) =>
  h("textarea", {class: "txt", value: valeur ?? "", placeholder: indication, "aria-label": nom, style: {height: `${hauteur}px`}, oninput: e => changer(e.target.value)});
/** Montant : « 12.5 » ou « 1 299 € » est remis au propre en quittant le champ. */
function montant(valeur, changer, {indication, ...reste} = {}) {
  const e = champ(valeur, changer, {indication: indication ?? `0${L.formats[1]}00`, genre: "montant", maxlength: 14, inputmode: "decimal", ...reste});
  e.addEventListener("change", async () => { const v = await api("montant", {texte: e.value}); if (v !== e.value) { e.value = v; changer(v); } });
  return e;
}
const entier = (valeur, changer, options = {}) => champ(valeur, changer, {genre: "entier", maxlength: 6, inputmode: "numeric", ...options, oninput: e => { e.target.value = e.target.value.replace(/\D/g, ""); changer(e.target.value); }});

const lireDate = t => { const m = /^\s*(\d{1,2})[\/.\- ](\d{1,2})[\/.\- ](\d{4})\s*$/.exec(t); return m && new Date(+m[3], m[2] - 1, +m[1]); };
const ecrireDate = d => [d.getDate(), d.getMonth() + 1].map(n => String(n).padStart(2, "0")).join("/") + "/" + d.getFullYear();
function date(valeur, changer, nom, genre = "") {
  const t = champ(valeur, changer, {indication: "—", nom, maxlength: 10, inputmode: "numeric"});
  const e = h("div", {class: `date ${genre}`}, t, btnIcone("calendrier", tr("Choisir dans le calendrier"), () => {
    const menu = h("div", {class: "menu cal", role: "dialog"}), choisie = lireDate(t.value), ici = new Date();
    let mois = new Date((choisie || ici).getFullYear(), (choisie || ici).getMonth(), 1);
    const mettre = v => { fermerMenu(true); t.value = v; changer(v); };
    const dessiner = () => {
      const memes = (a, b) => a && b && a.toDateString() === b.toDateString(), decalage = (mois.getDay() + 6) % 7, jours = new Date(mois.getFullYear(), mois.getMonth() + 1, 0).getDate();
      const fleche = (id, n) => btnIcone(L.envers ? {gauche: "droite", droite: "gauche"}[id] : id, "", () => { mois = new Date(mois.getFullYear(), mois.getMonth() + n, 1); dessiner(); }, "petit");
      menu.replaceChildren(h("header", null, fleche("gauche", -1), h("b", null, `${L.mois[mois.getMonth()]} ${mois.getFullYear()}`), fleche("droite", 1)),
        h("div", {class: "grille"}, L.jours.map(j => h("small", null, j.slice(0, 3))), Array.from({length: decalage}, () => h("span")),
          Array.from({length: jours}, (_, n) => { const d = new Date(mois.getFullYear(), mois.getMonth(), n + 1);
            return h("button", {type: "button", class: `${memes(d, ici) ? "ici" : ""} ${memes(d, choisie) ? "on" : ""}`, onclick: () => mettre(ecrireDate(d))}, n + 1); })),
        h("footer", null, lien(tr("Aujourd'hui"), () => mettre(ecrireDate(ici))), lien(tr("Effacer la date"), () => mettre(""))));
    };
    dessiner();
    placerMenu(menu, e);
  }, "petit"));
  e.mettre = v => { t.value = v; };
  return e;
}
function interrupteur(valeur, changer, nom) {
  const e = h("button", {type: "button", class: "sw", role: "switch", "aria-label": nom, onclick: () => { e.mettre(!e.oui); changer(e.oui); }});
  e.mettre = v => { e.oui = !!v; e.setAttribute("aria-checked", String(!!v)); };
  e.mettre(valeur);
  return e;
}
/** Interrupteur précédé de son texte, sur toute la largeur. */
const interrupteurNomme = (nom, valeur, changer) => h("div", {class: "inter"}, h("span", null, nom), interrupteur(valeur, changer, nom));
function segments(options, valeur, choisir) {
  const pastille = h("i"), e = h("div", {class: "seg", role: "radiogroup"}, pastille);
  e.mettre = v => {
    const i = options.findIndex(o => o[0] === v), b = e.querySelectorAll("button")[i];
    if (b?.offsetWidth) { pastille.style.width = `${b.offsetWidth}px`; pastille.style.transform = `translateX(${b.offsetLeft}px)`; }
    e.choisi = v;
    e.querySelectorAll("button").forEach((b, j) => { b.setAttribute("aria-checked", j === i); b.tabIndex = j === i ? 0 : -1; });
  };
  options.forEach(([v, texte]) => e.append(h("button", {type: "button", role: "radio", onclick: () => { e.classList.add("glisse"); e.mettre(v); choisir(v); }}, texte)));
  e.nommer = (i, texte) => { e.querySelectorAll("button")[i].textContent = texte; };
  e.addEventListener("keydown", k => {
    const d = {ArrowRight: 1, ArrowLeft: -1}[k.key] * (L.envers ? -1 : 1);
    if (!d) return;
    const l = [...e.querySelectorAll("button")], b = l[(l.indexOf(document.activeElement) + d + l.length) % l.length];
    b.focus(); b.click(); k.preventDefault();
  });
  e.mettre(valeur);
  new ResizeObserver(() => e.mettre(e.choisi)).observe(e);       // la pastille suit la largeur du texte
  return e;
}
function recherche(indication, changer, genre = "trouve") {
  const t = h("input", {placeholder: indication, "aria-label": indication, spellcheck: "false", oninput: () => { x.hidden = !t.value; changer(t.value); }});
  const x = btnIcone("croix", tr("Effacer la recherche"), () => { t.value = ""; x.hidden = true; changer(""); t.focus(); }, "petit");
  x.hidden = true;
  const e = h("div", {class: genre}, icone("loupe"), t, x);
  e.champ = t;
  e.mettre = v => { t.value = v; x.hidden = !v; };
  return e;
}

/* ── Groupes et lignes ───────────────────────────────────────────────── */

const groupe = (titre, ...lignes) => {
  const g = h("section", {class: "groupe"}, titre && h("header", null, typeof titre === "string" ? h("h3", null, titre) : titre), h("div", {class: "carte"}, lignes));
  return g;
};
/** Ligne de réglage : nom à gauche (et aide dessous), contrôles à droite. */
const ligne = (nom, controles, {aide, genre = ""} = {}) => h("div", {class: `ligne ${genre}`}, h("div", {class: "lab"}, nom, aide && (aide instanceof Node ? aide : h("span", {class: "aide"}, aide))),
  h("div", {class: "val"}, controles));
/** Ligne de fiche : nom en colonne, champ sur le reste. */
const ligneChamp = (nom, controles, options) => ligne(nom, controles, {...options, genre: `champ ${options?.genre || ""}`});
const texteDroite = (texte, niveau = "") => h("div", {class: `droite copie pre ${niveau}`}, texte);

function repli(titre, contenu, ouvert) {
  const p = h("div", {class: `pli ${ouvert ? "o" : ""}`}, h("div", null, contenu));
  const b = h("button", {type: "button", "aria-expanded": String(!!ouvert), onclick: () => { const o = p.classList.toggle("o"); b.setAttribute("aria-expanded", o); }}, icone("droite"), titre);
  return h("div", {class: "repli"}, b, p);
}
const jauge = (part, niveau = "") => part == null ? null : h("div", {class: `jauge ${niveau === "orange" ? "orange" : ""}`}, h("i", {style: {width: `${Math.max(part * 100, part > 0 ? 2 : 0)}%`}}));

/** Une ligne de liste. `ouvrir(id)` au clic, `menu(id)` : entrées du bouton « … ». */
function uneLigne(l, ouvrir, menu) {
  const points = menu && btnIcone("points", l.nom, e => { e.stopPropagation(); ouvrirMenu(points, menu(l), {clavier: !e.detail}); }, "petit");
  const e = h("div", {class: `li ${menu ? "menu-la" : ""} ${ouvrir ? "" : "fixe"}`, tabindex: ouvrir ? "0" : null, onclick: ouvrir && (() => ouvrir(l)), onkeydown: ouvrir && (k => { if (k.key === "Enter" && k.target === e) ouvrir(l); }),
    oncontextmenu: menu && (c => { c.preventDefault(); ouvrirMenu(points, menu(l)); })},
    h("div", {class: "pic"}, icone(l.icone)), h("div", {class: "b"},
      h("div", null, h("div", {class: "n", dir: "auto", title: l.nom.length > 50 ? l.nom : null}, l.nom), l.detail && h("div", {class: `d ${l.nd || ""}`, title: l.detail.length > 70 ? l.detail : null}, l.detail)),
      (l.valeur || l.part != null) && h("div", {class: `v ${l.nv || ""}`}, l.valeur, jauge(l.part, l.niveau)), points));
  return e;
}
const liste = (lignes, ouvrir, menu) => h("div", {class: "carte"}, lignes.map(l => uneLigne(l, ouvrir, menu)));
const vide = (image, titre, texte) => h("div", {class: "vide"}, h("img", {src: `img/${image}.png`, alt: ""}), h("h2", null, titre), texte && h("p", null, texte));
/** Tableau simple : première colonne à gauche, les autres à droite. */
const tableau = (titres, lignes, dernierTotal) => h("table", {class: "table"}, h("thead", null, h("tr", null, titres.map(t => h("th", null, t)))),
  h("tbody", null, lignes.map((l, n) => h("tr", {class: dernierTotal && n === lignes.length - 1 ? "total" : ""}, l.map(c => h("td", null, c))))));

/* ── Graphique par mois, répartition ─────────────────────────────────── */

const vus = new Set();       // les barres ne montent qu'une fois par ouverture de l'appli
function graphique(g, haut = 214, cle = "") {
  const W = 668, gauche = 58, droite = 4, tete = 32, pied = haut - 28, H = pied - tete, pas = (W - gauche - droite) / 12;
  const largeur = g.avant ? Math.min(12, pas * .34) : Math.min(18, pas * .45), Y = v => pied - H * v / g.echelle;
  const barre = (v, x, genre) => {
    if (!v || v <= 0) return null;
    const t = Math.max(2.5, H * v / g.echelle), r = Math.min(3, t), y = pied - t;
    return svg("path", {class: genre, d: `M${x} ${pied}V${y + r}q0 ${-r} ${r} ${-r}h${largeur - 2 * r}q${r} 0 ${r} ${r}V${pied}z`});
  };
  const s = svg("svg", {viewBox: `0 0 ${W} ${haut}`});
  s.style.setProperty("--pied", `${pied}px`);
  g.graduations.forEach((t, n) => { const y = Y(g.echelle * n / 4); s.append(svg("path", {class: "grad", d: `M${gauche} ${y}H${W - droite}`}), svg("text", {x: gauche - 10, y: y + 4, "text-anchor": "end"}, t)); });
  let x = W - droite;
  for (const [n, t] of [...g.legende.entries()].reverse()) {
    if (!t) continue;
    const long = t.length * 7.4;
    s.append(svg("text", {x, y: 14, "text-anchor": "end"}, t), svg("rect", {x: x - long - 17, y: 5, width: 10, height: 10, rx: 3, class: n ? "a" : "z"}));
    x -= long + 36;
  }
  const bulle = h("div", {class: "bulle", hidden: true});
  g.mois.forEach((m, n) => {
    const c = gauche + pas * (n + .5);
    s.append(...[g.avant ? barre(g.avant[n], c - largeur - 1, "a") : null, barre(g.valeurs[n], g.avant ? c + 1 : c - largeur / 2, "z"),
      svg("text", {x: c, y: haut - 8, "text-anchor": "middle", class: g.courant === n ? "ici" : null}, m)].filter(Boolean));
    const z = svg("rect", {class: "zone", x: gauche + pas * n, y: tete - 6, width: pas, height: H + 6, rx: 6});
    z.addEventListener("pointermove", e => { bulle.textContent = g.bulles[n]; bulle.hidden = false; const w = bulle.offsetWidth; bulle.style.left = `${Math.min(e.clientX + 12, innerWidth - w - 8)}px`; bulle.style.top = `${e.clientY - bulle.offsetHeight - 10}px`; });
    z.addEventListener("pointerleave", () => { bulle.hidden = true; });
    s.append(z);
  });
  const neuf = !vus.has(cle);
  vus.add(cle);
  return h("div", {class: `graphe ${neuf ? "neuf" : ""}`}, s, bulle);
}
const repartition = l => h("div", {class: "rep"}, l.length ? l.map(([nom, part, montant]) => h("div", null, h("span", {title: nom}, nom), h("div", {class: "jauge"}, h("i", {style: {width: `${part * 100}%`}})), h("em", null, montant))) : h("p", {class: "gris"}, tr("Aucune dépense.")));

/* ── Nouveau mot de passe ────────────────────────────────────────────── */

function champMdp(indication, entree) {
  return h("input", {class: "txt", type: "password", placeholder: indication, "aria-label": indication, autocomplete: "off", onkeydown: entree && (k => { if (k.key === "Enter") entree(); })});
}
const afficher = (...champs) => h("div", {class: "inter"}, h("span", null, tr("Afficher")), interrupteur(false, oui => champs.forEach(c => { c.type = oui ? "text" : "password"; }), tr("Afficher")));
/** Mot de passe, confirmation et solidité. `.valeurs()` : {mdp, confirmation}. */
function nouveauMdp(indication, entree, change) {
  const mdp = champMdp(indication), confirmation = champMdp(tr("Le même, une seconde fois"), entree), barre = h("i"), conseil = h("p", {class: "aide"});
  let n = 0;
  const evaluer = async () => {
    const moi = ++n, [score, texte] = await api("solidite", {mdp: mdp.value});
    if (moi !== n) return;
    barre.style.width = `${Math.max(score, 0) * 25}%`;
    barre.className = score >= 3 ? "ok" : score === 2 ? "orange" : "";
    conseil.textContent = texte;
  };
  mdp.addEventListener("input", () => { evaluer(); change?.(); });
  confirmation.addEventListener("input", () => change?.());
  evaluer();
  const e = h("div", {class: "mdp"}, h("div", {class: "barre"}, mdp, afficher(mdp, confirmation)), h("div", {class: "solide"}, barre), conseil, confirmation);
  e.valeurs = () => ({mdp: mdp.value, confirmation: confirmation.value});
  e.vider = () => { mdp.value = confirmation.value = ""; evaluer(); };
  e.premier = mdp;
  return e;
}
