// Elementos compartilhados de cenário: textura do gramado, curva do anel, céu.
import * as THREE from "./vendor/three.module.min.js";

export const PITCH_L = 105, PITCH_W = 68, FIELD_MARGIN = 4.5;
export const FIELD_W = PITCH_W + 2 * FIELD_MARGIN; // eixo X
export const FIELD_L = PITCH_L + 2 * FIELD_MARGIN; // eixo Z

/** Textura do gramado (retrato: largura = eixo X, altura = eixo Z; topo = Norte). */
export function fieldTexture(pxPerM = 18) {
  const W = Math.round(FIELD_W * pxPerM), H = Math.round(FIELD_L * pxPerM);
  const cv = document.createElement("canvas");
  cv.width = W; cv.height = H;
  const g = cv.getContext("2d");
  const s = pxPerM;
  const X = (x) => W / 2 + x * s, Y = (z) => H / 2 + z * s;
  g.fillStyle = "#2f7d3c"; g.fillRect(0, 0, W, H);
  const stripes = 14;
  for (let i = 0; i < stripes; i++) {
    g.fillStyle = i % 2 ? "#2f7d3c" : "#38904a";
    const z0 = -PITCH_L / 2 + (i * PITCH_L) / stripes;
    g.fillRect(X(-PITCH_W / 2), Y(z0), PITCH_W * s, (PITCH_L / stripes) * s + 1);
  }
  // leve ruído
  const img = g.getImageData(0, 0, W, H);
  for (let i = 0; i < img.data.length; i += 4) {
    const n = (Math.random() - 0.5) * 10;
    img.data[i] += n; img.data[i + 1] += n; img.data[i + 2] += n;
  }
  g.putImageData(img, 0, 0);
  g.strokeStyle = "rgba(245,248,245,0.95)";
  g.lineWidth = Math.max(2, 0.12 * s);
  const rect = (x0, z0, x1, z1) => g.strokeRect(X(x0), Y(z0), (x1 - x0) * s, (z1 - z0) * s);
  rect(-PITCH_W / 2, -PITCH_L / 2, PITCH_W / 2, PITCH_L / 2);
  g.beginPath(); g.moveTo(X(-PITCH_W / 2), Y(0)); g.lineTo(X(PITCH_W / 2), Y(0)); g.stroke();
  g.beginPath(); g.arc(X(0), Y(0), 9.15 * s, 0, Math.PI * 2); g.stroke();
  g.fillStyle = "rgba(245,248,245,0.95)";
  const dot = (x, z, r = 0.22) => { g.beginPath(); g.arc(X(x), Y(z), r * s, 0, Math.PI * 2); g.fill(); };
  dot(0, 0);
  for (const sg of [-1, 1]) {
    const gl = (sg * PITCH_L) / 2;
    rect(-20.16, Math.min(gl, gl - sg * 16.5), 20.16, Math.max(gl, gl - sg * 16.5));
    rect(-9.16, Math.min(gl, gl - sg * 5.5), 9.16, Math.max(gl, gl - sg * 5.5));
    const spot = gl - sg * 11;
    dot(0, spot);
    // meia-lua: arco de 9,15 m em torno da marca, fora da área
    const lim = Math.acos(5.5 / 9.15);
    g.beginPath();
    if (sg < 0) g.arc(X(0), Y(spot), 9.15 * s, Math.PI / 2 - lim, Math.PI / 2 + lim);
    else g.arc(X(0), Y(spot), 9.15 * s, -Math.PI / 2 - lim, -Math.PI / 2 + lim);
    g.stroke();
    for (const sx of [-1, 1]) {
      g.beginPath();
      const cx = X((sx * PITCH_W) / 2), cy = Y(gl);
      const a0 = sx > 0 ? (sg > 0 ? Math.PI : Math.PI / 2) : sg > 0 ? -Math.PI / 2 : 0;
      g.arc(cx, cy, 1 * s, a0, a0 + Math.PI / 2);
      g.stroke();
    }
  }
  const tex = new THREE.CanvasTexture(cv);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 8;
  return tex;
}

