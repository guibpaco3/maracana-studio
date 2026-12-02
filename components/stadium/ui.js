// Painel lateral, paleta, atalhos de teclado.
import { TOOLS } from "./tools.js";

const fmt = (n) => n.toLocaleString("pt-BR");
const HEX = /^#?([0-9a-fA-F]{6}|[0-9a-fA-F]{3})$/;
function normHex(v) {
  const m = HEX.exec((v || "").trim());
  if (!m) return null;
  let h = m[1];
  if (h.length === 3) h = h.split("").map((c) => c + c).join("");
  return "#" + h.toLowerCase();
}
function el(tag, attrs = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") e.className = v;
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (k === "html") e.innerHTML = v;
    else e.setAttribute(k, v);
  }
  for (const k of kids) if (k != null) e.append(k);
  return e;
}

export class UI {
  constructor(app, editor, hooks) {
    this.app = app; this.ed = editor; this.hooks = hooks;
    this.side = document.getElementById("side");
    this.palettes = [];
    this.palIdx = 0;
    this.myPalette = [];
  }
  attach(tools) { this.tools = tools; }

  toast(msg) {
    const t = document.getElementById("toast");
    t.textContent = msg; t.classList.add("show");
    clearTimeout(this._tt); this._tt = setTimeout(() => t.classList.remove("show"), 2200);
  }

  // ================================================================== modo editor
  buildEditor() {
    const s = this.side; s.innerHTML = "";
    // ferramentas
    this.toolBtns = {};
    const grid = el("div", { class: "tools" });
    for (const t of TOOLS) {
      const b = el("button", { class: "tool", title: `${t.name} (${t.key})`, onclick: () => this.setTool(t.id) },
        el("span", {}, t.icon), el("span", {}, t.name), el("span", { class: "k" }, t.key));
      this.toolBtns[t.id] = b; grid.append(b);
    }
    s.append(el("div", { class: "sec" }, el("h4", {}, "Ferramentas"), grid));
    // opções
    this.sizeLbl = el("span", { class: "kbd" }, "1");
    this.sizeRange = el("input", { type: "range", min: "1", max: "25", value: "1", oninput: (e) => this.setSize(+e.target.value) });
    this.granSeg = el("div", { class: "seg small" });
    for (const [v, n] of [["seat", "Cadeira"], ["row", "Fileira"], ["block", "Bloco"], ["zone", "Setor"]]) {
      this.granSeg.append(el("button", { "data-v": v, onclick: () => this.setGran(v) }, n));
    }
    this.optSize = el("div", { class: "row" }, el("label", {}, "Tamanho"), this.sizeRange, this.sizeLbl);
    this.optGran = el("div", { class: "row" }, el("label", {}, "Selecionar por"));
    this.optGran.append(this.granSeg);
    this.tipBox = el("div", { class: "tip" });
    s.append(el("div", { class: "sec" }, this.optSize, this.optGran, this.tipBox));
    // seleção
    this.selCount = el("span", { class: "grow", style: "text-align:right;text-transform:none;letter-spacing:0" }, "0");
    s.append(el("div", { class: "sec" }, el("h4", {}, "Seleção", this.selCount),
      el("div", { class: "btns" },
        el("button", { class: "btn pri", title: "Pintar seleção (F)", onclick: () => this.paintSelection() }, "Pintar seleção"),
        el("button", { class: "btn", title: "Apagar pintura da seleção (Delete)", onclick: () => this.eraseSelection() }, "Apagar"),
        el("button", { class: "btn", title: "Selecionar tudo (Ctrl+A)", onclick: () => this.ed.selectAll() }, "Tudo"),
        el("button", { class: "btn", title: "Inverter seleção", onclick: () => this.ed.invertSelection() }, "Inverter"),
        el("button", { class: "btn", title: "Limpar seleção (Esc)", onclick: () => this.ed.clearSelection() }, "Limpar"))));
    // cor atual
    this.curInput = el("input", { type: "color", value: this.ed.current, oninput: (e) => this.setCurrent(e.target.value, true) });
    this.curBig = el("div", { class: "big", style: `background:${this.ed.current}` }, this.curInput);
    this.curHex = el("input", { type: "text", value: this.ed.current, maxlength: "7", spellcheck: "false",
      onchange: (e) => { const h = normHex(e.target.value); if (h) this.setCurrent(h); else { this.toast("Cor hexadecimal inválida"); e.target.value = this.ed.current; } } });
    s.append(el("div", { class: "sec" }, el("h4", {}, "Cor atual"), el("div", { class: "cur" }, this.curBig, this.curHex)));
    // paletas
    this.palSelect = el("select", { class: "inp", onchange: (e) => { this.palIdx = +e.target.value; this.renderPalette(); } });
    this.palSw = el("div", { class: "sw-grid" });
    this.mySw = el("div", { class: "sw-grid" });
    this.palName = el("input", { class: "inp", placeholder: "Nome da paleta", maxlength: "40" });
    s.append(el("div", { class: "sec" }, el("h4", {}, "Paletas"), this.palSelect, this.palSw,
      el("h4", { style: "margin-top:10px" }, "Minha paleta"),
      this.mySw,
      el("div", { class: "btns", style: "margin-top:6px" },
        el("button", { class: "btn", onclick: () => this.addToMine(this.ed.current) }, "+ Cor atual"),
        el("button", { class: "btn", onclick: () => { this.myPalette = this.ed.usage().list.map((u) => u.hex).slice(0, 24); this.renderMine(); } }, "Usar cores do mosaico"),
        el("button", { class: "btn", onclick: () => { this.myPalette = []; this.renderMine(); } }, "Limpar")),
      el("div", { class: "row" }, this.palName,
        el("button", { class: "btn pri", onclick: () => this.saveMine() }, "Salvar"))));
    // cores em uso
    this.usageBox = el("div", { class: "usage" });
    s.append(el("div", { class: "sec" }, el("h4", {}, "Cores em uso"), this.usageBox));
    // progresso
    this.statBox = el("div", { class: "stat" });
    s.append(el("div", { class: "sec" }, el("h4", {}, "Progresso"), this.statBox));
    // histórico
    this.undoBtn = el("button", { class: "btn", onclick: () => this.ed.undo() }, "↶ Desfazer");
    this.redoBtn = el("button", { class: "btn", onclick: () => this.ed.redo() }, "↷ Refazer");
    this.histLbl = el("div", { style: "color:var(--mut);font-size:11px;margin-top:4px" }, "");
    s.append(el("div", { class: "sec" }, el("h4", {}, "Histórico"), el("div", { class: "btns" }, this.undoBtn, this.redoBtn), this.histLbl));
    s.append(el("div", { class: "sec" }, el("h4", {}, "Atalhos"), el("div", { class: "tip", html:
      "<b>Ctrl+Z</b> desfazer · <b>Ctrl+Y</b> refazer<br><b>F</b> pintar seleção · <b>Del</b> apagar seleção<br><b>Esc</b> limpar seleção · <b>Ctrl+A</b> tudo<br><b>1-9</b> cores da paleta · <b>[ ]</b> tamanho<br><b>Espaço</b>/botão direito: mover · <b>0</b> enquadrar" })));
    this.setTool("drag");
    this.setGran("seat");
    this.renderPalette();
    this.renderMine();
    this.refreshStats();
  }

