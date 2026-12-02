# MARACANÃ STUDIO
*Imagine. Crie. Viva a festa.*

Laboratório para planejar mosaicos de torcida no Maracanã, cadeira por cadeira, em 2D e 3D.

## Como rodar

```bash
pip install -r requirements.txt
streamlit run app.py
```

Na primeira execução o banco `data/maracana_studio.db` é gerado a partir de `data/maracana_config.json`
(77.638 cadeiras, ~5 s). O Three.js (r170) já vem embutido em `components/stadium/vendor/`, então nada é baixado da internet.

Testes: `pip install pytest && python -m pytest tests -q`

## Fluxo (passos 1 a 6)

1. **Início**: escolha os setores no estádio interativo (clique ou multisseleção) e clique em *Criar mosaico*.
2. **Editor e 3D**: planta 2D ou vista *Arquibancada* (desenrolada como vista do meio-campo) ao lado do 3D.
3. **Cores**: paletas prontas (Fluminense, Brasil, Preto e branco, Vermelho e branco, Azul e branco), cor em hex, paletas próprias salvas no banco e contagem de uso por cor.
4. **Criar**:
   - ferramentas: Pincel (B), Arrastar (D), Seleção (S), Fileira (R), Bloco (K), Setor (T, Shift = setor completo), Balde (G), Borracha (E), Conta‑gotas (I), Mover (H);
   - atalhos: Ctrl+Z/Ctrl+Y, Ctrl+A, Delete, Esc;
   - **Imagem → Mosaico**: PNG/JPG com corte, brilho, contraste, saturação, número de cores, pontilhado e encaixe; prévia antes de aplicar.
5. **3D**:
   - câmeras: meio‑campo a 1,70 m (N/S/L/O, giro 360°, inclinação, zoom), aérea, topo da arquibancada, perto do setor;
   - iluminação: dia, noite e refletores;
   - cobertura opcional;
   - pintar e selecionar também no 3D, com sincronização imediata com o 2D.
6. **Projetos e exportação**:
   - projetos: novo, salvar (com salvamento automático), renomear, duplicar, carregar, excluir;
   - exportar/importar JSON;
   - imagens: planta PNG, panorama PNG e imagem 3D;
   - relatório HTML/CSV.

## Arquitetura

```
app.py                         navegação (st.navigation) e barra lateral
maracana_studio/
  geometry.py                  reconstrução das cadeiras (x,y,z, fileira, número, vizinhos)
  database.py                  SQLite: cadeiras, versões de geometria, projetos, paletas
  mosaic.py                    cores por cadeira (uint16 + paleta), estatísticas
  imaging.py                   imagem → matriz de cadeiras (projeção do meio‑campo)
  exporting.py                 planta, panorama, relatórios, JSON
  component.py                 declaração do componente Streamlit
  ui/                          páginas e estado da sessão
components/stadium/            componente próprio (HTML/JS + Three.js)
  data.js  editor.js  tools.js  view2d.js  view3d.js  scenery.js  ui.js  main.js
data/maracana_config.json      TODOS os números do estádio (editável)
tools/build_config.py          gera o config a partir das tabelas do Anexo VII
docs/PESQUISA.md               fontes, dados documentados x estimados, método
```

- **Desempenho:**
  - as 77.638 cadeiras são um único `InstancedMesh` no 3D e outro na planta 2D;
  - a seleção no 3D é feita por projeção na CPU (sem raycasting);
  - as atualizações de cor são parciais (`addUpdateRange`);
  - as operações de pintura são em lote, e o histórico guarda apenas os índices alterados.
- **Sincronização:**
  - o componente envia as cores como base64 compacto (`uint16`), com debounce de 450 ms;
  - quando o Python altera as cores (imagem, importação), `rev` é incrementado e o componente aplica a mudança.

## Corrigir dados sem reescrever o sistema

Edite `data/maracana_config.json`, ou edite `tools/build_config.py` e rode `python tools/build_config.py`. Ele cobre:
- quantidade por bloco;
- número de fileiras;
- alturas;
- ângulos;
- forma do anel.

Ao reiniciar o app (ou com o botão *Regenerar* em *Sobre os dados*), o banco é reconstruído. Os projetos salvos são remapeados pelo ID de cada cadeira (`SETOR-NÍVEL-BLOCO-FILEIRA-NÚMERO`), e cadeiras que deixarem de existir são descartadas.

Veja `docs/PESQUISA.md` para saber o que é documentado e o que é estimado.
