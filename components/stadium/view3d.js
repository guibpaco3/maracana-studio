// Visualização tridimensional do Maracanã (Three.js).
// - Arquibancadas em degraus geradas a partir da mesma estrutura usada para posicionar as cadeiras.
// - Cadeiras: um único InstancedMesh (77 mil instâncias) cujas cores vêm do Editor compartilhado.
// - Câmeras: gramado (meio-campo, 1,70 m), aérea, topo da arquibancada e setor aproximado.
import * as THREE from "./vendor/three.module.min.js";
import { FIELD_L, FIELD_W, boardTexture, bowlPoint, bowlRadius, fieldTexture, skyDome } from "./scenery.js";

const YAW = { N: 0, L: Math.PI / 2, S: Math.PI, O: (3 * Math.PI) / 2 };
const POLAR = { N: -Math.PI / 2, L: 0, S: Math.PI / 2, O: Math.PI };
const OPP = { N: "S", S: "N", L: "O", O: "L" };
const DIR_NAME = { N: "Norte", S: "Sul", L: "Leste", O: "Oeste" };

function boxGeo(w, h, d, x, y, z) { const g = new THREE.BoxGeometry(w, h, d); g.translate(x, y, z); return g; }
function mergeGeos(geos) {
  const pos = [], nor = [], idx = [];
  let off = 0;
  for (const g of geos) {
    const p = g.attributes.position.array, n = g.attributes.normal.array, ix = g.index.array;
    for (let k = 0; k < p.length; k++) { pos.push(p[k]); nor.push(n[k]); }
    for (let k = 0; k < ix.length; k++) idx.push(ix[k] + off);
    off += p.length / 3;
  }
  const out = new THREE.BufferGeometry();
  out.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
  out.setAttribute("normal", new THREE.Float32BufferAttribute(nor, 3));
  out.setIndex(idx);
  return out;
}

export class View3D {
  constructor(els, model, editor, tools, hooks) {
    this.els = els; this.m = model; this.ed = editor; this.tools = tools; this.hooks = hooks;
    this.geo = model.meta.geometry;
    this.renderer = new THREE.WebGLRenderer({ canvas: els.canvas, antialias: true, preserveDrawingBuffer: true });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.scene = new THREE.Scene();
    this.camera = new THREE.PerspectiveCamera(70, 1, 0.1, 4000);
    this.interact = "nav";
    this.dir = "N";
    this.camMode = "field";
    this.cam = { mode: "fps", pos: new THREE.Vector3(0, this.geo.eye_height, 0), yaw: 0, pitch: 0.15, fov: 72,
                 target: new THREE.Vector3(0, 8, 0), radius: 330, az: 0, el: 0.75 };
    this.roofState = 0;
    this.projDirty = true;
    this.autoRotate = false;
    this.lastInteract = performance.now();
    this._build();
    this.setLighting("day");
    this.setCamera("field", "N");
    this._events();
    new ResizeObserver(() => this.resize()).observe(els.stage);
    this.resize();
  }

  // =================================================================== construção da cena
  _build() {
    const S = this.scene, g = this.geo;
    this.sky = skyDome("#4f8fd6", "#cfe4f4", "#36403a");
    S.add(this.sky);
    this.hemi = new THREE.HemisphereLight(0xdcecff, 0x2f4a2a, 1.0);
    S.add(this.hemi);
    this.sun = new THREE.DirectionalLight(0xfff3df, 2.0);
    this.sun.position.set(-160, 240, 90);
    S.add(this.sun);
    this.floods = [];
    for (const [x, z] of [[95, 120], [-95, 120], [95, -120], [-95, -120], [130, 0], [-130, 0]]) {
      const L = new THREE.DirectionalLight(0xf2f6ff, 0);
      L.position.set(x, 60, z);
      S.add(L); this.floods.push(L);
    }
    this.service = new THREE.PointLight(0xffd9a8, 0, 0, 0);
    this.service.position.set(0, 30, 0);
    S.add(this.service);

    // terreno externo e gramado
    const outside = new THREE.Mesh(new THREE.CircleGeometry(1400, 64), new THREE.MeshLambertMaterial({ color: 0x3a4640 }));
    outside.rotation.x = -Math.PI / 2; outside.position.y = -0.3; S.add(outside);
    const st0 = this.m.meta.structure[0];
    const shp = new THREE.Shape();
    st0.edges_x[0].forEach((x, k) => (k ? shp.lineTo(x, -st0.edges_z[0][k]) : shp.moveTo(x, -st0.edges_z[0][k])));
    const ground = new THREE.Mesh(new THREE.ShapeGeometry(shp, 2), new THREE.MeshLambertMaterial({ color: 0x2b6b37 }));
    ground.rotation.x = -Math.PI / 2; ground.position.y = -0.02; S.add(ground);
    const field = new THREE.Mesh(new THREE.PlaneGeometry(FIELD_W, FIELD_L), new THREE.MeshLambertMaterial({ map: fieldTexture(16) }));
    field.rotation.x = -Math.PI / 2; S.add(field);
    this._goals();
    this._boards();
    this._stands();
    this._roof();
    this._facade();
    this._seats();
  }

