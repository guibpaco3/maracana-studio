# Pesquisa arquitetônica e dados do modelo

Legenda: **[DOC]** = documentado em fonte oficial · **[EST]** = estimativa/reconstrução deste projeto.

## Fontes

| Fonte | Uso |
|---|---|
| Anexo VII – Manual de Instalação do Complexo do Maracanã (Governo do RJ) | Principal fonte: níveis, capacidades, tabela de assentos por bloco, gramado, fileiras, portões |
| Anexo X – Manual de Instalação | Na versão consultada, o texto é idêntico ao do Anexo VII (usado como conferência) |
| estadiodomaracana.com.br – mapa e setores | Nomes comerciais dos setores e posição relativa dos blocos |

## O que é documentado [DOC]

- **Capacidade total:** 77.638 lugares, dos quais 76.896 são liberados para eventos (Anexo VII, p.18).
- **Níveis:** há 6 níveis físicos, e 4 deles atendem o público (N1, N2, N3 e N5) (p.13-14).
- **Setores:** Norte, Sul, Leste e Oeste, com os nomes comerciais Maracanã Mais, Cadeiras Cativas, Leste Premium (Leste Mais) etc.
- **Assentos por bloco:** tabelas das p.19-23. Todos os blocos foram transcritos em `tools/build_config.py`, que confere os totais com `assert` (77.638 no total).
- **Outros números da p.18:**
  - VIP/Maracanã Mais: 2.157;
  - camarotes: 107 unidades e 2.118 lugares;
  - cativas: 4.835;
  - imprensa: 2.789 posições;
  - cadeirantes: 110;
  - cobertura de cerca de 96% dos assentos.
- **Gramado:** 105 × 68 m (p.27).
- **Fileiras:** identificadas por A–Z e depois AA–ZZ (p.29).
- **N1 com 37 fileiras:** a sinalização de vomitório "CC até KK" (p.29) indica que o anel inferior vai até a fileira KK, ou seja, 37 fileiras.
- **Portões e acessos:** p.30-31 (não usados no desenho).

### Totais por zona do modelo

Cada zona soma os blocos documentados do respectivo setor/nível.

| Zona | Cadeiras | Mosaico |
|---|---:|---|
| Norte Inferior | 6.478 | sim |
| Norte Superior N2 | 11.437 | sim |
| Norte Superior N5 | 4.431 | sim |
| Sul Inferior | 6.670 | sim |
| Sul Superior N2 | 11.684 | sim |
| Sul Superior N5 | 4.426 | sim |
| Leste Inferior | 2.857 | sim |
| Leste Premium (Leste Mais) | 4.794 | sim |
| Leste Superior | 9.954 | sim |
| Oeste Inferior | 5.267 | sim |
| Maracanã Mais | 2.157 | sim |
| Cadeiras Cativas | 5.019 | sim |
| Tribuna de Imprensa (bloco 506) | 264 | não |
| Camarotes Oeste + Tribuna de Honra | 1.525 | não |
| Camarotes Leste | 675 | não |
| **Total** | **77.638** | |

As categorias comerciais da p.18 (cativas 4.835, camarotes 2.118, imprensa 2.789) não coincidem exatamente com o agrupamento dos blocos nas tabelas das p.19-23. O modelo usa sempre as **tabelas por bloco**, porque são a única fonte com localização física.

## O que é estimado [EST]

Não há planta cotada pública com a posição de cada cadeira. Por isso, tudo abaixo é reconstrução:

- **Forma do anel:** superelipse `|x/a|^n + |z/b|^n = 1`, com `a = 47 + d`, `b = 70 + d`. O expoente `n` vai de 2,6 (borda do campo, cantos arredondados) a 2,05 (fachada, praticamente uma elipse), como o contorno oval do Maracanã.
- **Anel superior contínuo:** começa a 31 m e termina a 66 m da borda do anel inferior nos quatro lados. Cada lado divide essa faixa entre seus níveis (N/S: N2 + N5; Leste: camarotes + N3; Oeste: camarotes + N5), então o contorno interno e o externo não têm degraus.
- **Fileiras e alturas por nível:**
  - N1: 37 fileiras, com profundidade de 0,80 m;
  - N2: 31 fileiras;
  - N3: 40 fileiras;
  - N5: 10 a 22 fileiras;
  - o espelho dos degraus cresce para cima, de 0,30 m até 0,56 m.
  A largura resultante por cadeira fica entre 0,47 e 0,59 m, compatível com estádios FIFA.
- **Arco de cada bloco:** proporcional ao número de cadeiras do bloco, com corredores reservados primeiro. As divisas entre blocos são radiais.
- **Cadeiras por fileira:** distribuídas proporcionalmente ao comprimento da fileira (maiores restos), de modo que o total de cada bloco é **exato**.
- **Numeração:** em sentido anti-horário dentro da fileira. A ordem real pode diferir.
- **Cobertura, fachada, camarotes e Lounge:** posições e alturas aproximadas.

## Vistas do editor

- **Planta:** o estádio visto de cima, Norte para cima.
- **Arquibancada:** os setores escolhidos desenrolados em escala real. Cada fileira aparece com o comprimento verdadeiro, e os níveis ficam empilhados pela distância subindo a arquibancada. Por isso o setor tem forma de trapézio, mais largo em cima.
- **Imagem → Mosaico:** continua projetando a imagem como vista do meio-campo, para que o desenho pareça correto para quem está no estádio.

## Como corrigir

Todos os números ficam em `data/maracana_config.json`, que é gerado por `tools/build_config.py`:
- `zones[].blocks`: cadeiras por bloco;
- `lower_ring` e `upper_groups[].layers`: fileiras, profundidade, alturas e ângulos;
- `geometry.bowl`: forma do anel.

O hash do config identifica a versão da geometria. Quando ele muda, o banco é reconstruído e os projetos salvos são remapeados pelo ID de cada cadeira (`SETOR-NÍVEL-BLOCO-FILEIRA-NÚMERO`).

Diagnóstico de larguras e fileiras por camada: `python tools/diagnose_geometry.py`.
