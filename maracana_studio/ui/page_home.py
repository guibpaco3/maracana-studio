import streamlit as st

from . import state, theme


def render():
    ss = st.session_state
    theme.hero("Planeje mosaicos de cartões e cadeiras no Maracanã, cadeira por cadeira, e veja o resultado do centro do gramado.")
    theme.steps([0])
    t = state.table()
    cfg = state.config()
    zones = state.zone_info()
    paint = sum(z["seat_count"] for z in zones if z["paintable"])
    c = st.columns(4)
    c[0].metric("Cadeiras no modelo", theme.fmt(t["n"]), help="Soma das tabelas de assentos por bloco do Anexo VII (Governo do RJ).")
    c[1].metric("Disponíveis para mosaico", theme.fmt(paint), help="Exclui camarotes, Tribuna de Honra e tribuna de imprensa.")
    c[2].metric("Setores / níveis", f"{len([z for z in zones if z['paintable']])}", help="Zonas pintáveis (setor + nível).")
    c[3].metric("Blocos", theme.fmt(len([b for b in t["blocks"] if not b["block"].startswith("CAM") and b["block"] not in ("TRIBUNA", "LOUNGE")])))
    st.caption(f"Capacidade documentada: {theme.fmt(cfg['meta']['documented_total'])} lugares · "
               f"{theme.fmt(cfg['meta']['documented_released_for_events'])} liberados para eventos (Anexo VII, p.18).")

    state.render_stadium("home", height=640, key="stadium_home")

    left, right = st.columns([3, 1], vertical_alignment="bottom")
    with left:
        state.sync_zone_widget("zones_home")
        names = [z["name"] for z in zones if z["paintable"]]
        st.multiselect("Setores escolhidos", names, key="zones_home", on_change=state.on_zone_widget_change,
                       args=("zones_home",), placeholder="Nenhum: o editor libera todos os setores pintáveis")
    with right:
        if st.button("Criar mosaico  →", type="primary", width="stretch"):
            st.switch_page(st.session_state["_pages"]["editor"])
    sel = ss.zones
    total_sel = sum(z["seat_count"] for z in zones if z["code"] in sel) if sel else paint
    st.caption(f"{len(sel) or 'Todos os'} setores · {theme.fmt(total_sel)} cadeiras para pintar.")
