// Carrega a geometria dos assentos (gerada pelo Python a partir do banco) e cria índices.
const TYPES = { f32: Float32Array, i32: Int32Array, u16: Uint16Array, u8: Uint8Array };

export function rowLabel(r) {
  if (r < 26) return String.fromCharCode(65 + r);
  if (r < 52) { const c = String.fromCharCode(65 + r - 26); return c + c; }
  return "R" + (r + 1);
}

function groupIndex(keys, nKeys) {
  const counts = new Int32Array(nKeys + 1);
  for (let i = 0; i < keys.length; i++) counts[keys[i] + 1]++;
  for (let k = 0; k < nKeys; k++) counts[k + 1] += counts[k];
  const off = counts.slice();
  const order = new Int32Array(keys.length);
  const pos = counts.slice(0, nKeys);
  for (let i = 0; i < keys.length; i++) order[pos[keys[i]]++] = i;
  return { get: (k) => order.subarray(off[k], off[k + 1]), off, order };
}

export async function loadModel(base, hash) {
  const [meta, buf] = await Promise.all([
    fetch(`${base}meta_${hash}.json`).then((r) => { if (!r.ok) throw new Error("meta " + r.status); return r.json(); }),
    fetch(`${base}seats_${hash}.bin`).then((r) => { if (!r.ok) throw new Error("bin " + r.status); return r.arrayBuffer(); }),
  ]);
  const m = { meta, n: meta.n, hash };
  for (const f of meta.fields) m[f.name] = new TYPES[f.dtype](buf, f.offset, f.length);
  m.nbr = [m.nbr0, m.nbr1, m.nbr2, m.nbr3];
  m.zones = meta.zones;
  m.zoneCodes = meta.zones.map((z) => z.code);
  m.blocks = meta.blocks;
  m.sectors = [...new Set(meta.zones.map((z) => z.sector))];
  m.zoneSector = new Uint8Array(m.zones.length);
  m.zones.forEach((z, i) => (m.zoneSector[i] = m.sectors.indexOf(z.sector)));
  const nb = m.blocks.length;
  m.byZone = groupIndex(m.zone, m.zones.length);
  m.byBlock = groupIndex(m.block, nb);
  const rowKey = new Int32Array(m.n);
  for (let i = 0; i < m.n; i++) rowKey[i] = m.block[i] * 64 + m.row[i];
  m.byRow = groupIndex(rowKey, nb * 64);
  m.rowKey = rowKey;
  m.bySector = (s) => {
    const parts = [];
    m.zones.forEach((z, zi) => { if (m.zoneSector[zi] === s) parts.push(m.byZone.get(zi)); });
    let len = 0; parts.forEach((p) => (len += p.length));
    const out = new Int32Array(len); let o = 0;
    parts.forEach((p) => { out.set(p, o); o += p.length; });
    return out;
  };
  m.seatId = (i) => `${m.blocks[m.block[i]].block}-${rowLabel(m.row[i])}-${m.number[i]}`;
  m.seatInfo = (i) => {
    const z = m.zones[m.zone[i]];
    const b = m.blocks[m.block[i]].block;
    const blk = b.startsWith("CAM") ? `Camarote ${b.slice(3)}` : b === "TRIBUNA" ? "Tribuna de Honra" : `Bloco ${b}`;
    return `${z.name} · ${blk} · Fila ${rowLabel(m.row[i])} · Cadeira ${m.number[i]}  (${m.seatId(i)})`;
  };
  return m;
}
