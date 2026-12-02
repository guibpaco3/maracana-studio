"""Ponte Python <-> componente web (2D + 3D com Three.js).

O componente recebe a geometria por arquivo estático (components/stadium/data/*_{hash}.*)
e as cores do projeto como base64 (uint16 por assento). Devolve ao Python:
  {"seq": int, "kind": "sync", "palette": [...], "colors": "<b64>", "requests": [...]}
  {"seq": int, "kind": "zones", "zones": [...]}
"""
from __future__ import annotations

import streamlit.components.v1 as components

from .paths import COMPONENT_DIR

_stadium = components.declare_component("maracana_stadium", path=str(COMPONENT_DIR))


def stadium(*, mode: str, geometry_hash: str, zones: list[str], rev: int, palette: list[str], colors: str,
            palettes: list[dict], height: int = 820, reset_history: bool = False, key: str = "stadium",
            options: dict | None = None):
    return _stadium(mode=mode, hash=geometry_hash, zones=zones, rev=rev, palette=palette, colors=colors,
                    palettes=palettes, height=height, reset_history=reset_history, options=options or {},
                    key=key, default=None)
