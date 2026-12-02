import pandas as pd
import streamlit as st

from .. import database
from ..paths import CONFIG_PATH, ROOT
from . import state, theme


def render():
    st.markdown("## Sobre os dados")
    cfg = state.config()
    t = state.table()
    st.markdown(
        '<span class="ms-badge ms-doc">DOCUMENTADO</span> contagens por bloco, níveis, capacidade, gramado, numeração das fileiras '
        '&nbsp; <span class="ms-badge ms-est">ESTIMADO</span> posição de cada cadeira (fileiras por bloco, cadeiras por fileira, coordenadas)',
        unsafe_allow_html=True)
    st.write("")
    c = st.columns(4)
    c[0].metric("Total documentado", theme.fmt(cfg["meta"]["documented_total"]))
    c[1].metric("Assentos no modelo", theme.fmt(t["n"]))
    c[2].metric("Liberados p/ eventos (doc.)", theme.fmt(cfg["meta"]["documented_released_for_events"]))
    c[3].metric("Geometria", t["hash"])

    st.markdown("#### Setores e níveis")
    rows = []
    for z in state.zone_info():
        rows.append({"Setor/nível": z["name"], "Setor": z["sector"], "Nível": z["level"], "Cadeiras": z["seat_count"],
                     "Mosaico": "sim" if z["paintable"] else "não (camarote/imprensa)"})
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")

    st.markdown("#### Blocos")
    st.dataframe(pd.DataFrame([{"Bloco": b["block"], "Nível": b["level"], "Camada": b["layer"], "Zonas": b["zones"],
                                "Cadeiras (doc.)": b["seat_count"], "Fileiras (estim.)": b["rows"]}
                               for b in t["blocks"] if b["block"] != "LOUNGE"]),
                 hide_index=True, width="stretch", height=320)

    st.markdown("#### Pesquisa e metodologia")
    doc = ROOT / "docs" / "PESQUISA.md"
    if doc.exists():
        with st.expander("Abrir documentação completa (docs/PESQUISA.md)"):
            st.markdown(doc.read_text(encoding="utf-8"))
    st.markdown("#### Corrigir a geometria")
    st.caption(f"Edite `{CONFIG_PATH.relative_to(ROOT)}` (quantidades, fileiras, alturas, ângulos). "
               "Ao reiniciar, o banco e os arquivos do 3D são regenerados automaticamente; projetos antigos são remapeados pelo ID das cadeiras.")
    if st.button("Regenerar agora"):
        database.ensure_database(force=True)
        st.cache_resource.clear()
        st.cache_data.clear()
        st.success("Banco regenerado. A página será recarregada.")
        st.rerun()
