import time

import streamlit as st

from .. import database, exporting
from . import state, theme


def render():
    ss = st.session_state
    st.markdown("## Projetos e exportação")
    theme.steps([5])
    t = state.table()
    cfg = state.config()
    base, unav = cfg["default_seat_color"], cfg["unavailable_seat_color"]

    st.markdown("#### Projeto atual")
    c1, c2, c3 = st.columns([3, 1, 1], vertical_alignment="bottom")
    new_name = c1.text_input("Nome", value=ss.project_name, max_chars=80)
    if c2.button("Renomear", width="stretch", disabled=new_name.strip() == ss.project_name or not new_name.strip()):
        ss.project_name = new_name.strip()
        if ss.project_id is not None:
            database.rename_project(ss.project_id, ss.project_name)
        st.toast("Projeto renomeado")
        st.rerun()
    if c3.button("Salvar", type="primary", width="stretch"):
        state.save_current()

    c1, c2 = st.columns(2)
    with c1.container(border=True):
        st.markdown("**Novo projeto**")
        nm = st.text_input("Nome do novo projeto", value="Novo mosaico", key="new_proj_name")
        if st.button("Criar projeto vazio", width="stretch"):
            state.new_project(nm.strip() or "Novo mosaico")
            st.toast("Novo projeto criado")
            st.rerun()
    with c2.container(border=True):
        st.markdown("**Duplicar**")
        dn = st.text_input("Nome da cópia", value=f"{ss.project_name} (cópia)", key="dup_name")
        if st.button("Duplicar projeto atual", width="stretch"):
            if ss.project_id is None or ss.dirty:
                state.save_current(quiet=True)
            pid = database.duplicate_project(ss.project_id, dn.strip() or "Cópia")
            state.load_project_into_session(pid)
            st.rerun()

    st.markdown("#### Projetos salvos")
    projects = database.list_projects()
    if not projects:
        st.caption("Nenhum projeto salvo ainda.")
    else:
        labels = {p["id"]: f"{p['name']}  ·  atualizado {time.strftime('%d/%m/%Y %H:%M', time.localtime(p['updated_at']))}" for p in projects}
        ids = [p["id"] for p in projects]
        sel = st.selectbox("Escolha um projeto", ids, format_func=lambda i: labels[i],
                           index=ids.index(ss.project_id) if ss.project_id in ids else 0)
        b1, b2, b3 = st.columns([1, 1, 2], vertical_alignment="center")
        if b1.button("Carregar", width="stretch"):
            if ss.dirty and ss.project_id is not None:
                state.save_current(quiet=True)
            state.load_project_into_session(sel)
            st.rerun()
        confirm = b3.checkbox("Confirmo a exclusão definitiva", key="confirm_del")
        if b2.button("Excluir", width="stretch", disabled=not confirm):
            database.delete_project(sel)
            if sel == ss.project_id:
                ss.project_id = None
                ss.project_name = "Projeto sem título"
                ss.dirty = True
            st.toast("Projeto excluído")
            st.rerun()

    st.markdown("#### Exportar")
    e1, e2 = st.columns(2)
    with e1.container(border=True):
        st.markdown("**Projeto (JSON)** — identificação e cor de cada cadeira")
        only = st.checkbox("Somente cadeiras pintadas", value=False)
        if st.button("Gerar JSON", width="stretch"):
            ss["_json"] = exporting.project_to_json(ss.project_name, t, ss.mosaic, ss.zones, base, unav, only)
        if ss.get("_json"):
            st.download_button("Baixar JSON", ss["_json"], file_name=f"{_slug(ss.project_name)}.json",
                               mime="application/json", width="stretch")
        st.markdown("**Importar JSON**")
        upj = st.file_uploader("Projeto exportado", type=["json"], label_visibility="collapsed")
        if upj and st.button("Importar como novo projeto", width="stretch"):
            try:
                name, mos, zones, missing = exporting.project_from_json(upj.getvalue(), t)
            except Exception as exc:  # noqa: BLE001
                st.error(f"Arquivo inválido: {exc}")
            else:
                ss.project_id = None
                ss.project_name = name
                ss.zones = [z for z in zones if z in state.paintable_zone_codes()]
                state.set_colors_from_python(mos, reset_history=True)
                state.save_current(quiet=True)
                st.success(f"Importado: {name}" + (f" ({missing} cadeiras não encontradas na geometria atual)" if missing else ""))
    with e2.container(border=True):
        st.markdown("**Imagens e relatório**")
        if st.button("Gerar planta, panorama e relatório", width="stretch", type="primary"):
            with st.spinner("Desenhando…"):
                plan = exporting.render_plan(t, ss.mosaic, base, unav, size=2400, title=ss.project_name)
                ss["_plan_png"] = exporting.image_bytes(plan)
                pano = exporting.render_panorama(t, ss.mosaic, base, unav, state.zone_mask(), width=2400)
                ss["_pano_png"] = exporting.image_bytes(pano)
                small = exporting.image_bytes(exporting.render_plan(t, ss.mosaic, base, unav, size=1400))
                ss["_report_html"] = exporting.report_html(ss.project_name, t, ss.mosaic, state.zone_info(), small, ss["_pano_png"])
                ss["_report_csv"] = exporting.report_csv(t, ss.mosaic)
        if ss.get("_plan_png"):
            st.image(ss["_plan_png"], caption="Planta bidimensional", width="stretch")
            d1, d2 = st.columns(2)
            d1.download_button("Planta (PNG)", ss["_plan_png"], file_name=f"{_slug(ss.project_name)}-planta.png", mime="image/png", width="stretch")
            d2.download_button("Panorama (PNG)", ss["_pano_png"], file_name=f"{_slug(ss.project_name)}-panorama.png", mime="image/png", width="stretch")
            d1.download_button("Relatório (HTML)", ss["_report_html"], file_name=f"{_slug(ss.project_name)}-relatorio.html", mime="text/html", width="stretch")
            d2.download_button("Relatório (CSV)", ss["_report_csv"], file_name=f"{_slug(ss.project_name)}-relatorio.csv", mime="text/csv", width="stretch")
        st.markdown("**Imagem da visualização 3D**")
        if ss.snapshot_png:
            st.image(ss.snapshot_png, width="stretch")
            st.download_button("Baixar imagem 3D (PNG)", ss.snapshot_png, file_name=f"{_slug(ss.project_name)}-3d.png", mime="image/png", width="stretch")
        else:
            st.caption("No Editor, enquadre a vista 3D e clique em ⇪ (enviar ao projeto) — ou em ⤓ para baixar direto.")


def _slug(s: str) -> str:
    import re
    import unicodedata
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-zA-Z0-9]+", "-", s).strip("-").lower() or "projeto"
