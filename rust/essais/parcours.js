// Parcours complet dans la vraie fenêtre (dossier d'essai seulement). Lancé par essais/fenetre.mjs ; rend la liste des contrôles ratés.
const rates = [], notes = [], ok = (nom, x) => { if (!x) rates.push(nom); }, T = document.body;
const B = (t, r = pageActuelle.couches.at(-1) || pageActuelle) => [...r.querySelectorAll("button")].filter(b => b.offsetParent && !b.disabled && b.textContent.trim() === t).at(-1);
const clic = async (t, ms = 500) => { const b = B(t); ok(`bouton « ${t} »`, b); b?.click(); await W(ms); };
const ecrire = (e, v) => { e.focus(); e.value = v; e.dispatchEvent(new Event("input", {bubbles: true})); e.dispatchEvent(new Event("change", {bubbles: true})); };
const C = nom => [...(pageActuelle.couches.at(-1) || pageActuelle).querySelectorAll("input,textarea,button")].filter(e => (e.getAttribute("aria-label") || "").startsWith(nom)).at(0);
const lister = async (f = {}) => (await api("achats", {filtres: f, tri: "", vue: ""})).lignes;
const messages = () => $("#messages").innerText;
window.onerror = m => rates.push("ERREUR " + m);
addEventListener("unhandledrejection", e => { if (!muette(e.reason)) rates.push("ERREUR " + (e.reason?.message || e.reason)); });
if (!$("#ecran").hidden) { $("#ecran input").value = "essai rouge vélo 42 !"; $("#ecran .btn.go").click(); await W(2500); }

// Recherche, filtres, tri
const avant = (await lister()).length;
ecrire($("#p-accueil .grand input"), "s"); await W(500);
ok("recherche de l'accueil ouvre Achats", pageActuelle.nom === "achats" && $("#p-achats .grand input").value === "s" && document.activeElement === $("#p-achats .grand input"));
ecrire($("#p-achats .grand input"), "sony"); await W(400);
const vus1 = [...document.querySelectorAll("#p-achats .li .n")].map(e => e.textContent); ok("recherche sony", vus1.length > 0 && vus1.length < avant && vus1.every(x => /sony/i.test(x)));
ecrire($("#p-achats .grand input"), "zzz"); await W(400); ok("aucun résultat", $("#p-achats .vide")); await clic("Effacer les filtres"); ok("filtres effacés", document.querySelectorAll("#p-achats .li").length === avant);
const cat = document.querySelectorAll("#p-achats .barre .choix")[0]; cat.click(); await W(150); menuOuvert.menu.querySelectorAll("button")[2].click(); await W(500);
ok("filtre catégorie", document.querySelectorAll("#p-achats .li").length < avant && cat.textContent.trim() === menuNom()); function menuNom() { return cat.options[2][1]; } await clic("Effacer les filtres");

