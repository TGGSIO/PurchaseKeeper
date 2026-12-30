"use strict";
// Écrans avant l'appli : verrou, clé de secours, création du mot de passe, dossier absent.

const NOM = "PurchaseKeeper";
function ecran(...contenu) {
  $("#ecran").replaceChildren(h("div", {class: "seul"}, contenu));
  $("#ecran").hidden = false;
  $("#ecran").scrollTop = 0;
}
const dessinVerrou = () => h("img", {src: "img/verrou.png", alt: ""});

function ecranVerrou(attente) {
  const mdp = champMdp(tr("Mot de passe"), () => essayer()), etat = h("p", {class: "milieu", style: {"min-height": "20px"}}), ouvrir = btn(tr("Déverrouiller"), () => essayer(), "go");
  ecran(dessinVerrou(), h("h2", null, tr("{0} est verrouillée", NOM)), h("p", {class: "gris milieu"}, tr("Entrez votre mot de passe pour afficher vos données.")), h("div", {class: "barre"}, mdp, afficher(mdp)), etat,
    h("div", {class: "barre"}, ouvrir), h("div", {class: "barre"}, lien(tr("Mot de passe oublié ? Utiliser la clé de secours"), () => ecranSecours())));
  const essai = attendreEssai(etat, ouvrir);
  if (attente) essai.attendre(attente, tr("Trop d'essais."));
  mdp.focus();
  async function essayer() {
    if (ouvrir.disabled || !mdp.value) return;
    essai.dire(tr("Vérification…"));
    ouvrir.disabled = true;
    try { await api("deverrouiller", {mdp: mdp.value}); mdp.value = ""; await entrer(); }
    catch (e) { ouvrir.disabled = false; mdp.select(); essai.echec(e); }
  }
}
/** Message d'échec, et compte à rebours après plusieurs erreurs. */
function attendreEssai(etat, bouton) {
  let minuterie;
  const dire = (t, n = "") => { etat.textContent = t; etat.className = `milieu ${n}`; };
  const attendre = (secondes, raison) => {
    const fin = Date.now() + secondes * 1000;
    clearInterval(minuterie);
    const passer = () => {
      const reste = Math.ceil((fin - Date.now()) / 1000);
      bouton.disabled = reste > 0;
      if (reste > 0 && etat.isConnected) return dire(tr("{0} Nouvel essai possible dans {1} s.", raison, reste), "rouge");
      clearInterval(minuterie);
      dire(tr("Vous pouvez réessayer."));
    };
    minuterie = setInterval(passer, 500);
    passer();
  };
  return {dire, attendre, echec(e) {
    if (e.attente) attendre(e.attente, e.genre === "mot_de_passe" ? tr("Incorrect.") : tr("Trop d'essais."));
    else if (e.genre === "mot_de_passe") dire(tr("Incorrect. Vérifiez les majuscules et la langue du clavier."), "rouge");
    else dire(e.message, "rouge");
  }};
}
function ecranSecours() {
  const cle = h("input", {class: "txt", placeholder: "XXXX-XXXX-XXXX-XXXX-XXXX-XXXX-XXXX", "aria-label": tr("Clé de secours"), spellcheck: "false", autocomplete: "off", style: {direction: "ltr"}}), nouveau = nouveauMdp(tr("Nouveau mot de passe (10 caractères au moins)"), () => essayer());
  const etat = h("p"), ok = btn(tr("Choisir ce nouveau mot de passe"), () => essayer(), "go fin"), essai = attendreEssai(etat, ok);
  ecran(dessinVerrou(), h("h2", null, tr("Clé de secours")), h("p", {class: "gris"}, tr("Entrez la clé de secours notée lors de la création du mot de passe (les tirets et les majuscules n'ont pas d'importance), puis choisissez un nouveau mot de passe. Vos données ne changent pas.")),
    cle, nouveau, h("p", {class: "aide"}, AVERTISSEMENT()), etat, h("div", {class: "barre"}, btn(L.revenir, () => ecranVerrou()), ok));
  cle.focus();
  async function essayer() {
    if (ok.disabled) return;
    ok.disabled = true;
    try { await api("deverrouiller_secours", {cle: cle.value, ...nouveau.valeurs()}); await entrer(); }
    catch (e) { ok.disabled = false; essai.echec(e); }
  }
}
function ecranCreation() {
  const nouveau = nouveauMdp(tr("Mot de passe (10 caractères au moins)"), () => suite()), etat = h("p", {class: "rouge"});
  const premiere = [h("h2", null, tr("Protéger l'appli par un mot de passe")), h("p", {class: "gris milieu"}, tr("Ce mot de passe sera demandé à chaque ouverture. Toutes vos données (achats, factures, photos, documents, sauvegardes) seront chiffrées sur le disque : sans lui, elles sont illisibles.")), nouveau,
    h("p", {class: "aide"}, tr("Conseils : une phrase de plusieurs mots est facile à retenir et difficile à deviner (ex. « Mon vélo bleu dort au garage ! »). N'utilisez pas le mot de passe d'un autre site. Il n'est écrit nulle part : l'appli ne peut pas vous le rappeler.")), etat,
    h("div", {class: "barre"}, btn(tr("Continuer"), () => suite(), "go fin"))];
  const revenir = () => { ecran(dessinVerrou(), ...premiere); nouveau.premier.focus(); };
  revenir();
  async function suite() {
    let cle;
    try { cle = await api("creer", nouveau.valeurs()); } catch (e) { etat.textContent = e.message; return; }
    etat.textContent = "";
    nouveau.vider();
    const erreur = h("p"), finir = btn(tr("Terminer et chiffrer mes données"), async () => {
      finir.disabled = true;
      erreur.className = ""; erreur.textContent = tr("Chiffrement des données en cours…");
      try { await api("terminer_creation"); await entrer(); } catch (e) { erreur.className = "rouge"; erreur.textContent = e.message; finir.disabled = false; }
    }, "go fin");
    finir.disabled = true;
    ecran(dessinVerrou(), h("p", {class: "gris"}, tr("Étape 2 sur 2")), cleSecours(cle, oui => { finir.disabled = !oui; }), erreur, h("div", {class: "barre"}, btn(L.revenir, revenir), finir));
  }
}
function ecranErreur(e) {
  ecran(dessinVerrou(), h("p", {class: "bandeau rouge pre copie"}, e.texte), h("div", {class: "barre"}, e.habituel && btn(tr("Utiliser le dossier habituel"), () => api("dossier_habituel")), btn(tr("Fermer"), () => api("fen_fermer"), "go")));
}
