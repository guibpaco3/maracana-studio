import streamlit as st

from ..mosaic import summary
from . import state, theme


def render():
    ss = st.session_state
    st.markdown("## Editor de mosaicos")
    theme.steps([1, 2, 3, 4])
    with st.expander("Setores no editor", expanded=False):
        state.sync_zone_widget("zones_editor")
        names = [z["name"] for z in state.zone_info() if z["paintable"]]
        st.multiselect("Setores escolhidos", names, key="zones_editor", on_change=state.on_zone_widget_change,
                       args=("zones_editor",), placeholder="Todos os setores pintáveis", label_visibility="collapsed")
        st.caption("A vista **Arquibancada** mostra apenas os setores escolhidos, desenrolados como vistos do meio-campo. "
                   "A **Planta** mostra o estádio inteiro (setores fora da escolha ficam escurecidos e bloqueados).")
    state.render_stadium("editor", height=880, key="stadium_editor")
    t = state.table()
    s = summary(ss.mosaic, t["paintable"], state.zone_mask())
    c = st.columns(5)
    c[0].metric("Cadeiras nos setores", theme.fmt(s["pintaveis"]))
    c[1].metric("Pintadas", theme.fmt(s["pintadas"]))
    c[2].metric("Sem pintura", theme.fmt(s["sem_pintura"]))
    c[3].metric("Preenchido", f"{s['pct_preenchido']:.1f}%")
    c[4].metric("Cores", s["cores"])
    st.caption("Dica: escolha a cor, use **Bloco** ou **Setor** para o fundo e depois **Arrastar**/**Seleção** para os detalhes. "
               "Para imagens e escudos, use a página **Imagem → Mosaico**. Tudo o que você pinta no 2D aparece na hora no 3D.")
