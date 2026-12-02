"""Exportação: imagem da planta 2D, panorama, relatório (HTML/CSV) e JSON do projeto."""
from __future__ import annotations

import base64
import csv
import html
import io
import json
import time

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from . import imaging
from .mosaic import Mosaic, color_distribution, grouped_summary, hex_to_rgb, normalize_hex, summary

BG = (12, 18, 15)


def br(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def _font(size: int):
    for name in ("arialbd.ttf", "arial.ttf", "DejaVuSans-Bold.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _draw_pitch(dr: ImageDraw.ImageDraw, tf, scale: float):
    L, W = 105.0, 68.0
    line = (235, 240, 236)
    lw = max(1, int(round(0.15 * scale)))

    def rect(x0, z0, x1, z1, fill=None, outline=None):
        a, b = tf(x0, z0), tf(x1, z1)
        dr.rectangle([min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])],
                     fill=fill, outline=outline, width=lw)

    rect(-W / 2 - 4, -L / 2 - 4, W / 2 + 4, L / 2 + 4, fill=(38, 112, 52))
    for i in range(12):
        z0 = -L / 2 + i * L / 12
        if i % 2 == 0:
            rect(-W / 2, z0, W / 2, z0 + L / 12, fill=(45, 126, 60))
    rect(-W / 2, -L / 2, W / 2, L / 2, outline=line)
    a, b = tf(-W / 2, 0), tf(W / 2, 0)
    dr.line([a, b], fill=line, width=lw)
    c = tf(0, 0)
    r = 9.15 * scale
    dr.ellipse([c[0] - r, c[1] - r, c[0] + r, c[1] + r], outline=line, width=lw)
    for sgn in (-1, 1):
        rect(-20.16, sgn * L / 2, 20.16, sgn * (L / 2 - 16.5), outline=line)
        rect(-9.16, sgn * L / 2, 9.16, sgn * (L / 2 - 5.5), outline=line)


