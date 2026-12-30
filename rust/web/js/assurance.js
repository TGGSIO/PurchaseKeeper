"use strict";
// Dossier PDF pour l'assurance.

const sansAccents = t => t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

async function ouvrirAssurance() {
  let d = await api("assurance");
  return feuille("w620", (fermer, couche) => {
    let tout = true, choisis = new Set(), photos = true, factures = true, identite = d.identite, proteger = false, filtre = "", n = 0;
    const resume = h("p", {class: "gris dit"}), aidePhotos = h("span", {class: "aide"}), aideFactures = h("span", {class: "aide"}), objets = h("div", {class: "carte"}), manques = h("div");
    const cherche = recherche(tr("Rechercher un objet"), v => { filtre = sansAccents(v); filtrer(); }), liste2 = h("div", {class: "pile", hidden: true}, cherche, objets);
    const pris = () => tout ? null : [...choisis];
    const compter = async () => {
      const moi = ++n, r = await api("assurance_compte", {choisis: pris()});
      if (moi !== n) return;
      resume.textContent = r.resume; aidePhotos.textContent = r.photos; aideFactures.textContent = r.factures; creer.disabled = !r.nombre;
    };
    const filtrer = () => { for (const e of objets.children) e.hidden = !e.dataset.cherche.includes(filtre); };
    const dessiner = () => {
      cherche.hidden = d.objets.length < 10;
      objets.replaceChildren(...d.objets.map(o => { const e = ligne(o.nom, [h("span", {class: "gris num"}, o.prix), interrupteur(choisis.has(o.id), v => { v ? choisis.add(o.id) : choisis.delete(o.id); compter(); }, o.nom)], {aide: o.detail, genre: "longue"}); e.dataset.cherche = o.cherche; return e; }));
      filtrer();
      manques.replaceChildren(...d.manques.length ? [groupe(tr("À compléter si vous pouvez"), d.manques.map(m => ligne(m.texte, btn(tr("Voir"), () => voirManques(m), "court"), {genre: "longue"})))] : []);
    };
    const voirManques = m => feuille("w560", (f, c2) => {
      const l = h("div");
      c2.rafraichir = async () => { const r = await api("assurance_manques", {cle: m.cle}); l.replaceChildren(r.length ? liste(r, x => ouvrirFiche(x.id)) : h("p", {class: "gris"}, tr("Tout est complété."))); };
      c2.rafraichir();
      return {titre: m.titre, corps: l, pied: [btn(tr("Fermer"), () => f(), "go fin")]};
    });
    couche.rafraichir = async () => { d = await api("assurance"); dessiner(); compter(); };
    const bascule = segments([[true, tr("Tout ce que j'ai")], [false, tr("Choisir")]], true, v => { tout = v; liste2.hidden = v; manques.hidden = !v; compter(); });
    const nouveau = nouveauMdp(tr("Mot de passe du dossier (10 caractères au moins)"));
    nouveau.hidden = true;
    const creer = btn(tr("Créer le PDF…"), async () => {
      creer.disabled = true;
      const avant = resume.textContent;
      resume.textContent = tr("Création du PDF…");
      try {
        const r = await api("assurance_pdf", {choisis: pris(), photos, factures, identite, proteger, ...nouveau.valeurs()});
        if (r) { fermer(); if (r.voir) voirFichier(r.fichier, {titre: tr("Dossier pour l'assurance"), telQuel: true}); }
      } catch (e) { if (muette(e)) throw e; informer(tr("Création impossible"), e.message); }
      finally { creer.disabled = false; resume.textContent = avant; }
    }, "go");
    dessiner();
    compter();
    return {titre: tr("Dossier pour l'assurance"), corps: [h("p", {class: "gris"}, tr("Un seul PDF avec vos objets, leurs prix, photos, numéros de série et factures. À garder aussi ailleurs que chez vous.")), h("div", {class: "centre"}, bascule), liste2,
      groupe(tr("Dans le dossier"), ligne(tr("Photos"), interrupteur(true, v => { photos = v; }, tr("Photos")), {aide: aidePhotos, genre: "longue"}), ligne(tr("Factures entières, à la fin"), interrupteur(true, v => { factures = v; }, tr("Factures entières, à la fin")), {aide: aideFactures, genre: "longue"}),
        ligneChamp(tr("Nom et contrat"), champ(identite, v => { identite = v; }, {nom: tr("Nom et contrat"), indication: tr("facultatif")}))), manques,
      groupe("", ligne(tr("Protéger par un mot de passe"), interrupteur(false, v => { proteger = v; nouveau.hidden = !v; if (v) nouveau.premier.focus(); }, tr("Protéger par un mot de passe")), {aide: tr("Sans mot de passe, toute personne qui a le fichier peut le lire"), genre: "longue"})), nouveau],
      pied: [resume, btn(tr("Annuler"), () => fermer()), creer]};
  });
}
