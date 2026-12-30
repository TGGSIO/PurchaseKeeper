"use strict";
// Fichiers : dépôt, collage, visionneuse.

const IMAGES = ["jpg", "jpeg", "png", "webp", "bmp"], FACTURES = ["pdf", "jpg", "jpeg", "png"];
const adresseImage = (n, page = 0, largeur = 900) => `/image/${n}?p=${page}&l=${Math.round(largeur)}`;

/* ── Dépôt et collage ────────────────────────────────────────────────── */

let numeroZone = 0;
/** L'élément reçoit les fichiers lâchés dessus, s'ils sont du bon genre. Première zone d'une couche : elle reçoit aussi ce qu'on colle. */
function zone(e, extensions, recevoir) {
  e.dataset.zone = `z${++numeroZone}`;
  e.recevoir = trier(extensions, recevoir);
  return e;
}
const trier = (extensions, recevoir) => l => { const bons = l.filter(f => !extensions || extensions.includes(f.nom.split(".").at(-1).toLowerCase())); if (bons.length) recevoir(bons); return bons.length; };
const factureDeposee = l => l.length && api("factures_deposer", {fichiers: l.map(f => f.n)});
quand("fichiers", ({cible, fichiers}) => {
  if (!fichiers.length) return;
  (cible ? $(`[data-zone="${cible}"]`)?.recevoir : factureDeposee)?.(fichiers);
});
const cibleDe = e => e.target.closest?.("[data-zone]");
const appliLa = () => !$("#appli").hidden;
let surZone = null, sortie;
const marquer = z => { surZone?.classList.remove("sur"); surZone = z; z?.classList.add("sur"); };
addEventListener("dragover", e => {
  e.preventDefault();
  if (!e.dataTransfer.types.includes("Files")) return;
  const z = cibleDe(e), libre = appliLa() && !dessus();
  e.dataTransfer.dropEffect = z || libre ? "copy" : "none";
  marquer(z);
  $("#depot").classList.toggle("on", libre && !z);
  clearTimeout(sortie);
  sortie = setTimeout(() => { marquer(null); $("#depot").classList.remove("on"); }, 250);
});
addEventListener("drop", e => {
  e.preventDefault();
  const z = cibleDe(e), l = [...e.dataTransfer.files];
  marquer(null);
  $("#depot").classList.remove("on");
  if (l.length && (z || (appliLa() && !dessus()))) pont?.postMessageWithAdditionalObjects(z?.dataset.zone || "", l);
});
async function coller(recevoir, dite) {
  const l = await api("coller");
  if (!(l.length && recevoir(l)) && dite) dire(tr("Rien à coller : copiez d'abord une image ou des fichiers."), "orange");
}
addEventListener("paste", e => {
  if (!appliLa() || ![...e.clipboardData.types].includes("Files")) return;
  e.preventDefault();
  const c = dessus(), z = c && [...c.querySelectorAll("[data-zone]")].find(z => z.offsetParent);
  if (z) coller(z.recevoir); else if (!c) coller(factureDeposee);
});
const choisirFichiers = async (titre, extensions, recevoir) => { const l = await api("choisir_fichiers", {titre, extensions, plusieurs: true}); if (l.length) recevoir(l); };
/** Petite zone de dépôt des fiches : texte, « Coller », « Ajouter… ». */
const zoneFichiers = (texte, extensions, ajouter, titre, recevoir) => zone(h("div", {class: "carte zone-f"}, h("p", null, texte + tr(". Glissez-les ici, ou collez une image (Ctrl+V).")),
  btn(tr("Coller"), () => coller(trier(extensions, recevoir), true), "court", tr("Coller une image ou des fichiers copiés (Ctrl+V)")), btn(ajouter, () => choisirFichiers(titre, extensions, recevoir), "court")), extensions, recevoir);

/* ── Visionneuse ─────────────────────────────────────────────────────── */