  _goals() {
    const mat = new THREE.MeshLambertMaterial({ color: 0xffffff });
    const net = new THREE.MeshLambertMaterial({ color: 0xffffff, transparent: true, opacity: 0.25, side: THREE.DoubleSide });
    for (const sg of [-1, 1]) {
      const z = (sg * 105) / 2, gr = new THREE.Group();
      gr.add(new THREE.Mesh(boxGeo(0.12, 2.44, 0.12, -3.66, 1.22, 0), mat));
      gr.add(new THREE.Mesh(boxGeo(0.12, 2.44, 0.12, 3.66, 1.22, 0), mat));
      gr.add(new THREE.Mesh(boxGeo(7.44, 0.12, 0.12, 0, 2.44, 0), mat));
      gr.add(new THREE.Mesh(boxGeo(7.32, 2.44, 2.0, 0, 1.22, sg * 1.0), net));
      gr.position.z = z;
      this.scene.add(gr);
    }
  }

  _boards() {
    const tex = boardTexture("MARACANÃ STUDIO  ·  IMAGINE. CRIE. VIVA A FESTA.");
    this.boardMat = new THREE.MeshBasicMaterial({ map: tex });
    const dark = new THREE.MeshLambertMaterial({ color: 0x15191a });
    const mk = (len, x, z, rot) => {
      const t = tex.clone(); t.repeat.set(len / 30, 1); t.needsUpdate = true;
      const m = new THREE.MeshBasicMaterial({ map: t });
      const b = new THREE.Mesh(new THREE.BoxGeometry(len, 0.9, 0.25), [dark, dark, dark, dark, m, dark]);
      b.position.set(x, 0.45, z); b.rotation.y = rot;
      this.scene.add(b);
    };
    mk(100, 40.5, 0, -Math.PI / 2);
    mk(100, -40.5, 0, Math.PI / 2);
    mk(46, 0, 59.5, Math.PI);
    mk(46, 0, -59.5, 0);
  }