  setTool(id) {
    this.tools.tool = id;
    for (const [k, b] of Object.entries(this.toolBtns || {})) b.classList.toggle("on", k === id);
    const t = TOOLS.find((q) => q.id === id);
    if (this.tipBox) this.tipBox.textContent = t ? t.tip : "";
    if (this.optSize) this.optSize.style.display = id === "drag" || id === "eraser" ? "flex" : "none";
    if (this.optGran) this.optGran.style.display = id === "select" ? "flex" : "none";
  }
  setSize(v) { this.tools.size = Math.max(1, Math.min(25, v)); if (this.sizeRange) { this.sizeRange.value = this.tools.size; this.sizeLbl.textContent = this.tools.size; } }
  setGran(v) { this.tools.gran = v; this.granSeg && this.granSeg.querySelectorAll("button").forEach((b) => b.classList.toggle("on", b.dataset.v === v)); }
  setCurrent(hex, fromPicker) {
    const h = normHex(hex); if (!h) return;
    this.ed.current = h;
    if (this.curHex) { this.curHex.value = h; this.curBig.style.background = h; if (!fromPicker) this.curInput.value = h; }
    this.renderPalette(); this.renderMine();
  }
  paintSelection() {
    const l = this.ed.selectedList();
    if (!l.length) return this.toast("Nenhuma cadeira selecionada.");
    this.ed.paint(l, this.ed.current); this.ed.commit("Pintar seleção");
    this.toast(`${fmt(l.length)} cadeiras pintadas`);
  }
  eraseSelection() {
    const l = this.ed.selectedList();
    if (!l.length) return this.toast("Nenhuma cadeira selecionada.");
    this.ed.paint(l, null); this.ed.commit("Apagar seleção");
  }

