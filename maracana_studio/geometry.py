"""Reconstrução geométrica dos assentos do Maracanã.

Entrada: data/maracana_config.json
  * contagens por bloco  -> DOCUMENTADAS (Anexo VII, p.19-23)
  * curva da arquibancada, fileiras, alturas, ângulos -> ESTIMADAS (ver docs/PESQUISA.md)

Saída: tabela de assentos (um registro por cadeira) com ID, setor, nível, bloco,
fila, número, coordenadas X/Y/Z e dados auxiliares para as vistas 2D/3D.

Sistema de coordenadas (metros): origem na marca do meio-campo, X para o Leste,
Z para o Sul, Y para cima. O gramado (105 x 68 m) tem o comprimento no eixo Z.

Algoritmo
---------
1. Cada "camada" (layer) é uma arquibancada contínua: N1 (anel inferior inteiro),
   ou uma das camadas do anel superior (N2, N3, N5, camarotes) dentro de um setor.
2. A camada ocupa um intervalo de ângulo polar. Os segmentos (blocos) recebem uma
   fatia do arco proporcional ao número documentado de assentos, medida na fileira
   do meio -> largura de cadeira uniforme dentro da camada.
3. As fronteiras entre blocos são radiais (mesmo ângulo polar em todas as fileiras);
   entre blocos diferentes é descontado um corredor (escada).
4. Em cada bloco, as cadeiras são distribuídas entre as fileiras proporcionalmente
   ao comprimento de cada fileira (as de trás são mais longas). A soma por bloco é
   exatamente o valor documentado.
"""
from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np

GEOMETRY_VERSION = "5"
LUT_N = 4096
TWO_PI = 2.0 * math.pi


def row_label(r: int) -> str:
    """Fileiras A..Z e depois AA, BB, ..., ZZ (Anexo VII p.29)."""
    if r < 26:
        return chr(65 + r)
    if r < 52:
        return chr(65 + r - 26) * 2
    return f"R{r + 1}"


# --------------------------------------------------------------------------- curva
class Curve:
    """Superelipse afastada d metros da borda interna do anel inferior."""

    def __init__(self, bowl: dict, d: float):
        frac = min(max(d / bowl["d_max"], 0.0), 1.0)
        self.a = bowl["a0"] + d
        self.b = bowl["b0"] + d
        self.n = bowl["n_inner"] + (bowl["n_outer"] - bowl["n_inner"]) * frac
        t = np.linspace(0.0, TWO_PI, LUT_N + 1)
        c, s = np.cos(t), np.sin(t)
        e = 2.0 / self.n
        self.x = self.a * np.sign(c) * np.abs(c) ** e
        self.z = self.b * np.sign(s) * np.abs(s) ** e
        seg = np.hypot(np.diff(self.x), np.diff(self.z))
        self.S = np.concatenate([[0.0], np.cumsum(seg)])
        self.P = float(self.S[-1])
        phi = np.unwrap(np.arctan2(self.z, self.x))
        phi[0] = 0.0
        phi[-1] = TWO_PI
        self.phi = phi

    def s_of_phi(self, phi):
        p = np.mod(np.asarray(phi, dtype=float), TWO_PI)
        return np.interp(p, self.phi, self.S)

    def phi_of_s(self, s):
        return np.interp(np.mod(np.asarray(s, dtype=float), self.P), self.S, self.phi)

    def point(self, s):
        s = np.mod(np.asarray(s, dtype=float), self.P)
        x = np.interp(s, self.S, self.x)
        z = np.interp(s, self.S, self.z)
        # normal externa via diferença finita
        h = 0.05
        x1 = np.interp(np.mod(s + h, self.P), self.S, self.x)
        z1 = np.interp(np.mod(s + h, self.P), self.S, self.z)
        x0 = np.interp(np.mod(s - h, self.P), self.S, self.x)
        z0 = np.interp(np.mod(s - h, self.P), self.S, self.z)
        tx, tz = x1 - x0, z1 - z0
        ln = np.hypot(tx, tz) + 1e-12
        nx, nz = tz / ln, -tx / ln
        return x, z, nx, nz


