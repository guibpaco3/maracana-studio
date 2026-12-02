"""Persistência em SQLite: estrutura do estádio (zonas, blocos, assentos) e projetos.

Tabelas
-------
meta(key, value)                 hash da configuração geométrica atual, estrutura 3D
zones(code, ...)                 setores/níveis (Norte Inferior, Sul Superior N2, ...)
blocks(block, ...)               blocos com contagem documentada
seats(idx, seat_id, ...)         um registro por cadeira (ID, setor, nível, bloco, fila, número, X/Y/Z, ...)
seat_versions(hash, ids)         lista de IDs de cada versão da geometria (para remapear projetos antigos)
projects(id, name, ...)          projetos de mosaico (cores por assento em BLOB compacto)
palettes(id, name, colors)       paletas salvas pelo usuário

Cores de um projeto: vetor uint16 (um valor por assento, na ordem de `seats.idx`),
0 = sem pintura, k = paleta[k-1]. Gravado comprimido (zlib) -> ~10-60 KB por projeto.
"""
from __future__ import annotations

import json
import sqlite3
import time
import zlib
from contextlib import contextmanager
from pathlib import Path

import numpy as np

from . import geometry
from .paths import COMPONENT_DATA_DIR, CONFIG_PATH, DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS zones (
    code TEXT PRIMARY KEY, name TEXT, sector TEXT, level TEXT, paintable INTEGER,
    color TEXT, seat_count INTEGER, ord INTEGER);
CREATE TABLE IF NOT EXISTS blocks (
    ord INTEGER PRIMARY KEY, block TEXT UNIQUE, level TEXT, layer TEXT, grp TEXT,
    zones TEXT, seat_count INTEGER, rows INTEGER);
CREATE TABLE IF NOT EXISTS seats (
    idx INTEGER PRIMARY KEY, seat_id TEXT UNIQUE, sector TEXT, level TEXT, zone TEXT,
    block TEXT, row_label TEXT, row_index INTEGER, number INTEGER,
    x REAL, y REAL, z REAL, yaw REAL, width REAL, phi REAL, elev REAL,
    status_default TEXT, base_color TEXT);