  setPalettes(list) {
    const key = JSON.stringify(list);
    if (key === this._palKey) return;
    this._palKey = key;
    this.palettes = list;
    if (!this.palSelect) return;
    this.palSelect.innerHTML = "";
    list.forEach((p, i) => this.palSelect.append(el("option", { value: String(i) }, (p.saved ? "★ " : "") + p.name)));
    this.palIdx = Math.min(this.palIdx, Math.max(list.length - 1, 0));
    this.palSelect.value = String(this.palIdx);
    this.renderPalette();
  }
  _swatch(hex, i, onclick, onctx) {
    const sw = el("div", { class: "sw" + (hex === this.ed.current ? " on" : ""), title: hex + (i != null ? ` (tecla ${i + 1})` : ""), onclick });
    sw.style.background = hex;
    if (onctx) sw.addEventListener("contextmenu", (e) => { e.preventDefault(); onctx(); });
    if (i != null && i < 9) sw.append(el("small", {}, String(i + 1)));
    return sw;
  }
  renderPalette() {
    if (!this.palSw) return;
    this.palSw.innerHTML = "";
    const p = this.palettes[this.palIdx];
    if (!p) return;
    p.colors.forEach((h, i) => this.palSw.append(this._swatch(h, i, () => this.setCurrent(h))));
  }
  renderMine() {
    if (!this.mySw) return;
    this.mySw.innerHTML = "";
    if (!this.myPalette.length) this.mySw.append(el("span", { style: "color:var(--mut);font-size:12px" }, "Adicione cores para montar e salvar sua paleta."));
    this.myPalette.forEach((h) => this.mySw.append(this._swatch(h, null, () => this.setCurrent(h), () => { this.myPalette = this.myPalette.filter((q) => q !== h); this.renderMine(); })));
  }
  addToMine(h) { if (!this.myPalette.includes(h)) this.myPalette.push(h); this.renderMine(); }
  saveMine() {
    const name = this.palName.value.trim();
    if (!name) return this.toast("Dê um nome para a paleta.");
    if (!this.myPalette.length) return this.toast("A paleta está vazia.");
    this.hooks.request({ type: "save_palette", name, colors: this.myPalette.slice() });
    this.toast(`Paleta “${name}” enviada para salvar`);
    this.palName.value = "";
  }

  refreshStats() {
    if (!this.statBox) return;
    const u = this.ed.usage();
    const pct = u.editable ? (100 * u.paintedEd) / u.editable : 0;
    this.statBox.innerHTML = "";
    const tile = (lbl, val) => el("div", {}, lbl, el("b", {}, val));
    this.statBox.append(tile("Editáveis", fmt(u.editable)), tile("Pintadas", fmt(u.paintedEd)),
      tile("Preenchido", pct.toFixed(1) + "%"), tile("Cores", String(u.list.length)));
    this.usageBox.innerHTML = "";
    if (!u.list.length) this.usageBox.append(el("span", { style: "color:var(--mut);font-size:12px" }, "Nenhuma cadeira pintada ainda."));
    const max = u.list.length ? u.list[0].c : 1;
    for (const it of u.list.slice(0, 40)) {
      const bar = el("div", { class: "bar" }, el("i", { style: `width:${(100 * it.c) / max}%;background:${it.hex}` }));
      this.usageBox.append(el("div", { class: "u", title: `${it.hex}: ${fmt(it.c)} cadeiras (${((100 * it.c) / u.paintable).toFixed(2)}% do estádio)` },
        el("span", { class: "s", style: `background:${it.hex}`, onclick: () => this.setCurrent(it.hex) }), bar,
        el("span", { class: "n" }, fmt(it.c)),
        el("button", { title: "Selecionar cadeiras desta cor", onclick: () => this.ed.selectColor(it.k) }, "◎"),
        el("button", { title: "Trocar esta cor pela cor atual", onclick: () => this.replaceColor(it.hex) }, "⇄")));
    }
    this.selCount.textContent = fmt(this.ed.selCount);
    this.undoBtn.disabled = !this.ed.undoStack.length;
    this.redoBtn.disabled = !this.ed.redoStack.length;
    const last = this.ed.undoStack[this.ed.undoStack.length - 1];
    this.histLbl.textContent = last ? `Última ação: ${last.label} (${fmt(last.ids.length)} cadeiras)` : "Sem alterações nesta sessão.";
  }
  replaceColor(hex) {
    const m = this.ed.m, l = [];
    for (let i = 0; i < m.n; i++) if (this.ed.editable[i] && this.ed.idx[i] && this.ed.palette[this.ed.idx[i]] === hex) l.push(i);
    if (!l.length) return this.toast("Nenhuma cadeira editável com essa cor.");
    this.ed.paint(l, this.ed.current); this.ed.commit("Trocar cor");
    this.toast(`${fmt(l.length)} cadeiras trocadas para ${this.ed.current}`);
  }
  refreshSelection() { if (this.selCount) this.selCount.textContent = fmt(this.ed.selCount); }