@dataclass
class LayerSpec:
    uid: str
    level: str
    kind: str
    d0: float
    rows: int
    row_depth: float
    y0: float
    rise0: float
    rise1: float
    aisle: float
    phi_from: float  # rad (maior)
    span: float      # rad (> 0), percorrido no sentido decrescente de phi (anti-horário da numeração)
    segments: list
    group: str

    def rises(self):
        if self.rows <= 1:
            return np.array([self.rise0])
        return np.linspace(self.rise0, self.rise1, self.rows)

    def tread_heights(self):
        r = self.rises()
        return self.y0 + np.concatenate([[0.0], np.cumsum(r[:-1])])

    def edge_d(self, e):
        return self.d0 + e * self.row_depth


def config_hash(cfg: dict) -> str:
    raw = json.dumps(cfg, sort_keys=True, ensure_ascii=False) + GEOMETRY_VERSION
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]


def _layers_from_config(cfg: dict) -> list[LayerSpec]:
    geo = cfg["geometry"]
    bowl = geo["bowl"]
    layers: list[LayerSpec] = []

    lr = cfg["lower_ring"]
    L = lr["layer"]
    segs = lr["segments"]
    # Ancora: centro do trecho contínuo de zonas Oeste do anel inferior em 180°
    mid = Curve(bowl, L["d0"] + L["rows"] * L["row_depth"] / 2)
    w = np.array([s["count"] for s in segs], float)
    cum = np.concatenate([[0.0], np.cumsum(w)]) / w.sum() * mid.P
    anchor_z = set(lr["anchor"]["zones"])
    idx = [i for i, s in enumerate(segs) if s["zone"] in anchor_z]
    p_c = (cum[idx[0]] + cum[idx[-1] + 1]) / 2
    s_anchor = float(mid.s_of_phi(math.radians(lr["anchor"]["polar_deg"])))
    phi_from = float(mid.phi_of_s(s_anchor + p_c))
    layers.append(LayerSpec(L["id"], L["level"], L.get("kind", "stand"), L["d0"], L["rows"], L["row_depth"],
                            L["y0"], L["rise0"], L["rise1"], L.get("aisle", geo["aisle_width"]),
                            phi_from, TWO_PI, segs, lr["id"]))
    for g in cfg["upper_groups"]:
        pf, pt = math.radians(g["polar_from"]), math.radians(g["polar_to"])
        span = pf - pt
        for L in g["layers"]:
            layers.append(LayerSpec(L["id"], L["level"], L.get("kind", "stand"), L["d0"], L["rows"],
                                    L["row_depth"], L["y0"], L["rise0"], L["rise1"],
                                    L.get("aisle", geo["aisle_width"]), pf, span, L["segments"], g["id"]))
    return layers


def _largest_remainder(weights: np.ndarray, total: int) -> np.ndarray:
    if total <= 0 or weights.sum() <= 0:
        return np.zeros(len(weights), int)
    raw = weights / weights.sum() * total
    base = np.floor(raw).astype(int)
    rem = total - base.sum()
    if rem > 0:
        order = np.argsort(-(raw - base))
        base[order[:rem]] += 1
    return base


