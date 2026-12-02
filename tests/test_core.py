"""Testes do núcleo (sem interface). Execute:  python -m pytest -q  (ou python tests/test_core.py)"""
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from maracana_studio import database, exporting, geometry, imaging  # noqa: E402
from maracana_studio.mosaic import Mosaic, color_distribution, grouped_summary, summary  # noqa: E402
from maracana_studio.paths import CONFIG_PATH  # noqa: E402

CFG = geometry.load_config(CONFIG_PATH)
MODEL = geometry.build_seats(CFG)

DOC_ZONES = {"NI": 6478, "NS2": 11437, "NS5": 4431, "SI": 6670, "SS2": 11684, "SS5": 4426, "LI": 2857, "LP": 4794,
             "LS": 9954, "OI": 5267, "MM": 2157, "CC": 5019, "IMP": 264, "CAMO": 1525, "CAML": 675}


def test_total_matches_documentation():
    assert MODEL["n"] == 77638 == CFG["meta"]["documented_total"]


def test_zone_counts_match_documentation():
    a = MODEL["arrays"]
    counts = np.bincount(a["zone"], minlength=len(MODEL["zone_codes"]))
    got = {c: int(counts[i]) for i, c in enumerate(MODEL["zone_codes"])}
    assert got == DOC_ZONES


def test_block_counts_match_config():
    a = MODEL["arrays"]
    expected = {}
    for s in CFG["lower_ring"]["segments"]:
        expected[s["block"]] = expected.get(s["block"], 0) + s["count"]
    for g in CFG["upper_groups"]:
        for lay in g["layers"]:
            for s in lay["segments"]:
                expected[s["block"]] = expected.get(s["block"], 0) + s["count"]
    counts = np.bincount(a["block"], minlength=len(MODEL["blocks"]))
    for bi, b in enumerate(MODEL["blocks"]):
        assert counts[bi] == expected[b["block"]], b["block"]


def test_unique_ids_and_plausible_geometry():
    ids = geometry.seat_ids(MODEL)
    assert len(set(ids)) == len(ids)
    a = MODEL["arrays"]
    horiz = np.hypot(a["x"], a["z"])
    assert horiz.min() > 40 and horiz.max() < 150          # fora do gramado, dentro da fachada
    assert a["y"].min() >= 1.0 and a["y"].max() < 46        # abaixo da cobertura
    lay = [i for i, L in enumerate(MODEL["layers"]) if L["kind"] != "camarote"]
    w = a["width"][np.isin(a["layer"], lay)]
    assert 0.42 < np.median(w) < 0.62                       # largura de cadeira plausível


def test_neighbours_symmetric_on_rows():
    nb = MODEL["arrays"]["nbr"]
    left, right = nb[0], nb[1]
    ok = right[left[left >= 0]]
    assert (ok == np.flatnonzero(left >= 0)).mean() > 0.99


def test_mosaic_encode_paint_compact():
    m = Mosaic(10)
    m.paint(np.array([1, 1, 0, 0, 0, 0, 0, 0, 0, 1], bool), "#FF0000")
    m.paint(np.array([0, 0, 1, 0, 0, 0, 0, 0, 0, 0], bool), "#00ff00")
    m.paint(np.array([0, 0, 1, 0, 0, 0, 0, 0, 0, 0], bool), "#0000ff")
    assert m.palette == ["#ff0000", "#00ff00", "#0000ff"]
    m.compact()
    assert m.palette == ["#ff0000", "#0000ff"]
    back = Mosaic.decode(m.encode(), 10)
    assert (back == m.colors).all()
    d = color_distribution(m)
    assert d[0]["cor"] == "#ff0000" and d[0]["cadeiras"] == 3
    s = summary(m, np.ones(10, bool))
    assert s["pintadas"] == 4 and abs(s["pct_preenchido"] - 40) < 1e-9
    g = grouped_summary(m, np.array(list("aabbbccccc"), dtype=object), np.ones(10, bool))
    assert [x["grupo"] for x in g] == ["a", "b", "c"]


def test_database_roundtrip_and_remap():
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / "t.db"
        h = database.ensure_database(db_path=db)
        t = database.load_seat_table(db)
        assert t["n"] == 77638 and t["hash"] == h
        m = Mosaic(t["n"])
        m.paint(t["zone"] == "SI", "#7a1131")
        pid = database.save_project("teste", m.palette, m.colors, ["SI"], h, db_path=db)
        p = database.load_project(pid, h, list(t["seat_id"]), db_path=db)
        assert (p["colors"] == m.colors).all() and p["zones"] == ["SI"]
        dup = database.duplicate_project(pid, "copia", db_path=db)
        assert len(database.list_projects(db)) == 2
        database.rename_project(dup, "renomeado", db_path=db)
        database.delete_project(dup, db_path=db)
        assert [x["name"] for x in database.list_projects(db)] == ["teste"]
        # remapeamento por ID quando a geometria muda (simulado com ordem invertida)
        ids_rev = list(t["seat_id"])[::-1]
        p2 = database.load_project(pid, "outro-hash", ids_rev, db_path=db)
        assert p2["remapped"] and (p2["colors"][::-1] == m.colors).all()
        database.save_palette("Minha", ["#000000", "#ffffff"], db_path=db)
        assert database.list_palettes(db)[0]["colors"] == ["#000000", "#ffffff"]


def test_image_to_seats_and_exports():
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / "t.db"
        database.ensure_database(db_path=db)
        t = database.load_seat_table(db)
    img = Image.new("RGB", (200, 100), "white")
    for x in range(100):
        for y in range(100):
            img.putpixel((x, y), (122, 17, 49))
    mask = (t["zone"] == "SS2")
    lay = imaging.pano_layout(t, mask)
    res = imaging.image_to_seats(imaging.prepare_image(img), lay, fit="stretch", n_colors=2)
    assert len(res["idx"]) == mask.sum()
    hexes = set(h for h, _ in res["colors"])
    assert len(hexes) == 2
    m = Mosaic(t["n"])
    m.paint_many(res["idx"], res["hex"])
    assert np.count_nonzero(m.colors) == mask.sum()
    # metade esquerda (vista do centro) grená, metade direita branca
    u = lay["u"]
    left = res["hex"][u < np.median(u)]
    assert (left != "#ffffff").mean() > 0.8
    js = exporting.project_to_json("p", t, m, ["SS2"], "#8d97a6", "#4a4f58", only_painted=True)
    name, m2, zones, missing = exporting.project_from_json(js, t)
    assert missing == 0 and zones == ["SS2"]
    assert (np.array(m2.palette)[m2.colors[mask] - 1] == np.array(m.palette)[m.colors[mask] - 1]).all()
    png = exporting.image_bytes(exporting.render_plan(t, m, "#8d97a6", "#4a4f58", size=600))
    assert png[:4] == b"\x89PNG"
    html = exporting.report_html("p", t, m, t["zones"], png)
    assert b"Distribui" in html
    assert exporting.report_csv(t, m).count(b"\n") > 10


if __name__ == "__main__":
    import inspect
    for name, fn in list(globals().items()):
        if name.startswith("test_") and inspect.isfunction(fn):
            fn()
            print("ok", name)
