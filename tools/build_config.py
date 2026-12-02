"""Gera data/maracana_config.json.

As contagens por bloco foram transcritas das tabelas "TOTAIS DE ASSENTOS" do
Anexo VII - Manual de Instalação do Complexo do Maracanã (Governo do RJ, 2023),
páginas 19 (1º pavimento), 20 (2º), 21 (3º), 22 (5º) e 23 (camarotes).

Os parâmetros geométricos (seção "geometry", d0/rows/y0/rise de cada camada e
os ângulos dos grupos do anel superior) são ESTIMATIVAS reconstruídas a partir
do mapa oficial de setores (Anexo VII p.18). Edite o JSON gerado (ou este
script) para corrigi-los: o banco de assentos é regenerado automaticamente.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def blocks(numbers, counts, zone, prefix=""):
    return [{"block": f"{prefix}{b}", "zone": zone, "count": c} for b, c in zip(numbers, counts)]


# ---------------- 1º pavimento (N1) - ordem anti-horária a partir do bloco 101
n1 = [
    {"block": "101", "zone": "OI", "count": 955},
    {"block": "102", "zone": "OI", "count": 1157},
    {"block": "103", "zone": "OI", "count": 543},
    {"block": "103", "zone": "MM", "count": 574},
    {"block": "104", "zone": "MM", "count": 972},
    {"block": "105", "zone": "MM", "count": 611},
    {"block": "105", "zone": "OI", "count": 507},
    {"block": "106", "zone": "OI", "count": 1151},
    {"block": "107", "zone": "OI", "count": 954},
    {"block": "107", "zone": "SI", "count": 48},
]
n1 += blocks(range(108, 116), [841, 822, 794, 814, 831, 794, 825, 853], "SI")
n1 += [
    {"block": "116", "zone": "SI", "count": 48},
    {"block": "116", "zone": "LI", "count": 978},
    {"block": "117", "zone": "LI", "count": 437},
    {"block": "117", "zone": "LP", "count": 627},
    {"block": "118", "zone": "LP", "count": 1165},
    {"block": "119", "zone": "LP", "count": 1221},
    {"block": "120", "zone": "LP", "count": 1165},
    {"block": "121", "zone": "LP", "count": 616},
    {"block": "121", "zone": "LI", "count": 453},
    {"block": "122", "zone": "LI", "count": 989},
    {"block": "122", "zone": "NI", "count": 48},
]
n1 += blocks(range(123, 131), [850, 824, 785, 733, 731, 792, 822, 845], "NI")
n1 += [{"block": "101", "zone": "NI", "count": 48}]

# ---------------- 2º pavimento (N2)
sul_n2 = [64, 526, 860, 533, 861, 445, 842, 535, 789, 602, 859, 530, 859, 535, 858, 531, 865, 528, 62]
norte_n2 = [62, 520, 864, 530, 858, 536, 861, 527, 868, 525, 863, 523, 528, 528, 868, 526, 862, 525, 63]
# ---------------- 3º pavimento (N3) - Leste
leste_n3 = [923, 622, 824, 704, 858, 563, 912, 590, 854, 750, 740, 730, 884]
# ---------------- 5º pavimento (N5)
oeste_n5 = blocks(range(501, 506), [551, 549, 520, 437, 448], "CC")
oeste_n5 += [{"block": "506", "zone": "IMP", "count": 264}]
oeste_n5 += blocks(range(507, 512), [448, 434, 519, 561, 552], "CC")
sul_n5 = blocks(list(range(512, 519)) + list(range(520, 530)),
                [99, 222, 275, 279, 276, 275, 537, 222, 246, 260, 274, 272, 276, 274, 265, 236, 138], "SS5")
norte_n5 = blocks(list(range(530, 536)) + list(range(537, 548)),
                  [130, 234, 274, 273, 274, 548, 259, 249, 225, 248, 273, 275, 273, 274, 272, 236, 114], "NS5")
# ---------------- Camarotes (p.23)
cam_o_n2 = [14, 14, 16, 16, 18, 18, 16, 16, 16, 16, 16, 16, 23, 23, 23, 23, 23, 23, 23, 23, 23, 23, 23, 23,
            23, 23, 19, 19, 16, 16, 18, 18, 16, 16, 19, 17, 15, 15, 15]
cam_l_n2 = {240: 15, 241: 15, 242: 13, 243: 17, 244: 19, 245: 16, 246: 16, 247: 17, 248: 17, 249: 16, 250: 19,
            251: 19, 252: 19, 253: 23, 254: 23, 255: 23, 256: 23, 257: 23, 261: 23, 262: 23, 263: 23, 264: 23,
            265: 23, 266: 23, 267: 17, 268: 17, 269: 16, 270: 16, 271: 19, 272: 19, 273: 19, 274: 19, 275: 16,
            276: 16, 277: 15, 278: 15}
cam_o_n3a = [22, 22, 21, 22, 20, 20, 20, 20, 21, 21, 19, 19, 23, 23, 22, 40]
cam_o_n3b = [39, 23, 23, 23, 19, 19, 23, 20, 20, 20, 20, 20, 23, 21, 21, 21]
assert len(cam_o_n2) == 39 and sum(cam_o_n2) == 733
assert sum(cam_l_n2.values()) == 675
assert sum(cam_o_n3a) + 82 + sum(cam_o_n3b) == 792

cam_o2 = blocks(range(201, 240), cam_o_n2, "CAMO", "CAM")
cam_l2 = []
for b in range(240, 279):
    if b in cam_l_n2:
        cam_l2.append({"block": f"CAM{b}", "zone": "CAML", "count": cam_l_n2[b]})
    elif b == 258:
        cam_l2.append({"block": "LOUNGE", "zone": "CAML", "count": 0, "gap_weight": 69,
                       "note": "Camarotes 258-260: Lounge Bossa Nova (sem assentos listados)"})
cam_o3 = blocks(range(301, 317), cam_o_n3a, "CAMO", "CAM") + [{"block": "TRIBUNA", "zone": "CAMO", "count": 82}] \
    + blocks(range(317, 333), cam_o_n3b, "CAMO", "CAM")

ROWS_NOTE = ("37 fileiras (A até KK) inferidas da placa do vomitório dos blocos 115/116 "
             "(Anexo VII p.29: 'Q até BB descer', 'CC até KK subir'). Profundidade e espelhos estimados.")

cfg = {
    "meta": {
        "name": "Estádio Jornalista Mário Filho (Maracanã)",
        "documented_total": 77638,
        "documented_released_for_events": 76896,
        "documented_levels": "6 níveis físicos; 4 para o público: N1, N2, N3 e N5 (Anexo VII p.13)",
        "sources": [
            {"id": "anexo_vii",
             "title": "Anexo VII - Manual de Instalação do Complexo Esportivo do Maracanã (Governo do RJ, 2023)",
             "url": "https://www.rj.gov.br/casacivil/sites/default/files/arquivos_paginas/08.%20Anexo%20VII%20-%20Manual%20de%20Instala%C3%A7%C3%A3o.pdf",
             "used_for": "contagem por bloco (p.19-23), níveis (p.13-14), capacidades (p.18), gramado 105x68 (p.27), "
                         "fileiras A-Z/AA-ZZ e vomitórios (p.29), portões (p.30-31), mapa de setores (p.18)"},
            {"id": "anexo_x", "title": "Anexo X - Manual de Instalação (texto idêntico ao Anexo VII na versão consultada)",
             "url": "https://www.rj.gov.br/casacivil/sites/default/files/arquivos_paginas/13.Anexo%20X%20-%20Manual%20de%20Instala%C3%A7%C3%A3o_0.pdf"},
            {"id": "site_mapa", "title": "Mapa do Estádio do Maracanã",
             "url": "https://www.estadiodomaracana.com.br/mapa-estadio-do-maracana/"},
            {"id": "site_setores", "title": "Setores do Estádio do Maracanã",
             "url": "https://www.estadiodomaracana.com.br/setores-do-estadio-do-maracana/"},
        ],
    },
    "zones": {
        "NI": {"name": "Norte Inferior", "sector": "Norte", "level": "N1", "paintable": True, "color": "#43b05c"},
        "NS2": {"name": "Norte Superior N2", "sector": "Norte", "level": "N2", "paintable": True, "color": "#23904a"},
        "NS5": {"name": "Norte Superior N5", "sector": "Norte", "level": "N5", "paintable": True, "color": "#116231"},
        "SI": {"name": "Sul Inferior", "sector": "Sul", "level": "N1", "paintable": True, "color": "#f2c75c"},
        "SS2": {"name": "Sul Superior N2", "sector": "Sul", "level": "N2", "paintable": True, "color": "#eea23b"},
        "SS5": {"name": "Sul Superior N5", "sector": "Sul", "level": "N5", "paintable": True, "color": "#dc7a22"},
        "LI": {"name": "Leste Inferior", "sector": "Leste", "level": "N1", "paintable": True, "color": "#e8393f"},
        "LP": {"name": "Leste Premium (Leste Mais)", "sector": "Leste", "level": "N1", "paintable": True, "color": "#c4202a"},
        "LS": {"name": "Leste Superior", "sector": "Leste", "level": "N3", "paintable": True, "color": "#8e1420"},
        "OI": {"name": "Oeste Inferior", "sector": "Oeste", "level": "N1", "paintable": True, "color": "#4373d4"},
        "MM": {"name": "Maracanã Mais", "sector": "Oeste", "level": "N1", "paintable": True, "color": "#2952ab"},
        "CC": {"name": "Cadeiras Cativas", "sector": "Oeste", "level": "N5", "paintable": True, "color": "#1d3172"},
        "IMP": {"name": "Tribuna de Imprensa (bloco 506)", "sector": "Oeste", "level": "N5", "paintable": False, "color": "#5d6470"},
        "CAMO": {"name": "Camarotes Oeste e Tribuna de Honra", "sector": "Oeste", "level": "N2/N3", "paintable": False, "color": "#6c4a8c"},
        "CAML": {"name": "Camarotes Leste", "sector": "Leste", "level": "N2", "paintable": False, "color": "#6c4a8c"},
    },
    "geometry": {
        "_status": "ESTIMATIVA - reconstrução a partir do mapa oficial de setores (Anexo VII p.18).",
        "pitch": {"length": 105.0, "width": 68.0, "_status": "documentado (Anexo VII p.27)"},
        "eye_height": 1.7,
        "bowl": {"a0": 44.0, "b0": 69.0, "n_inner": 3.2, "n_outer": 2.25, "d_max": 72.0,
                 "_doc": "Superelipse |x/a|^n + |z/b|^n = 1 com x = leste(+), z = sul(+); a = a0 + d, b = b0 + d; "
                         "n interpolado linearmente por d (afastamento horizontal da borda interna do anel inferior)."},
        "seat_depth_ratio": 0.55,
        "aisle_width": 1.2,
        "roof": {"inner_d": 4.0, "inner_y": 49.0, "outer_d": 74.0, "outer_y": 46.0,
                 "_status": "estimativa visual; cobertura documentada: ~96% dos assentos (Anexo VII p.18)"},
        "facade": {"d": 76.0, "height": 42.0},
    },
    "lower_ring": {
        "id": "inferior",
        "anchor": {"zones": ["OI", "MM"], "polar_deg": 180.0},
        "layer": {"id": "N1", "level": "N1", "d0": 0.0, "rows": 37, "row_depth": 0.8, "y0": 1.2,
                  "rise0": 0.30, "rise1": 0.45, "_status": ROWS_NOTE},
        "segments": n1,
    },
    "upper_groups": [
        {"id": "UO", "name": "Anel superior - Oeste", "polar_from": 216.0, "polar_to": 144.0, "layers": [
            {"id": "CAM-O-N2", "level": "N2", "kind": "camarote", "d0": 31.0, "rows": 4, "row_depth": 0.9,
             "y0": 16.5, "rise0": 0.3, "rise1": 0.3, "aisle": 0.3, "segments": cam_o2},
            {"id": "CAM-O-N3", "level": "N3", "kind": "camarote", "d0": 31.0, "rows": 4, "row_depth": 0.9,
             "y0": 21.0, "rise0": 0.3, "rise1": 0.3, "aisle": 0.3, "segments": cam_o3},
            {"id": "O-N5", "level": "N5", "d0": 40.0, "rows": 22, "row_depth": 0.85, "y0": 27.0,
             "rise0": 0.5, "rise1": 0.56, "segments": oeste_n5},
        ]},
        {"id": "US", "name": "Anel superior - Sul", "polar_from": 144.0, "polar_to": 38.0, "layers": [
            {"id": "S-N2", "level": "N2", "d0": 31.0, "rows": 31, "row_depth": 0.8, "y0": 17.0,
             "rise0": 0.4, "rise1": 0.5, "segments": blocks(range(201, 220), sul_n2, "SS2")},
            {"id": "S-N5", "level": "N5", "d0": 57.4, "rows": 10, "row_depth": 0.8, "y0": 33.0,
             "rise0": 0.55, "rise1": 0.6, "segments": sul_n5},
        ]},
        {"id": "UL", "name": "Anel superior - Leste", "polar_from": 38.0, "polar_to": -38.0, "layers": [
            {"id": "CAM-L-N2", "level": "N2", "kind": "camarote", "d0": 31.0, "rows": 4, "row_depth": 0.9,
             "y0": 16.5, "rise0": 0.3, "rise1": 0.3, "aisle": 0.3, "segments": cam_l2},
            {"id": "L-N3", "level": "N3", "d0": 36.0, "rows": 40, "row_depth": 0.8, "y0": 21.0,
             "rise0": 0.44, "rise1": 0.56, "segments": blocks(range(301, 314), leste_n3, "LS")},
        ]},
        {"id": "UN", "name": "Anel superior - Norte", "polar_from": -38.0, "polar_to": -144.0, "layers": [
            {"id": "N-N2", "level": "N2", "d0": 31.0, "rows": 31, "row_depth": 0.8, "y0": 17.0,
             "rise0": 0.4, "rise1": 0.5, "segments": blocks(range(220, 239), norte_n2, "NS2")},
            {"id": "N-N5", "level": "N5", "d0": 57.4, "rows": 10, "row_depth": 0.8, "y0": 33.0,
             "rise0": 0.55, "rise1": 0.6, "segments": norte_n5},
        ]},
    ],
    "default_seat_color": "#8d97a6",
    "unavailable_seat_color": "#4a4f58",
}

if __name__ == "__main__":
    total = sum(s["count"] for s in n1)
    assert total == 28223
    for g in cfg["upper_groups"]:
        for lay in g["layers"]:
            total += sum(s["count"] for s in lay["segments"])
    assert total == 77638, total
    out = ROOT / "data" / "maracana_config.json"
    out.write_text(json.dumps(cfg, ensure_ascii=False, indent=1), encoding="utf-8")
    print("ok", total, out)