  _stands() {
    const concrete = new THREE.MeshLambertMaterial({ color: 0xbfc3c6, side: THREE.DoubleSide });
    const darker = new THREE.MeshLambertMaterial({ color: 0x8e9396, side: THREE.DoubleSide });
    const glass = new THREE.MeshLambertMaterial({ color: 0x9fc6dc, transparent: true, opacity: 0.28, side: THREE.DoubleSide, depthWrite: false });
    const roofY = this.geo.roof.outer_y - 1;
    const P = [], D = [], G = [];
    const quad = (arr, a, b, c, d) => { arr.push(...a, ...b, ...c, ...a, ...c, ...d); };
    const structs = this.m.meta.structure;
    // camada mais externa de cada grupo (só ela tem parede de fundo até a cobertura)
    const outer = {};
    for (const st of structs) {
      const back = Math.hypot(st.edges_x[st.rows][0], st.edges_z[st.rows][0]);
      if (!outer[st.group] || back > outer[st.group].back) outer[st.group] = { id: st.id, back };
    }
    for (const st of structs) {
      const E = st.rows, M = st.edges_x[0].length, h = st.heights;
      const isOuter = outer[st.group].id === st.id;
      const lower = st.group === "inferior";
      const base = lower ? 0 : h[0] - 1.6;
      const ex = st.edges_x, ez = st.edges_z;
      const pt = (e, k, y) => [ex[e][k], y, ez[e][k]];
      const hTop = h[E - 1];
      const camarote = st.kind === "camarote";
      for (let k = 0; k < M - 1; k++) {
        for (let r = 0; r < E; r++) {
          quad(P, pt(r, k, h[r]), pt(r, k + 1, h[r]), pt(r + 1, k + 1, h[r]), pt(r + 1, k, h[r]));
          const yb = r === 0 ? base : h[r - 1];
          quad(D, pt(r, k, yb), pt(r, k + 1, yb), pt(r, k + 1, h[r]), pt(r, k, h[r]));
        }
        // parede de fundo
        const backTop = lower ? hTop + 2.4 : camarote ? hTop + 3.2 : isOuter ? roofY : hTop + 1.1;
        quad(D, pt(E, k, camarote ? hTop : hTop), pt(E, k + 1, hTop), pt(E, k + 1, backTop), pt(E, k, backTop));
        if (!lower) {
          quad(D, pt(0, k, base), pt(0, k + 1, base), pt(E, k + 1, base), pt(E, k, base)); // forro
          quad(D, pt(E, k, base), pt(E, k + 1, base), pt(E, k + 1, hTop), pt(E, k, hTop));
        }
        if (camarote) {
          quad(G, pt(0, k, h[0] - 0.2), pt(0, k + 1, h[0] - 0.2), pt(0, k + 1, hTop + 2.9), pt(0, k, hTop + 2.9));
          quad(D, pt(0, k, hTop + 3.2), pt(0, k + 1, hTop + 3.2), pt(E, k + 1, hTop + 3.2), pt(E, k, hTop + 3.2));
          quad(D, pt(0, k, hTop + 2.9), pt(0, k + 1, hTop + 2.9), pt(0, k + 1, hTop + 3.2), pt(0, k, hTop + 3.2));
        }
      }
      // tampas laterais (camadas que não fecham o anel)
      if (!st.full) {
        for (const k of [0, M - 1]) {
          for (let r = 0; r < E; r++) quad(D, pt(r, k, base), pt(r + 1, k, base), pt(r + 1, k, h[r]), pt(r, k, h[r]));
        }
      }
      // divisórias: entre camarotes (paredes) e entre setores no anel inferior (vidro)
      const b = st.bounds_deg, span = b[0] - b[b.length - 1];
      const idxOf = (deg) => Math.min(M - 1, Math.max(0, Math.round(((b[0] - deg) / span) * (M - 1))));
      for (let s = 1; s < b.length - 1; s++) {
        const za = st.seg_zones[s - 1], zb = st.seg_zones[s];
        const k = idxOf(b[s]);
        if (camarote && st.seg_blocks[s - 1] !== st.seg_blocks[s]) {
          quad(D, pt(0, k, h[0]), pt(E, k, h[0]), pt(E, k, hTop + 2.9), pt(0, k, hTop + 2.9));
        } else if (lower && this._sectorOf(za) !== this._sectorOf(zb)) {
          for (let r = 0; r < E; r++) quad(G, pt(r, k, h[r]), pt(r + 1, k, h[r]), pt(r + 1, k, h[r] + 1.3), pt(r, k, h[r] + 1.3));
        }
      }
    }
    const mk = (arr, mat) => {
      const geo = new THREE.BufferGeometry();
      geo.setAttribute("position", new THREE.Float32BufferAttribute(arr, 3));
      geo.computeVertexNormals();
      const mesh = new THREE.Mesh(geo, mat);
      this.scene.add(mesh);
      return mesh;
    };
    this.treads = mk(P, concrete);
    this.walls = mk(D, darker);
    this.glass = mk(G, glass);
    this.glass.renderOrder = 5;
    this.concrete = concrete; this.darker = darker;
  }
  _sectorOf(code) { const z = this.m.zones.find((q) => q.code === code); return z ? z.sector : ""; }

