// Vista bidimensional: "Arquibancada" (desenrolada em escala real) ou "Planta" (de cima).
// Cada cadeira é uma instância de um quadrado em um InstancedMesh -> dezenas de milhares sem custo.
import * as THREE from "./vendor/three.module.min.js";
import { FIELD_L, FIELD_W, fieldTexture, panoCut } from "./scenery.js";

const DEG = 180 / Math.PI;

export class View2D {
  constructor(els, model, editor, tools, hooks) {
    this.els = els; this.m = model; this.ed = editor; this.tools = tools; this.hooks = hooks;
    this.mode = "pano";
    this.renderer = new THREE.WebGLRenderer({ canvas: els.canvas, antialias: true, preserveDrawingBuffer: true });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    this.renderer.setClearColor(0x0b110e);
    this.scene = new THREE.Scene();
    this.camera = new THREE.OrthographicCamera(-1, 1, 1, -1, -10, 10);
    this.cx = 0; this.cy = 0; this.scale = 0.3;
    this.bg = new THREE.Group(); this.scene.add(this.bg);
    this.mesh = null;
    this.instOf = new Int32Array(model.n).fill(-1);
    this.labels = [];
    this.space = false;
    this.pan = null;
    this._hoverMesh();
    this._events();
    new ResizeObserver(() => this.resize()).observe(els.stage);
    this.resize();
  }

  // ------------------------------------------------------------------ construção
  setMode(mode) { this.mode = mode; this.rebuild(true); }

  rebuild(fit) {
    const m = this.m, ed = this.ed;
    const vis = [];
    if (this.mode === "plan" || ed.mode === "home") { for (let i = 0; i < m.n; i++) vis.push(i); }
    else { for (let i = 0; i < m.n; i++) if (ed.editable[i]) vis.push(i); }
    this.vis = Int32Array.from(vis);
    const N = this.vis.length;
    this.instOf.fill(-1);
    const X = (this.X = new Float32Array(N)), Y = (this.Y = new Float32Array(N));
    const W = (this.W = new Float32Array(N)), H = (this.H = new Float32Array(N)), R = (this.R = new Float32Array(N));
    if (this.mode === "plan" || ed.mode === "home") {
      for (let j = 0; j < N; j++) {
        const i = this.vis[j];
        X[j] = m.x[i]; Y[j] = -m.z[i]; W[j] = m.width[i] * 0.86; H[j] = 0.44; R[j] = m.yaw[i];
      }
    } else {
      // Arquibancada desenrolada em escala real (metros): x = posição ao longo da própria fileira,
      // y = distância subindo a arquibancada. Cada fileira mantém o comprimento verdadeiro.
      this.cut = panoCut(m.phi, this.vis);
      let u0 = Infinity, u1 = -Infinity;
      const U = new Float32Array(N);
      for (let j = 0; j < N; j++) {
        let u = m.phi[this.vis[j]] * DEG - this.cut; u = ((u % 360) + 360) % 360;
        U[j] = u; u0 = Math.min(u0, u); u1 = Math.max(u1, u);
      }
      const phic = (((u0 + u1) / 2 + this.cut) / DEG);
      this.phic = phic;
      const wrapPi = (a) => Math.atan2(Math.sin(a), Math.cos(a));
      // referência por fileira: posição (arc) da fileira no ângulo central
      const ref = new Map();
      for (let j = 0; j < N; j++) {
        const i = this.vis[j], key = m.layer[i] * 4096 + m.row[i];
        const dphi = wrapPi(phic - m.phi[i]);
        const r = ref.get(key);
        if (!r || Math.abs(dphi) < Math.abs(r.d)) ref.set(key, { d: dphi, sc: m.arc[i] + dphi * Math.hypot(m.x[i], m.z[i]) });
      }
      for (let j = 0; j < N; j++) {
        const i = this.vis[j], L = m.rowlen[i];
        const sc = ref.get(m.layer[i] * 4096 + m.row[i]).sc;
        let dx = (m.arc[i] - sc) % L; if (dx < -L / 2) dx += L; if (dx >= L / 2) dx -= L;
        X[j] = dx; Y[j] = m.slope[i]; W[j] = m.width[i] * 0.86; H[j] = m.srow[i] * 0.72; R[j] = 0;
      }
    }
    for (let j = 0; j < N; j++) this.instOf[this.vis[j]] = j;
    // malha instanciada
    if (this.mesh) { this.scene.remove(this.mesh); this.mesh.geometry.dispose(); this.mesh.material.dispose(); }
    const geo = new THREE.PlaneGeometry(1, 1);
    const mat = new THREE.MeshBasicMaterial({ color: 0xffffff });
    const mesh = new THREE.InstancedMesh(geo, mat, Math.max(N, 1));
    mesh.count = N;
    const a = mesh.instanceMatrix.array;
    for (let j = 0; j < N; j++) {
      const c = Math.cos(R[j]), s = Math.sin(R[j]), o = j * 16;
      a[o] = W[j] * c; a[o + 1] = W[j] * s; a[o + 2] = 0; a[o + 3] = 0;
      a[o + 4] = -H[j] * s; a[o + 5] = H[j] * c; a[o + 6] = 0; a[o + 7] = 0;
      a[o + 8] = 0; a[o + 9] = 0; a[o + 10] = 1; a[o + 11] = 0;
      a[o + 12] = X[j]; a[o + 13] = Y[j]; a[o + 14] = 0; a[o + 15] = 1;
    }
    mesh.instanceMatrix.needsUpdate = true;
    mesh.instanceColor = new THREE.InstancedBufferAttribute(new Float32Array(Math.max(N, 1) * 3), 3);
    mesh.frustumCulled = false;
    this.mesh = mesh;
    this.scene.add(mesh);
    this.refreshColors(null);
    // tamanho típico (para pincel e grade)
    const sizes = Array.from(W.slice(0, 4000)).sort((p, q) => p - q);
    this.pitch = N ? sizes[Math.floor(sizes.length / 2)] / 0.87 : 1;
    this._grid();
    this._background();
    this._labels();
    if (fit) this.fit();
    this.render();
    this.els.empty && (this.els.empty.style.display = N ? "none" : "flex");
  }

