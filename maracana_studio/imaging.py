"""Transformação de imagens (PNG/JPG) em mosaicos de cadeiras.

Projeção usada: panorama visto da marca do meio-campo, a 1,70 m de altura.
  u = ângulo horizontal (azimute) do assento, v = ângulo de elevação.
Isso faz com que a imagem apareça sem distorção para quem está no centro do
gramado, que é exatamente a câmera principal da visualização 3D. É a mesma
projeção da vista "Arquibancada" do editor.
"""
from __future__ import annotations

import math

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageOps

from .mosaic import hex_to_rgb, rgb_to_hex

EYE = 1.7


def pano_cut_deg(phi: np.ndarray) -> float:
    """Ângulo onde 'cortar' o anel para desenrolá-lo: centro do maior intervalo vazio.
    (Mesmo algoritmo do componente web: components/stadium/view2d.js -> panoCut)."""
    deg = np.mod(np.degrees(phi), 360.0)
    hist = np.bincount(np.floor(deg).astype(int) % 360, minlength=360)
    empty = hist == 0
    if not empty.any():
        return float(np.argmin(hist)) + 0.5
    best_len, best_start, run, start = 0, 0, 0, 0
    doubled = np.concatenate([empty, empty])
    for i, e in enumerate(doubled):
        if e:
            if run == 0:
                start = i
            run += 1
            if run > best_len and run <= 360:
                best_len, best_start = run, start
        else:
            run = 0
    return float((best_start + best_len / 2.0) % 360)


def pano_layout(table: dict, mask: np.ndarray) -> dict:
    """Coordenadas (graus) de cada assento da máscara na vista panorâmica."""
    idx = np.flatnonzero(mask)
    phi = table["phi"][idx]
    cut = pano_cut_deg(phi)
    u = np.mod(np.degrees(phi) - cut, 360.0)
    v = np.degrees(table["elev"][idx])
    horiz = np.hypot(table["x"][idx], table["z"][idx]).astype(np.float64)
    du = np.degrees(table["width"][idx] / horiz)
    dv = np.degrees(0.45 / horiz)
    return {"idx": idx, "u": u, "v": v, "du": du, "dv": dv, "cut": cut}


def prepare_image(img: Image.Image, crop=(0.0, 0.0, 100.0, 100.0), brightness=1.0, contrast=1.0,
                  saturation=1.0, mirror=False) -> Image.Image:
    img = ImageOps.exif_transpose(img).convert("RGBA")
    bg = Image.new("RGBA", img.size, (255, 255, 255, 255))
    img = Image.alpha_composite(bg, img).convert("RGB")
    w, h = img.size
    l, t, r, b = crop
    box = (int(w * l / 100), int(h * t / 100), max(int(w * r / 100), int(w * l / 100) + 1),
           max(int(h * b / 100), int(h * t / 100) + 1))
    img = img.crop(box)
    if mirror:
        img = ImageOps.mirror(img)
    if brightness != 1.0:
        img = ImageEnhance.Brightness(img).enhance(brightness)
    if contrast != 1.0:
        img = ImageEnhance.Contrast(img).enhance(contrast)
    if saturation != 1.0:
        img = ImageEnhance.Color(img).enhance(saturation)
    return img


