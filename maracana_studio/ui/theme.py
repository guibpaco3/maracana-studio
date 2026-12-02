import time

import streamlit as st

from ..mosaic import summary
from . import state

CSS = """
<style>
.block-container{padding-top:1.6rem;padding-bottom:2rem;max-width:1500px}
h1,h2,h3{letter-spacing:-.01em}
.ms-hero{display:flex;align-items:flex-end;justify-content:space-between;gap:24px;padding:22px 26px;border-radius:18px;
  background:linear-gradient(120deg,#5c0d25 0%,#7a1131 38%,#00613c 100%);border:1px solid #ffffff1a;margin-bottom:18px}
.ms-hero h1{margin:0;font-size:2.4rem;font-weight:800;color:#fff;letter-spacing:.04em}
.ms-hero p{margin:.2rem 0 0;color:#f4e9ec;font-size:1.05rem}
.ms-hero .sub{font-style:italic;color:#fff;font-size:1.2rem;opacity:.95}
.ms-steps{display:flex;gap:8px;flex-wrap:wrap;margin:4px 0 12px}
.ms-steps span{background:#141d19;border:1px solid #25342d;border-radius:999px;padding:4px 12px;font-size:.85rem;color:#b9c9c0}
.ms-steps span b{color:#fff;margin-right:4px}
.ms-steps span.on{background:#0f8a55;border-color:#0f8a55;color:#fff}
.ms-card{background:#141d19;border:1px solid #25342d;border-radius:14px;padding:14px 16px}
.ms-mut{color:#93a59b;font-size:.9rem}
.ms-badge{display:inline-block;font-size:.72rem;padding:2px 8px;border-radius:999px;margin-left:6px;vertical-align:middle}
.ms-doc{background:#0f8a5533;color:#7fe0b0;border:1px solid #0f8a55}
.ms-est{background:#c9822033;color:#f3c37a;border:1px solid #c98220}
table.ms-tbl{border-collapse:collapse;width:100%;font-size:.9rem}
table.ms-tbl td,table.ms-tbl th{padding:5px 8px;border-bottom:1px solid #25342d;text-align:left}
.ms-sw{display:inline-block;width:14px;height:14px;border-radius:4px;border:1px solid #fff3;vertical-align:-2px;margin-right:6px}
[data-testid="stSidebarNav"] a span{font-size:.95rem}
</style>
"""

STEPS = ["Escolher setores", "Abrir o editor", "Escolher cores", "Criar o mosaico", "Ver em 3D", "Salvar ou exportar"]


def apply():
    st.markdown(CSS, unsafe_allow_html=True)


def hero(subtitle_extra: str = ""):
    st.markdown(f"""<div class="ms-hero"><div><h1>MARACANÃ STUDIO</h1>
<p class="sub">Imagine. Crie. Viva a festa.</p>{f'<p>{subtitle_extra}</p>' if subtitle_extra else ''}</div></div>""",
                unsafe_allow_html=True)


def steps(active: list[int]):
    html = "".join(f'<span class="{"on" if i in active else ""}"><b>{i + 1}</b>{s}</span>' for i, s in enumerate(STEPS))
    st.markdown(f'<div class="ms-steps">{html}</div>', unsafe_allow_html=True)


def fmt(n) -> str:
    return f"{int(n):,}".replace(",", ".")


def sidebar():
    ss = st.session_state
    with st.sidebar:
        st.markdown("### Projeto")
        st.markdown(f"**{ss.project_name}**")
        t = state.table()
        s = summary(ss.mosaic, t["paintable"])
        st.progress(min(s["pct_preenchido"] / 100, 1.0), text=f"{fmt(s['pintadas'])} cadeiras pintadas ({s['pct_preenchido']:.1f}%)")
        c1, c2 = st.columns(2)
        if c1.button("Salvar", width="stretch", type="primary"):
            state.save_current()
        ss.autosave = c2.toggle("Auto", value=ss.autosave, help="Salvar automaticamente a cada alteração")
        if ss.project_id is None:
            st.caption("Ainda não salvo no banco.")
        elif ss.dirty:
            st.caption("Alterações não salvas.")
        elif ss.last_saved:
            st.caption(f"Salvo às {time.strftime('%H:%M:%S', time.localtime(ss.last_saved))}")
        zs = ss.zones
        st.caption("Setores: " + (", ".join(state.zone_name(z) for z in zs) if zs else "todos os pintáveis"))