  // ================================================================== modo início (escolha dos setores)
  buildHome() {
    const s = this.side; s.innerHTML = "";
    s.append(el("div", { class: "sec" }, el("h4", {}, "1 · Escolha os setores"),
      el("div", { class: "tip" }, "Clique nos setores da planta, no 3D ou na lista. Shift+clique escolhe o setor inteiro (todos os níveis).")));
    this.zoneBox = el("div", { class: "zone-list" });
    s.append(el("div", { class: "sec" }, this.zoneBox));
    s.append(el("div", { class: "sec btns" },
      el("button", { class: "btn", onclick: () => this.setZones(this.ed.m.zones.filter((z) => z.paintable).map((z) => z.code)) }, "Todos"),
      el("button", { class: "btn", onclick: () => this.setZones([]) }, "Nenhum")));
    this.homeStat = el("div", { class: "stat" });
    s.append(el("div", { class: "sec" }, el("h4", {}, "Seleção"), this.homeStat));
    this.refreshZones();
  }
  refreshZones() {
    if (!this.zoneBox) return;
    const m = this.ed.m;
    this.zoneBox.innerHTML = "";
    for (const sec of m.sectors) {
      const zs = m.zones.filter((z) => z.sector === sec);
      const head = el("div", { class: "sector", title: "Selecionar/remover o setor inteiro", onclick: () => this.toggleSector(sec) }, sec);
      this.zoneBox.append(head);
      for (const z of zs) {
        const cb = el("input", { type: "checkbox" });
        cb.checked = this.ed.zonesSel.has(z.code);
        cb.disabled = !z.paintable;
        cb.addEventListener("change", () => this.toggleZone(z.code));
        this.zoneBox.append(el("label", { class: z.paintable ? "" : "dis", title: z.paintable ? "" : "Área sem mosaico (camarotes/imprensa)" },
          cb, el("span", { class: "dot", style: `background:${z.color}` }), z.name, el("span", { class: "cnt" }, fmt(z.count))));
      }
    }
    let seats = 0;
    for (const z of m.zones) if (this.ed.zonesSel.has(z.code)) seats += z.count;
    this.homeStat.innerHTML = "";
    this.homeStat.append(el("div", {}, "Setores", el("b", {}, String(this.ed.zonesSel.size))), el("div", {}, "Cadeiras", el("b", {}, fmt(seats))));
  }
  setZones(list) { this.hooks.zonesChanged(list); }
  toggleZone(code) {
    const s = new Set(this.ed.zonesSel);
    s.has(code) ? s.delete(code) : s.add(code);
    this.setZones([...s]);
  }
  toggleSector(sec) {
    const zs = this.ed.m.zones.filter((z) => z.sector === sec && z.paintable).map((z) => z.code);
    const all = zs.every((c) => this.ed.zonesSel.has(c));
    const s = new Set(this.ed.zonesSel);
    zs.forEach((c) => (all ? s.delete(c) : s.add(c)));
    this.setZones([...s]);
  }
  toggleZoneOfSeat(i, wide) {
    const m = this.ed.m, z = m.zones[m.zone[i]];
    if (!z.paintable) return this.toast(`${z.name}: área sem mosaico`);
    if (wide) this.toggleSector(z.sector); else this.toggleZone(z.code);
  }

  // ================================================================== teclado
  keys(view2d) {
    window.addEventListener("keydown", (e) => {
      if (this.ed.mode === "home") return;
      const tag = (e.target.tagName || "").toLowerCase();
      if (tag === "input" || tag === "select" || tag === "textarea") return;
      const k = e.key.toLowerCase();
      const mod = e.ctrlKey || e.metaKey;
      if (mod && k === "z" && !e.shiftKey) { e.preventDefault(); this.ed.undo(); return; }
      if ((mod && k === "y") || (mod && e.shiftKey && k === "z")) { e.preventDefault(); this.ed.redo(); return; }
      if (mod && k === "a") { e.preventDefault(); this.ed.selectAll(); return; }
      if (mod) return;
      if (k === "f") return this.paintSelection();
      if (k === "delete" || k === "backspace") return this.eraseSelection();
      if (k === "escape") return this.ed.clearSelection();
      if (k === "[") return this.setSize(this.tools.size - 1);
      if (k === "]") return this.setSize(this.tools.size + 1);
      if (k === "0") return view2d.fit();
      if (/^[1-9]$/.test(k)) {
        const p = this.palettes[this.palIdx];
        const h = p && p.colors[+k - 1];
        if (h) this.setCurrent(h);
        return;
      }
      const t = TOOLS.find((q) => q.key.toLowerCase() === k);
      if (t) this.setTool(t.id);
    });
  }
}