def build_seats(cfg: dict) -> dict:
    """Retorna dicionário com arrays numpy (um elemento por assento) + estrutura 3D."""
    geo = cfg["geometry"]
    bowl = geo["bowl"]
    eye = geo["eye_height"]
    depth_ratio = geo["seat_depth_ratio"]
    zones = cfg["zones"]
    zone_codes = list(zones.keys())
    layers = _layers_from_config(cfg)

    cols = {k: [] for k in ("x", "y", "z", "nx", "nz", "width", "rise", "zone", "layer", "row", "number",
                            "block", "prog", "rowlen", "arc", "slope", "srow")}
    structure = []
    block_order: list[str] = []
    block_info: dict[str, dict] = {}

    for li, lay in enumerate(layers):
        segs = lay.segments
        nseg = len(segs)
        weights = np.array([s.get("gap_weight", s["count"]) for s in segs], float)
        mid = Curve(bowl, lay.edge_d(lay.rows / 2))
        s_from_mid = float(mid.s_of_phi(lay.phi_from))
        L_mid = mid.P if lay.span >= TWO_PI - 1e-9 else float(np.mod(s_from_mid - mid.s_of_phi(lay.phi_from - lay.span), mid.P))
        full = lay.span >= TWO_PI - 1e-9
        # reserva os corredores antes de dividir o arco: arco_k = count_k * w + corredores_k
        ins = np.zeros(nseg)
        for k in range(nseg):
            prev_b = segs[(k - 1) % nseg]["block"] if (full or k > 0) else None
            next_b = segs[(k + 1) % nseg]["block"] if (full or k < nseg - 1) else None
            ins[k] = (lay.aisle / 2 if prev_b != segs[k]["block"] else 0.0) + \
                     (lay.aisle / 2 if next_b != segs[k]["block"] else 0.0)
        w_seat = max(L_mid - ins.sum(), 1e-6) / weights.sum()
        arcs = weights * w_seat + ins
        cum = np.concatenate([[0.0], np.cumsum(arcs)])
        bounds_phi = mid.phi_of_s(s_from_mid - cum)  # nseg+1 ângulos polares (decrescentes)

        rises = lay.rises()
        heights = lay.tread_heights()
        row_curves = [Curve(bowl, lay.edge_d(r + depth_ratio)) for r in range(lay.rows)]

        # comprimento útil de cada segmento em cada fileira
        lens = np.zeros((nseg, lay.rows))
        starts = np.zeros((nseg, lay.rows))
        for r, cv in enumerate(row_curves):
            s_b = cv.s_of_phi(bounds_phi)
            for k in range(nseg):
                L = float(np.mod(s_b[k] - s_b[k + 1], cv.P))
                if full and nseg == 1:
                    L = cv.P
                prev_b = segs[(k - 1) % nseg]["block"] if (full or k > 0) else None
                next_b = segs[(k + 1) % nseg]["block"] if (full or k < nseg - 1) else None
                ins0 = lay.aisle / 2 if prev_b != segs[k]["block"] else 0.0
                ins1 = lay.aisle / 2 if next_b != segs[k]["block"] else 0.0
                lens[k, r] = max(L - ins0 - ins1, 0.05 * L)
                starts[k, r] = s_b[k] - min(ins0, 0.475 * L)

        number_offset: dict[tuple, int] = {}
        for k, seg in enumerate(segs):
            cnt = int(seg["count"])
            b = seg["block"]
            if b not in block_info:
                block_order.append(b)
                block_info[b] = {"block": b, "level": lay.level, "layer": lay.uid, "group": lay.group,
                                 "zones": [], "count": 0, "rows": 0}
            if cnt <= 0:
                continue
            if seg["zone"] not in block_info[b]["zones"]:
                block_info[b]["zones"].append(seg["zone"])
            block_info[b]["count"] += cnt
            per_row = _largest_remainder(lens[k], cnt)
            for r, n in enumerate(per_row):
                if n <= 0:
                    continue
                cv = row_curves[r]
                step = lens[k, r] / n
                s = starts[k, r] - (np.arange(n) + 0.5) * step
                x, z, nx, nz = cv.point(s)
                key = (b, r)
                off = number_offset.get(key, 0)
                number_offset[key] = off + n
                block_info[b]["rows"] = max(block_info[b]["rows"], r + 1)
                cols["x"].append(x)
                cols["z"].append(z)
                cols["nx"].append(nx)
                cols["nz"].append(nz)
                cols["y"].append(np.full(n, heights[r]))
                cols["rise"].append(np.full(n, rises[r]))
                cols["width"].append(np.full(n, step))
                cols["zone"].append(np.full(n, zone_codes.index(seg["zone"])))
                cols["layer"].append(np.full(n, li))
                cols["row"].append(np.full(n, r))
                cols["number"].append(off + 1 + np.arange(n))
                cols["block"].append(np.full(n, len(block_order) - 1 if b == block_order[-1] else block_order.index(b)))
                # progresso normalizado ao longo da fileira (para vizinhança)
                prog = np.mod(cv.s_of_phi(lay.phi_from) - s, cv.P) / (cv.P if full else max(
                    float(np.mod(cv.s_of_phi(lay.phi_from) - cv.s_of_phi(lay.phi_from - lay.span), cv.P)), 1e-6))
                cols["prog"].append(prog)
                cols["rowlen"].append(np.full(n, cv.P))
                # vista "desenrolada": posição ao longo da fileira (m) e distância subindo a arquibancada (m)
                cols["arc"].append(np.mod(s, cv.P))
                d_e = lay.edge_d(r + depth_ratio)
                cols["slope"].append(np.full(n, math.hypot(d_e, heights[r])))
                cols["srow"].append(np.full(n, math.hypot(lay.edge_d(r + 1) - lay.edge_d(r), rises[r])))

        # ---------------- estrutura 3D (polilinhas das bordas dos degraus)
        deg_span = math.degrees(lay.span)
        M = max(24, int(deg_span * 2)) + 1
        phis = np.linspace(lay.phi_from, lay.phi_from - lay.span, M)
        edges_x, edges_z = [], []
        for e in range(lay.rows + 1):
            cv = Curve(bowl, lay.edge_d(e))
            x, z, _, _ = cv.point(cv.s_of_phi(phis))
            edges_x.append(np.round(x, 3).tolist())
            edges_z.append(np.round(z, 3).tolist())
        structure.append({
            "id": lay.uid, "level": lay.level, "kind": lay.kind, "group": lay.group, "full": full,
            "rows": lay.rows, "heights": np.round(heights, 3).tolist(), "rises": np.round(rises, 3).tolist(),
            "edges_x": edges_x, "edges_z": edges_z,
            "bounds_deg": np.round(np.degrees(bounds_phi), 3).tolist(),
            "seg_zones": [sg["zone"] for sg in segs],
            "seg_blocks": [sg["block"] for sg in segs],
        })

    out = {k: np.concatenate(v) for k, v in cols.items()}
    n = len(out["x"])
    out["x"] = out["x"].astype(np.float32)
    out["z"] = out["z"].astype(np.float32)
    out["y"] = out["y"].astype(np.float32)
    # orientação: cadeira olha para dentro (-normal)
    out["yaw"] = np.arctan2(-out["nx"], -out["nz"]).astype(np.float32)
    horiz = np.hypot(out["x"], out["z"])
    out["phi"] = np.arctan2(out["z"], out["x"]).astype(np.float32)
    out["elev"] = np.arctan2(out["y"] + 0.45 - eye, horiz).astype(np.float32)
    out["du"] = (out["width"] / horiz).astype(np.float32)
    out["dv"] = (out["rise"] * np.cos(out["elev"]) ** 2 / horiz * 1.0 + 0.0).astype(np.float32)
    out["dv"] = np.maximum(out["dv"], (out["rise"] / horiz) * 0.6).astype(np.float32)
    out["paintable"] = np.array([zones[zone_codes[z]]["paintable"] for z in out["zone"]], bool)

    # vizinhança (esquerda, direita, frente, trás) para o balde de tinta
    nbr = np.full((4, n), -1, np.int32)
    key = out["layer"].astype(np.int64) * 1000 + out["row"]
    order = np.lexsort((out["prog"], key))
    sk = key[order]
    breaks = np.flatnonzero(np.diff(sk)) + 1
    groups = np.split(order, breaks)
    by_key = {int(key[g[0]]): g for g in groups}
    for g in groups:
        li = int(out["layer"][g[0]])
        full = structure[li]["full"]
        if len(g) > 1:
            nbr[0, g[1:]] = g[:-1]
            nbr[1, g[:-1]] = g[1:]
            if full:
                nbr[0, g[0]] = g[-1]
                nbr[1, g[-1]] = g[0]
        k0 = int(key[g[0]])
        for side, dk in ((2, -1), (3, 1)):
            other = by_key.get(k0 + dk)
            if other is None:
                continue
            op = out["prog"][other]
            pos = np.searchsorted(op, out["prog"][g])
            pos = np.clip(pos, 0, len(other) - 1)
            prev = np.clip(pos - 1, 0, len(other) - 1)
            choose = np.where(np.abs(op[prev] - out["prog"][g]) < np.abs(op[pos] - out["prog"][g]), prev, pos)
            nbr[side, g] = other[choose]
    out["nbr"] = nbr

    blocks = [block_info[b] for b in block_order]
    return {
        "arrays": out,
        "n": n,
        "zones": zones,
        "zone_codes": zone_codes,
        "blocks": blocks,
        "layers": [{"id": l.uid, "level": l.level, "kind": l.kind, "group": l.group, "rows": l.rows} for l in layers],
        "structure": structure,
    }


def seat_ids(model: dict) -> list[str]:
    a = model["arrays"]
    blocks = model["blocks"]
    return [f"{blocks[b]['block']}-{row_label(int(r))}-{int(num)}"
            for b, r, num in zip(a["block"], a["row"], a["number"])]


def load_config(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))
