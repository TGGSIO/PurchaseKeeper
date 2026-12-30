const rates = [], notes = [], ok = (nom, x) => { if (!x) rates.push(nom); };
const B = t => [...(pageActuelle?.couches.at(-1) || pageActuelle || document).querySelectorAll("button")].filter(b => b.offsetParent && !b.disabled && b.textContent.trim() === t).at(-1) || [...document.querySelectorAll("#ecran button")].find(b => !b.disabled && b.textContent.trim() === t);
const clic = async (t, ms = 500) => { const b = B(t); ok(`bouton « ${t} »`, b); b?.click(); await W(ms); };
const ecrire = (e, v) => { e.focus(); e.value = v; e.dispatchEvent(new Event("input", {bubbles: true})); e.dispatchEvent(new Event("change", {bubbles: true})); };
const nombre = async () => (await api("achats", {filtres: {}, tri: "", vue: ""})).lignes.length;
addEventListener("unhandledrejection", e => { if (!muette(e.reason)) rates.push("ERREUR " + (e.reason?.message || e.reason)); });
const M1 = "essai rouge vélo 42 !", M2 = "second essai violet 7", M3 = "troisième essai gris 9";
$("#ecran input").value = M1; $("#ecran .btn.go").click(); await W(2500);
await api("regler", {cle: "factures_auto", valeur: true}); const n0 = await nombre();
await aller("reglages"); await W(400); await clic("Importer…", 900); const imp = [...document.querySelectorAll(".alerte, #messages .avis, #messages > *")].map(e => e.innerText).join("|"); notes.push(imp); ok("import CSV", await nombre() === n0 + 2); dessus()?.fermer(); await W(200);
await clic("Sauvegarder…", 2500); dessus()?.fermer(); await W(200);
// Facture en image, lue par la reconnaissance de texte
await aller("factures"); await W(400); await clic("Choisir des fichiers", 300); for (let k = 0; k < 50 && !dessus() && !/facture2/.test($("#messages").innerText); k++) await W(300); notes.push((dessus() || $("#messages")).innerText); ok("facture en image lue", await nombre() > n0 + 2); dessus()?.fermer(); await W(200);
// Mot de passe
await aller("reglages"); await W(400); [...document.querySelectorAll("#p-reglages .repli > button")].find(b => b.textContent.includes("mot de passe")).click(); await W(200);
const mdp = () => [...document.querySelectorAll("#p-reglages input[type=password]")]; ecrire(mdp()[0], "faux mot de passe"); ecrire(mdp()[1], M2); ecrire(mdp()[2], M2); await clic("Changer le mot de passe", 2000); ok("ancien mot de passe faux refusé", $("#p-reglages .repli .rouge:not([hidden])")); notes.push($("#p-reglages .repli .rouge")?.textContent);
ecrire(mdp()[0], M1); ecrire(mdp()[1], M2); ecrire(mdp()[2], M2); await clic("Changer le mot de passe", 2500); ok("mot de passe changé", $("#p-reglages .repli .ok")); notes.push($("#p-reglages .repli .ok")?.textContent);
await clic("Créer une nouvelle clé de secours…"); await clic("Créer la nouvelle clé", 2000); const cle = $("#p-reglages .cle").textContent; ok("clé affichée", /^([A-Z0-9]{4}-){6}[A-Z0-9]{4}$/.test(cle));
// Verrouillage avec une feuille ouverte, puis clé de secours
await aller("achats"); ouvrirFiche((await api("achats", {filtres: {}})).lignes[0].id); await W(700); await api("verrouiller"); await W(700); ok("feuille retirée", !document.querySelector(".feuille") && !$("#ecran").hidden);
$("#ecran input").value = M1; $("#ecran .btn.go").click(); await W(1500); ok("ancien mot de passe refusé", !$("#ecran").hidden);
await clic("Mot de passe oublié ? Utiliser la clé de secours"); const c = document.querySelectorAll("#ecran input.txt"); ecrire(c[0], "AAAA-BBBB-CCCC-DDDD-EEEE-FFFF-GGGG"); ecrire(c[1], M3); ecrire(c[2], M3); await clic("Choisir ce nouveau mot de passe", 1500); ok("fausse clé refusée", !$("#ecran").hidden); notes.push([...document.querySelectorAll("#ecran p")].at(-1).textContent);
for (let k = 0; k < 20 && !B("Choisir ce nouveau mot de passe"); k++) await W(500); ecrire(c[0], cle.toLowerCase().replaceAll("-", " ")); await clic("Choisir ce nouveau mot de passe", 3000); ok("ouverte avec la clé", $("#ecran").hidden);
// Restauration : la sauvegarde a été faite avec le premier mot de passe
const avant = await nombre(); await aller("reglages"); await W(400); await clic("Restaurer…", 700); ecrire($(".feuille input"), "mauvais"); await clic("Continuer", 2000); ok("sauvegarde : mauvais mot de passe", $(".alerte")?.innerText.includes("incorrect")); dessus()?.fermer(); await W(300); dessus()?.fermer(); await W(200);
notes.push({avant, rates}); if (rates.length) return notes;
await clic("Restaurer…", 700); ecrire($(".feuille input"), M1); await clic("Continuer", 2000); console.log("x"); B("Restaurer").click(); await W(20000); return {rates, notes};
//// RELANCE
const n = () => api("achats", {filtres: {}}).then(d => d.lignes.length), r = [document.querySelector("#ecran h2").textContent, document.querySelector("#ecran").innerText.slice(0, 400)];
$("#ecran input").value = "troisième essai gris 9"; $("#ecran .btn.go").click(); await W(3000); r.push($("#ecran").hidden, await n(), $("#messages").innerText);
const l = (await api("achats", {filtres: {}})).lignes; r.push(l.filter(x => /importé/.test(x.nom)).length); await aller("factures"); await W(800); return r;
