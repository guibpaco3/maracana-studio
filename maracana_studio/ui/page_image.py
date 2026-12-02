import io

import numpy as np
import streamlit as st
from PIL import Image

from .. import imaging
from ..mosaic import normalize_hex
from . import state, theme


@st.cache_data(show_spinner=False, max_entries=8)
def _layout(h: str, key: tuple, kind: str) -> dict:
    t = state.table()
    if kind == "block":
        mask = (t["block"] == key[0]) & t["paintable"]
    else:
        mask = np.isin(t["zone"], np.array(key, dtype=object)) & t["paintable"] if key else t["paintable"].copy()
    return imaging.pano_layout(t, mask)


@st.cache_data(show_spinner=False, max_entries=4)
def _load(data: bytes) -> Image.Image:
    img = Image.open(io.BytesIO(data))
    img.load()
    return img


def render():
    ss = st.session_state
    st.markdown("## Imagem → Mosaico")
    theme.steps([2, 3])
    st.caption("Envie um escudo, bandeira ou desenho. A imagem é convertida em uma matriz de pixels do tamanho da região "
               "(1 pixel ≈ 1 cadeira) e projetada como é vista do **centro do gramado**, evitando distorções.")
    t = state.table()
    up = st.file_uploader("Imagem (PNG ou JPG)", type=["png", "jpg", "jpeg"])
    if not up:
        st.info("Envie uma imagem para começar.")
        return
    try:
        img0 = _load(up.getvalue())
    except Exception as exc:  # noqa: BLE001
        st.error(f"Não foi possível abrir a imagem: {exc}")
        return

    col_cfg, col_prev = st.columns([1, 2], gap="large")
    with col_cfg:
        st.markdown("**1. Onde aplicar**")
        target = st.radio("Região", ["Setores escolhidos", "Vários setores", "Um bloco"], horizontal=True, label_visibility="collapsed")
        zones = state.zone_info()
        names = {z["name"]: z["code"] for z in zones if z["paintable"]}
        if target == "Setores escolhidos":
            key, kind = tuple(sorted(ss.zones)), "zones"
            st.caption(", ".join(state.zone_name(z) for z in ss.zones) if ss.zones else "Nenhum setor escolhido: todos os pintáveis.")
        elif target == "Vários setores":
            pick = st.multiselect("Setores", list(names), default=[state.zone_name(z) for z in ss.zones][:6])
            key, kind = tuple(sorted(names[p] for p in pick)), "zones"
        else:
            blocks = [b["block"] for b in t["blocks"] if not b["block"].startswith("CAM") and b["block"] not in ("TRIBUNA", "LOUNGE", "506")]
            b = st.selectbox("Bloco", blocks, index=blocks.index("110") if "110" in blocks else 0)
            key, kind = (b,), "block"
        lay = _layout(state.geometry_hash(), key, kind)
        if len(lay["idx"]) == 0:
            st.warning("Região vazia.")
            return
        st.caption(f"Resolução da região: {imaging.suggested_grid_text(lay)} · {imaging.angular_size_text(lay)}")
        ratio = (lay["u"].max() - lay["u"].min()) / max(lay["v"].max() - lay["v"].min(), 1e-6)
        if ratio > 4:
            st.caption(f"Vista do meio-campo, esta região é ~{ratio:.0f}× mais larga que alta. "
                       "Para cobrir toda a arquibancada, use o encaixe **Esticar** ou **Preencher**.")

        st.markdown("**2. Cortar e ajustar**")
        hx = st.slider("Corte horizontal (%)", 0, 100, (0, 100))
        vy = st.slider("Corte vertical (%)", 0, 100, (0, 100))
        c1, c2 = st.columns(2)
        bright = c1.slider("Brilho", 0.3, 2.0, 1.0, 0.05)
        contrast = c2.slider("Contraste", 0.3, 2.5, 1.0, 0.05)
        sat = c1.slider("Saturação", 0.0, 2.5, 1.0, 0.05)
        mirror = c2.checkbox("Espelhar", help="Inverte horizontalmente")

        st.markdown("**3. Encaixe e tamanho**")
        fit_lbl = st.radio("Encaixe", ["Ajustar (inteira)", "Preencher (cortar sobras)", "Esticar"], horizontal=True)
        fit = {"Ajustar (inteira)": "contain", "Preencher (cortar sobras)": "cover", "Esticar": "stretch"}[fit_lbl]
        scale = st.slider("Tamanho na região (%)", 10, 100, 100, 5) / 100
        c1, c2 = st.columns(2)
        ox = c1.slider("Deslocar →", -50, 50, 0)
        oy = c2.slider("Deslocar ↓", -50, 50, 0)

        st.markdown("**4. Cores**")
        mode = st.radio("Redução de cores", ["Automática", "Usar uma paleta"], horizontal=True)
        palette = None
        method = "mediancut"
        if mode == "Automática":
            n_colors = st.slider("Quantidade de cores", 2, 32, 6)
            if st.checkbox("Refinar com k-means", value=True, help="Agrupa melhor as cores (um pouco mais lento)"):
                method = "kmeans"
        else:
            options = {p["name"]: p["colors"] for p in state.all_palettes()}
            if ss.mosaic.palette:
                options["Cores do projeto atual"] = list(dict.fromkeys(ss.mosaic.palette))[:64]
            pal_name = st.selectbox("Paleta", list(options))
            palette = options[pal_name]
            st.markdown(" ".join(f'<span class="ms-sw" style="background:{h}"></span>' for h in palette), unsafe_allow_html=True)
            method = "palette"
            n_colors = len(palette)
        dither = st.checkbox("Pontilhado (dithering)", help="Simula tons intermediários alternando cadeiras")
        keep = st.radio("Cadeiras fora da imagem", ["Manter como estão", "Pintar com uma cor de fundo"], horizontal=True)
        bg = None
        if keep != "Manter como estão":
            bg = normalize_hex(st.color_picker("Cor de fundo", "#ffffff"))

    img = imaging.prepare_image(img0, (hx[0], vy[0], hx[1], vy[1]), bright, contrast, sat, mirror)
    with st.spinner("Convertendo…"):
        res = imaging.image_to_seats(img, lay, fit=fit, scale=scale, offset_x=ox, offset_y=oy, n_colors=n_colors,
                                     method=method, palette=palette, dither=dither, background=bg)
        base = state.config()["default_seat_color"]
        cur = ss.mosaic.hex_per_seat(base, state.config()["unavailable_seat_color"], t["paintable"])[lay["idx"]].copy()
        sel = res["inside"] if bg is None else np.ones(len(cur), bool)
        cur[sel] = res["all_hex"][sel]
        preview = imaging.render_pano(lay, cur, width=1500)

    with col_prev:
        st.markdown("**Prévia — vista do meio-campo**")
        st.image(preview, width="stretch")
        a, b = st.columns(2)
        with a:
            st.caption("Imagem recortada e ajustada")
            st.image(img, width="stretch")
        with b:
            gw, gh = res["grid"]
            st.caption(f"Matriz de cadeiras: {gw} × {gh} pixels")
            q = res["quantized"]
            st.image(q.resize((max(1, gw) * max(1, 360 // max(gw, 1)), max(1, gh) * max(1, 360 // max(gw, 1))), Image.Resampling.NEAREST),
                     width="stretch")
        st.markdown("**Cores resultantes**")
        rows = "".join(f'<tr><td><span class="ms-sw" style="background:{h}"></span>{h}</td><td>{theme.fmt(c)}</td>'
                       f'<td>{100 * c / max(len(res["idx"]), 1):.1f}%</td></tr>' for h, c in res["colors"][:32])
        st.markdown(f'<table class="ms-tbl"><tr><th>Cor</th><th>Cadeiras</th><th>%</th></tr>{rows}</table>', unsafe_allow_html=True)
        st.write("")
        if st.button(f"Aplicar ao mosaico ({theme.fmt(len(res['idx']))} cadeiras)", type="primary", width="stretch"):
            ss.image_undo = ss.mosaic.copy()
            m = ss.mosaic.copy()
            m.paint_many(res["idx"], res["hex"])
            m.compact()
            state.set_colors_from_python(m, reset_history=False)
            st.success("Imagem aplicada! Abra o Editor para ajustar detalhes ou ver em 3D.")
        if ss.get("image_undo") is not None and st.button("Desfazer a última aplicação de imagem", width="stretch"):
            state.set_colors_from_python(ss.image_undo, reset_history=False)
            ss.image_undo = None
            st.info("Aplicação desfeita.")
        if st.button("Abrir o editor", width="stretch"):
            st.switch_page(st.session_state["_pages"]["editor"])
