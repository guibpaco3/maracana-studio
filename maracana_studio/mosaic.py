"""Estado de um mosaico e lógica de edição (independente da interface).

Representação: `colors` = uint16 por assento (0 = sem pintura, k = palette[k-1]).
É a mesma representação trafegada para o componente 2D/3D (base64 little-endian),
garantindo uma única estrutura de dados para todas as vistas.
"""
from __future__ import annotations

import base64
import re
from dataclasses import dataclass, field

import numpy as np

HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")

PRESET_PALETTES = [
    {"name": "Fluminense", "colors": ["#7a1131", "#00613c", "#ffffff"]},
    {"name": "Brasil", "colors": ["#009c3b", "#ffdf00", "#002776", "#ffffff"]},
    {"name": "Preto e branco", "colors": ["#111111", "#ffffff"]},
    {"name": "Vermelho e branco", "colors": ["#d1121b", "#ffffff"]},
    {"name": "Azul e branco", "colors": ["#0b3d91", "#ffffff"]},
]


def normalize_hex(value: str) -> str | None:
    if not isinstance(value, str):
        return None
    v = value.strip()
    if not v.startswith("#"):
        v = "#" + v
    if len(v) == 4 and re.match(r"^#[0-9a-fA-F]{3}$", v):
        v = "#" + "".join(ch * 2 for ch in v[1:])
    return v.lower() if HEX_RE.match(v) else None


def hex_to_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def rgb_to_hex(rgb) -> str:
    return "#%02x%02x%02x" % tuple(int(max(0, min(255, c))) for c in rgb[:3])


@dataclass
class Mosaic:
    n: int
    palette: list[str] = field(default_factory=list)
    colors: np.ndarray | None = None

    def __post_init__(self):
        if self.colors is None:
            self.colors = np.zeros(self.n, np.uint16)

    # ------------------------------------------------------------ codificação
    def encode(self) -> str:
        return base64.b64encode(np.ascontiguousarray(self.colors, dtype="<u2").tobytes()).decode("ascii")

    @staticmethod
    def decode(b64: str, n: int) -> np.ndarray:
        arr = np.frombuffer(base64.b64decode(b64), dtype="<u2").astype(np.uint16)
        if len(arr) != n:
            raise ValueError(f"tamanho inesperado: {len(arr)} != {n}")
        return arr

    def copy(self) -> "Mosaic":
        return Mosaic(self.n, list(self.palette), self.colors.copy())

    # ------------------------------------------------------------ edição
    def color_index(self, hex_color: str) -> int:
        h = normalize_hex(hex_color)
        if h is None:
            raise ValueError(f"cor inválida: {hex_color}")
        if h in self.palette:
            return self.palette.index(h) + 1
        self.palette.append(h)
        if len(self.palette) >= 65535:
            raise ValueError("limite de cores atingido")
        return len(self.palette)

    def paint(self, mask: np.ndarray, hex_color: str, paintable: np.ndarray | None = None) -> int:
        m = np.asarray(mask, bool)
        if paintable is not None:
            m = m & paintable
        k = self.color_index(hex_color)
        changed = int(np.count_nonzero(self.colors[m] != k))
        self.colors[m] = k
        return changed

    def paint_many(self, indices: np.ndarray, hex_colors: list[str] | np.ndarray) -> None:
        """Atribui uma cor (hex) diferente para cada índice de assento (em lote)."""
        hex_colors = np.asarray(hex_colors, dtype=object)
        uniq, inv = np.unique(hex_colors, return_inverse=True)
        codes = np.array([self.color_index(h) for h in uniq], np.uint16)
        self.colors[np.asarray(indices)] = codes[inv]

    def erase(self, mask: np.ndarray) -> int:
        m = np.asarray(mask, bool)
        changed = int(np.count_nonzero(self.colors[m]))
        self.colors[m] = 0
        return changed

    def compact(self) -> None:
        """Remove cores sem uso e renumera a paleta (mantém a ordem de primeira utilização)."""
        used = np.unique(self.colors)
        used = used[used > 0]
        remap = np.zeros(len(self.palette) + 1, np.uint16)
        new_palette = []
        for k in used:
            h = self.palette[k - 1]
            if h in new_palette:
                remap[k] = new_palette.index(h) + 1
            else:
                new_palette.append(h)
                remap[k] = len(new_palette)
        self.colors = remap[self.colors]
        self.palette = new_palette

    def hex_per_seat(self, base: str, unavailable: str, paintable: np.ndarray) -> np.ndarray:
        lut = np.array([base] + list(self.palette), dtype=object)
        out = lut[self.colors]
        out[~paintable] = unavailable
        return out

    def status(self, paintable: np.ndarray) -> np.ndarray:
        st = np.where(self.colors > 0, "pintada", "disponivel").astype(object)
        st[~paintable] = "indisponivel"
        return st


# ---------------------------------------------------------------- estatísticas
def color_distribution(m: Mosaic, mask: np.ndarray | None = None) -> list[dict]:
    """Quantidade de cadeiras por cor (somente pintadas) dentro da máscara."""
    c = m.colors if mask is None else m.colors[mask]
    total = len(c)
    counts = np.bincount(c, minlength=len(m.palette) + 1)
    merged: dict[str, int] = {}
    for k in range(1, len(counts)):
        if counts[k]:
            h = m.palette[k - 1]
            merged[h] = merged.get(h, 0) + int(counts[k])
    painted = sum(merged.values())
    rows = [{"cor": h, "cadeiras": v,
             "pct_total": (100.0 * v / total) if total else 0.0,
             "pct_pintadas": (100.0 * v / painted) if painted else 0.0}
            for h, v in merged.items()]
    rows.sort(key=lambda r: -r["cadeiras"])
    return rows


def summary(m: Mosaic, paintable: np.ndarray, mask: np.ndarray | None = None) -> dict:
    sel = np.ones(m.n, bool) if mask is None else np.asarray(mask, bool)
    total = int(sel.sum())
    avail = int((sel & paintable).sum())
    painted = int(np.count_nonzero(m.colors[sel & paintable]))
    return {
        "total": total,
        "pintaveis": avail,
        "indisponiveis": total - avail,
        "pintadas": painted,
        "sem_pintura": avail - painted,
        "pct_preenchido": (100.0 * painted / avail) if avail else 0.0,
        "cores": len(color_distribution(m, sel)),
    }


def grouped_summary(m: Mosaic, keys: np.ndarray, paintable: np.ndarray, within: np.ndarray | None = None) -> list[dict]:
    """Resumo por grupo (setor, zona, bloco...), opcionalmente restrito a uma máscara."""
    keys = np.asarray(keys, dtype=object)
    within = np.ones(len(keys), bool) if within is None else np.asarray(within, bool)
    out = []
    sub = keys[within].astype(str)
    uniq, first = np.unique(sub, return_index=True)
    skeys = keys.astype(str)
    for key in uniq[np.argsort(first)]:
        mask = (skeys == key) & within
        s = summary(m, paintable, mask)
        dist = color_distribution(m, mask & paintable)
        s["grupo"] = key
        s["cor_principal"] = dist[0]["cor"] if dist else None
        s["distribuicao"] = dist
        out.append(s)
    return out
