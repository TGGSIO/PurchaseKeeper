"use strict";
// Réglages.

const THEMES = () => [["clair", tr("Clair")], ["sombre", tr("Sombre")], ["auto", tr("Automatique (suit Windows)")]];
async function changerLangue(code, revenir) {
  if (code === L.code) return;
  if (await confirmer(tr("Langue"), tr("L'appli va redémarrer pour changer de langue."), tr("Redémarrer"))) await api("langue", {code}); else revenir?.();
}
const AVERTISSEMENT = () => tr("Sans le mot de passe NI la clé de secours, vos données sont définitivement illisibles : personne ne pourra les récupérer, pas même l'auteur de l'appli.");
/** La clé de secours à noter ; `notee(oui)` suit l'interrupteur. */
function cleSecours(cle, notee) {
  const etat = h("p", {hidden: true}), dit = ([t, n]) => { etat.hidden = false; etat.textContent = t; etat.className = `pre ${n}`; };
  return h("div", {class: "pile", style: {gap: "12px"}}, h("h2", null, tr("Votre clé de secours")), h("p", {class: "gris"}, tr("Elle remplace le mot de passe si vous l'oubliez. Notez-la sur papier ou enregistrez-la sur une clé USB rangée à part, pas dans le dossier de l'appli.")),
    h("p", {class: "bandeau cle"}, cle), h("div", {class: "barre centre"}, btn(tr("Copier"), async () => { await api("copier", {texte: cle}); dit([tr("Clé copiée. Collez-la dans un endroit sûr, puis videz le presse-papiers."), "ok"]); }),
      btn(tr("Enregistrer dans un fichier…"), async () => { const r = await api("enregistrer_cle", {cle}); if (r) dit(r); })), etat, h("p", {class: "orange"}, AVERTISSEMENT()),
    interrupteurNomme(tr("J'ai noté ma clé de secours dans un endroit sûr"), false, notee));
}

