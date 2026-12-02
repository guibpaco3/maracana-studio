// Orquestrador do componente: recebe argumentos do Streamlit, cria Editor + vistas 2D/3D e
// devolve as alterações ao Python (cores codificadas em base64, uint16 por cadeira).
import { Streamlit } from "./streamlit.js";
import { loadModel } from "./data.js";
import { Editor, decodeColors } from "./editor.js";
import { Tools } from "./tools.js";
import { UI } from "./ui.js";
import { View2D } from "./view2d.js";
import { View3D } from "./view3d.js";

const $ = (id) => document.getElementById(id);
const app = $("app");
const SID = Math.random().toString(36).slice(2);
let model = null, ed = null, v2 = null, v3 = null, ui = null, tools = null;
let loading = null, appliedRev = null, mode = null, seq = 0, syncTimer = 0, pendingReq = [];
let lastArgs = null;

function send(kind, extra) {
  seq += 1;
  Streamlit.setValue({ sid: SID, seq, kind, ...extra });
}
function syncNow() {
  clearTimeout(syncTimer); syncTimer = 0;
  if (!ed || mode !== "editor") return;
  send("sync", { palette: ed.palette.slice(1), colors: ed.encode(), requests: pendingReq.splice(0) });
}
function scheduleSync(delay = 450) { clearTimeout(syncTimer); syncTimer = setTimeout(syncNow, delay); }

function seg(id, cb) {
  const box = $(id);
  box.addEventListener("click", (e) => {
    const b = e.target.closest("button"); if (!b) return;
    box.querySelectorAll("button").forEach((q) => q.classList.toggle("on", q === b));
    cb(b.dataset.v);
  });
}
function setSeg(id, v) { $(id).querySelectorAll("button").forEach((q) => q.classList.toggle("on", q.dataset.v === v)); }

async function init(args) {
  $("loading-text").textContent = "Carregando a geometria do Maracanã…";
  model = await loadModel("./data/", args.hash);
  ed = new Editor(model);
  mode = args.mode === "home" ? "home" : "editor";
  ed.mode = mode;
  app.className = `mode-${mode} layout-split`;
  const hooks = {
    onHover(i, where) {
      const txt = i >= 0 ? model.seatInfo(i) + (mode === "editor" && i >= 0 && !ed.editable[i] ? " · fora dos setores escolhidos" : "") : where === "2d" ? "Passe o mouse sobre uma cadeira" : hint3d();
      $(where === "2d" ? "hover2d" : "hover3d").textContent = txt;
    },
    request(r) { pendingReq.push(r); syncNow(); },
    zonesChanged(list) {
      ed.setZones(list); ui.refreshZones(); v2.refreshColors(null); v3.refreshColors(null);
      send("zones", { zones: list });
    },
  };
  ui = new UI(app, ed, hooks);
  tools = new Tools(ed, ui);
  ui.attach(tools);
  v2 = new View2D({ stage: $("stage2d"), canvas: $("c2d"), labels: $("labels2d"), rect: $("rect2d") }, model, ed, tools, hooks);
  v3 = new View3D({ stage: $("stage3d"), canvas: $("c3d"), rect: $("rect3d"), compass: $("compass") }, model, ed, tools, hooks);

  // ---- eventos do editor -> vistas
  ed.on("colors", (list) => { v2.refreshColors(list); v3.refreshColors(list); });
  ed.on("selection", (list) => { v2.refreshColors(list); v3.refreshColors(list); ui.refreshSelection(); });
  ed.on("editable", () => { if (v2.mode === "pano") v2.rebuild(true); else v2.refreshColors(null); v3.refreshColors(null); });
  ed.on("commit", (e) => { ui.refreshStats(); if (!e.external) scheduleSync(); });

  // ---- cabeçalhos
  seg("v2d-mode", (v) => v2.setMode(v));
  $("v2d-fit").onclick = () => v2.fit();
  $("v2d-zin").onclick = () => v2.zoom(1 / 1.3);
  $("v2d-zout").onclick = () => v2.zoom(1.3);
  seg("cam-mode", (v) => { v3.setCamera(v); $("hover3d").textContent = hint3d(); });
  seg("cam-dir", (v) => v3.setCamera(null, v));
  seg("light-mode", (v) => v3.setLighting(v));
  seg("i3d-mode", (v) => { v3.interact = v; $("hover3d").textContent = hint3d(); });
  let roof = 0;
  $("roof-btn").onclick = () => { roof = (roof + 1) % 3; ui.toast(v3.setRoof(roof)); };
  $("shot-btn").onclick = () => {
    const a = document.createElement("a");
    a.href = v3.snapshot(); a.download = "maracana-studio-3d.png";
    document.body.appendChild(a); a.click(); a.remove();
  };
  $("shot-send").onclick = () => { hooks.request({ type: "snapshot", png: v3.snapshot() }); ui.toast("Imagem 3D enviada ao projeto (página Projetos)"); };
  seg("layout-switch", (v) => { app.classList.remove("layout-split", "layout-2d", "layout-3d"); app.classList.add("layout-" + v); setTimeout(() => { v2.resize(); v3.resize(); }, 30); });

  if (mode === "home") {
    ui.buildHome();
    v2.mode = "plan"; setSeg("v2d-mode", "plan"); $("v2d-mode").style.display = "none";
    v3.setCamera("aerial", "S"); setSeg("cam-mode", "aerial"); setSeg("cam-dir", "S");
    v3.autoRotate = true;
  } else {
    ui.buildEditor();
    ui.keys(v2);
    if (!(args.zones || []).length) { v2.mode = "plan"; setSeg("v2d-mode", "plan"); }
  }
  ed.setZones(args.zones || []);
  if (mode === "home") ui.refreshZones();
  v2.rebuild(true);
  const loop = () => { v3.tick(); requestAnimationFrame(loop); };
  loop();
  $("loading").classList.add("hide");
}