// Nouvel achat, avec toutes les saisies
ouvrirFiche(); await W(700); await clic("Enregistrer"); ok("nom obligatoire", $(".alerte")?.innerText.includes("nom est obligatoire")); await clic("OK");
ecrire(C("Nom *"), "Lampe d'essai"); ecrire(C("Prix TTC"), "1 234.5"); await W(300); ok("montant mis en forme", C("Prix TTC").value === "1234,50" || (notes.push(C("Prix TTC").value), C("Prix TTC").value.endsWith("234,50")));
ecrire(C("Date d'achat"), "15/03/2026"); ecrire(C("Magasin"), "Boutique d'essai"); ecrire(C("Quantité achetée"), "2"); fermerMenu(); C("Achat en ligne").click();
await W(400); ok("garantie calculée", $(".feuille .dessus").innerText.includes("15/03/2028") && $(".feuille .dessus strong").textContent.includes("234,50"));
await clic("Enregistrer", 900); const [x] = await lister({recherche: "lampe d'essai"}); ok("achat créé", x && x.detail.includes("Boutique d'essai")); 
const f1 = await api("fiche", {id: x.id}); ok("champs gardés", f1.champs.quantite === "2" && f1.champs.en_ligne === true && f1.champs.date_achat === "15/03/2026" && f1.champs.prix_ttc.replace(/\s/g, "") === "1234,50");
// Modifier, dupliquer, supprimer, annuler
ouvrirFiche(x.id); await W(700); ecrire(C("Marque"), "Lumio"); C("Neuf ou occasion").click(); await W(150); menuOuvert.menu.querySelectorAll("button")[1].click(); await W(300); await clic("Enregistrer", 800);
const f2 = await api("fiche", {id: x.id}); ok("modifié", f2.champs.marque === "Lumio" && f2.champs.occasion === 1 && f2.champs.quantite === "2");
ouvrirFiche(x.id); await W(600); await clic("Dupliquer", 1200); ok("copie ouverte", $(".feuille h2")?.textContent.includes("Lampe d'essai")); await clic("Annuler"); ok("copie créée", (await lister({recherche: "lampe d'essai"})).length === 2);
ouvrirFiche(x.id); await W(600); await clic("Supprimer", 700); ok("supprimé", (await lister({recherche: "lampe d'essai"})).length === 1);
[...document.querySelectorAll("#messages .btn")].at(-1).click(); await W(900); ok("suppression annulée", (await lister({recherche: "lampe d'essai"})).length === 2 && (await api("fiche", {id: x.id})).champs.marque === "Lumio");
// Fichiers : photo puis facture (réponses données d'avance), retrait et annulation
ouvrirFiche(x.id); await W(600); await clic("Photos et factures", 300); await clic("Ajouter des photos…", 1200); ok("photo ajoutée", document.querySelectorAll(".feuille .photos button").length === 1); ok("vignette lisible", $(".feuille .photos img")?.naturalWidth > 0);
await clic("Ajouter une facture…", 1200); ok("facture jointe", document.querySelectorAll(".feuille .li").length === 1); $(".feuille .li").click(); await W(1200); ok("facture affichée", dessus().querySelector(".vue img")?.naturalWidth > 200); dessus().fermer(); await W(200);
await clic("Annuler");
// Panne, SAV
ouvrirPanne(x.id); await W(700); ecrire(C("Que se passe"), "ne s'allume plus"); ok("message complété", C("Message pour").value.includes("ne s'allume plus")); ecrire(C("Que se passe"), "clignote"); ok("message remplacé", C("Message pour").value.includes("clignote") && !C("Message pour").value.includes("ne s'allume plus")); dessus().fermer();
ouvrirSav({achat: x.id}); await W(600); ecrire(C("Description"), "Clignote"); await clic("Enregistrer", 1200); ok("dossier SAV rouvert après création", $(".feuille h2")?.textContent === "Dossier SAV"); ecrire(C("Ajouter une note"), "Appelé le magasin"); await clic("Ajouter", 500); ok("note SAV", $(".feuille .lu").textContent.includes("Appelé le magasin")); await clic("Fermer");
ok("état en panne", (await api("fiche", {id: x.id})).champs.etat === "en panne");
// Réglages
await aller("reglages"); await W(500); const n0 = (await api("reglages")).categories.length;
$("#p-reglages .repli:last-of-type button"); [...document.querySelectorAll("#p-reglages .repli > button")].at(-1).click(); await W(500); await clic("Ajouter une catégorie", 700); const e = document.activeElement; ok("nom de catégorie modifiable", e.matches("#p-reglages input")); ecrire(e, "Catégorie d'essai"); e.blur(); await W(600);
const cats = (await api("reglages")).categories; ok("catégorie ajoutée", cats.length === n0 + 1 && cats.some(c => c[1] === "Catégorie d'essai"));
const c1 = [...document.querySelectorAll("#p-reglages .ligne[data-id]")].find(l => l.textContent === "Catégorie d'essai"); c1?.click(); await clic("Supprimer la catégorie", 700); ok("catégorie supprimée", (await api("reglages")).categories.length === n0);
await clic("Sauvegarder…", 2500); ok("sauvegarde faite", dessus()?.innerText || messages().includes("auvegarde")); notes.push(dessus()?.innerText); dessus()?.fermer();
api("theme", {nom: "clair"}); await W(500); ok("thème clair", racine.dataset.theme === "light"); 
// Exports
await aller("depenses"); await W(300); ouvrirExport("xlsx", 2026); await W(400); $(".feuille .sw").click(); await W(200); const m = document.querySelectorAll(".feuille input[type=password]"); ecrire(m[0], "court"); ecrire(m[1], "court"); await clic("Choisir l'emplacement…", 600); ok("mot de passe trop court refusé", $(".feuille .rouge:not([hidden])")?.textContent); ecrire(m[0], "export assez long 7"); ecrire(m[1], "export assez long 7"); await clic("Choisir l'emplacement…", 1500); notes.push(dessus()?.innerText); ok("export fait", dessus()?.matches(":has(.alerte)")); dessus()?.fermer();
// Verrouillage : plus rien à l'écran, puis mauvais mot de passe, puis le bon
$("#bas .fin").click(); await W(900); ok("verrouillée", !$("#ecran").hidden && $("#appli").hidden && !$("#main").children.length); let refus = 0; try { await api("achats", {filtres: {}}); } catch (z) { refus = z.genre === "verrouille"; } ok("données refusées une fois verrouillée", refus);
$("#ecran input").value = "mauvais mot"; $("#ecran .btn.go").click(); await W(1800); ok("mauvais mot de passe", $("#ecran").innerText.includes("Incorrect")); await W(300); $("#ecran input").value = "essai rouge vélo 42 !"; for (let k = 0; k < 12 && $("#ecran .btn.go")?.disabled; k++) await W(500); $("#ecran .btn.go").click(); await W(2500); ok("rouverte", $("#ecran").hidden && document.querySelectorAll("#p-accueil .li").length > 3);
const total = (await lister()).length; ok("un achat de plus, et sa copie", total === avant + 2);
return {rates, notes};
