// Prueba de la interfaz en un navegador simulado (opcional): npm i jsdom && python publish_static.py site && node tests/web/reach_ui.js site
// Espera un sitio generado con un perfil con alcance (profile.json › reach) y las actividades de ejemplo del README.
const { JSDOM } = require("jsdom"); const fs = require("fs"), path = require("path");
const dir = process.argv[2]; let fails = 0;
const ok = (c, m) => { if (!c) { fails++; console.error("FALLA:", m); } else console.log("ok  ", m); };
const tick = () => new Promise(r => setTimeout(r, 120));
(async () => {
  const html = fs.readFileSync(path.join(dir, "index.html"), "utf8");
  const dom = new JSDOM(html, { runScripts: "dangerously", url: "https://x.test/rua/", pretendToBeVisual: true,
    beforeParse(w) { w.fetch = f => Promise.resolve({ json: () => Promise.resolve(JSON.parse(fs.readFileSync(path.join(dir, f), "utf8"))) }); } });
  const d = dom.window.document, W = dom.window; await tick();
  const titles = () => [...d.querySelectorAll("#list h3")].map(h => h.textContent);
  const heads = () => [...d.querySelectorAll("#list h2")].map(h => h.textContent);
  const prof = JSON.parse(fs.readFileSync(path.join(dir, "profile.json"), "utf8"));
  ok(!d.getElementById("reach").hidden && d.getElementById("mine").hidden, "panel «Hasta dónde voy» visible y «Mis intereses» oculto");
  ok(d.getElementById("example").hidden, "sin banner de ejemplo (es tu configuración)");
  ok(heads()[0].startsWith("Artistas que sigues (2)"), "primera sección: artistas que sigues (" + heads().join(" | ") + ")");
  ok(titles().includes("Hard GZ en concierto") && d.body.textContent.includes("9 km"), "Hard GZ aparece con su distancia (9 km) a la ancla más cercana");
  ok(!titles().includes("Rap en O Carballiño") && !titles().includes("Rap en Verín (lejos)") && !titles().includes("Rap en A Coruña"), "lo que queda fuera de alcance no aparece");
  ok(!titles().includes("Obra de teatro en Vigo"), "lo que no te interesa no se publica");
  ok(heads().some(h => h.startsWith("Por descubrir")), "sección «Por descubrir» (sala afín)");
  ok(d.querySelector(".why") && /Sigues a/.test(d.body.textContent), "cada tarjeta explica por qué aparece");
  // 1. mostrar también lo de fuera de alcance
  const far = [...d.querySelectorAll("#reachBox label")].find(l => /fuera de alcance/.test(l.textContent)).querySelector("input");
  far.checked = true; far.dispatchEvent(new W.Event("change")); await tick();
  ok(titles().includes("Rap en Verín (lejos)") && d.querySelectorAll(".card.out").length === 3, "con «mostrar fuera de alcance» salen 3 atenuadas");
  ok(/FUERA DE ALCANCE/.test(d.body.textContent), "etiqueta «FUERA DE ALCANCE»");
  far.checked = false; far.dispatchEvent(new W.Event("change")); await tick();
  // 2. el deslizador amplía el radio: O Carballiño está a ~20,6 km de Ourense; radio = 25 × época × ajuste
  const rg = d.querySelector("#reachBox input[type=range]"); const season = prof.reach.season_factor;
  rg.value = String(Math.min(3, Math.ceil((20.6 / (25 * season)) * 10) / 10 + 0.1)); rg.dispatchEvent(new W.Event("input")); await tick();
  ok(titles().includes("Rap en O Carballiño"), "subir el ajuste (×" + rg.value + ") hace entrar O Carballiño");
  ok(!titles().includes("Rap en Verín (lejos)"), "…pero no Verín (56 km): sigue fuera");
  rg.value = "1"; rg.dispatchEvent(new W.Event("input")); await tick();
  ok(!titles().includes("Rap en O Carballiño"), "volver a ×1 lo deja fuera otra vez");
  // 3. modo escapada: activa la ancla A Coruña y duplica
  const sel = d.querySelector("#reachBox select"); sel.value = "escapada"; sel.dispatchEvent(new W.Event("change")); await tick();
  ok(titles().includes("Rap en A Coruña"), "modo «escapada»: entra Rap en A Coruña (ancla extra + ×2)");
  ok(titles().includes("Rap en O Carballiño"), "modo «escapada»: también O Carballiño (×2)");
  ok(/escapada/.test(d.getElementById("reachBox").textContent) && /A Coruña/.test(d.getElementById("reachBox").textContent), "el resumen nombra las anclas activas");
  // 4. niveles de interés
  const lab = [...d.querySelectorAll("#reachBox label")].find(l => /Para ti/.test(l.textContent)).querySelector("input");
  lab.checked = false; lab.dispatchEvent(new W.Event("change")); await tick();
  ok(!heads().some(h => h.startsWith("Para ti")) && titles().includes("Hard GZ en concierto"), "desmarcar «Para ti» oculta ese nivel y deja los seguidos");
  // 5. persistencia
  const saved = JSON.parse(W.localStorage.getItem("rua.reach.v1"));
  ok(saved.mode === "escapada" && saved.tiers.affine === false, "la elección se guarda en el navegador");
  console.log(fails ? `\n${fails} FALLOS` : "\ntodo correcto"); process.exit(fails ? 1 : 0);
})();