function hint3d() {
  if (!v3) return "";
  if (mode === "home") return "Clique em uma cadeira para escolher o setor · arraste para girar";
  if (v3.interact === "paint") return "Modo pintura: botão esquerdo usa a ferramenta atual · botão direito gira a câmera";
  if (v3.interact === "select") return "Modo seleção: clique ou arraste um retângulo · botão direito gira a câmera";
  return v3.cam.mode === "fps" ? "Arraste para olhar ao redor · roda do mouse = zoom · setas giram" : "Arraste para orbitar · botão direito move · roda = distância";
}

async function onRender(args) {
  lastArgs = args;
  Streamlit.setHeight(args.height || 820);
  if (!model) {
    if (!loading) loading = init(args).catch((err) => { $("loading-text").textContent = "Erro ao carregar: " + err.message; console.error(err); });
    await loading;
    if (!model) return;
    args = lastArgs;
  }
  // zonas escolhidas
  const zones = args.zones || [];
  const zkey = zones.slice().sort().join(",");
  if (zkey !== [...ed.zonesSel].sort().join(",")) {
    ed.setZones(zones);
    if (mode === "home") ui.refreshZones();
  }
  // paletas disponíveis
  if (ui && args.palettes) ui.setPalettes(args.palettes);
  // cores vindas do Python (somente quando a revisão muda)
  if (mode === "editor" && args.rev !== appliedRev) {
    const arr = decodeColors(args.colors, model.n);
    if (arr) {
      const first = appliedRev === null;
      ed.applyExternal(args.palette || [], arr, first || !!args.reset_history);
      if (!first && !args.reset_history) ui.toast("Projeto atualizado");
    }
    appliedRev = args.rev;
    if (args.options && args.options.color) ui.setCurrent(args.options.color);
  }
  if (mode === "home") { v2.refreshColors(null); v3.refreshColors(null); }
}

Streamlit.onRender((args) => { onRender(args); });
Streamlit.ready();
window.addEventListener("beforeunload", () => { if (syncTimer) syncNow(); });
