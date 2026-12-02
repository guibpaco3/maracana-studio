// Ferramentas de pintura e seleção. Funcionam com qualquer vista que implemente:
//   pick(px,py) -> índice | -1,  pickRadius(px,py,size) -> [índices],  pickRect(x0,y0,x1,y1) -> [índices]
export const TOOLS = [
  { id: "brush", name: "Pincel", key: "B", icon: "✎", tip: "Clique em uma cadeira para pintá-la com a cor atual." },
  { id: "drag", name: "Arrastar", key: "D", icon: "〰", tip: "Clique e arraste para pintar várias cadeiras seguidas. Ajuste o tamanho do pincel abaixo." },
  { id: "select", name: "Seleção", key: "S", icon: "⬚", tip: "Clique ou arraste um retângulo. Shift adiciona, Alt remove. Em 'Cadeira', Shift+clique seleciona a sequência na fileira. Depois use 'Pintar seleção' (F)." },
  { id: "row", name: "Fileira", key: "R", icon: "≡", tip: "Clique em uma cadeira para pintar toda a fileira do bloco. Alt+clique apaga a fileira." },
  { id: "block", name: "Bloco", key: "K", icon: "▦", tip: "Clique para pintar o bloco inteiro. Alt+clique apaga o bloco." },
  { id: "zone", name: "Setor", key: "T", icon: "◩", tip: "Clique para pintar o setor/nível inteiro (ex.: Norte Inferior). Shift+clique pinta o setor completo (ex.: todo o Norte)." },
  { id: "bucket", name: "Balde", key: "G", icon: "◍", tip: "Preenche a região contínua de cadeiras com a mesma cor da cadeira clicada." },
  { id: "eraser", name: "Borracha", key: "E", icon: "⌫", tip: "Arraste para devolver as cadeiras à cor original." },
  { id: "picker", name: "Conta-gotas", key: "I", icon: "⦿", tip: "Clique em uma cadeira pintada para usar a cor dela." },
  { id: "pan", name: "Mover", key: "H", icon: "✋", tip: "Arraste para mover a vista. Atalho: segure Espaço ou use o botão direito." },
];

const LABEL = { brush: "Pincel", drag: "Pincel de arrastar", row: "Fileira", block: "Bloco", zone: "Setor", bucket: "Balde de tinta", eraser: "Borracha" };

export class Tools {
  constructor(editor, ui) {
    this.ed = editor; this.ui = ui;
    this.tool = "drag"; this.size = 1; this.gran = "seat";
    this.anchor = -1; this.stroke = null; this.sel = null;
  }

  down(view, e, px, py) {
    const ed = this.ed;
    if (ed.mode === "home") { const i = view.pick(px, py); if (i >= 0) this.ui.toggleZoneOfSeat(i, e.shiftKey); return; }
    const t = this.tool;
    const i = ["brush", "row", "block", "zone", "bucket", "picker"].includes(t) ? view.pick(px, py) : -1;
    switch (t) {
      case "brush":
        if (i >= 0) { ed.paint([i], e.altKey ? null : ed.current); ed.commit(LABEL.brush); }
        break;
      case "drag": case "eraser":
        this.stroke = { last: [px, py] };
        this._strokeAt(view, px, py);
        break;
      case "row": case "block": case "zone":
        if (i >= 0) {
          const n = ed.paint(ed.expand(i, t, e.shiftKey), e.altKey ? null : ed.current);
          ed.commit(LABEL[t]);
          if (!n && !ed.editable[i]) this.ui.toast("Este setor não está habilitado para edição.");
        }
        break;
      case "bucket":
        if (i >= 0) { ed.paint(ed.flood(i), ed.current); ed.commit(LABEL.bucket); }
        break;
      case "picker":
        if (i >= 0 && ed.idx[i]) this.ui.setCurrent(ed.palette[ed.idx[i]]);
        else if (i >= 0) this.ui.toast("Cadeira sem pintura.");
        break;
      case "select":
        this.sel = { x0: px, y0: py, moved: false, op: e.altKey ? "remove" : e.shiftKey || e.ctrlKey || e.metaKey ? "add" : "replace", shift: e.shiftKey };
        break;
    }
  }

  move(view, e, px, py) {
    if (this.stroke) {
      const [lx, ly] = this.stroke.last;
      const dist = Math.hypot(px - lx, py - ly);
      const step = Math.max(2, view.brushPx(this.size) * 0.6);
      const n = Math.ceil(dist / step);
      for (let k = 1; k <= n; k++) this._strokeAt(view, lx + ((px - lx) * k) / n, ly + ((py - ly) * k) / n);
      this.stroke.last = [px, py];
    }
    if (this.sel) {
      if (Math.abs(px - this.sel.x0) + Math.abs(py - this.sel.y0) > 4) this.sel.moved = true;
      if (this.sel.moved) view.showRect(this.sel.x0, this.sel.y0, px, py);
    }
  }

  up(view, e, px, py) {
    const ed = this.ed;
    if (this.stroke) { ed.commit(LABEL[this.tool] || "Pincel"); this.stroke = null; }
    if (this.sel) {
      const s = this.sel;
      this.sel = null;
      view.hideRect();
      if (s.moved) {
        let list = view.pickRect(s.x0, s.y0, px, py);
        if (this.gran !== "seat") list = this._expandAll(list);
        ed.select(list, s.op);
      } else {
        const i = view.pick(px, py);
        if (i < 0) { if (s.op === "replace") ed.clearSelection(); return; }
        if (this.gran === "seat" && s.shift && this.anchor >= 0) ed.select(ed.sequence(this.anchor, i), "add");
        else ed.select(ed.expand(i, this.gran), s.op === "replace" && this.gran === "seat" && ed.sel[i] && ed.selCount === 1 ? "remove" : s.op);
        this.anchor = i;
      }
    }
  }

  _expandAll(list) {
    const m = this.ed.m, seen = new Set(), out = [];
    const keyOf = { row: (i) => m.rowKey[i], block: (i) => m.block[i], zone: (i) => m.zone[i], sector: (i) => m.zoneSector[m.zone[i]] }[this.gran];
    for (const i of list) {
      const k = keyOf(i);
      if (seen.has(k)) continue;
      seen.add(k);
      const g = this.ed.expand(i, this.gran);
      for (let j = 0; j < g.length; j++) out.push(g[j]);
    }
    return out;
  }

  _strokeAt(view, px, py) {
    const list = view.pickRadius(px, py, this.size);
    if (list.length) this.ed.paint(list, this.tool === "eraser" ? null : this.ed.current);
  }
}
