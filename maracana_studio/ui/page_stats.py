import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

from ..mosaic import color_distribution, grouped_summary, summary
from . import state, theme


def render():
    ss = st.session_state
    st.markdown("## Estatísticas")
    t = state.table()
    m = ss.mosaic
    zones = state.zone_info()
    zname = {z["code"]: z["name"] for z in zones}

    scope = st.radio("Abrangência", ["Estádio inteiro", "Setores escolhidos", "Um setor/nível", "Um bloco"], horizontal=True)
    mask = np.ones(t["n"], bool)
    label = "Estádio inteiro"
    if scope == "Setores escolhidos":
        mask = state.zone_mask()
        label = ", ".join(zname[z] for z in ss.zones) or "todos os setores pintáveis"
    elif scope == "Um setor/nível":
        z = st.selectbox("Setor/nível", [z["name"] for z in zones])
        code = next(q["code"] for q in zones if q["name"] == z)
        mask = t["zone"] == code
        label = z
    elif scope == "Um bloco":
        blocks = [b["block"] for b in t["blocks"] if b["block"] != "LOUNGE"]
        b = st.selectbox("Bloco", blocks)
        mask = t["block"] == b
        label = f"Bloco {b}"

    s = summary(m, t["paintable"], mask)
    c = st.columns(6)
    c[0].metric("Cadeiras", theme.fmt(s["total"]))
    c[1].metric("Pintadas", theme.fmt(s["pintadas"]))
    c[2].metric("Sem pintura", theme.fmt(s["sem_pintura"]))
    c[3].metric("Preenchido", f"{s['pct_preenchido']:.1f}%")
    c[4].metric("Setores escolhidos", len(ss.zones) or "todos")
    c[5].metric("Cores", s["cores"])
    if s["indisponiveis"]:
        st.caption(f"{theme.fmt(s['indisponiveis'])} cadeiras indisponíveis para mosaico (camarotes/imprensa) em: {label}.")

    dist = color_distribution(m, mask & t["paintable"])
    st.markdown(f"#### Distribuição das cores — {label}")
    if not dist:
        st.info("Nenhuma cadeira pintada nesta abrangência.")
    else:
        df = pd.DataFrame(dist)
        left, right = st.columns([3, 2])
        with left:
            chart = (alt.Chart(df.head(30)).mark_bar(cornerRadiusEnd=3)
                     .encode(y=alt.Y("cor:N", sort="-x", title=None),
                             x=alt.X("cadeiras:Q", title="Cadeiras"),
                             color=alt.Color("cor:N", scale=alt.Scale(domain=list(df.head(30)["cor"]), range=list(df.head(30)["cor"])), legend=None),
                             tooltip=["cor", "cadeiras", alt.Tooltip("pct_total:Q", format=".2f", title="% do total")])
                     .properties(height=max(120, 26 * min(len(df), 30))))
            st.altair_chart(chart, width="stretch")
        with right:
            rows = "".join(f'<tr><td><span class="ms-sw" style="background:{d["cor"]}"></span>{d["cor"]}</td>'
                           f'<td>{theme.fmt(d["cadeiras"])}</td><td>{d["pct_total"]:.2f}%</td><td>{d["pct_pintadas"]:.1f}%</td></tr>'
                           for d in dist[:40])
            st.markdown(f'<table class="ms-tbl"><tr><th>Cor</th><th>Cadeiras</th><th>% do total</th><th>% das pintadas</th></tr>{rows}</table>',
                        unsafe_allow_html=True)

    st.markdown("#### Por setor / nível")
    gz = grouped_summary(m, t["zone"], t["paintable"])
    st.dataframe(pd.DataFrame([{
        "Setor": zname.get(g["grupo"], g["grupo"]), "Cadeiras": g["total"], "Pintáveis": g["pintaveis"],
        "Pintadas": g["pintadas"], "Preenchido (%)": round(g["pct_preenchido"], 1),
        "Cores": g["cores"], "Cor principal": g["cor_principal"] or "-"} for g in gz]),
        width="stretch", hide_index=True,
        column_config={"Preenchido (%)": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%.1f%%")})

    st.markdown("#### Por bloco")
    only = st.toggle("Somente blocos com pintura", value=True)
    gb = grouped_summary(m, t["block"], t["paintable"], within=mask)
    data = [{"Bloco": g["grupo"], "Cadeiras": g["total"], "Pintadas": g["pintadas"],
             "Preenchido (%)": round(g["pct_preenchido"], 1), "Cores": g["cores"], "Cor principal": g["cor_principal"] or "-",
             "Distribuição": ", ".join(f"{d['cor']} ({d['cadeiras']})" for d in g["distribuicao"][:5])}
            for g in gb if g["pintadas"] > 0 or not only]
    if data:
        st.dataframe(pd.DataFrame(data), width="stretch", hide_index=True,
                     column_config={"Preenchido (%)": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%.1f%%")})
    else:
        st.caption("Nenhum bloco com pintura nesta abrangência.")
