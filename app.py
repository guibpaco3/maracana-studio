"""MARACANÃ STUDIO — Imagine. Crie. Viva a festa.

Execute com:  streamlit run app.py
"""
import streamlit as st

from maracana_studio.ui import page_data, page_editor, page_home, page_image, page_projects, page_stats, state, theme

st.set_page_config(page_title="Maracanã Studio", page_icon="🏟️", layout="wide", initial_sidebar_state="expanded")
theme.apply()
state.init_session()

pages = {
    "home": st.Page(page_home.render, title="Início", icon=":material/stadium:", url_path="inicio", default=True),
    "editor": st.Page(page_editor.render, title="Editor e 3D", icon=":material/brush:", url_path="editor"),
    "image": st.Page(page_image.render, title="Imagem → Mosaico", icon=":material/image:", url_path="imagem"),
    "stats": st.Page(page_stats.render, title="Estatísticas", icon=":material/bar_chart:", url_path="estatisticas"),
    "projects": st.Page(page_projects.render, title="Projetos e exportação", icon=":material/folder:", url_path="projetos"),
    "data": st.Page(page_data.render, title="Sobre os dados", icon=":material/menu_book:", url_path="dados"),
}
st.session_state["_pages"] = pages
nav = st.navigation(list(pages.values()))
nav.run()
theme.sidebar()  # depois da página: reflete a sincronização recebida nesta execução
