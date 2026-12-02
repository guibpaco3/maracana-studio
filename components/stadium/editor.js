// Núcleo do editor: UMA estrutura de cores/seleção compartilhada por todas as vistas.
import * as THREE from "./vendor/three.module.min.js";

const _c = new THREE.Color();
function lin(hex) { _c.set(hex); return [_c.r, _c.g, _c.b]; }

export class Editor {
  constructor(model) {
    this.m = model;
    const n = model.n;
    this.idx = new Uint16Array(n);        // 0 = sem pintura; k -> palette[k]
    this.palette = [null];
    this.sel = new Uint8Array(n);
    this.selCount = 0;
    this.editable = new Uint8Array(n);
    this.zonesSel = new Set();
    this.undoStack = [];
    this.redoStack = [];
    this.pending = null;
    this.current = "#7a1131";
    this.mode = "editor";
    this.listeners = {};
    this.linCache = [null];
    this.baseLin = lin(model.meta.default_seat_color);
    this.unavLin = lin(model.meta.unavailable_seat_color);
    this.selLin = lin("#22e6ff");
    this.zoneLin = model.zones.map((z) => lin(z.color));
    this.tmp = [0, 0, 0];
    this.setZones([]);
  }

  on(ev, fn) { (this.listeners[ev] ||= []).push(fn); }
  emit(ev, data) { (this.listeners[ev] || []).forEach((fn) => fn(data)); }

  // ----------------------------------------------------------- zonas editáveis
  setZones(codes) {
    this.zonesSel = new Set(codes || []);
    const m = this.m;
    const zoneOk = m.zones.map((z) => this.zonesSel.size === 0 || this.zonesSel.has(z.code));
    for (let i = 0; i < m.n; i++) this.editable[i] = m.paintable[i] && zoneOk[m.zone[i]] ? 1 : 0;
    // seleção não pode conter cadeiras não editáveis
    let changed = false;
    for (let i = 0; i < m.n; i++) if (this.sel[i] && !this.editable[i]) { this.sel[i] = 0; this.selCount--; changed = true; }
    this.emit("editable");
    if (changed) this.emit("selection", null);
  }
  editableCount() { let c = 0; for (let i = 0; i < this.m.n; i++) c += this.editable[i]; return c; }

  // ----------------------------------------------------------- cores
  colorIndex(hex) {
    hex = hex.toLowerCase();
    let k = this.palette.indexOf(hex, 1);
    if (k < 1) { this.palette.push(hex); k = this.palette.length - 1; this.linCache[k] = lin(hex); }
    return k;
  }
  linOf(k) { return this.linCache[k] || (this.linCache[k] = lin(this.palette[k])); }

  /** Cor exibida (espaço linear) para a vista. opts.dim = escurecer não editáveis. */
  display(i, dim) {
    const m = this.m, t = this.tmp;
    let c;
    if (this.mode === "home") {
      c = this.zoneLin[m.zone[i]];
      const on = this.zonesSel.has(m.zoneCodes[m.zone[i]]);
      const f = on ? 1 : 0.22;
      t[0] = c[0] * f + (on ? 0 : 0.02); t[1] = c[1] * f + (on ? 0 : 0.02); t[2] = c[2] * f + (on ? 0 : 0.02);
      return t;
    }
    const k = this.idx[i];
    c = !m.paintable[i] ? this.unavLin : k ? this.linOf(k) : this.baseLin;
    t[0] = c[0]; t[1] = c[1]; t[2] = c[2];
    if (this.sel[i]) {
      const s = this.selLin, a = 0.55;
      t[0] = t[0] * (1 - a) + s[0] * a; t[1] = t[1] * (1 - a) + s[1] * a; t[2] = t[2] * (1 - a) + s[2] * a;
    } else if (dim && !this.editable[i]) {
      t[0] *= 0.28; t[1] *= 0.28; t[2] *= 0.28;
    }
    return t;
  }

  // ----------------------------------------------------------- pintura com histórico
  begin() { if (!this.pending) this.pending = new Map(); }
  _set(i, k) {
    if (!this.editable[i]) return false;
    const cur = this.idx[i];
    if (cur === k) return false;
    if (!this.pending.has(i)) this.pending.set(i, cur);
    this.idx[i] = k;
    return true;
  }
  paint(list, hex) {
    this.begin();
    const k = hex ? this.colorIndex(hex) : 0;
    const ch = [];
    for (let j = 0; j < list.length; j++) if (this._set(list[j], k)) ch.push(list[j]);
    if (ch.length) this.emit("colors", ch);
    return ch.length;
  }
  commit(label) {
    const p = this.pending;
    this.pending = null;
    if (!p || p.size === 0) return false;
    const n = p.size, ids = new Int32Array(n), before = new Uint16Array(n), after = new Uint16Array(n);
    let j = 0;
    for (const [i, b] of p) { ids[j] = i; before[j] = b; after[j] = this.idx[i]; j++; }
    this.undoStack.push({ label, ids, before, after });
    if (this.undoStack.length > 300) this.undoStack.shift();
    this.redoStack.length = 0;
    this.emit("commit", { label, n });
    return true;
  }
  _applyAct(a, useAfter) {
    const src = useAfter ? a.after : a.before;
    for (let j = 0; j < a.ids.length; j++) this.idx[a.ids[j]] = src[j];
    this.emit("colors", a.ids);
  }
  undo() { const a = this.undoStack.pop(); if (!a) return null; this._applyAct(a, false); this.redoStack.push(a); this.emit("commit", { label: "Desfazer: " + a.label }); return a; }
  redo() { const a = this.redoStack.pop(); if (!a) return null; this._applyAct(a, true); this.undoStack.push(a); this.emit("commit", { label: "Refazer: " + a.label }); return a; }