/** Montre les pages d'un fichier, avec zoom. `retirer` : bouton en plus. */
function visionneuse(f, boutons) {
  const cadre = h("div", {class: "vue", tabindex: "0"}), compte = h("span", {class: "aide"}), pages = h("div", {class: "outils"});
  const barre = h("div", {class: "outils"}, pages, h("span", {class: "fin"}), btnIcone("moins", tr("Réduire"), () => zoomer(1 / 1.25)), btnIcone("plus", tr("Agrandir"), () => zoomer(1.25)), btn(tr("Ajuster"), () => { zoom = 1; poserImage(); }, "court"), boutons);
  let page = 0, nombre = 1, zoom = 1, chargee = 0;
  const image = h("img", {alt: ""});
  const dire2 = t => cadre.replaceChildren(h("p", null, t));
  // À « Ajuster », la page entière tient dans le cadre.
  const poserImage = () => {
    const l = image.naturalWidth, H = image.naturalHeight;
    if (!l) return;
    const base = Math.min((cadre.clientWidth - 16) / l, (cadre.clientHeight - 16) / H), large = l * base * zoom;
    image.style.width = `${large}px`;
    if (large * devicePixelRatio > chargee * 1.15 && chargee < 4000) charger(Math.min(4000, large * devicePixelRatio * 1.2));
  };
  const zoomer = x => { zoom = Math.min(5, Math.max(.3, zoom * x)); poserImage(); };
  const charger = large => { chargee = Math.max(chargee, large); image.src = adresseImage(f.n, page, large); };
  const aller = d => { page = (page + d + nombre) % nombre; chargee = 0; compte.textContent = tr("Page {0} sur {1}", page + 1, nombre); cadre.scrollTop = 0; charger(1400); };
  image.onload = () => { if (!image.isConnected) cadre.replaceChildren(image); poserImage(); };
  image.onerror = () => dire2(tr("Aperçu impossible pour ce type de fichier.\nUtilisez « Ouvrir dans Windows »."));
  cadre.addEventListener("wheel", e => { if (e.ctrlKey) { e.preventDefault(); zoomer(e.deltaY < 0 ? 1.25 : 1 / 1.25); } }, {passive: false});
  new ResizeObserver(() => poserImage()).observe(cadre);
  if (!f.n) dire2(tr("Le fichier est introuvable : {0}", f.nom));
  else if (!f.apercu) image.onerror();
  else {
    charger(1400);
    if (!f.image) api("fichier_pages", {n: f.n}).then(n => {
      nombre = n || 1;
      if (nombre > 1) { pages.append(btnIcone("gauche", tr("Page précédente"), () => aller(-1)), compte, btnIcone("droite", tr("Page suivante"), () => aller(1))); compte.textContent = tr("Page {0} sur {1}", 1, nombre); }
    });
  }
  return [cadre, barre];
}
/** Le fichier en grand. */
function voirFichier(f, {titre, retirer, telQuel} = {}) {
  return poser(fermer => {
    const [cadre, barre] = visionneuse(f);
    return h("div", {class: "feuille w820", tabindex: "-1", role: "dialog", "aria-label": titre || f.nom},
      h("header", null, h("h2", null, titre || f.nom), btnIcone("croix", tr("Fermer (Échap)"), () => fermer(), "plein")),
      h("div", {class: "cote", style: {flex: 1, "min-height": 0, display: "flex", "flex-direction": "column", gap: "10px", padding: "0 22px"}}, cadre, barre),
      h("footer", null, retirer && btn(tr("Retirer"), () => { fermer(); retirer(); }, "danger"), h("span", {class: "fin"}),
        f.n > 0 && btn(tr("Afficher dans le dossier"), () => api("fichier_montrer", {n: f.n, tel_quel: !!telQuel})), f.n > 0 && btn(tr("Ouvrir dans Windows"), () => api("fichier_ouvrir", {n: f.n})), btn(tr("Fermer"), () => fermer(), "go")));
  });
}
ACTIONS.fichier_montrer = n => api("fichier_montrer", {n, tel_quel: true});
