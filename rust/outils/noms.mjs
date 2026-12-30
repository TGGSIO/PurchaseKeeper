// Noms employés mais jamais déclarés dans web/js (hors chaînes, commentaires et propriétés) : node outils/noms.mjs
import {readFileSync, readdirSync} from "node:fs";
const tous = readdirSync("web/js").filter(f => f !== "dossier.js").map(f => readFileSync("web/js/" + f, "utf8")).join("\n");
const nu = s => { let r = "", i = 0; const pile = [];        // retire chaînes et commentaires, garde le code des ${}
  while (i < s.length) { const c = s[i], d = s.slice(i, i + 2);
    if (pile.at(-1) === "`") { if (c === "\\") i += 2; else if (d === "${") { pile.push("$"); r += " "; i += 2; } else { if (c === "`") pile.pop(); i++; } continue; }
    if (d === "//") { while (i < s.length && s[i] !== "\n") i++; continue; }
    if (d === "/*") { i = s.indexOf("*/", i) + 2; continue; }
    if (c === '"' || c === "'") { i++; while (s[i] !== c) i += s[i] === "\\" ? 2 : 1; i++; r += '""'; continue; }
    if (c === "/" && /[(,=:!&|?{;]\s*$/.test(r)) { i++; let cl = false; while (s[i] !== "/" || cl) { if (s[i] === "\\") i++; else if (s[i] === "[") cl = true; else if (s[i] === "]") cl = false; i++; } i++; while (/[a-z]/.test(s[i])) i++; r += " 0 "; continue; }
    if (c === "`") { pile.push("`"); r += " "; i++; continue; }
    if (c === "{") pile.push("{"); else if (c === "}") { if (pile.pop() === "$") { r += " "; i++; continue; } }
    r += c; i++; }
  return r; };
const code = nu(tous), declares = new Set();
for (const m of code.matchAll(/\b(?:const|let|var|function\*?|class)\s+([\w$]+)/g)) declares.add(m[1]);
for (const m of code.matchAll(/(?:const|let|,)\s*[\[{]([^=;()]*)[\]}]\s*(?:=|of)/g)) m[1].match(/[\w$]+/g)?.forEach(x => declares.add(x));
for (const m of code.matchAll(/\b(?:const|let)\b([^;]*)/g)) for (const x of m[1].matchAll(/(?:^|,)\s*([\w$]+)\s*(?==(?!=)|,|$)/g)) declares.add(x[1]);
for (const m of code.matchAll(/([\w$]+)\s*=>/g)) declares.add(m[1]);
for (const m of code.matchAll(/\(([^()]*(?:\([^()]*\)[^()]*)*)\)\s*(?:=>|\{)/g)) m[1].match(/[\w$]+/g)?.forEach(x => declares.add(x));
const mots = new Set("if else for while do return await async new typeof instanceof in of case break continue switch default try catch finally throw function const let var null true false undefined this void delete yield class static extends super Infinity NaN".split(" "));
const absents = new Map();
for (const m of code.matchAll(/(?<![\w$.])(?<!\.\s)([A-Za-z_$][\w$]*)(?![\w$])(?!\s*:(?!:))/g)) { const x = m[1]; if (!mots.has(x) && !declares.has(x) && !(x in globalThis)) absents.set(x, (absents.get(x) || 0) + 1); }
console.log([...absents].map(([x, n]) => `${x}(${n})`).join(" "));