def render_plan(table: dict, mosaic: Mosaic, base: str, unavailable: str, size: int = 2200,
                labels: bool = True, title: str | None = None, highlight: np.ndarray | None = None) -> Image.Image:
    """Planta (vista de cima, Norte para cima) com cada cadeira colorida."""
    extent = 150.0
    scale = size / (2 * extent)
    im = Image.new("RGB", (size, size + (70 if title else 0)), BG)
    dr = ImageDraw.Draw(im)
    oy = 70 if title else 0

    def tf(x, z):
        return (size / 2 + x * scale, oy + size / 2 + z * scale)

    _draw_pitch(dr, tf, scale)
    hexes = mosaic.hex_per_seat(base, unavailable, table["paintable"])
    X = size / 2 + table["x"] * scale
    Y = oy + size / 2 + table["z"] * scale
    hw = np.maximum(table["width"] * scale * 0.42, 0.6)
    cache: dict = {}
    for i in range(table["n"]):
        h = hexes[i]
        c = cache.get(h)
        if c is None:
            c = cache[h] = hex_to_rgb(h)
        if highlight is not None and not highlight[i]:
            c = tuple(int(v * 0.35) for v in c)
        dr.rectangle([X[i] - hw[i], Y[i] - hw[i], X[i] + hw[i], Y[i] + hw[i]], fill=c)
    if labels:
        f = _font(max(10, size // 140))
        blocks = table["block"]
        for b in dict.fromkeys(blocks):
            m = blocks == b
            if m.sum() < 30:
                continue
            cx, cy = float(X[m].mean()), float(Y[m].mean())
            txt = str(b).replace("CAM", "")
            if str(b).startswith("CAM") or b in ("TRIBUNA", "LOUNGE"):
                continue
            dr.text((cx, cy), txt, fill=(255, 255, 255), font=f, anchor="mm", stroke_width=2,
                    stroke_fill=(0, 0, 0))
    fc = _font(max(14, size // 60))
    for txt, (x, z) in {"NORTE": (0, -143), "SUL": (0, 143), "LESTE": (141, 0), "OESTE": (-141, 0)}.items():
        dr.text(tf(x, z), txt, fill=(230, 236, 232), font=fc, anchor="mm")
    if title:
        dr.text((24, 20), title, fill=(255, 255, 255), font=_font(34))
    return im


def render_panorama(table: dict, mosaic: Mosaic, base: str, unavailable: str, mask: np.ndarray,
                    width: int = 2400) -> Image.Image:
    lay = imaging.pano_layout(table, mask)
    hexes = mosaic.hex_per_seat(base, unavailable, table["paintable"])[lay["idx"]]
    return imaging.render_pano(lay, hexes, width=width)


def image_bytes(img: Image.Image, fmt: str = "PNG") -> bytes:
    buf = io.BytesIO()
    img.save(buf, format=fmt, optimize=True)
    return buf.getvalue()


# ------------------------------------------------------------------- relatórios
def report_csv(table: dict, mosaic: Mosaic) -> bytes:
    out = io.StringIO()
    w = csv.writer(out, delimiter=";")
    w.writerow(["nivel_agregacao", "grupo", "total", "pintaveis", "pintadas", "sem_pintura", "pct_preenchido",
                "cor", "cadeiras_da_cor", "pct_da_cor_no_grupo"])
    for level, keys in (("estadio", np.full(table["n"], "Maracanã", dtype=object)), ("setor", table["sector"]),
                        ("zona", table["zone"]), ("bloco", table["block"])):
        for g in grouped_summary(mosaic, keys, table["paintable"]):
            if not g["distribuicao"]:
                w.writerow([level, g["grupo"], g["total"], g["pintaveis"], g["pintadas"], g["sem_pintura"],
                            f"{g['pct_preenchido']:.2f}", "", "", ""])
            for d in g["distribuicao"]:
                w.writerow([level, g["grupo"], g["total"], g["pintaveis"], g["pintadas"], g["sem_pintura"],
                            f"{g['pct_preenchido']:.2f}", d["cor"], d["cadeiras"], f"{d['pct_total']:.2f}"])
    return out.getvalue().encode("utf-8-sig")


def report_html(project_name: str, table: dict, mosaic: Mosaic, zones_info: list[dict], plan_png: bytes,
                pano_png: bytes | None = None) -> bytes:
    s = summary(mosaic, table["paintable"])
    dist = color_distribution(mosaic, table["paintable"])
    zone_names = {z["code"]: z["name"] for z in zones_info}
    by_zone = grouped_summary(mosaic, table["zone"], table["paintable"])
    by_block = grouped_summary(mosaic, table["block"], table["paintable"])
    e = html.escape

    def swatch(c):
        return f'<span class="sw" style="background:{c}"></span>{c}'

    rows_dist = "".join(
        f"<tr><td>{swatch(d['cor'])}</td><td>{d['cadeiras']:,}</td><td>{d['pct_total']:.2f}%</td>"
        f"<td>{d['pct_pintadas']:.1f}%</td></tr>".replace(",", ".") for d in dist)
    rows_zone = "".join(
        f"<tr><td>{e(zone_names.get(g['grupo'], g['grupo']))}</td><td>{g['total']:,}</td><td>{g['pintadas']:,}</td>"
        f"<td>{g['pct_preenchido']:.1f}%</td><td>{swatch(g['cor_principal']) if g['cor_principal'] else '-'}</td></tr>"
        .replace(",", ".") for g in by_zone)
    rows_block = "".join(
        f"<tr><td>{e(str(g['grupo']))}</td><td>{g['total']:,}</td><td>{g['pintadas']:,}</td>"
        f"<td>{g['pct_preenchido']:.1f}%</td><td>"
        + " ".join(f'<span class="sw" title="{d["cor"]}: {d["cadeiras"]}" style="background:{d["cor"]}"></span>'
                   for d in g["distribuicao"][:8])
        + "</td></tr>" for g in by_block if g["pintadas"] > 0)
    img = base64.b64encode(plan_png).decode()
    pano = f'<h2>Panorama (visto do meio-campo)</h2><img src="data:image/png;base64,{base64.b64encode(pano_png).decode()}">' if pano_png else ""
    doc = f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<title>Relatório - {e(project_name)}</title>
<style>
body{{font-family:Segoe UI,Arial,sans-serif;max-width:1100px;margin:32px auto;color:#16201b;padding:0 20px}}
h1{{color:#7a1131;margin-bottom:4px}} h2{{color:#00613c;border-bottom:2px solid #e5ece8;padding-bottom:6px;margin-top:36px}}
.k{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}} .k div{{background:#f3f6f4;border-radius:10px;padding:12px}}
.k b{{display:block;font-size:24px}} table{{border-collapse:collapse;width:100%;font-size:14px}}
td,th{{border-bottom:1px solid #e3e8e5;padding:6px 8px;text-align:left}} th{{background:#f3f6f4}}
.sw{{display:inline-block;width:14px;height:14px;border-radius:3px;border:1px solid #0003;vertical-align:-2px;margin-right:6px}}
img{{max-width:100%;border-radius:10px}} .muted{{color:#5c6b63;font-size:13px}}
</style></head><body>
<h1>{e(project_name)}</h1>
<div class="muted">Maracanã Studio · relatório gerado em {time.strftime('%d/%m/%Y %H:%M')}</div>
<h2>Resumo</h2>
<div class="k">
<div>Cadeiras no modelo<b>{br(s['total'])}</b></div><div>Pintáveis<b>{br(s['pintaveis'])}</b></div>
<div>Pintadas<b>{br(s['pintadas'])}</b></div><div>Preenchimento<b>{s['pct_preenchido']:.1f}%</b></div>
</div>
<h2>Distribuição das cores</h2>
<table><tr><th>Cor</th><th>Cadeiras</th><th>% das pintáveis</th><th>% das pintadas</th></tr>{rows_dist or '<tr><td colspan=4>Nenhuma cadeira pintada.</td></tr>'}</table>
<h2>Planta</h2><img src="data:image/png;base64,{img}">
{pano}
<h2>Por setor/nível</h2>
<table><tr><th>Setor</th><th>Cadeiras</th><th>Pintadas</th><th>Preenchido</th><th>Cor principal</th></tr>{rows_zone}</table>
<h2>Por bloco (somente blocos com pintura)</h2>
<table><tr><th>Bloco</th><th>Cadeiras</th><th>Pintadas</th><th>Preenchido</th><th>Cores</th></tr>{rows_block or '<tr><td colspan=5>-</td></tr>'}</table>
<p class="muted">Contagens por bloco: Anexo VII - Manual de Instalação do Complexo do Maracanã (Governo do RJ).
Posições das cadeiras: reconstrução geométrica estimada (ver docs/PESQUISA.md).</p>
</body></html>"""
    return doc.encode("utf-8")


# ------------------------------------------------------------------- JSON
def project_to_json(name: str, table: dict, mosaic: Mosaic, zones: list[str], base: str, unavailable: str,
                    only_painted: bool = False) -> bytes:
    hexes = mosaic.hex_per_seat(base, unavailable, table["paintable"])
    status = mosaic.status(table["paintable"])
    seats = []
    for i in range(table["n"]):
        if only_painted and status[i] != "pintada":
            continue
        seats.append({
            "id": table["seat_id"][i], "setor": table["sector"][i], "nivel": table["level"][i],
            "zona": table["zone"][i], "bloco": table["block"][i], "fila": table["row_label"][i],
            "numero": int(table["number"][i]),
            "x": round(float(table["x"][i]), 2), "y": round(float(table["y"][i]), 2),
            "z": round(float(table["z"][i]), 2),
            "cor": hexes[i], "situacao": status[i],
        })
    doc = {
        "formato": "maracana-studio/projeto", "versao": 1, "nome": name,
        "exportado_em": time.strftime("%Y-%m-%dT%H:%M:%S"), "geometria": table["hash"],
        "setores_selecionados": zones, "paleta": mosaic.palette,
        "resumo": summary(mosaic, table["paintable"]),
        "assentos": seats,
    }
    return json.dumps(doc, ensure_ascii=False, indent=None, separators=(",", ":")).encode("utf-8")


def project_from_json(data: bytes, table: dict) -> tuple[str, Mosaic, list[str], int]:
    """Importa um JSON exportado. Retorna (nome, mosaico, zonas, cadeiras_não_encontradas)."""
    doc = json.loads(data.decode("utf-8"))
    if doc.get("formato") != "maracana-studio/projeto":
        raise ValueError("arquivo não é um projeto do Maracanã Studio")
    pos = {sid: i for i, sid in enumerate(table["seat_id"])}
    m = Mosaic(table["n"])
    missing = 0
    idx, cols = [], []
    for s in doc.get("assentos", []):
        if s.get("situacao") != "pintada":
            continue
        i = pos.get(s.get("id"))
        h = normalize_hex(s.get("cor", ""))
        if i is None or h is None:
            missing += 1
            continue
        idx.append(i)
        cols.append(h)
    if idx:
        m.paint_many(np.array(idx), cols)
    return doc.get("nome", "Projeto importado"), m, list(doc.get("setores_selecionados", [])), missing
