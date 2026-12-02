"""Estado da sessão Streamlit: modelo do estádio, mosaico atual, projeto e sincronização com o componente."""
from __future__ import annotations

import base64
import time

import numpy as np
import streamlit as st

from .. import database
from ..component import stadium
from ..geometry import load_config
from ..mosaic import PRESET_PALETTES, Mosaic
from ..paths import CONFIG_PATH


@st.cache_resource(show_spinner="Preparando o banco de dados do Maracanã…")
def _bootstrap() -> str:
    return database.ensure_database()


@st.cache_resource(show_spinner=False)
def _table(h: str) -> dict:
    return database.load_seat_table()


@st.cache_resource(show_spinner=False)
def _config(h: str) -> dict:
    return load_config(CONFIG_PATH)


def table() -> dict:
    return _table(_bootstrap())


def config() -> dict:
    return _config(_bootstrap())


def geometry_hash() -> str:
    return _bootstrap()


def zone_info() -> list[dict]:
    return table()["zones"]


def zone_name(code: str) -> str:
    for z in zone_info():
        if z["code"] == code:
            return z["name"]
    return code


def paintable_zone_codes() -> list[str]:
    return [z["code"] for z in zone_info() if z["paintable"]]


def init_session() -> None:
    ss = st.session_state
    if "mosaic" in ss:
        return
    t = table()
    ss.mosaic = Mosaic(t["n"])
    ss.rev = 1
    ss.reset_history = True
    ss.zones = []
    ss.project_id = None
    ss.project_name = "Projeto sem título"
    ss.dirty = False
    ss.autosave = True
    ss.last_seq = {}
    ss.snapshot_png = None
    ss.last_saved = None
    projects = database.list_projects()
    if projects:
        load_project_into_session(projects[0]["id"], quiet=True)


def load_project_into_session(project_id: int, quiet: bool = False) -> bool:
    ss = st.session_state
    t = table()
    p = database.load_project(project_id, geometry_hash(), list(t["seat_id"]))
    if not p:
        return False
    ss.mosaic = Mosaic(t["n"], p["palette"], p["colors"])
    ss.zones = [z for z in p["zones"] if z in paintable_zone_codes()]
    ss.project_id = p["id"]
    ss.project_name = p["name"]
    ss.dirty = False
    ss.rev += 1
    ss.reset_history = True
    if not quiet:
        st.toast(f"Projeto “{p['name']}” carregado" + (" (assentos remapeados para a geometria atual)" if p["remapped"] else ""))
    return True


def new_project(name: str) -> None:
    ss = st.session_state
    ss.mosaic = Mosaic(table()["n"])
    ss.project_id = None
    ss.project_name = name or "Projeto sem título"
    ss.dirty = False
    ss.rev += 1
    ss.reset_history = True
    save_current()


def save_current(quiet: bool = False) -> int:
    ss = st.session_state
    m: Mosaic = ss.mosaic
    pid = database.save_project(ss.project_name, m.palette, m.colors, ss.zones, geometry_hash(), ss.project_id)
    ss.project_id = pid
    ss.dirty = False
    ss.last_saved = time.time()
    if not quiet:
        st.toast("Projeto salvo")
    return pid


def set_colors_from_python(mosaic: Mosaic, reset_history: bool = False) -> None:
    """Toda alteração feita no Python incrementa a revisão -> o componente aplica e registra no histórico."""
    ss = st.session_state
    ss.mosaic = mosaic
    ss.rev += 1
    ss.reset_history = reset_history
    ss.dirty = True
    if ss.autosave and ss.project_id is not None:
        save_current(quiet=True)


def all_palettes() -> list[dict]:
    saved = [{"name": p["name"], "colors": p["colors"], "saved": True} for p in database.list_palettes()]
    return PRESET_PALETTES + saved


def handle_component_value(val) -> None:
    """Processa uma mensagem do componente apenas uma vez (sid + seq)."""
    if not isinstance(val, dict):
        return
    ss = st.session_state
    sid, seq = val.get("sid"), int(val.get("seq", 0))
    if seq <= ss.last_seq.get(sid, 0):
        return
    ss.last_seq[sid] = seq
    kind = val.get("kind")
    if kind == "zones":
        ss.zones = [z for z in val.get("zones", []) if z in paintable_zone_codes()]
    elif kind == "sync":
        n = table()["n"]
        try:
            colors = Mosaic.decode(val.get("colors", ""), n)
        except Exception as exc:  # noqa: BLE001
            st.error(f"Falha ao sincronizar cores: {exc}")
            return
        ss.mosaic = Mosaic(n, list(val.get("palette", [])), colors)
        ss.dirty = True
        for req in val.get("requests", []) or []:
            if req.get("type") == "save_palette" and req.get("colors"):
                database.save_palette(str(req.get("name", "Minha paleta"))[:40], list(req["colors"])[:64])
                st.toast(f"Paleta “{req.get('name')}” salva")
            elif req.get("type") == "snapshot" and str(req.get("png", "")).startswith("data:image/png;base64,"):
                ss.snapshot_png = base64.b64decode(req["png"].split(",", 1)[1])
                st.toast("Imagem 3D recebida — baixe em Projetos e exportação")
        if ss.autosave and ss.project_id is not None:
            save_current(quiet=True)


def render_stadium(mode: str, height: int, key: str) -> None:
    ss = st.session_state
    val = stadium(mode=mode, geometry_hash=geometry_hash(), zones=ss.zones, rev=ss.rev,
                  palette=ss.mosaic.palette, colors=ss.mosaic.encode(), palettes=all_palettes(),
                  height=height, reset_history=ss.reset_history, key=key)
    handle_component_value(val)


def sync_zone_widget(widget_key: str) -> None:
    """Mantém o multiselect de setores coerente com o estado (antes de instanciar o widget)."""
    st.session_state[widget_key] = [zone_name(c) for c in st.session_state.zones]


def on_zone_widget_change(widget_key: str) -> None:
    names = st.session_state.get(widget_key, [])
    by_name = {z["name"]: z["code"] for z in zone_info()}
    st.session_state.zones = [by_name[nm] for nm in names if nm in by_name]


def zone_mask(codes: list[str] | None = None) -> np.ndarray:
    t = table()
    codes = codes if codes is not None else st.session_state.zones
    if not codes:
        return t["paintable"].copy()
    return np.isin(t["zone"], np.array(codes, dtype=object)) & t["paintable"]