  _ringStrip(d0, y0, d1, y1, N = 360) {
    const bowl = this.geo.bowl, pos = [], idx = [];
    for (let k = 0; k <= N; k++) {
      const t = (k / N) * Math.PI * 2;
      const [xa, za] = bowlPoint(bowl, d0, t), [xb, zb] = bowlPoint(bowl, d1, t);
      pos.push(xa, y0, za, xb, y1, zb);
      if (k < N) { const o = k * 2; idx.push(o, o + 1, o + 2, o + 1, o + 3, o + 2); }
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
    geo.setIndex(idx);
    geo.computeVertexNormals();
    return geo;
  }

  _roof() {
    const r = this.geo.roof, bowl = this.geo.bowl;
    this.roof = new THREE.Group();
    const steps = 8, N = 360, pos = [], idx = [];
    for (let k = 0; k <= N; k++) {
      const t = (k / N) * Math.PI * 2;
      for (let s = 0; s <= steps; s++) {
        const f = s / steps;
        const d = r.inner_d + (r.outer_d - r.inner_d) * f;
        const [x, z] = bowlPoint(bowl, d, t);
        const y = r.inner_y + (r.outer_y - r.inner_y) * f - Math.sin(Math.PI * f) * 2.2;
        pos.push(x, y, z);
      }
    }
    for (let k = 0; k < N; k++) for (let s = 0; s < steps; s++) {
      const a = k * (steps + 1) + s, b = (k + 1) * (steps + 1) + s;
      idx.push(a, b, a + 1, b, b + 1, a + 1);
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
    geo.setIndex(idx); geo.computeVertexNormals();
    this.roofMat = new THREE.MeshLambertMaterial({ color: 0xeef0f1, side: THREE.DoubleSide, transparent: true, opacity: 0.96 });
    this.roofMesh = new THREE.Mesh(geo, this.roofMat);
    this.roof.add(this.roofMesh);
    // cabos radiais
    const lp = [];
    for (let k = 0; k < 120; k++) {
      const t = (k / 120) * Math.PI * 2;
      const [x0, z0] = bowlPoint(bowl, r.inner_d, t), [x1, z1] = bowlPoint(bowl, r.outer_d, t);
      lp.push(x0, r.inner_y - 0.3, z0, x1, r.outer_y - 0.3, z1);
    }
    const lg = new THREE.BufferGeometry(); lg.setAttribute("position", new THREE.Float32BufferAttribute(lp, 3));
    this.cables = new THREE.LineSegments(lg, new THREE.LineBasicMaterial({ color: 0x8c949a }));
    this.roof.add(this.cables);
    const ringMat = new THREE.MeshLambertMaterial({ color: 0x5f666b, side: THREE.DoubleSide });
    this.roof.add(new THREE.Mesh(this._ringStrip(r.inner_d, r.inner_y - 1.4, r.inner_d, r.inner_y + 0.3), ringMat));
    this.roof.add(new THREE.Mesh(this._ringStrip(r.outer_d, r.outer_y - 3, r.outer_d, r.outer_y + 1), ringMat));
    // refletores (LED) na borda interna
    const nL = 240;
    this.ledMat = new THREE.MeshBasicMaterial({ color: 0x8a9196 });
    const leds = new THREE.InstancedMesh(new THREE.BoxGeometry(1.4, 0.45, 0.7), this.ledMat, nL);
    const o = new THREE.Object3D();
    for (let k = 0; k < nL; k++) {
      const t = (k / nL) * Math.PI * 2;
      const [x, z] = bowlPoint(bowl, r.inner_d + 0.6, t);
      o.position.set(x, r.inner_y - 1.7, z);
      o.lookAt(0, 0, 0);
      o.updateMatrix();
      leds.setMatrixAt(k, o.matrix);
    }
    this.roof.add(leds);
    this.scene.add(this.roof);
  }

  _facade() {
    const f = this.geo.facade;
    const mat = new THREE.MeshLambertMaterial({ color: 0xd3d5d4, side: THREE.DoubleSide });
    this.scene.add(new THREE.Mesh(this._ringStrip(f.d, 0, f.d, f.height), mat));
    const nP = 60;
    const pillars = new THREE.InstancedMesh(new THREE.BoxGeometry(1.6, f.height + 4, 3), new THREE.MeshLambertMaterial({ color: 0xe6e7e6 }), nP);
    const o = new THREE.Object3D();
    for (let k = 0; k < nP; k++) {
      const t = (k / nP) * Math.PI * 2;
      const [x, z] = bowlPoint(this.geo.bowl, f.d + 1.5, t);
      o.position.set(x, (f.height + 4) / 2, z); o.lookAt(0, (f.height + 4) / 2, 0); o.updateMatrix();
      pillars.setMatrixAt(k, o.matrix);
    }
    this.scene.add(pillars);
  }

  _seats() {
    const m = this.m, n = m.n;
    const geo = mergeGeos([boxGeo(1, 0.07, 0.4, 0, 0.44, 0.02), boxGeo(1, 0.42, 0.06, 0, 0.69, -0.19)]);
    const mat = new THREE.MeshLambertMaterial({ color: 0xffffff });
    const mesh = new THREE.InstancedMesh(geo, mat, n);
    const a = mesh.instanceMatrix.array;
    for (let i = 0; i < n; i++) {
      const c = Math.cos(m.yaw[i]), s = Math.sin(m.yaw[i]), w = m.width[i] * 0.9, o = i * 16;
      // rotação em Y (yaw) * escala X (largura)
      a[o] = c * w; a[o + 1] = 0; a[o + 2] = -s * w; a[o + 3] = 0;
      a[o + 4] = 0; a[o + 5] = 1; a[o + 6] = 0; a[o + 7] = 0;
      a[o + 8] = s; a[o + 9] = 0; a[o + 10] = c; a[o + 11] = 0;
      a[o + 12] = m.x[i]; a[o + 13] = m.y[i]; a[o + 14] = m.z[i]; a[o + 15] = 1;
    }
    mesh.instanceMatrix.needsUpdate = true;
    mesh.instanceColor = new THREE.InstancedBufferAttribute(new Float32Array(n * 3), 3);
    mesh.frustumCulled = false;
    this.seats = mesh;
    this.scene.add(mesh);
    this.sx = new Float32Array(n); this.sy = new Float32Array(n); this.sd = new Float32Array(n); this.ss = new Float32Array(n);
    this.refreshColors(null);
    const hl = new THREE.Mesh(new THREE.BoxGeometry(1, 0.9, 0.7), new THREE.MeshBasicMaterial({ color: 0xffffff, wireframe: true }));
    hl.visible = false; this.hl = hl; this.scene.add(hl);
  }

  refreshColors(list) {
    const attr = this.seats.instanceColor, arr = attr.array, ed = this.ed;
    let lo = Infinity, hi = -1;
    const put = (i) => {
      const c = ed.display(i, false);
      arr[i * 3] = c[0]; arr[i * 3 + 1] = c[1]; arr[i * 3 + 2] = c[2];
      if (i < lo) lo = i; if (i > hi) hi = i;
    };
    if (!list) for (let i = 0; i < this.m.n; i++) put(i);
    else for (let k = 0; k < list.length; k++) put(list[k]);
    if (hi >= 0) {
      attr.clearUpdateRanges();
      attr.addUpdateRange(lo * 3, (hi - lo + 1) * 3);
      attr.needsUpdate = true;
      this.render();
    }
  }

  // =================================================================== iluminação
  setLighting(mode) {
    this.light = mode;
    const f = this.floods;
    if (mode === "day") {
      this.sky.setColors("#4f8fd6", "#d3e7f6", "#3c463f");
      this.hemi.color.set(0xdcecff); this.hemi.groundColor.set(0x3d5636); this.hemi.intensity = 1.25;
      this.sun.intensity = 1.9; this.sun.color.set(0xfff1dc);
      f.forEach((L) => (L.intensity = 0));
      this.service.intensity = 0;
      this.ledMat.color.set(0x8a9196);
      this.concrete.color.set(0xc4c8cb);
      this.roofMat.emissive.set(0x9aa1a6);
    } else if (mode === "night") {
      this.sky.setColors("#03060c", "#172338", "#07090a");
      this.hemi.color.set(0x3a4766); this.hemi.groundColor.set(0x0b0d0b); this.hemi.intensity = 0.55;
      this.sun.intensity = 0.18; this.sun.color.set(0x9fb2ff);
      f.forEach((L) => (L.intensity = 0));
      this.service.intensity = 2.2; this.service.color.set(0xffc98f);
      this.ledMat.color.set(0x3b3f44);
      this.concrete.color.set(0xa9a59e);
      this.roofMat.emissive.set(0x1a1d22);
    } else {
      this.sky.setColors("#02040a", "#121d30", "#050607");
      this.hemi.color.set(0x8fa6cc); this.hemi.groundColor.set(0x1a2a1a); this.hemi.intensity = 0.55;
      this.sun.intensity = 0;
      f.forEach((L) => { L.intensity = 0.62; L.color.set(0xf3f7ff); });
      this.service.intensity = 0;
      this.ledMat.color.set(0xffffff);
      this.concrete.color.set(0xc9ccd0);
      this.roofMat.emissive.set(0x4a5058);
    }
    this.render();
  }

  setRoof(state) {
    this.roofState = state;
    this.roof.visible = state !== 2;
    this.roofMat.opacity = state === 1 ? 0.28 : 0.96;
    this.roofMat.depthWrite = state === 0;
    this.render();
    return ["Cobertura visível", "Cobertura translúcida", "Cobertura oculta"][state];
  }

  // =================================================================== câmeras
  setCamera(mode, dir) {
    if (mode) this.camMode = mode;
    if (dir) this.dir = dir;
    const c = this.cam, d = this.dir, bowl = this.geo.bowl;
    if (this.camMode === "field") {
      Object.assign(c, { mode: "fps", yaw: YAW[d], pitch: 0.16, fov: 72 });
      c.pos.set(0, this.geo.eye_height, 0);
    } else if (this.camMode === "aerial") {
      Object.assign(c, { mode: "orbit", az: -YAW[d], el: 0.72, radius: 340, fov: 50 });
      c.target.set(0, 6, 0);
    } else if (this.camMode === "top") {
      const phi = POLAR[d], rr = bowlRadius(bowl, 60, phi);
      Object.assign(c, { mode: "fps", yaw: YAW[OPP[d]], pitch: -0.3, fov: 70 });
      c.pos.set(rr * Math.cos(phi), 42.5, rr * Math.sin(phi));
    } else if (this.camMode === "sector") {
      const phi = POLAR[d], rr = bowlRadius(bowl, 30, phi);
      Object.assign(c, { mode: "orbit", az: Math.atan2(-Math.cos(phi), -Math.sin(phi)), el: 0.1, radius: 78, fov: 55 });
      c.target.set(rr * Math.cos(phi), 17, rr * Math.sin(phi));
    }
    this._applyCam();
  }
  _applyCam() {
    const c = this.cam, cam = this.camera;
    cam.fov = c.fov;
    if (c.mode === "fps") {
      cam.position.copy(c.pos);
      const cp = Math.cos(c.pitch);
      cam.lookAt(c.pos.x + Math.sin(c.yaw) * cp, c.pos.y + Math.sin(c.pitch), c.pos.z - Math.cos(c.yaw) * cp);
    } else {
      const ce = Math.cos(c.el);
      cam.position.set(c.target.x + c.radius * Math.sin(c.az) * ce, c.target.y + c.radius * Math.sin(c.el), c.target.z + c.radius * Math.cos(c.az) * ce);
      cam.lookAt(c.target);
    }
    cam.updateProjectionMatrix();
    cam.updateMatrixWorld();
    this.projDirty = true;
    this._compass();
    this.render();
  }
  _compass() {
    const c = this.cam;
    let yaw;
    if (c.mode === "fps") yaw = c.yaw;
    else yaw = -c.az;
    const deg = ((((yaw * 180) / Math.PI) % 360) + 360) % 360;
    const names = ["Norte", "Nordeste", "Leste", "Sudeste", "Sul", "Sudoeste", "Oeste", "Noroeste"];
    const nm = names[Math.round(deg / 45) % 8];
    const lbl = { field: "Meio-campo, 1,70 m", aerial: "Visão aérea", top: `Topo do setor ${DIR_NAME[this.dir]}`, sector: `Setor ${DIR_NAME[this.dir]}` }[this.camMode];
    this.els.compass.textContent = `${lbl} · olhando para ${nm} · ${Math.round(c.fov)}°`;
  }

  resize() {
    const r = this.els.stage.getBoundingClientRect();
    this.w = Math.max(r.width, 10); this.h = Math.max(r.height, 10);
    this.renderer.setSize(this.w, this.h, false);
    this.camera.aspect = this.w / this.h;
    this._applyCam();
  }
  render() {
    if (this.raf) return;
    this.raf = requestAnimationFrame(() => { this.raf = 0; this.renderer.render(this.scene, this.camera); });
  }
  tick() {
    if (this.autoRotate && this.cam.mode === "orbit" && performance.now() - this.lastInteract > 2500) {
      this.cam.az += 0.0016; this._applyCam();
    }
  }
  snapshot() { this.renderer.render(this.scene, this.camera); return this.els.canvas.toDataURL("image/png"); }

  // =================================================================== picking por projeção (rápido, sem raycast)
  _project() {
    if (!this.projDirty) return;
    this.projDirty = false;
    const m = this.m, e = new THREE.Matrix4().multiplyMatrices(this.camera.projectionMatrix, this.camera.matrixWorldInverse).elements;
    const W = this.w, H = this.h, f = H / 2 / Math.tan((this.camera.fov * Math.PI) / 360);
    for (let i = 0; i < m.n; i++) {
      const x = m.x[i], y = m.y[i] + 0.55, z = m.z[i];
      const cw = e[3] * x + e[7] * y + e[11] * z + e[15];
      if (cw < 0.5) { this.sd[i] = -1; continue; }
      const cx = e[0] * x + e[4] * y + e[8] * z + e[12], cy = e[1] * x + e[5] * y + e[9] * z + e[13];
      this.sx[i] = (cx / cw * 0.5 + 0.5) * W;
      this.sy[i] = (1 - (cy / cw * 0.5 + 0.5)) * H;
      this.sd[i] = cw;
      this.ss[i] = (m.width[i] * f) / cw;
    }
  }
  pick(px, py) {
    this._project();
    let best = -1, bd = Infinity;
    for (let i = 0; i < this.m.n; i++) {
      const d = this.sd[i];
      if (d < 0) continue;
      const r = Math.max(3, this.ss[i] * 0.6), dx = this.sx[i] - px, dy = this.sy[i] - py;
      if (dx * dx + dy * dy <= r * r && d < bd) { bd = d; best = i; }
    }
    return best;
  }
  pickRadius(px, py, size) {
    const h = this.pick(px, py);
    if (h < 0) return [];
    if (size <= 1) return [h];
    const m = this.m, r = size * 0.5 * m.width[h], r2 = r * r, out = [];
    const hx = m.x[h], hy = m.y[h], hz = m.z[h];
    for (let i = 0; i < m.n; i++) {
      const dx = m.x[i] - hx, dy = m.y[i] - hy, dz = m.z[i] - hz;
      if (dx * dx + dy * dy + dz * dz <= r2) out.push(i);
    }
    return out;
  }
  pickRect(x0, y0, x1, y1) {
    this._project();
    const ax = Math.min(x0, x1), bx = Math.max(x0, x1), ay = Math.min(y0, y1), by = Math.max(y0, y1), out = [];
    for (let i = 0; i < this.m.n; i++) if (this.sd[i] > 0 && this.sx[i] >= ax && this.sx[i] <= bx && this.sy[i] >= ay && this.sy[i] <= by) out.push(i);
    return out;
  }
  brushPx() { return 0; }
  showRect(x0, y0, x1, y1) {
    const r = this.els.rect;
    r.style.display = "block";
    r.style.left = Math.min(x0, x1) + "px"; r.style.top = Math.min(y0, y1) + "px";
    r.style.width = Math.abs(x1 - x0) + "px"; r.style.height = Math.abs(y1 - y0) + "px";
  }
  hideRect() { this.els.rect.style.display = "none"; }
  _hover(i) {
    const m = this.m;
    if (i >= 0) {
      this.hl.visible = true;
      this.hl.position.set(m.x[i], m.y[i] + 0.5, m.z[i]);
      this.hl.rotation.set(0, m.yaw[i], 0);
      this.hl.scale.set(m.width[i], 1, 1);
    } else this.hl.visible = false;
    this.hooks.onHover(i, "3d");
    this.render();
  }

  // =================================================================== eventos
  _events() {
    const cv = this.els.canvas;
    const xy = (e) => { const r = cv.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
    cv.addEventListener("contextmenu", (e) => e.preventDefault());
    cv.addEventListener("wheel", (e) => {
      e.preventDefault();
      this.lastInteract = performance.now();
      const k = Math.pow(1.0012, e.deltaY);
      if (this.cam.mode === "fps") this.cam.fov = Math.min(Math.max(this.cam.fov * k, 12), 100);
      else this.cam.radius = Math.min(Math.max(this.cam.radius * k, 15), 700);
      this._applyCam();
    }, { passive: false });
    let drag = null;
    cv.addEventListener("pointerdown", (e) => {
      cv.setPointerCapture(e.pointerId);
      cv.focus();
      this.lastInteract = performance.now();
      const [x, y] = xy(e);
      const toolMode = this.interact !== "nav" && e.button === 0 && this.ed.mode !== "home";
      const homeClick = this.ed.mode === "home" && e.button === 0;
      if (toolMode) {
        const saved = this.tools.tool;
        if (this.interact === "select") this.tools.tool = "select";
        this.tools.down(this, e, x, y);
        this.tools._restore = this.interact === "select" ? saved : null;
        drag = { tool: true };
        return;
      }
      drag = { x, y, lx: x, ly: y, button: e.button, moved: false, home: homeClick };
    });
    cv.addEventListener("pointermove", (e) => {
      const [x, y] = xy(e);
      if (drag && drag.tool) { this.tools.move(this, e, x, y); this._hover(this.pick(x, y)); return; }
      if (drag) {
        const dx = x - drag.lx, dy = y - drag.ly;
        drag.lx = x; drag.ly = y;
        if (Math.abs(x - drag.x) + Math.abs(y - drag.y) > 3) drag.moved = true;
        this.lastInteract = performance.now();
        const c = this.cam, k = 0.0045 * (c.fov / 70);
        if (c.mode === "fps") {
          c.yaw -= dx * k; c.pitch = Math.min(Math.max(c.pitch + dy * k, -1.45), 1.45);
        } else if (drag.button === 2 || e.shiftKey) {
          const s = c.radius * 0.0016, ca = Math.cos(c.az), sa = Math.sin(c.az);
          c.target.x -= (dx * ca + dy * sa) * s; c.target.z -= (-dx * sa + dy * ca) * s;
        } else {
          c.az -= dx * 0.005; c.el = Math.min(Math.max(c.el + dy * 0.005, 0.02), 1.52);
        }
        this._applyCam();
        return;
      }
      if (this.interact !== "nav" || this.ed.mode === "home") this._hover(this.pick(x, y));
    });
    const up = (e) => {
      const [x, y] = xy(e);
      if (drag && drag.tool) {
        this.tools.up(this, e, x, y);
        if (this.tools._restore) { this.tools.tool = this.tools._restore; this.tools._restore = null; }
      } else if (drag && drag.home && !drag.moved) {
        this.tools.down(this, e, x, y);
      } else if (drag && !drag.moved && drag.button === 0) {
        this._hover(this.pick(x, y));
      }
      drag = null;
    };
    cv.addEventListener("pointerup", up);
    cv.addEventListener("pointercancel", up);
    cv.addEventListener("pointerleave", () => { if (!drag) { this.hl.visible = false; this.hooks.onHover(-1, "3d"); this.render(); } });
    cv.tabIndex = 0;
    cv.addEventListener("keydown", (e) => {
      const c = this.cam, k = 0.06;
      if (!["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"].includes(e.key)) return;
      e.preventDefault(); e.stopPropagation();
      if (c.mode === "fps") {
        if (e.key === "ArrowLeft") c.yaw -= k; if (e.key === "ArrowRight") c.yaw += k;
        if (e.key === "ArrowUp") c.pitch = Math.min(c.pitch + k, 1.45); if (e.key === "ArrowDown") c.pitch = Math.max(c.pitch - k, -1.45);
      } else {
        if (e.key === "ArrowLeft") c.az += k; if (e.key === "ArrowRight") c.az -= k;
        if (e.key === "ArrowUp") c.el = Math.min(c.el + k, 1.52); if (e.key === "ArrowDown") c.el = Math.max(c.el - k, 0.02);
      }
      this._applyCam();
    });
  }
}
