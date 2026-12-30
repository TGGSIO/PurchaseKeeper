// Pilote la vraie fenêtre : node essais/fenetre.mjs <dossier> <réponses JSON> <script.js> <photo.png> [langue] [thème]
// Le script est exécuté dans la page (avec W(ms) pour attendre) ; ce qu'il renvoie est affiché.
import {spawn} from "node:child_process";
import {readFileSync, writeFileSync} from "node:fs";
const [, , dossier, reponses, script, photo, langue] = process.argv, port = 9300 + Math.floor(Math.random() * 500);
const exe = process.env.PK_EXE || `${process.env.CARGO_TARGET_DIR || "target"}/debug/PurchaseKeeper.exe`;
const p = spawn(exe, [], {env: {...process.env, INVENTAIRE_DOSSIER: dossier, PK_PORT: port, ...(process.env.PK_EXE ? {WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS: `--remote-debugging-port=${port}`} : {}), PK_REPONSES: reponses, ...(langue ? {INVENTAIRE_LANGUE: langue} : {})}, stdio: "inherit"});
const fin = setTimeout(() => { console.log("trop long"); p.kill(); process.exit(1); }, 80000);
const W = ms => new Promise(f => setTimeout(f, ms));
let s, n = 0, attente = new Map(), ancienne;
const cmd = (method, params = {}) => new Promise(f => { attente.set(++n, f); s.send(JSON.stringify({id: n, method, params})); });
// DEPOSER(x, y, [chemins]) dans un script : fichiers glissés depuis l'Explorateur
async function deposer({x, y, files}) {
  for (const type of ["dragEnter", "dragOver", "drop"]) { await cmd("Input.dispatchDragEvent", {type, x, y, data: {items: [], files, dragOperationsMask: 1}}); await W(120); }
}
async function joindre() {
  let page;
  for (let k = 0; k < 60 && !page; k++) { await W(250); try { page = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find(x => x.type === "page" && x.url.includes("index.html") && x.id !== ancienne); } catch {} }
  if (!page) { console.log("fenêtre introuvable"); p.kill(); process.exit(1); }
  ancienne = page.id;
  s = new WebSocket(page.webSocketDebuggerUrl);
  s.onmessage = m => { const d = JSON.parse(m.data); if (d.id) { attente.get(d.id)?.(d.result ?? d.error); attente.delete(d.id); } else if (d.method === "Runtime.bindingCalled" && d.params.payload.startsWith("{")) deposer(JSON.parse(d.params.payload));
    else if (d.method === "Runtime.bindingCalled") cmd("Page.captureScreenshot").then(r => { writeFileSync(`${process.env.PK_PHOTOS}/${d.params.payload}.png`, Buffer.from(r.data, "base64")); cmd("Runtime.evaluate", {expression: "priseFaite()"}); });
    else if (d.method === "Runtime.exceptionThrown") console.log("ERREUR", d.params.exceptionDetails.exception?.description || d.params.exceptionDetails.text); };
  await new Promise(f => { s.onopen = f; });
  await cmd("Runtime.enable");
  await cmd("Runtime.addBinding", {name: "prendre"}); // PHOTO("nom") dans un script : photo dans le dossier PK_PHOTOS
  await cmd("Emulation.setFocusEmulationEnabled", {enabled: true}); // comme si la fenêtre était au premier plan
  await W(1200);
}
for (const partie of readFileSync(script, "utf8").split("//// RELANCE")) {
  await joindre();
  const coupee = new Promise(f => { s.onclose = () => f({result: {value: "(redémarre)"}}); });
  const r = await Promise.race([coupee, cmd("Runtime.evaluate", {expression: `(async()=>{const W=ms=>new Promise(f=>setTimeout(f,ms)),DEPOSER=(x,y,files)=>prendre(JSON.stringify({x,y,files})),PHOTO=nom=>new Promise(f=>{window.priseFaite=f;prendre(nom);});${partie}})()`, awaitPromise: true, returnByValue: true})]);
  console.log(r.exceptionDetails ? "ARRÊT " + r.exceptionDetails.exception?.description : JSON.stringify(r.result?.value ?? r, null, 1));
  if (r.result?.value !== "(redémarre)") break;
}
if (photo) writeFileSync(photo, Buffer.from((await cmd("Page.captureScreenshot")).data, "base64"));
const fermee = new Promise(f => { s.onclose = f; });
cmd("Runtime.evaluate", {expression: "api('fen_fermer')"});
await Promise.race([fermee, W(6000).then(() => { console.log("ne s'est pas fermée seule"); p.kill(); })]);
await W(800);
clearTimeout(fin);
process.exit(0);