  /** Cores vindas do Python (novo projeto, carregar, imagem importada...). */
  applyExternal(palette, arr, resetHistory) {
    const map = new Uint16Array(palette.length + 1);
    palette.forEach((h, j) => (map[j + 1] = this.colorIndex(h)));
    const ids = [], before = [], after = [];
    for (let i = 0; i < this.m.n; i++) {
      const k = map[arr[i]] || 0;
      if (this.idx[i] !== k) { ids.push(i); before.push(this.idx[i]); after.push(k); this.idx[i] = k; }
    }
    if (resetHistory) { this.undoStack.length = 0; this.redoStack.length = 0; }
    else if (ids.length) {
      this.undoStack.push({ label: "Atualização do projeto", ids: Int32Array.from(ids), before: Uint16Array.from(before), after: Uint16Array.from(after) });
      this.redoStack.length = 0;
    }
    this.emit("colors", null);
    this.emit("commit", { label: "sync", external: true });
  }

  // ----------------------------------------------------------- seleção
  select(list, op = "replace") {
    const changed = [];
    if (op === "replace") {
      for (let i = 0; i < this.m.n; i++) if (this.sel[i]) { this.sel[i] = 0; changed.push(i); }
      this.selCount = 0;
    }
    for (let j = 0; j < list.length; j++) {
      const i = list[j];
      if (!this.editable[i]) continue;
      const v = op === "remove" ? 0 : op === "toggle" ? 1 - this.sel[i] : 1;
      if (this.sel[i] !== v) { this.sel[i] = v; this.selCount += v ? 1 : -1; changed.push(i); }
    }
    this.emit("selection", changed);
  }
  clearSelection() { this.select([], "replace"); }
  selectAll() { const l = []; for (let i = 0; i < this.m.n; i++) if (this.editable[i]) l.push(i); this.select(l, "replace"); }
  invertSelection() { const l = []; for (let i = 0; i < this.m.n; i++) if (this.editable[i] && !this.sel[i]) l.push(i); this.select(l, "replace"); }
  selectedList() { const l = []; for (let i = 0; i < this.m.n; i++) if (this.sel[i]) l.push(i); return l; }
  selectColor(k) { const l = []; for (let i = 0; i < this.m.n; i++) if (this.editable[i] && this.idx[i] === k) l.push(i); this.select(l, "replace"); }

  // ----------------------------------------------------------- agrupamentos
  expand(i, gran, wide) {
    const m = this.m;
    if (i < 0) return [];
    switch (gran) {
      case "row": return m.byRow.get(m.rowKey[i]);
      case "block": return m.byBlock.get(m.block[i]);
      case "zone": return wide ? m.bySector(m.zoneSector[m.zone[i]]) : m.byZone.get(m.zone[i]);
      case "sector": return m.bySector(m.zoneSector[m.zone[i]]);
      default: return [i];
    }
  }
  /** Sequência de cadeiras na mesma fileira de bloco entre a e b. */
  sequence(a, b) {
    const m = this.m;
    if (a < 0 || m.rowKey[a] !== m.rowKey[b]) return [b];
    const row = m.byRow.get(m.rowKey[a]);
    const na = m.number[a], nb = m.number[b];
    const lo = Math.min(na, nb), hi = Math.max(na, nb);
    return Array.from(row).filter((i) => m.number[i] >= lo && m.number[i] <= hi);
  }
  /** Balde de tinta: região contígua com a mesma cor (vizinhança esquerda/direita/frente/trás). */
  flood(start) {
    const m = this.m;
    if (start < 0 || !this.editable[start]) return [];
    const target = this.idx[start];
    const seen = new Uint8Array(m.n);
    const out = [], stack = [start];
    seen[start] = 1;
    while (stack.length) {
      const i = stack.pop();
      out.push(i);
      for (let d = 0; d < 4; d++) {
        const j = m.nbr[d][i];
        if (j >= 0 && !seen[j] && this.editable[j] && this.idx[j] === target) { seen[j] = 1; stack.push(j); }
      }
    }
    return out;
  }

  // ----------------------------------------------------------- estatísticas
  usage() {
    const counts = new Uint32Array(this.palette.length);
    let editable = 0, paintedEd = 0, painted = 0, paintable = 0;
    const m = this.m;
    for (let i = 0; i < m.n; i++) {
      const k = this.idx[i];
      counts[k]++;
      if (m.paintable[i]) paintable++;
      if (k) painted++;
      if (this.editable[i]) { editable++; if (k) paintedEd++; }
    }
    const byHex = new Map();
    for (let k = 1; k < counts.length; k++) if (counts[k]) byHex.set(this.palette[k], (byHex.get(this.palette[k]) || 0) + counts[k]);
    const list = [...byHex.entries()].map(([hex, c]) => ({ hex, c, k: this.palette.indexOf(hex, 1) })).sort((a, b) => b.c - a.c);
    return { list, editable, paintedEd, painted, paintable, total: m.n };
  }

  encode() {
    const bytes = new Uint8Array(this.idx.buffer, this.idx.byteOffset, this.idx.byteLength);
    let s = "";
    const CH = 0x8000;
    for (let i = 0; i < bytes.length; i += CH) s += String.fromCharCode.apply(null, bytes.subarray(i, i + CH));
    return btoa(s);
  }
}

export function decodeColors(b64, n) {
  const bin = atob(b64 || "");
  if (bin.length !== n * 2) return null;
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  return new Uint16Array(bytes.buffer);
}
