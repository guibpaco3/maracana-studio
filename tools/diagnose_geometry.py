"""Imprime diagnósticos da reconstrução: largura média das cadeiras por camada,
fileiras, extensões e verificação das contagens documentadas."""
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from maracana_studio.geometry import build_seats, load_config, seat_ids  # noqa: E402

cfg = load_config(ROOT / "data" / "maracana_config.json")
m = build_seats(cfg)
a = m["arrays"]
print("assentos:", m["n"])
for li, lay in enumerate(m["layers"]):
    sel = a["layer"] == li
    w = a["width"][sel]
    hz = np.hypot(a["x"][sel], a["z"][sel])
    print(f"{lay['id']:10s} n={sel.sum():6d} rows={lay['rows']:2d} largura med={np.median(w):.3f} "
          f"min={w.min():.3f} max={w.max():.3f}  y={a['y'][sel].min():.1f}-{a['y'][sel].max():.1f}  "
          f"dist={hz.min():.1f}-{hz.max():.1f}")
zc = Counter(m["zone_codes"][z] for z in a["zone"])
print(dict(zc))
for b in m["blocks"][:5]:
    print(b)
ids = seat_ids(m)
assert len(set(ids)) == len(ids), "IDs duplicados"
print("ids ok", ids[0], ids[-1])
print("bounds lower", m["structure"][0]["bounds_deg"][:3], "...")
print("vizinhos ausentes:", (a["nbr"] < 0).sum(axis=1))
