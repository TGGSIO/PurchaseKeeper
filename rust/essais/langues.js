// Tous les écrans dans une langue : textes coupés, débordements, erreurs. Rend la liste des défauts.
const defauts = [];
addEventListener("unhandledrejection", e => { if (!muette(e.reason)) defauts.push("ERREUR " + (e.reason?.message || e.reason)); });
const controler = ou => {
  const vus = new Set();
  for (const e of document.querySelectorAll("#appli *, #ecran *, #messages *")) {
    if (!e.offsetParent || e.closest("svg") || !e.clientWidth) continue;
    const st = getComputedStyle(e), texte = [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim());
    if (texte && e.scrollWidth > e.clientWidth + 1 && st.display !== "inline" && !/ellipsis/.test(st.textOverflow) && !/auto|scroll/.test(st.overflowX)) vus.add(`déborde : ${e.className || e.tagName} « ${e.textContent.slice(0, 50)} » ${e.scrollWidth}>${e.clientWidth}`);
    if (texte && /ellipsis/.test(st.textOverflow) && e.scrollWidth > e.clientWidth + 1 && e.matches("button, .btn, h1, h2, .choix, .lab, nav *")) vus.add(`coupé : ${e.className || e.tagName} « ${e.textContent.slice(0, 50)} »`);
    if (e.matches("button, .btn") && texte && st.whiteSpace !== "nowrap" && e.clientHeight > 46) vus.add(`sur 2 lignes : « ${e.textContent.slice(0, 50)} »`);
    if (e.matches(".defile, .corps, .feuille, .barre, .ligne, .carte") && e.scrollWidth > e.clientWidth + 1 && !/hidden|clip/.test(st.overflowX)) vus.add(`trop large : ${e.className} ${e.scrollWidth}>${e.clientWidth} « ${e.innerText.slice(0, 40)} »`);
  }
  for (const v of vus) defauts.push(`${ou} | ${v}`);
};
controler("verrou"); $("#ecran input").value = "essai rouge vélo 42 !"; $("#ecran .btn.go").click(); await W(2500);
const id = (await api("achats", {filtres: {recherche: "sony wh-ch"}})).lignes[0].id;
for (const p of ["accueil", "achats", "factures", "garanties", "depenses", "reglages"]) { await aller(p); await W(350); controler(p); }
document.querySelectorAll("#p-reglages .repli > button").forEach(b => b.click()); await W(300); controler("reglages ouverts");
await aller("achats"); ouvrirFiche(id); await W(600); controler("fiche");
for (const n of [1, 2]) { document.querySelectorAll(".feuille .seg button")[n]?.click(); await W(200); controler("fiche " + n); } dessus()?.fermer(); await W(150);
ouvrirPanne(id); await W(600); controler("panne"); dessus()?.fermer(); await W(150);
ouvrirSav({achat: id}); await W(500); controler("sav"); dessus()?.fermer(); await W(150);
ouvrirAssurance(); await W(500); controler("assurance"); dessus()?.fermer(); await W(150);
ouvrirExport("xlsx", 2026); await W(300); controler("export"); dessus()?.fermer(); await W(150);
const reste = document.body.innerText.match(/\{\d\}|undefined|NaN|\[object/g); if (reste) defauts.push("texte brut " + reste);
await aller("reglages"); await W(400);
return [document.documentElement.lang, document.documentElement.dir, ...new Set(defauts)];