/** Ponto da superelipse do anel (mesma fórmula do Python: maracana_studio/geometry.py). */
export function bowlParams(bowl, d) {
  const f = Math.min(Math.max(d / bowl.d_max, 0), 1);
  return { a: bowl.a0 + d, b: bowl.b0 + d, n: bowl.n_inner + (bowl.n_outer - bowl.n_inner) * f };
}
export function bowlPoint(bowl, d, t) {
  const { a, b, n } = bowlParams(bowl, d);
  const c = Math.cos(t), s = Math.sin(t), e = 2 / n;
  return [a * Math.sign(c) * Math.abs(c) ** e, b * Math.sign(s) * Math.abs(s) ** e];
}
/** Raio da superelipse na direção polar phi. */
export function bowlRadius(bowl, d, phi) {
  const { a, b, n } = bowlParams(bowl, d);
  const c = Math.abs(Math.cos(phi)), s = Math.abs(Math.sin(phi));
  return 1 / Math.pow((c / a) ** n + (s / b) ** n, 1 / n);
}

export function skyDome(top, horizon, bottom) {
  const geo = new THREE.SphereGeometry(1500, 32, 16);
  const mat = new THREE.ShaderMaterial({
    side: THREE.BackSide, depthWrite: false,
    uniforms: { top: { value: new THREE.Color(top) }, hor: { value: new THREE.Color(horizon) }, bot: { value: new THREE.Color(bottom) } },
    vertexShader: "varying vec3 vP; void main(){ vP = normalize(position); gl_Position = projectionMatrix*modelViewMatrix*vec4(position,1.0); }",
    fragmentShader: "uniform vec3 top; uniform vec3 hor; uniform vec3 bot; varying vec3 vP; void main(){ float h=vP.y; vec3 c = h>0.0 ? mix(hor, top, pow(h,0.55)) : mix(hor, bot, pow(-h,0.4)); gl_FragColor=vec4(c,1.0); }",
  });
  const m = new THREE.Mesh(geo, mat);
  m.renderOrder = -10;
  m.setColors = (t, h, b) => { mat.uniforms.top.value.set(t); mat.uniforms.hor.value.set(h); mat.uniforms.bot.value.set(b); };
  return m;
}

export function boardTexture(text) {
  const cv = document.createElement("canvas");
  cv.width = 1024; cv.height = 32;
  const g = cv.getContext("2d");
  const grd = g.createLinearGradient(0, 0, 1024, 0);
  grd.addColorStop(0, "#7a1131"); grd.addColorStop(0.5, "#00613c"); grd.addColorStop(1, "#7a1131");
  g.fillStyle = grd; g.fillRect(0, 0, 1024, 32);
  g.fillStyle = "#ffffff"; g.font = "bold 20px Segoe UI, Arial"; g.textBaseline = "middle";
  const w = g.measureText(text).width + 60;
  for (let x = 10; x < 1024; x += w) g.fillText(text, x, 17);
  const t = new THREE.CanvasTexture(cv);
  t.colorSpace = THREE.SRGBColorSpace;
  t.wrapS = THREE.RepeatWrapping;
  return t;
}

export function panoCut(phiArr, list) {
  // mesmo algoritmo de maracana_studio/imaging.py -> pano_cut_deg
  const hist = new Int32Array(360);
  for (const i of list) {
    let d = (phiArr[i] * 180) / Math.PI;
    d = ((d % 360) + 360) % 360;
    hist[Math.floor(d) % 360]++;
  }
  let anyEmpty = false;
  for (let k = 0; k < 360; k++) if (!hist[k]) { anyEmpty = true; break; }
  if (!anyEmpty) { let mi = 0; for (let k = 1; k < 360; k++) if (hist[k] < hist[mi]) mi = k; return mi + 0.5; }
  let bestLen = 0, bestStart = 0, run = 0, start = 0;
  for (let i = 0; i < 720; i++) {
    if (!hist[i % 360]) { if (run === 0) start = i; run++; if (run > bestLen && run <= 360) { bestLen = run; bestStart = start; } }
    else run = 0;
  }
  return (bestStart + bestLen / 2) % 360;
}