PAGES.reglages = {titre: () => tr("Réglages"), icone: "parametres", construire(col) {
  const corps = h("div", {class: "pile", style: {gap: "26px"}});
  let etatSauvegarde = null, cle = null, ouverts = new Set();
  col.append(entete(tr("Réglages")), corps);
  const regler = cle2 => async valeur => { await api("regler", {cle: cle2, valeur}); };
  const avecNotes = (g, ...notes) => { g.append(h("div", {class: "pile", style: {margin: "9px 16px 0"}}, notes.filter(Boolean).map(([t, n]) => h("p", {class: `aide ${n || ""}`}, t)))); return g; };
  const plier = (nom, titre, contenu) => { const r = repli(titre, contenu, ouverts.has(nom)); $("button", r).addEventListener("click", () => ouverts.has(nom) ? ouverts.delete(nom) : ouverts.add(nom)); return r; };

  async function copie(n) {
    const r = await api("copie_choisir", n ? {n} : {});
    if (r?.meme_disque && await confirmer(tr("Même disque"), tr("Ce dossier est sur le même disque que vos données. Si ce disque tombe en panne, la copie sera perdue aussi."), tr("Utiliser quand même"))) await copie(r.meme_disque);
    charger();
  }
  async function restaurer() {
    const c = await api("restaurer_choisir");
    if (!c) return;
    let secret = "";
    if (c.chiffree) {
      secret = await feuille("w520", fermer => {
        const mdp = champMdp(tr("Mot de passe ou clé de secours"), () => mdp.value && fermer(mdp.value));
        mdp.dataset.ici = "";
        return {titre: tr("Sauvegarde chiffrée"), corps: [h("p", {class: "gris"}, tr("Cette sauvegarde est chiffrée. Entrez le mot de passe de l'appli au moment où elle a été faite, ou la clé de secours de cette époque. Après la restauration, votre mot de passe ACTUEL reste celui qui ouvre l'appli.")),
          h("div", {class: "barre"}, mdp, afficher(mdp))], pied: [h("span", {class: "fin"}), btn(tr("Annuler"), () => fermer()), btn(tr("Continuer"), () => mdp.value && fermer(mdp.value), "go")]};
      });
      if (!secret) return;
    }
    try { await api("restaurer_verifier", {n: c.n, secret}); } catch (e) {
      if (muette(e)) throw e;
      return informer(e.genre === "mot_de_passe" ? tr("Restauration") : tr("Restauration impossible"), e.genre === "mot_de_passe" ? tr("Mot de passe ou clé de secours incorrect pour cette sauvegarde.") : e.message);
    }
    if (await confirmer(tr("Restaurer une sauvegarde"), tr("Les données actuelles seront remplacées par celles de la sauvegarde.\nElles ne sont pas effacées : elles sont mises de côté dans un dossier « avant_restauration… ».\n\nL'appli va redémarrer. Continuer ?"), tr("Restaurer"))) await api("restaurer", {n: c.n, secret});
  }
  async function dossier() {
    const c = await api("dossier_choisir");
    if (c && await confirmer(tr("Dossier des données"), c.texte, c.oui)) await api("dossier_changer", {n: c.n});
  }
  async function nouvelleCle() {
    if (!await confirmer(tr("Nouvelle clé de secours"), tr("L'ancienne clé de secours ne marchera plus. Continuer ?"), tr("Créer la nouvelle clé"))) return;
    cle = await api("nouvelle_cle");
    charger();
  }
  function categories(l) {
    let choisie = null;
    const supprimer = btn(tr("Supprimer la catégorie"), () => api("categorie_supprimer", {id: choisie}), "danger court");
    supprimer.disabled = true;
    const lignes = l.map(([id, nom]) => {
      const e = h("div", {class: "ligne", tabindex: "0", onclick: () => { choisie = id; supprimer.disabled = false; lignes.forEach(x => x.classList.toggle("sur", x === e)); }, ondblclick: () => editer()}, h("div", {class: "lab"}, nom));
      const editer = () => {
        const t = champ(nom, () => {}, {nom: tr("Nom")});
        let fini = false;
        const finir = async garder => { if (fini) return; fini = true; if (garder && t.value.trim() !== nom) { try { await api("categorie_renommer", {id, nom: t.value}); } catch (x) { if (x.genre !== "refus") throw x; informer(tr("Catégories"), x.message); } } charger(); };
        t.onblur = () => finir(true);
        t.onkeydown = k => { if (k.key === "Enter") finir(true); else if (k.key === "Escape") { k.stopPropagation(); finir(false); } };
        e.replaceChildren(t); t.focus(); t.select();
      };
      e.onkeydown = k => { if (k.key === "Enter" && k.target === e) editer(); };
      e.dataset.id = id;
      e.editer = editer;
      return e;
    });
    return h("div", {class: "pile"}, h("div", {class: "carte"}, lignes), h("p", {class: "aide note"}, tr("Double-cliquez sur un nom pour le modifier.")), h("div", {class: "barre"}, btn(tr("Ajouter une catégorie"), async () => {
      const id = await api("categorie_ajouter"); await charger(); const e = $(`[data-id="${id}"]`, corps); e?.scrollIntoView({block: "center"}); e?.editer(); }, "court"), supprimer));
  }
  function changerMdp() {
    const ancien = champMdp(tr("Mot de passe actuel")), nouveau = nouveauMdp(tr("Nouveau mot de passe (10 caractères au moins)")), etat = h("p", {hidden: true});
    const changer = async () => {
      try { etat.textContent = await api("changer_mdp", {ancien: ancien.value, ...nouveau.valeurs()}); etat.className = "ok"; ancien.value = ""; nouveau.vider(); }
      catch (e) { if (e.genre !== "refus") throw e; etat.textContent = e.message; etat.className = "rouge"; }
      etat.hidden = false;
    };
    return h("div", {class: "carte", style: {padding: "16px", display: "grid", gap: "10px"}}, ancien, nouveau, etat, h("div", {class: "barre"}, h("p", {class: "aide"}, tr("Vos données ne sont pas modifiées : seule la clé qui les protège est rechiffrée. La clé de secours reste valable.")), btn(tr("Changer le mot de passe"), changer, "fin")));
  }

  async function charger(prudent) {
    const d = await api("reglages"), c = d.copie;
    if (prudent && enSaisie()) return; // le champ a pu s'ouvrir pendant la lecture
    const theme = choix(THEMES(), BOOT.theme.choisi, v => api("theme", {nom: v}), tr("Thème")), langue = choix(Object.entries(L.langues).map(([k, v]) => Array.isArray(v) ? v : [k, v]), L.code, v => changerLangue(v, () => langue.mettre(L.code)), tr("Langue"));
    const sauver = btn(tr("Sauvegarder…"), async () => { sauver.disabled = true; try { const r = await api("sauvegarder"); if (r) { etatSauvegarde = r.etat; await charger(); montrerAvis(r.avis); } } finally { sauver.disabled = false; } }, "go court");
    const L1 = (nom, controle, aide) => ligne(nom, controle, {aide, genre: "longue"});
    corps.replaceChildren(
      groupe(tr("Apparence"), L1(tr("Thème"), theme), L1(tr("Langue"), langue)),
      avecNotes(groupe(tr("Données et sauvegarde"), L1(tr("Dossier des données"), btn(tr("Changer de dossier…"), dossier, "court"), d.dossier), L1(tr("Sauvegarde complète"), sauver, tr("Un seul fichier ZIP avec la base, les photos et les factures")),
        L1(tr("Copie sur un autre disque"), [c.active && btn(tr("Arrêter"), async () => { if (await confirmer(tr("Copie sur un autre disque"), tr("Il n'y aura plus de copie automatique. Celles déjà faites restent sur le disque."), tr("Arrêter"))) { await api("copie_arreter"); charger(); } }, "court"),
          Object.assign(btn(c.active ? tr("Changer…") : tr("Choisir…"), () => copie(), "court"), {disabled: c.en_cours})], h("span", {class: `aide ${c.niveau}`}, c.texte)),
        L1(tr("Restaurer une sauvegarde"), btn(tr("Restaurer…"), restaurer, "court"), tr("Remplace les données actuelles, qui sont mises de côté")),
        L1(tr("Importer des achats"), btn(tr("Importer…"), async () => montrerAvis(await api("importer")), "court"), tr("Depuis un fichier CSV"))),
        etatSauvegarde, [d.sauvegardes], [tr("Avec le mot de passe activé, la sauvegarde complète est chiffrée : pour la restaurer, il faudra le mot de passe (ou la clé de secours) en vigueur au moment de la sauvegarde.")]),
      groupe(tr("Garanties"), L1(tr("Prévenir avant la fin"), choix([[0, tr("Jamais")], [7, tr("1 semaine avant")], [30, tr("1 mois avant")], [90, tr("3 mois avant")]], d.alerte, regler("alerte"), tr("Prévenir avant la fin")), tr("Notification au démarrage de Windows, même appli fermée. Le nom de l'objet n'y figure pas."))),
      h("div", {class: "pile", style: {gap: "12px"}}, avecNotes(groupe(tr("Sécurité"), L1(tr("Verrouiller automatiquement après"), choix([[5, tr("5 minutes")], [15, tr("15 minutes")], [30, tr("30 minutes")], [0, tr("Jamais")]], d.verrou_minutes, regler("verrou_minutes"), tr("Verrouiller automatiquement après")), tr("Sans clavier ni souris")),
        L1(tr("Verrouillage"), btn(tr("Verrouiller maintenant"), () => api("verrouiller"), "court"), tr("Verrouillée, l'appli n'affiche plus rien jusqu'au mot de passe")),
        L1(tr("Clé de secours"), btn(tr("Créer une nouvelle clé de secours…"), nouvelleCle, "court"), tr("Perdue, ou peut-être vue par quelqu'un ? L'ancienne ne marchera plus"))),
        [tr("Mot de passe activé : la base, les factures, les photos, les documents, les pièces jointes, les caches et les sauvegardes sont chiffrés sur le disque (AES-256)."), "ok"], [AVERTISSEMENT()]),
        cle && h("div", {class: "carte", style: {padding: "18px"}}, cleSecours(cle, oui => { if (oui) setTimeout(() => { cle = null; charger(); }, 600); })), plier("mdp", tr("Changer le mot de passe"), changerMdp())),
      avecNotes(groupe(tr("Lecture des factures"), L1(tr("Créer les achats automatiquement"), interrupteur(d.factures_auto, regler("factures_auto"), tr("Créer les achats automatiquement")), tr("Seulement quand tous les contrôles sont bons. Sinon, la facture va dans « À vérifier ».")),
        L1(tr("Moyen de paiement par défaut"), choix(d.paiements, d.paiement_defaut, regler("paiement_defaut"), tr("Moyen de paiement par défaut")), tr("Utilisé quand la facture n'en indique pas (marqué « supposé » dans la fiche)")),
        L1(tr("« Lot de 4 » sur la facture"), choix([["quantite", tr("Une fiche avec la quantité")], ["objets", tr("Une fiche par objet")]], d.lots_mode, regler("lots_mode"), tr("« Lot de 4 » sur la facture")), tr("Quantité 4 sur une fiche, ou 4 fiches"))),
        d.ocr, [tr("Les PDF sont lus directement ; les images et les PDF scannés passent par la reconnaissance de caractères. Tout se fait sur ce PC, rien n'est envoyé sur Internet.")],
        [tr("Contrôles : magasin trouvé, date valide, total égal à la somme des lignes, chaque chiffre retrouvé dans la facture, pas de doublon. Chaque création automatique peut être annulée depuis la fiche de l'achat.")]),
      plier("categories", tr("Catégories d'achats"), categories(d.categories)), h("p", {class: "aide note"}, d.version));
  }
  const enSaisie = () => { const e = document.activeElement; return corps.contains(e) && e.matches("input,textarea"); }; // vrai aussi quand une autre appli est devant
  return () => { if (!enSaisie()) return charger(true); };
}};
quand("reglages", () => { if (pageActuelle?.nom === "reglages") PAGES.reglages.rafraichir(); });