  _background() {
    this.bg.clear();
    const m = this.m;
    if (this.mode === "plan" || this.ed.mode === "home") {
      // gramado
      const ground = new THREE.Shape();
      const st0 = m.meta.structure[0];
      st0.edges_x[0].forEach((x, k) => (k ? ground.lineTo(x, -st0.edges_z[0][k]) : ground.moveTo(x, -st0.edges_z[0][k])));
      const gm = new THREE.Mesh(new THREE.ShapeGeometry(ground), new THREE.MeshBasicMaterial({ color: 0x1f4a2a }));
      gm.position.z = -2; this.bg.add(gm);
      this.fieldTex ||= fieldTexture(12);
      const f = new THREE.Mesh(new THREE.PlaneGeometry(FIELD_W, FIELD_L), new THREE.MeshBasicMaterial({ map: this.fieldTex }));
      f.position.z = -1; this.bg.add(f);
      // contornos das arquibancadas
      const lm = new THREE.LineBasicMaterial({ color: 0x2b3b34 });
      for (const st of m.meta.structure) {
        for (const e of [0, st.rows]) {
          const pts = st.edges_x[e].map((x, k) => new THREE.Vector3(x, -st.edges_z[e][k], -0.5));
          const ln = st.full ? new THREE.LineLoop(new THREE.BufferGeometry().setFromPoints(pts), lm) : new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts), lm);
          this.bg.add(ln);
        }
      }
    } else if (false) {
      // (sem linhas de referência na vista desenrolada)
      const lm = new THREE.LineBasicMaterial({ color: 0x24332c });
      let y0 = Infinity, y1 = -Infinity;
      for (let j = 0; j < this.Y.length; j++) { y0 = Math.min(y0, this.Y[j]); y1 = Math.max(y1, this.Y[j]); }
      for (const [, deg] of [["L", 0], ["S", 90], ["O", 180], ["N", 270]]) {
        const u = (((deg - this.cut) % 360) + 360) % 360;
        const pts = [new THREE.Vector3(u, y0 - 3, -0.5), new THREE.Vector3(u, y1 + 3, -0.5)];
        this.bg.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts), lm));
      }
    }
  }

  _labels() {
    const host = this.els.labels;
    host.innerHTML = "";
    this.labels = [];
    const m = this.m;
    const add = (txt, x, y, cls) => {
      const s = document.createElement("span");
      s.textContent = txt; s.className = cls;
      host.appendChild(s);
      this.labels.push({ el: s, x, y, cls });
    };
    // centroides por bloco e por zona
    const nb = m.blocks.length, nz = m.zones.length;
    const bx = new Float64Array(nb), by = new Float64Array(nb), bc = new Int32Array(nb);
    const zx = new Float64Array(nz), zy = new Float64Array(nz), zc = new Int32Array(nz);
    for (let j = 0; j < this.vis.length; j++) {
      const i = this.vis[j];
      const b = m.block[i], z = m.zone[i];
      bx[b] += this.X[j]; by[b] += this.Y[j]; bc[b]++;
      zx[z] += this.X[j]; zy[z] += this.Y[j]; zc[z]++;
    }
    for (let b = 0; b < nb; b++) {
      const name = m.blocks[b].block;
      if (bc[b] < 40 || name.startsWith("CAM") || name === "LOUNGE") continue;
      add(name === "TRIBUNA" ? "Tribuna" : name, bx[b] / bc[b], by[b] / bc[b], "b");
    }
    const planLike = this.mode === "plan" || this.ed.mode === "home";
    if (!planLike) for (let z = 0; z < nz; z++) if (zc[z] > 100 && m.zones[z].paintable) add(m.zones[z].name, zx[z] / zc[z], zy[z] / zc[z], "z");
    if (this.mode === "pano" && this.ed.mode !== "home" && this.vis.length) {
      // direções cardeais: acima da cadeira mais baixa que está naquela direção
      let y1 = -Infinity;
      for (let j = 0; j < this.Y.length; j++) y1 = Math.max(y1, this.Y[j]);
      for (const [nm, deg] of [["LESTE", 0], ["SUL", 90], ["OESTE", 180], ["NORTE", 270]]) {
        const ph = deg / DEG;
        let best = -1, bs = Infinity;
        for (let j = 0; j < this.vis.length; j++) {
          const i = this.vis[j];
          if (Math.abs(Math.atan2(Math.sin(ph - m.phi[i]), Math.cos(ph - m.phi[i]))) < 0.03 && m.slope[i] < bs) { bs = m.slope[i]; best = j; }
        }
        if (best >= 0) add(nm, this.X[best], y1 + 5, "dir");
      }
    } else {
      for (const [nm, x, y] of [["NORTE", 0, 146], ["SUL", 0, -146], ["LESTE", 140, 0], ["OESTE", -140, 0]]) add(nm, x, y, "dir");
    }
  }

  _updateLabels() {
    const w = this.w, h = this.h;
    const blockPx = 11 / this.scale;
    const showBlocks = blockPx > 30;
    for (const L of this.labels) {
      const sx = (L.x - this.cx) / this.scale + w / 2, sy = h / 2 - (L.y - this.cy) / this.scale;
      const vis = sx > -40 && sx < w + 40 && sy > -20 && sy < h + 20 &&
        (L.cls === "dir" || (L.cls === "b" ? showBlocks : !showBlocks));
      L.el.style.display = vis ? "block" : "none";
      if (vis) L.el.style.transform = `translate(${sx}px,${sy}px) translate(-50%,-50%)`;
      L.el.style.left = "0"; L.el.style.top = "0";
    }
  }

  _grid() {
    const N = this.vis.length;
    let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
    for (let j = 0; j < N; j++) { minX = Math.min(minX, this.X[j]); maxX = Math.max(maxX, this.X[j]); minY = Math.min(minY, this.Y[j]); maxY = Math.max(maxY, this.Y[j]); }
    const cs = Math.max(this.pitch * 2.5, 1e-3);
    const nx = Math.max(1, Math.ceil((maxX - minX) / cs) + 1), ny = Math.max(1, Math.ceil((maxY - minY) / cs) + 1);
    const cell = new Int32Array(N);
    const start = new Int32Array(nx * ny + 1);
    for (let j = 0; j < N; j++) {
      const c = Math.floor((this.X[j] - minX) / cs) + Math.floor((this.Y[j] - minY) / cs) * nx;
      cell[j] = c; start[c + 1]++;
    }
    for (let c = 0; c < nx * ny; c++) start[c + 1] += start[c];
    const pos = start.slice(0, nx * ny), items = new Int32Array(N);
    for (let j = 0; j < N; j++) items[pos[cell[j]]++] = j;
    this.grid = { minX, minY, cs, nx, ny, start, items, bounds: [minX, minY, maxX, maxY] };
  }

  // ------------------------------------------------------------------ cores
  refreshColors(list) {
    if (!this.mesh) return;
    const attr = this.mesh.instanceColor, arr = attr.array, ed = this.ed;
    const dim = this.mode === "plan" && ed.mode !== "home";
    let lo = Infinity, hi = -1;
    const put = (i) => {
      const j = this.instOf[i];
      if (j < 0) return;
      const c = ed.display(i, dim);
      arr[j * 3] = c[0]; arr[j * 3 + 1] = c[1]; arr[j * 3 + 2] = c[2];
      if (j < lo) lo = j; if (j > hi) hi = j;
    };
    if (!list) { for (let j = 0; j < this.vis.length; j++) put(this.vis[j]); }
    else for (let k = 0; k < list.length; k++) put(list[k]);
    if (hi >= 0) {
      attr.clearUpdateRanges();
      attr.addUpdateRange(lo * 3, (hi - lo + 1) * 3);
      attr.needsUpdate = true;
      this.render();
    }
  }

  // ------------------------------------------------------------------ câmera
  resize() {
    const r = this.els.stage.getBoundingClientRect();
    this.w = Math.max(r.width, 10); this.h = Math.max(r.height, 10);
    this.renderer.setSize(this.w, this.h, false);
    if (!this.userMoved && this.vis) this.fit(); else this._cam();
  }
  _cam() {
    const c = this.camera, s = this.scale;
    c.left = this.cx - (this.w / 2) * s; c.right = this.cx + (this.w / 2) * s;
    c.top = this.cy + (this.h / 2) * s; c.bottom = this.cy - (this.h / 2) * s;
    c.updateProjectionMatrix();
    this.render();
  }
  fit() {
    if (!this.grid || !this.vis.length) { this.cx = 0; this.cy = 0; this.scale = 0.35; this._cam(); return; }
    let [x0, y0, x1, y1] = this.grid.bounds;
    if (this.mode === "plan" || this.ed.mode === "home") { x0 = Math.min(x0, -125); x1 = Math.max(x1, 125); y0 = Math.min(y0, -150); y1 = Math.max(y1, 150); }
    else { y1 += 8; }
    this.cx = (x0 + x1) / 2; this.cy = (y0 + y1) / 2;
    this.scale = Math.max((x1 - x0) / this.w, (y1 - y0) / this.h) * 1.08;
    this._cam();
  }
  zoom(f, px, py) {
    this.userMoved = true;
    if (px === undefined) { px = this.w / 2; py = this.h / 2; }
    const [wx, wy] = this.toWorld(px, py);
    this.scale = Math.min(Math.max(this.scale * f, 0.002), 2);
    this.cx = wx - (px - this.w / 2) * this.scale;
    this.cy = wy + (py - this.h / 2) * this.scale;
    this._cam();
  }
  toWorld(px, py) { return [this.cx + (px - this.w / 2) * this.scale, this.cy - (py - this.h / 2) * this.scale]; }
  render() {
    if (this.raf) return;
    this.raf = requestAnimationFrame(() => {
      this.raf = 0;
      this.renderer.render(this.scene, this.camera);
      this._updateLabels();
    });
  }

  // ------------------------------------------------------------------ picking (interface usada pelas ferramentas)
  pick(px, py) {
    if (!this.grid || !this.vis.length) return -1;
    const [wx, wy] = this.toWorld(px, py);
    const g = this.grid, tol = 2.5 * this.scale;
    const rc = Math.ceil((g.cs / 2 + tol) / g.cs);
    const gx = Math.floor((wx - g.minX) / g.cs), gy = Math.floor((wy - g.minY) / g.cs);
    let best = -1, bd = Infinity;
    for (let yy = gy - rc; yy <= gy + rc; yy++) {
      if (yy < 0 || yy >= g.ny) continue;
      for (let xx = gx - rc; xx <= gx + rc; xx++) {
        if (xx < 0 || xx >= g.nx) continue;
        const c = xx + yy * g.nx;
        for (let k = g.start[c]; k < g.start[c + 1]; k++) {
          const j = g.items[k];
          const dx = wx - this.X[j], dy = wy - this.Y[j];
          const co = Math.cos(this.R[j]), si = Math.sin(this.R[j]);
          const lx = dx * co + dy * si, ly = -dx * si + dy * co;
          if (Math.abs(lx) <= this.W[j] * 0.6 + tol && Math.abs(ly) <= this.H[j] * 0.7 + tol) {
            const d = lx * lx + ly * ly;
            if (d < bd) { bd = d; best = j; }
          }
        }
      }
    }
    return best >= 0 ? this.vis[best] : -1;
  }
  pickRadius(px, py, size) {
    if (size <= 1) { const i = this.pick(px, py); return i >= 0 ? [i] : []; }
    const [wx, wy] = this.toWorld(px, py);
    const r = size * this.pitch * 0.5, r2 = r * r;
    const g = this.grid, rc = Math.ceil(r / g.cs) + 1;
    const gx = Math.floor((wx - g.minX) / g.cs), gy = Math.floor((wy - g.minY) / g.cs);
    const out = [];
    for (let yy = gy - rc; yy <= gy + rc; yy++) {
      if (yy < 0 || yy >= g.ny) continue;
      for (let xx = gx - rc; xx <= gx + rc; xx++) {
        if (xx < 0 || xx >= g.nx) continue;
        const c = xx + yy * g.nx;
        for (let k = g.start[c]; k < g.start[c + 1]; k++) {
          const j = g.items[k];
          const dx = wx - this.X[j], dy = wy - this.Y[j];
          if (dx * dx + dy * dy <= r2) out.push(this.vis[j]);
        }
      }
    }
    return out;
  }
  pickRect(x0, y0, x1, y1) {
    const [ax, ay] = this.toWorld(Math.min(x0, x1), Math.max(y0, y1));
    const [bx, by] = this.toWorld(Math.max(x0, x1), Math.min(y0, y1));
    const out = [];
    for (let j = 0; j < this.vis.length; j++) if (this.X[j] >= ax && this.X[j] <= bx && this.Y[j] >= ay && this.Y[j] <= by) out.push(this.vis[j]);
    return out;
  }
  brushPx(size) { return (size * this.pitch * 0.5) / this.scale; }
  showRect(x0, y0, x1, y1) {
    const r = this.els.rect;
    r.style.display = "block";
    r.style.left = Math.min(x0, x1) + "px"; r.style.top = Math.min(y0, y1) + "px";
    r.style.width = Math.abs(x1 - x0) + "px"; r.style.height = Math.abs(y1 - y0) + "px";
  }
  hideRect() { this.els.rect.style.display = "none"; }

  // ------------------------------------------------------------------ eventos
  _hoverMesh() {
    const pts = [[-0.5, -0.5], [0.5, -0.5], [0.5, 0.5], [-0.5, 0.5]].map(([x, y]) => new THREE.Vector3(x, y, 1));
    this.hover = new THREE.LineLoop(new THREE.BufferGeometry().setFromPoints(pts), new THREE.LineBasicMaterial({ color: 0xffffff }));
    this.hover.visible = false;
    this.scene.add(this.hover);
    const circ = [];
    for (let k = 0; k < 48; k++) circ.push(new THREE.Vector3(Math.cos((k / 48) * Math.PI * 2), Math.sin((k / 48) * Math.PI * 2), 1));
    this.brush = new THREE.LineLoop(new THREE.BufferGeometry().setFromPoints(circ), new THREE.LineBasicMaterial({ color: 0x22e6ff }));
    this.brush.visible = false;
    this.scene.add(this.brush);
  }
  _setHover(i, px, py) {
    const j = i >= 0 ? this.instOf[i] : -1;
    if (j >= 0) {
      this.hover.visible = true;
      this.hover.position.set(this.X[j], this.Y[j], 1);
      this.hover.rotation.z = this.R[j];
      this.hover.scale.set(Math.max(this.W[j], 3 * this.scale), Math.max(this.H[j], 3 * this.scale), 1);
    } else this.hover.visible = false;
    const t = this.tools;
    if ((t.tool === "drag" || t.tool === "eraser") && t.size > 1 && px !== undefined && this.ed.mode !== "home") {
      const [wx, wy] = this.toWorld(px, py);
      const r = t.size * this.pitch * 0.5;
      this.brush.visible = true; this.brush.position.set(wx, wy, 1); this.brush.scale.set(r, r, 1);
    } else this.brush.visible = false;
    this.hooks.onHover(i, "2d");
    this.render();
  }
  _events() {
    const cv = this.els.canvas;
    const xy = (e) => { const r = cv.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
    cv.addEventListener("contextmenu", (e) => e.preventDefault());
    cv.addEventListener("wheel", (e) => { e.preventDefault(); const [x, y] = xy(e); this.zoom(Math.pow(1.0015, e.deltaY), x, y); }, { passive: false });
    window.addEventListener("keydown", (e) => { if (e.code === "Space" && e.target === document.body) { this.space = true; e.preventDefault(); } });
    window.addEventListener("keyup", (e) => { if (e.code === "Space") this.space = false; });
    cv.addEventListener("pointerdown", (e) => {
      cv.setPointerCapture(e.pointerId);
      const [x, y] = xy(e);
      const panning = e.button === 1 || e.button === 2 || (e.button === 0 && (this.space || this.tools.tool === "pan"));
      if (panning) { this.userMoved = true; this.pan = { x, y, cx: this.cx, cy: this.cy }; cv.style.cursor = "grabbing"; return; }
      if (e.button === 0) this.tools.down(this, e, x, y);
    });
    cv.addEventListener("pointermove", (e) => {
      const [x, y] = xy(e);
      if (this.pan) {
        this.cx = this.pan.cx - (x - this.pan.x) * this.scale;
        this.cy = this.pan.cy + (y - this.pan.y) * this.scale;
        this._cam();
        return;
      }
      if (e.buttons & 1) this.tools.move(this, e, x, y);
      this._setHover(this.pick(x, y), x, y);
    });
    const up = (e) => {
      const [x, y] = xy(e);
      if (this.pan) { this.pan = null; cv.style.cursor = ""; return; }
      this.tools.up(this, e, x, y);
    };
    cv.addEventListener("pointerup", up);
    cv.addEventListener("pointercancel", up);
    cv.addEventListener("pointerleave", () => { this.hover.visible = false; this.brush.visible = false; this.hooks.onHover(-1, "2d"); this.render(); });
  }
}