CREATE INDEX IF NOT EXISTS seats_block ON seats(block);
CREATE INDEX IF NOT EXISTS seats_zone ON seats(zone);
CREATE TABLE IF NOT EXISTS seat_versions (hash TEXT PRIMARY KEY, ids BLOB, created_at REAL);
CREATE TABLE IF NOT EXISTS projects (
    id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, created_at REAL, updated_at REAL,
    geometry_hash TEXT, palette TEXT, colors BLOB, zones TEXT, notes TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS palettes (
    id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE, colors TEXT, created_at REAL);
"""


@contextmanager
def connect(path: Path = DB_PATH):
    con = sqlite3.connect(str(path))
    try:
        con.execute("PRAGMA journal_mode=WAL")
        yield con
        con.commit()
    finally:
        con.close()


def _get_meta(con, key):
    row = con.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
    return row[0] if row else None


def _set_meta(con, key, value):
    con.execute("INSERT OR REPLACE INTO meta(key, value) VALUES(?, ?)", (key, value))


def ensure_database(db_path: Path = DB_PATH, config_path: Path = CONFIG_PATH, force: bool = False) -> str:
    """Cria/atualiza o banco. Regenera assentos se a configuração mudou. Retorna o hash."""
    cfg = geometry.load_config(config_path)
    h = geometry.config_hash(cfg)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with connect(db_path) as con:
        con.executescript(SCHEMA)
        if not force and _get_meta(con, "config_hash") == h and _component_files_exist(h):
            return h
        model = geometry.build_seats(cfg)
        _write_structure(con, cfg, model, h)
        _set_meta(con, "config_hash", h)
    write_component_data(cfg, model, h)
    return h


def _write_structure(con, cfg, model, h):
    a = model["arrays"]
    zones = model["zones"]
    codes = model["zone_codes"]
    blocks = model["blocks"]
    n = model["n"]
    ids = geometry.seat_ids(model)
    con.execute("DELETE FROM zones")
    con.execute("DELETE FROM blocks")
    con.execute("DELETE FROM seats")
    zc = np.bincount(a["zone"], minlength=len(codes))
    con.executemany(
        "INSERT INTO zones VALUES (?,?,?,?,?,?,?,?)",
        [(c, zones[c]["name"], zones[c]["sector"], zones[c]["level"], int(zones[c]["paintable"]),
          zones[c]["color"], int(zc[i]), i) for i, c in enumerate(codes)])
    con.executemany(
        "INSERT INTO blocks VALUES (?,?,?,?,?,?,?,?)",
        [(i, b["block"], b["level"], b["layer"], b["group"], ",".join(b["zones"]), b["count"], b["rows"])
         for i, b in enumerate(blocks)])
    base = cfg["default_seat_color"]
    unav = cfg["unavailable_seat_color"]
    rows = []
    for i in range(n):
        zcode = codes[a["zone"][i]]
        z = zones[zcode]
        paint = bool(a["paintable"][i])
        rows.append((i, ids[i], z["sector"], z["level"], zcode, blocks[a["block"][i]]["block"],
                     geometry.row_label(int(a["row"][i])), int(a["row"][i]), int(a["number"][i]),
                     round(float(a["x"][i]), 3), round(float(a["y"][i]), 3), round(float(a["z"][i]), 3),
                     round(float(a["yaw"][i]), 4), round(float(a["width"][i]), 3),
                     round(float(a["phi"][i]), 5), round(float(a["elev"][i]), 5),
                     "disponivel" if paint else "indisponivel", base if paint else unav))
    con.executemany("INSERT INTO seats VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
    con.execute("INSERT OR REPLACE INTO seat_versions VALUES (?,?,?)",
                (h, zlib.compress(json.dumps(ids).encode()), time.time()))
    _set_meta(con, "structure", json.dumps(model["structure"]))


# --------------------------------------------------------------------------- arquivos do componente 3D
def _component_files_exist(h: str) -> bool:
    return (COMPONENT_DATA_DIR / f"seats_{h}.bin").exists() and (COMPONENT_DATA_DIR / f"meta_{h}.json").exists()


def write_component_data(cfg: dict, model: dict, h: str) -> None:
    """Binário compacto (float32/int32/uint16) + JSON de metadados lidos pelo componente web."""
    COMPONENT_DATA_DIR.mkdir(parents=True, exist_ok=True)
    for old in COMPONENT_DATA_DIR.glob("*_*.*"):
        if h not in old.name:
            old.unlink(missing_ok=True)
    a = model["arrays"]
    fields = [
        ("x", "f32", a["x"]), ("y", "f32", a["y"]), ("z", "f32", a["z"]), ("yaw", "f32", a["yaw"]),
        ("width", "f32", a["width"]), ("phi", "f32", a["phi"]), ("elev", "f32", a["elev"]),
        ("du", "f32", a["du"]), ("dv", "f32", a["dv"]),
        ("arc", "f32", a["arc"]), ("rowlen", "f32", a["rowlen"]), ("slope", "f32", a["slope"]),
        ("srow", "f32", a["srow"]),
        ("nbr0", "i32", a["nbr"][0]), ("nbr1", "i32", a["nbr"][1]), ("nbr2", "i32", a["nbr"][2]),
        ("nbr3", "i32", a["nbr"][3]),
        ("zone", "u16", a["zone"]), ("block", "u16", a["block"]), ("row", "u16", a["row"]),
        ("number", "u16", a["number"]), ("layer", "u16", a["layer"]),
        ("paintable", "u8", a["paintable"]),
    ]
    np_types = {"f32": "<f4", "i32": "<i4", "u16": "<u2", "u8": "u1"}
    chunks, desc, off = [], [], 0
    for name, dt, arr in fields:
        buf = np.ascontiguousarray(arr, dtype=np_types[dt]).tobytes()
        desc.append({"name": name, "dtype": dt, "offset": off, "length": int(len(arr))})
        chunks.append(buf)
        off += len(buf)
        pad = (-off) % 4
        if pad:
            chunks.append(b"\0" * pad)
            off += pad
    (COMPONENT_DATA_DIR / f"seats_{h}.bin").write_bytes(b"".join(chunks))
    zc = np.bincount(a["zone"], minlength=len(model["zone_codes"]))
    meta = {
        "hash": h, "n": model["n"], "fields": desc,
        "zones": [{"code": c, **model["zones"][c], "count": int(zc[i])} for i, c in enumerate(model["zone_codes"])],
        "blocks": model["blocks"], "layers": model["layers"], "structure": model["structure"],
        "geometry": {k: v for k, v in cfg["geometry"].items() if not k.startswith("_")},
        "default_seat_color": cfg["default_seat_color"],
        "unavailable_seat_color": cfg["unavailable_seat_color"],
    }
    (COMPONENT_DATA_DIR / f"meta_{h}.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")


# --------------------------------------------------------------------------- leitura do modelo
def load_seat_table(db_path: Path = DB_PATH) -> dict:
    """Carrega os assentos do banco como arrays numpy (fonte única para Python)."""
    with connect(db_path) as con:
        cur = con.execute("SELECT idx, seat_id, sector, level, zone, block, row_label, row_index, number, "
                          "x, y, z, phi, elev, status_default, width FROM seats ORDER BY idx")
        rows = cur.fetchall()
        zones = [dict(zip(("code", "name", "sector", "level", "paintable", "color", "seat_count"), r))
                 for r in con.execute("SELECT code, name, sector, level, paintable, color, seat_count "
                                      "FROM zones ORDER BY ord")]
        blocks = [dict(zip(("block", "level", "layer", "grp", "zones", "seat_count", "rows"), r))
                  for r in con.execute("SELECT block, level, layer, grp, zones, seat_count, rows FROM blocks ORDER BY ord")]
        h = _get_meta(con, "config_hash")
    cols = list(zip(*rows))
    return {
        "hash": h,
        "n": len(rows),
        "seat_id": np.array(cols[1], dtype=object),
        "sector": np.array(cols[2], dtype=object),
        "level": np.array(cols[3], dtype=object),
        "zone": np.array(cols[4], dtype=object),
        "block": np.array(cols[5], dtype=object),
        "row_label": np.array(cols[6], dtype=object),
        "row_index": np.array(cols[7], dtype=np.int32),
        "number": np.array(cols[8], dtype=np.int32),
        "x": np.array(cols[9], dtype=np.float32),
        "y": np.array(cols[10], dtype=np.float32),
        "z": np.array(cols[11], dtype=np.float32),
        "phi": np.array(cols[12], dtype=np.float64),
        "elev": np.array(cols[13], dtype=np.float64),
        "paintable": np.array([s == "disponivel" for s in cols[14]]),
        "width": np.array(cols[15], dtype=np.float32),
        "zones": zones,
        "blocks": blocks,
    }


def load_structure(db_path: Path = DB_PATH) -> list:
    with connect(db_path) as con:
        return json.loads(_get_meta(con, "structure") or "[]")


def seat_ids_for_hash(h: str, db_path: Path = DB_PATH) -> list[str] | None:
    with connect(db_path) as con:
        row = con.execute("SELECT ids FROM seat_versions WHERE hash=?", (h,)).fetchone()
    return json.loads(zlib.decompress(row[0])) if row else None


# --------------------------------------------------------------------------- projetos
def _pack(colors: np.ndarray) -> bytes:
    return zlib.compress(np.ascontiguousarray(colors, dtype="<u2").tobytes(), 6)


def _unpack(blob: bytes) -> np.ndarray:
    return np.frombuffer(zlib.decompress(blob), dtype="<u2").astype(np.uint16)


def list_projects(db_path: Path = DB_PATH) -> list[dict]:
    with connect(db_path) as con:
        rows = con.execute("SELECT id, name, created_at, updated_at FROM projects ORDER BY updated_at DESC").fetchall()
    return [{"id": r[0], "name": r[1], "created_at": r[2], "updated_at": r[3]} for r in rows]


def save_project(name: str, palette: list[str], colors: np.ndarray, zones: list[str], geometry_hash: str,
                 project_id: int | None = None, db_path: Path = DB_PATH) -> int:
    now = time.time()
    with connect(db_path) as con:
        if project_id is None:
            cur = con.execute(
                "INSERT INTO projects(name, created_at, updated_at, geometry_hash, palette, colors, zones) "
                "VALUES (?,?,?,?,?,?,?)",
                (name, now, now, geometry_hash, json.dumps(palette), _pack(colors), json.dumps(zones)))
            return int(cur.lastrowid)
        con.execute("UPDATE projects SET name=?, updated_at=?, geometry_hash=?, palette=?, colors=?, zones=? "
                    "WHERE id=?", (name, now, geometry_hash, json.dumps(palette), _pack(colors),
                                   json.dumps(zones), project_id))
        return project_id


def load_project(project_id: int, current_hash: str, current_ids: list[str] | None = None,
                 db_path: Path = DB_PATH) -> dict | None:
    with connect(db_path) as con:
        r = con.execute("SELECT id, name, geometry_hash, palette, colors, zones FROM projects WHERE id=?",
                        (project_id,)).fetchone()
    if not r:
        return None
    colors = _unpack(r[4])
    remapped = False
    if r[2] != current_hash:
        old_ids = seat_ids_for_hash(r[2], db_path)
        if old_ids is not None and current_ids is not None:
            pos = {sid: i for i, sid in enumerate(current_ids)}
            new = np.zeros(len(current_ids), np.uint16)
            for i, sid in enumerate(old_ids):
                j = pos.get(sid)
                if j is not None and i < len(colors):
                    new[j] = colors[i]
            colors = new
            remapped = True
    return {"id": r[0], "name": r[1], "palette": json.loads(r[3] or "[]"), "colors": colors,
            "zones": json.loads(r[5] or "[]"), "remapped": remapped}


def rename_project(project_id: int, name: str, db_path: Path = DB_PATH) -> None:
    with connect(db_path) as con:
        con.execute("UPDATE projects SET name=?, updated_at=? WHERE id=?", (name, time.time(), project_id))


def duplicate_project(project_id: int, new_name: str, db_path: Path = DB_PATH) -> int:
    now = time.time()
    with connect(db_path) as con:
        cur = con.execute(
            "INSERT INTO projects(name, created_at, updated_at, geometry_hash, palette, colors, zones, notes) "
            "SELECT ?, ?, ?, geometry_hash, palette, colors, zones, notes FROM projects WHERE id=?",
            (new_name, now, now, project_id))
        return int(cur.lastrowid)


def delete_project(project_id: int, db_path: Path = DB_PATH) -> None:
    with connect(db_path) as con:
        con.execute("DELETE FROM projects WHERE id=?", (project_id,))


# --------------------------------------------------------------------------- paletas salvas
def list_palettes(db_path: Path = DB_PATH) -> list[dict]:
    with connect(db_path) as con:
        rows = con.execute("SELECT id, name, colors FROM palettes ORDER BY name").fetchall()
    return [{"id": r[0], "name": r[1], "colors": json.loads(r[2])} for r in rows]


def save_palette(name: str, colors: list[str], db_path: Path = DB_PATH) -> None:
    with connect(db_path) as con:
        con.execute("INSERT INTO palettes(name, colors, created_at) VALUES (?,?,?) "
                    "ON CONFLICT(name) DO UPDATE SET colors=excluded.colors",
                    (name, json.dumps(colors), time.time()))


def delete_palette(palette_id: int, db_path: Path = DB_PATH) -> None:
    with connect(db_path) as con:
        con.execute("DELETE FROM palettes WHERE id=?", (palette_id,))
