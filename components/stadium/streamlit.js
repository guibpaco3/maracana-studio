// Implementação mínima do protocolo de componentes do Streamlit (v1), sem dependências.
function post(type, data) {
  window.parent.postMessage({ isStreamlitMessage: true, type, ...data }, "*");
}

export const Streamlit = {
  ready() { post("streamlit:componentReady", { apiVersion: 1 }); },
  setHeight(height) { post("streamlit:setFrameHeight", { height }); },
  setValue(value) { post("streamlit:setComponentValue", { value, dataType: "json" }); },
  onRender(cb) {
    window.addEventListener("message", (ev) => {
      const d = ev.data;
      if (d && d.type === "streamlit:render") cb(d.args || {}, d);
    });
  },
};