def _quantize(img: Image.Image, n_colors: int, method: str, palette: list[str] | None, dither: bool):
    d = Image.Dither.FLOYDSTEINBERG if dither else Image.Dither.NONE
    if method == "palette" and palette:
        pal_img = Image.new("P", (1, 1))
        flat = []
        for h in palette[:256]:
            flat.extend(hex_to_rgb(h))
        flat += flat[:3] * (256 - len(flat) // 3)
        pal_img.putpalette(flat)
        q = img.quantize(palette=pal_img, dither=d)
    else:
        m = Image.Quantize.MEDIANCUT if method == "mediancut" else Image.Quantize.MAXCOVERAGE
        if method == "kmeans":
            q = img.quantize(colors=n_colors, method=Image.Quantize.MEDIANCUT, kmeans=4, dither=d)
        else:
            q = img.quantize(colors=n_colors, method=m, dither=d)
    return q.convert("RGB")


def image_to_seats(img: Image.Image, layout: dict, *, fit: str = "contain", scale: float = 1.0,
                   offset_x: float = 0.0, offset_y: float = 0.0, n_colors: int = 6,
                   method: str = "mediancut", palette: list[str] | None = None, dither: bool = False,
                   background: str | None = None) -> dict:
    """Converte a imagem em uma cor por assento.

    1. calcula a 'resolução natural' da região (assentos na horizontal x vertical);
    2. encaixa a imagem (contain/cover/stretch, escala e deslocamento);
    3. redimensiona a imagem para essa matriz de assentos (cada pixel ~ 1 cadeira);
    4. reduz a quantidade de cores (median cut / k-means / paleta fixa);
    5. amostra o pixel correspondente a cada assento.
    """
    u, v, du, dv = layout["u"], layout["v"], layout["du"], layout["dv"]
    if len(u) == 0:
        raise ValueError("nenhum assento na região escolhida")
    u0, u1 = float(u.min() - du.max() / 2), float(u.max() + du.max() / 2)
    v0, v1 = float(v.min() - dv.max() / 2), float(v.max() + dv.max() / 2)
    rw, rh = max(u1 - u0, 1e-6), max(v1 - v0, 1e-6)
    cols = max(1, int(round(rw / float(np.median(du)))))
    rows = max(1, int(round(rh / float(np.median(dv)))))

    iw, ih = img.size
    img_aspect = iw / ih
    reg_aspect = rw / rh
    if fit == "stretch":
        w, h = rw, rh
    elif fit == "cover":
        if img_aspect > reg_aspect:
            h = rh
            w = rh * img_aspect
        else:
            w = rw
            h = rw / img_aspect
    else:  # contain
        if img_aspect > reg_aspect:
            w = rw
            h = rw / img_aspect
        else:
            h = rh
            w = rh * img_aspect
    w *= scale
    h *= scale
    x0 = u0 + (rw - w) / 2 + offset_x / 100.0 * rw
    ytop = v1 - (rh - h) / 2 - offset_y / 100.0 * rh

    gw = max(1, int(round(cols * w / rw)))
    gh = max(1, int(round(rows * h / rh)))
    small = img.resize((gw, gh), Image.Resampling.LANCZOS)
    q = _quantize(small, n_colors, method, palette, dither)
    arr = np.asarray(q)

    nx = (u - x0) / w
    ny = (ytop - v) / h
    inside = (nx >= 0) & (nx < 1) & (ny >= 0) & (ny < 1)
    px = np.clip((nx * gw).astype(int), 0, gw - 1)
    py = np.clip((ny * gh).astype(int), 0, gh - 1)
    rgb = arr[py, px]
    hexes = np.array([rgb_to_hex(c) for c in rgb], dtype=object)
    if background:
        hexes[~inside] = background
        apply_mask = np.ones(len(u), bool)
    else:
        apply_mask = inside
    used, counts = np.unique(hexes[apply_mask], return_counts=True)
    order = np.argsort(-counts)
    return {
        "idx": layout["idx"][apply_mask],
        "hex": hexes[apply_mask],
        "all_hex": hexes,
        "inside": inside,
        "grid": (gw, gh),
        "natural_grid": (cols, rows),
        "colors": [(str(used[i]), int(counts[i])) for i in order],
        "quantized": q,
    }


def render_pano(layout: dict, hexes: np.ndarray, width: int = 1400, bg=(14, 20, 17),
                mask_draw: np.ndarray | None = None) -> Image.Image:
    """Desenha os assentos (retângulos) na projeção panorâmica."""
    u, v, du, dv = layout["u"], layout["v"], layout["du"], layout["dv"]
    if len(u) == 0:
        return Image.new("RGB", (width, 200), bg)
    u0, u1 = u.min() - du.max(), u.max() + du.max()
    v0, v1 = v.min() - dv.max(), v.max() + dv.max()
    s = (width - 20) / (u1 - u0)
    height = int(min(max((v1 - v0) * s + 20, 120), 2400))
    if (v1 - v0) * s + 20 > 2400:
        s = (2400 - 20) / (v1 - v0)
    im = Image.new("RGB", (width, height), bg)
    dr = ImageDraw.Draw(im)
    X = 10 + (u - u0) * s
    Y = height - 10 - (v - v0) * s
    hw = np.maximum(du * s * 0.45, 0.5)
    hh = np.maximum(dv * s * 0.45, 0.5)
    rgb_cache: dict = {}
    for i in range(len(u)):
        if mask_draw is not None and not mask_draw[i]:
            continue
        h = hexes[i]
        c = rgb_cache.get(h)
        if c is None:
            c = rgb_cache[h] = hex_to_rgb(h)
        dr.rectangle([X[i] - hw[i], Y[i] - hh[i], X[i] + hw[i], Y[i] + hh[i]], fill=c)
    return im


def suggested_grid_text(layout: dict) -> str:
    u, v, du, dv = layout["u"], layout["v"], layout["du"], layout["dv"]
    if len(u) == 0:
        return "-"
    cols = int(round((u.max() - u.min()) / float(np.median(du)))) + 1
    rows = int(round((v.max() - v.min()) / float(np.median(dv)))) + 1
    return f"~{cols} x {rows} cadeiras ({len(u):,} assentos)".replace(",", ".")


def angular_size_text(layout: dict) -> str:
    u, v = layout["u"], layout["v"]
    if len(u) == 0:
        return "-"
    return f"{u.max() - u.min():.0f}° de largura x {v.max() - v.min():.0f}° de altura (vistos do meio-campo)"


__all__ = ["pano_layout", "prepare_image", "image_to_seats", "render_pano", "pano_cut_deg", "math"]
