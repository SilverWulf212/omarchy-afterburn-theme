#!/usr/bin/env python3
"""Generate the 1600x900 Afterburn edition preview cards.

Reads each edition's colors.toml and edition.conf, composites a simulated
desktop/terminal showcase over its signature wallpaper, and writes:
  previews/<edition>.png, previews/previews.json, previews/README.md

The root `preview.png` is the theme-selector thumbnail (a 1200px render of the default wallpaper) and
is intentionally not overwritten by this tool.

Usage:
  python3 tools/make-previews.py          # rebuild everything
  python3 tools/make-previews.py --check  # validate outputs, no writes
"""
from __future__ import annotations

import json
import math
import random
import shutil
import sys
import tomllib
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "previews"
W, H = 1600, 900
S = 2  # supersampling factor
CW, CH = W * S, H * S

DARK_BG = "#090a08"
INK = "#1f1b16"
PAPER = "#f5efe4"
EDITIONS = ["afterburn", "cyber", "lite", "overdrive", "phantom", "redline", "voltage"]

FONT_DIRS = [Path("/usr/share/fonts/TTF"), Path("/usr/share/fonts/truetype/dejavu")]
FONT_FILES = {
    "regular": ["JetBrainsMonoNerdFont-Regular.ttf", "DejaVuSansMono.ttf"],
    "bold": ["JetBrainsMonoNerdFont-Bold.ttf", "DejaVuSansMono-Bold.ttf"],
    "italic": ["JetBrainsMonoNerdFont-Italic.ttf", "DejaVuSansMono-Oblique.ttf"],
    "bolditalic": ["JetBrainsMonoNerdFont-BoldItalic.ttf", "DejaVuSansMono-BoldOblique.ttf"],
}

BASE_META = {
    "name": "afterburn",
    "num": "01",
    "source": "backgrounds/1-horizon.jpg",
    "focus_x": 0.50,
    "tagline": "Orange on black. The original burn.",
    "personality": "The original: warm, confident, jet at full burn.",
    "feeling": "heat, momentum",
    "cursor_fx": "embers",
    "rotate": "slow",
    "ember_style": "rise",
    "background": "#0c0d0b",
    "foreground": "#e6e0d6",
    "muted": "#8d867c",
    "selection": "#3d2614",
    "palette": {"red": "#ff6467", "yellow": "#f3ca3e", "green": "#f7b57a",
                "cyan": "#d9c4a5", "blue": "#f59145", "magenta": "#e8703a"},
}

EDITION_VISUALS = {
    "afterburn": {"focus_x": 0.50},
    "cyber": {"focus_x": 0.68},
    "lite": {"focus_x": 0.64},
    "overdrive": {"focus_x": 0.42},
    "phantom": {"focus_x": 0.58},
    "redline": {"focus_x": 0.82},
    "voltage": {"focus_x": 0.64},
}

ROTATE_LABEL = {
    "off": "off · still",
    "slow": "slow · 10 s",
    "medium": "medium · 5 s",
    "fast": "fast · 2.5 s",
}

FONT_CACHE: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}


def font_path(style: str) -> Path:
    for directory in FONT_DIRS:
        for filename in FONT_FILES[style]:
            candidate = directory / filename
            if candidate.exists():
                return candidate
    raise FileNotFoundError(f"no monospace font found for {style}")


def font(style: str, size: float) -> ImageFont.FreeTypeFont:
    key = (style, int(round(size * S)))
    if key not in FONT_CACHE:
        FONT_CACHE[key] = ImageFont.truetype(str(font_path(style)), key[1])
    return FONT_CACHE[key]


def rgb(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


def rgba(value: str, alpha: int = 255) -> tuple[int, int, int, int]:
    return (*rgb(value), int(alpha))


def mix(a: str, b: str, t: float) -> str:
    ar, ag, ab = rgb(a)
    br, bg, bb = rgb(b)
    return "#%02x%02x%02x" % (
        round(ar + (br - ar) * t),
        round(ag + (bg - ag) * t),
        round(ab + (bb - ab) * t),
    )


def px(value: float) -> int:
    return int(round(value * S))


def box(x0: float, y0: float, x1: float, y1: float) -> tuple[int, int, int, int]:
    return (px(x0), px(y0), px(x1), px(y1))


def load_edition(name: str) -> dict:
    base = ROOT if name == "afterburn" else ROOT / ".editions" / name
    colors = tomllib.loads((base / "colors.toml").read_text())
    meta = dict(BASE_META)
    meta.update(EDITION_VISUALS[name])
    meta["name"] = name
    meta["num"] = f"{EDITIONS.index(name) + 1:02d}"
    meta["accent"] = colors["accent"]
    meta["background"] = colors.get("background", meta["background"])
    meta["foreground"] = colors.get("foreground", meta["foreground"])
    meta["muted"] = colors.get("muted", meta["muted"])
    meta["selection"] = colors.get("selection", meta["selection"])
    meta["palette"] = {k: colors.get(k, meta["palette"][k]) for k in meta["palette"]}
    conf = base / "edition.conf"
    if name == "lite":
        meta["source"] = ".editions/lite/backgrounds/1-horizon.jpg"
    elif name != "afterburn":
        meta["source"] = {
            "cyber": "backgrounds/cyber-phosphor-path.jpg",
            "overdrive": "backgrounds/overdrive-midnight-ribbon.jpg",
            "phantom": "backgrounds/phantom-spectral-veil.jpg",
            "redline": "backgrounds/redline-crimson-turbine.jpg",
            "voltage": "backgrounds/voltage-resonance.jpg",
        }[name]
    if conf.exists():
        values = {}
        for raw in conf.read_text().splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            val = val.strip().strip('"')
            values[key.strip()] = val
        for src, dst in [("TAGLINE", "tagline"), ("PERSONALITY", "personality"),
                         ("FEELING", "feeling"), ("CURSOR_FX", "cursor_fx"),
                         ("ROTATE", "rotate"), ("EMBER_STYLE", "ember_style")]:
            if values.get(src):
                meta[dst] = values[src]
    # Keep derived text colour readable on very dark cards.
    meta["fg"] = meta["foreground"] if name != "lite" else INK
    meta["is_light"] = name == "lite"
    meta["rotate_label"] = ROTATE_LABEL.get(meta["rotate"], meta["rotate"])
    return meta


# --------------------------------------------------------------------------- helpers

def text_w(draw: ImageDraw.ImageDraw, text: str, fnt: ImageFont.FreeTypeFont) -> float:
    return draw.textlength(text, font=fnt) / S


def draw_text(draw, x, y, text, fnt, fill, anchor="la", spacing=None):
    if spacing is None:
        draw.text((px(x), px(y)), text, font=fnt, fill=fill, anchor=anchor)
        return text_w(draw, text, fnt)
    # Manual tracking for tiny uppercase labels.
    cursor = x
    for ch in text:
        draw.text((px(cursor), px(y)), ch, font=fnt, fill=fill, anchor=anchor)
        cursor += (draw.textlength(ch, font=fnt) / S) + spacing
    return cursor - x


def tracked(draw, x, y, text, fnt, fill, spacing=1.6, anchor="la"):
    total = sum(draw.textlength(ch, font=fnt) / S for ch in text) + spacing * max(0, len(text) - 1)
    if anchor.startswith("r"):
        x -= total
    elif anchor.startswith("m"):
        x -= total / 2
    cursor = x
    for ch in text:
        draw.text((px(cursor), px(y)), ch, font=fnt, fill=fill, anchor="l" + anchor[1])
        cursor += draw.textlength(ch, font=fnt) / S + spacing
    return total


def wrap(draw, text: str, fnt, max_width: float) -> list[str]:
    words = text.split()
    lines, current = [], ""
    for word in words:
        trial = word if not current else f"{current} {word}"
        if text_w(draw, trial, fnt) <= max_width:
            current = trial
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines or [""]


def fit_font(draw, text: str, style: str, max_size: float, max_width: float, min_size: float = 40) -> ImageFont.FreeTypeFont:
    size = max_size
    while size > min_size:
        fnt = font(style, size)
        if text_w(draw, text, fnt) <= max_width:
            return fnt
        size -= 2
    return font(style, min_size)


def vertical_gradient(size, top, bottom):
    w, h = size
    strip = Image.new("RGBA", (1, 2))
    strip.putpixel((0, 0), top)
    strip.putpixel((0, 1), bottom)
    return strip.resize((w, h), Image.Resampling.BILINEAR)


def soft_glow(base, box_px, radius, color, alpha, blur, rounded=None):
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    if rounded is not None:
        d.rounded_rectangle(box_px, radius=rounded, fill=rgba(color, alpha))
    else:
        d.ellipse(box_px, fill=rgba(color, alpha))
    layer = layer.filter(ImageFilter.GaussianBlur(blur * S))
    base.alpha_composite(layer)


def bezier(points, steps=100):
    # de Casteljau for arbitrary degree.
    out = []
    for i in range(steps + 1):
        t = i / steps
        pts = list(points)
        while len(pts) > 1:
            pts = [(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
                   for a, b in zip(pts, pts[1:])]
        out.append(pts[0])
    return out


def draw_polyline_glow(base, pts, color, width, alpha=255, glow=24, glow_alpha=110, core=None):
    if glow:
        layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        d.line([(px(x), px(y)) for x, y in pts], fill=rgba(color, glow_alpha),
               width=px(width), joint="curve")
        base.alpha_composite(layer.filter(ImageFilter.GaussianBlur(glow * S)))
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.line([(px(x), px(y)) for x, y in pts], fill=rgba(color, alpha),
           width=max(1, px(width)), joint="curve")
    if core:
        d.line([(px(x), px(y)) for x, y in pts], fill=rgba(core, alpha),
               width=max(1, px(width * 0.36)), joint="curve")
    base.alpha_composite(layer)


# --------------------------------------------------------------------------- background

def prepare_background(meta: dict) -> Image.Image:
    src = Image.open(ROOT / meta["source"]).convert("RGB")
    img = ImageOps.fit(src, (CW, CH), method=Image.Resampling.LANCZOS,
                       centering=(meta["focus_x"], 0.5))
    base = img.convert("RGBA")
    accent = meta["accent"]

    if meta["is_light"]:
        # Washed warm paper: keep the contrail art, tame contrast for ink legibility.
        paper = Image.new("RGB", (CW, CH), tuple(rgb(PAPER)))
        base = Image.blend(img, paper, 0.58).convert("RGBA")
        # Subtle warm grain so it reads as stock, not a flat fill.
        grain = Image.effect_noise((CW // 2, CH // 2), 24).resize((CW, CH), Image.Resampling.BILINEAR)
        grain_rgba = Image.merge("RGBA", (grain, grain, grain, Image.new("L", (CW, CH), 13)))
        base.alpha_composite(grain_rgba)
        # Warm edge tint and a printed-sun halo behind the right edge.
        base.alpha_composite(vertical_gradient(base.size, rgba("#fffaf1", 36), rgba("#d9c5a8", 26)))
        soft_glow(base, box(px(1090), px(-160), px(1750), px(500)), 30, "#e98a48", 30, 110)
    else:
        dark = Image.new("RGB", (CW, CH), tuple(rgb(DARK_BG)))
        base = Image.blend(img, dark, 0.46).convert("RGBA")
        # Cinematic edge falloff: darken bottom and top slightly, leave art breathing.
        base.alpha_composite(vertical_gradient(base.size, rgba("#040504", 112), rgba("#040504", 26)))
        top_fade = vertical_gradient(base.size, rgba("#040504", 74), rgba("#040504", 0))
        base.alpha_composite(top_fade)
        bottom_fade = ImageOps.flip(vertical_gradient(base.size, rgba("#040504", 150), rgba("#040504", 0)))
        base.alpha_composite(bottom_fade)
        # Accent bloom in the corner opposite the focus.
        glow_x = (1450, 120, 1450, 120, 120, 1400, 1450)[EDITIONS.index(meta["name"])]
        glow_y = (60, 120, 60, 520, 200, 200, 100)[EDITIONS.index(meta["name"])]
        soft_glow(base, box(px(glow_x - 360), px(glow_y - 260), px(glow_x + 420), px(glow_y + 300)),
                  20, accent, 42, 150)
    return base


# --------------------------------------------------------------------------- motifs behind window

def motif_afterburn_bg(base, meta):
    accent, rnd = meta["accent"], random.Random(104)
    # Horizon hairline low on the card + rising embers on the exposed margins.
    d = ImageDraw.Draw(base)
    d.line([(px(0), px(774)), (px(W), px(774))], fill=rgba(accent, 34), width=px(1))
    glow = Image.new("RGBA", base.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for _ in range(44):
        x = rnd.choice([rnd.uniform(8, 130), rnd.uniform(1460, 1592), rnd.uniform(120, 1480)])
        y = rnd.uniform(48, 870) if 0 < x < 130 or 1460 < x else rnd.uniform(760, 885)
        r = rnd.uniform(1.2, 4.2)
        c = rnd.choice([accent, "#ffb066", "#ff7a1a", "#ffd39a"])
        a = int(rnd.uniform(80, 220))
        gd.ellipse(box(x - r * 3, y - r * 3, x + r * 3, y + r * 3), fill=rgba(c, int(a * 0.5)))
        d.ellipse(box(x - r, y - r, x + r, y + r), fill=rgba(c, a))
    base.alpha_composite(glow.filter(ImageFilter.GaussianBlur(7 * S)))


def motif_voltage_bg(base, meta):
    accent, rnd = meta["accent"], random.Random(202)
    # Jagged live-wire bolts down the left edge and a fork from the top-right.
    def bolt(start, end, segments, jag):
        pts = [start]
        x0, y0 = start
        x1, y1 = end
        for i in range(1, segments):
            t = i / segments
            bx = x0 + (x1 - x0) * t + rnd.uniform(-jag, jag)
            by = y0 + (y1 - y0) * t + rnd.uniform(-jag * 0.45, jag * 0.45)
            pts.append((bx, by))
        pts.append(end)
        return pts

    bolts = [
        bolt((60, 70), (54, 812), 11, 30),
        bolt((88, 210), (66, 548), 7, 22),
        bolt((1515, 54), (1588, 250), 5, 18),
    ]
    for pts in bolts:
        draw_polyline_glow(base, pts, accent, 2.6, 240, 18, 150, core="#eaffff")
    # Forked branches and crisp sparks.
    for pts in [bolt((62, 354), (24, 470), 4, 14), bolt((56, 610), (100, 708), 4, 12)]:
        draw_polyline_glow(base, pts, accent, 1.3, 170, 10, 90, core="#dffcff")
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for _ in range(26):
        x, y = rnd.uniform(14, 116), rnd.uniform(90, 830)
        d.line([(px(x), px(y)), (px(x + rnd.uniform(6, 20)), px(y - rnd.uniform(2, 12)))],
               fill=rgba("#dffcff", rnd.randint(70, 190)), width=px(1.2))
    for y in (126, 690, 746):
        d.line([(px(18), px(y)), (px(120), px(y))], fill=rgba(accent, 70), width=px(1))
    base.alpha_composite(layer)
    # Speed ticks at the top edge.
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for i, length in enumerate([70, 34, 120, 46, 86, 28]):
        x = 210 + i * 56
        d.line([(px(x), px(28)), (px(x + length), px(28))], fill=rgba(accent, 110), width=px(1.5))
    base.alpha_composite(layer)


def motif_cyber_bg(base, meta):
    accent, rnd = meta["accent"], random.Random(303)
    d = ImageDraw.Draw(base)
    # Engraved perspective lattice along the floor / margins.
    for i in range(-8, 9):
        x_top = W / 2 + i * 92
        d.line([(px(x_top), px(652)), (px(W / 2 + i * 205), px(H))], fill=rgba(accent, 34), width=px(1))
    for y in (676, 710, 754, 812, 880):
        d.line([(px(0), px(y)), (px(W), px(y))], fill=rgba(accent, 28), width=px(1))
    # Falling glyph rain in the margins.
    glyphs = "0123456789ABCDEF#$%&<>/\\|=+*"
    for col, (x, y0, y1, fs) in enumerate([
        (26, 70, 744, 16), (50, 40, 738, 13), (78, 110, 736, 15),
        (1524, 60, 740, 15), (1552, 90, 744, 13), (1578, 44, 738, 16),
    ]):
        fnt = font("bold", fs)
        step = fs * 1.34
        y = y0 + rnd.uniform(0, 20)
        while y < y1:
            alpha = int(rnd.choice([40, 64, 92, 126, 170, 215]))
            color = "#d8ffd2" if alpha > 195 else accent
            ch = rnd.choice(glyphs)
            d.text((px(x), px(y)), ch, font=fnt, fill=rgba(color, alpha))
            y += step
        # Indicate the falling ember direction with a tiny chevron.
        d.line([(px(x + 4), px(y1 - 22)), (px(x + 7), px(y1 - 14)), (px(x + 10), px(y1 - 22))],
               fill=rgba(accent, 150), width=px(1.4))
    # Pixel circuit nodes right edge.
    for _ in range(12):
        x, y = rnd.uniform(1470, 1588), rnd.uniform(60, 860)
        d.rectangle(box(x, y, x + 3, y + 3), fill=rgba(accent, rnd.randint(80, 210)))


def motif_overdrive_bg(base, meta):
    accent, rnd = meta["accent"], random.Random(404)
    accent2 = "#ffb347" if meta["is_light"] else "#8a5cff"
    # Neon highway speed lines fanning across the exposed right side and bottom.
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for i in range(7):
        y = 78 + i * 24
        x1 = 1600 - rnd.uniform(0, 30)
        x0 = 1410 + rnd.uniform(-20, 60) + i * 10
        d.line([(px(x0), px(y)), (px(x1), px(y - 38))], fill=rgba(accent, 100 - i * 8),
               width=px(2.2 if i in (0, 3) else 1.2))
    for i in range(5):
        y = 676 + i * 34
        x0 = rnd.uniform(0, 160)
        d.line([(px(x0), px(y)), (px(x0 + 330 - i * 34), px(y + 46))],
               fill=rgba(accent, 120 - i * 14), width=px(1.5))
    base.alpha_composite(layer)
    # Pulsing concentric arcs behind the right edge.
    for radius, alpha, width in [(118, 150, 2.2), (168, 92, 1.5), (224, 54, 1.2), (286, 30, 1.0)]:
        cx, cy = 1512, 474
        layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        d.arc(box(cx - radius, cy - radius, cx + radius, cy + radius), start=-64, end=154,
              fill=rgba(accent if radius < 200 else accent2, alpha), width=px(width))
        base.alpha_composite(layer.filter(ImageFilter.GaussianBlur((6 if radius < 200 else 2) * S)))
        base.alpha_composite(layer)
    # Glowing neon pillar / chevrons down the right margin.
    for i, y in enumerate((594, 634, 674)):
        pts = [(1438, y), (1470, y + 26), (1438, y + 52)]
        draw_polyline_glow(base, pts, accent, 3, 230 - i * 40, 12, 100, core="#ffe6fa")
    d = ImageDraw.Draw(base)
    d.line([(px(1544), px(104)), (px(1544), px(838))], fill=rgba(accent, 110), width=px(2))
    d.line([(px(1556), px(190)), (px(1556), px(760))], fill=rgba(accent2, 70), width=px(1))


def motif_phantom_bg(base, meta):
    accent, rnd = meta["accent"], random.Random(505)
    # Translucent spectral veils: blurred broad strokes with fine bright edges.
    curves = [
        [(-80, 210), (330, -20), (720, 330), (1160, 130), (1450, -20), (1640, 160)],
        [(-120, 700), (280, 540), (660, 840), (1080, 700), (1420, 500), (1700, 640)],
        [(760, 920), (980, 700), (1320, 760), (1700, 420)],
    ]
    for idx, pts in enumerate(curves):
        path = bezier(pts, 170)
        xys = [(px(x), px(y)) for x, y in path]
        layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        d.line(xys, fill=rgba(accent if idx != 1 else "#c8a5d9", 30 - idx * 4),
               width=px(46 - idx * 9), joint="curve")
        base.alpha_composite(layer.filter(ImageFilter.GaussianBlur(12 * S)))
        layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        d.line(xys, fill=rgba("#e6cff2", 100 - idx * 20), width=px(1.3), joint="curve")
        base.alpha_composite(layer.filter(ImageFilter.GaussianBlur(1.2 * S)))
        base.alpha_composite(layer)
    # Drifting motes.
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for _ in range(28):
        x, y = rnd.uniform(20, 1580), rnd.uniform(30, 870)
        r = rnd.uniform(0.8, 2.2)
        d.ellipse(box(x - r, y - r, x + r, y + r), fill=rgba("#d9b8ff", rnd.randint(45, 140)))
    base.alpha_composite(layer.filter(ImageFilter.GaussianBlur(2.5 * S)))


def motif_redline_bg(base, meta):
    accent = meta["accent"]
    # Razor diagonal slashes and a cropped tachometer behind the right margin.
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for offset, width, alpha in [(0, 3, 190), (13, 1.2, 110), (26, 7, 120), (48, 1.2, 80)]:
        d.line([(px(1180 + offset), px(-30)), (px(1640), px(430 + offset))],
               fill=rgba(accent, alpha), width=px(width))
    for offset, width, alpha in [(0, 2.2, 150), (12, 1.0, 90)]:
        d.line([(px(-40), px(650 + offset)), (px(240), px(930 + offset))],
               fill=rgba(accent, alpha), width=px(width))
    base.alpha_composite(layer)
    # Tachometer.
    cx, cy, radius = 1512, 468, 132
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.arc(box(cx - radius, cy - radius, cx + radius, cy + radius), start=140, end=400,
          fill=rgba("#3a3333", 230), width=px(8))
    d.arc(box(cx - radius, cy - radius, cx + radius, cy + radius), start=316, end=400,
          fill=rgba(accent, 255), width=px(8))
    d.arc(box(cx - radius + 18, cy - radius + 18, cx + radius - 18, cy + radius - 18), start=140, end=400,
          fill=rgba(accent, 80), width=px(1.4))
    for i in range(20):
        ang = math.radians(140 + i * (260 / 19))
        r0 = radius - 22
        r1 = radius - (34 if i % 4 else 42)
        x0, y0 = cx + math.cos(ang) * r0, cy + math.sin(ang) * r0
        x1, y1 = cx + math.cos(ang) * r1, cy + math.sin(ang) * r1
        d.line([(px(x0), px(y0)), (px(x1), px(y1))],
               fill=rgba("#ffd6d9" if i > 14 else "#b7a9a9", 220), width=px(1.6))
    needle = math.radians(366)
    d.line([(px(cx), px(cy)), (px(cx + math.cos(needle) * 88), px(cy + math.sin(needle) * 88))],
           fill=rgba("#fff1f2", 245), width=px(2.6))
    d.ellipse(box(cx - 8, cy - 8, cx + 8, cy + 8), fill=rgba(accent, 255))
    base.alpha_composite(layer.filter(ImageFilter.GaussianBlur(8 * S)))
    base.alpha_composite(layer)
    # Hazard ticks in bottom-right corner.
    d = ImageDraw.Draw(base)
    for i in range(6):
        x = 1516 + i * 14
        d.polygon([(px(x), px(858)), (px(x + 6), px(858)), (px(x + 20), px(840)), (px(x + 14), px(840))],
                  fill=rgba(accent, 170 - i * 18))


def motif_lite_bg(base, meta):
    accent = meta["accent"]
    # Editorial registration marks, a printed-sun arc, and a dot grid on paper.
    d = ImageDraw.Draw(base)
    # Printed halftone band tucked between the terminal window and the footer rule.
    for gx in range(1074, 1590, 15):
        for gy in range(754, 781, 12):
            alpha = int(max(0, min(88, 16 + (gx - 1074) * 0.11)))
            d.ellipse(box(gx, gy, gx + 1.8, gy + 1.8), fill=rgba(INK, alpha))
    # Large warm sun arc peeking in from the right edge.
    cx, cy, r = 1650, 610, 250
    for off, width, alpha in [(0, 1.5, 190), (18, 1.0, 115), (36, 1.0, 70)]:
        d.arc(box(cx - r - off, cy - r - off, cx + r + off, cy + r + off), start=135, end=330,
              fill=rgba(accent, alpha), width=px(width))
    # Crop marks in the four corners.
    for x, y, sx, sy in [(24, 24, 1, 1), (W - 24, 24, -1, 1), (24, H - 24, 1, -1), (W - 24, H - 24, -1, -1)]:
        d.line([(px(x + sx * 8), px(y)), (px(x + sx * 26), px(y))], fill=rgba(INK, 150), width=px(1.2))
        d.line([(px(x), px(y + sy * 8)), (px(x), px(y + sy * 26))], fill=rgba(INK, 150), width=px(1.2))
    # Warm drifting paper embers: tiny dashes, not glows.
    rnd = random.Random(606)
    for _ in range(22):
        x = rnd.choice([rnd.uniform(26, 80), rnd.uniform(1520, 1580), rnd.uniform(60, 1540)])
        y = rnd.uniform(56, 856)
        ln = rnd.uniform(3, 9)
        d.line([(px(x), px(y)), (px(x + ln), px(y - ln * 0.35))],
               fill=rgba(accent, rnd.randint(70, 170)), width=px(1.2))


MOTIFS_BG = {
    "afterburn": motif_afterburn_bg,
    "voltage": motif_voltage_bg,
    "cyber": motif_cyber_bg,
    "overdrive": motif_overdrive_bg,
    "phantom": motif_phantom_bg,
    "redline": motif_redline_bg,
    "lite": motif_lite_bg,
}


# --------------------------------------------------------------------------- window geometry by edition

WINDOW_GEOM = {
    "afterburn": (88, 96, 1424, 646),
    "cyber": (108, 100, 1352, 642),
    "lite": (88, 92, 1424, 650),
    "overdrive": (68, 104, 1336, 644),
    "phantom": (116, 96, 1368, 646),
    "redline": (96, 94, 1280, 650),
    "voltage": (134, 98, 1376, 646),
}

RADIUS = {"afterburn": 22, "cyber": 6, "lite": 5, "overdrive": 28,
          "phantom": 26, "redline": 3, "voltage": 14}


def window_rect(meta):
    x, y, w, h = WINDOW_GEOM[meta["name"]]
    return x, y, x + w, y + h, RADIUS[meta["name"]]


# --------------------------------------------------------------------------- window + content

def draw_window(base, meta):
    accent = meta["accent"]
    fg = meta["fg"]
    light = meta["is_light"]
    x0, y0, x1, y1, rad = window_rect(meta)
    title_h = 54
    name = meta["name"]

    # Shadow and accent aura.
    if not light:
        soft_glow(base, box(x0 + 8, y0 + 26, x1 + 8, y1 + 34), rad, "#000000", 190, 34)
        glow_alpha = {"phantom": 92, "redline": 78, "afterburn": 88}.get(name, 100)
        soft_glow(base, box(x0 - 10, y0 - 10, x1 + 10, y1 + 10), rad + 8, accent, glow_alpha, 42)
        if name == "phantom":
            # Ghost outline deliberately offset like a fading afterimage.
            gd = ImageDraw.Draw(base)
            gx0, gy0, gx1, gy1 = x0 + 16, y0 + 14, x1 + 16, y1 + 14
            # Dashed outline drawn as short segments around a rounded rect approximated by arcs/lines.
            for t in range(0, 100, 6):
                a0, a1 = t * 3.6, (t + 3) * 3.6
                gd.arc(box(gx0 + rad, gy0, gx1 - rad, gy1), start=a0, end=a1, fill=rgba("#c8a5d9", 115), width=px(1.3))
            for yy in (gy0 + rad, gy1 - rad):
                gd.line([(px(gx0 + rad + 8), px(yy)), (px(gx1 - rad - 8), px(yy))],
                        fill=rgba("#c8a5d9", 70), width=px(1.1))
    else:
        # Flat print offset shadow, no blur.
        layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        d.rounded_rectangle(box(x0 + 9, y0 + 9, x1 + 9, y1 + 9), radius=px(rad),
                            fill=rgba(accent, 62))
        base.alpha_composite(layer)

    # Window plate.
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    if light:
        plate = "#fbf7ee"
        border = rgba(INK, 235)
        title_bg = "#f0e7d8"
        divider = rgba(INK, 42)
        inset_bg = "#f4ecdf"
        muted = "#7e7364"
        dim = "#a69b8a"
    elif name == "cyber":
        plate = rgba("#070c07", 238)
        border = rgba(accent, 235)
        title_bg = rgba(accent, 22)
        divider = rgba(accent, 56)
        inset_bg = rgba(accent, 16)
        muted = "#8fa88b"
        dim = "#5d735a"
    elif name == "phantom":
        plate = rgba("#0e0a17", 212)
        border = rgba("#c8a5d9", 185)
        title_bg = rgba(accent, 22)
        divider = rgba("#c8a5d9", 45)
        inset_bg = rgba(accent, 22)
        muted = "#a496b8"
        dim = "#75678c"
    elif name == "redline":
        plate = rgba("#0c0909", 240)
        border = rgba(accent, 220)
        title_bg = rgba(accent, 26)
        divider = rgba(accent, 62)
        inset_bg = rgba(accent, 14)
        muted = "#9e8f8f"
        dim = "#6f5f5f"
    else:
        plate = rgba("#0a0c0a" if name != "overdrive" else "#0b0710", 234)
        border = rgba(accent, 225)
        title_bg = rgba(accent, 18)
        divider = rgba(accent, 52)
        inset_bg = rgba(accent, 16)
        muted = "#9a958d"
        dim = "#69645d"

    # Main plate and title strip.
    d.rounded_rectangle(box(x0, y0, x1, y1), radius=px(rad), fill=plate)
    # Clip title strip to top rounded corners, then flatten its lower edge.
    strip = Image.new("RGBA", base.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(strip)
    tb = title_bg if isinstance(title_bg, tuple) else rgba(title_bg, 255)
    sd.rounded_rectangle(box(x0, y0, x1, y0 + title_h + rad), radius=px(rad), fill=tb)
    sd.rectangle(box(x0, y0 + title_h, x1, y0 + title_h + rad), fill=(*tb[:3], 0))
    layer.alpha_composite(strip)
    d = ImageDraw.Draw(layer)
    d.line([(px(x0), px(y0 + title_h)), (px(x1), px(y0 + title_h))], fill=divider, width=px(1))

    # Border accent.
    bw = 2.4 if name in ("afterburn", "overdrive", "redline") else 1.8
    if name == "phantom":
        bw = 1.3
    d.rounded_rectangle(box(x0, y0, x1, y1), radius=px(rad), outline=border, width=max(1, px(bw)))
    if name in ("overdrive", "cyber"):
        inset = 5 if name == "overdrive" else 4
        d.rounded_rectangle(box(x0 + inset, y0 + inset, x1 - inset, y1 - inset),
                            radius=max(1, px(rad - inset)), outline=rgba(accent, 72),
                            width=px(1))

    # Edition window hardware quirks.
    if name == "redline":
        # Solid left rail + red slash notches at the top corners.
        d.rectangle(box(x0, y0 + 14, x0 + 4.5, y1 - 14), fill=rgba(accent, 255))
        d.line([(px(x1 - 74), px(y0)), (px(x1), px(y0 + 74))], fill=rgba(accent, 230), width=px(3))
        d.line([(px(x1 - 48), px(y0)), (px(x1), px(y0 + 48))], fill=rgba(accent, 120), width=px(1.2))
    elif name == "cyber":
        # Terminal corner brackets, crisp not rounded.
        for cx, cy, sx, sy in [(x0 + 10, y0 + 10, 1, 1), (x1 - 10, y0 + 10, -1, 1)]:
            d.line([(px(cx), px(cy + sy * 16)), (px(cx), px(cy)), (px(cx + sx * 16), px(cy))],
                   fill=rgba(accent, 230), width=px(1.6))
    elif name == "voltage":
        # Little live-wire notch on the border.
        for nx in (x0 + 160, x1 - 160):
            d.line([(px(nx - 16), px(y0)), (px(nx - 6), px(y0 - 7)), (px(nx), px(y0 + 5)),
                    (px(nx + 8), px(y0 - 3)), (px(nx + 18), px(y0))],
                   fill=rgba(accent, 235), width=px(1.8))
    elif name == "overdrive":
        # Double accent tabs on top edge.
        d.line([(px(x0 + 28), px(y0)), (px(x0 + 110), px(y0))], fill=rgba(accent, 255), width=px(4))
        d.line([(px(x0 + 118), px(y0)), (px(x0 + 146), px(y0))], fill=rgba(accent, 170), width=px(4))
    elif name == "lite":
        # Thin double rule along the top edge, like a print header.
        d.line([(px(x0 + 24), px(y0 + 7)), (px(x1 - 24), px(y0 + 7))], fill=rgba(accent, 180), width=px(1))

    # Traffic lights.
    lights = ["#ff5f57", "#febc2e", "#28c840"]
    if name == "phantom":
        lights = [accent, "#c8a5d9", "#e6cff2"]
    elif name == "cyber":
        lights = [accent, rgba_hex(accent, 0.55), rgba_hex(accent, 0.28)]
    for i, col in enumerate(lights):
        cx = x0 + 30 + i * 23
        cy = y0 + title_h / 2
        if name == "lite":
            d.ellipse(box(cx - 5.5, cy - 5.5, cx + 5.5, cy + 5.5), outline=rgba(INK, 190), width=px(1.4),
                      fill=rgba(col, 130) if i != 0 else rgba(accent, 200))
        elif name == "cyber":
            d.rectangle(box(cx - 5, cy - 5, cx + 5, cy + 5), outline=rgba(accent, 170 - i * 35), width=px(1.5),
                        fill=rgba(col, 55 - i * 12))
        else:
            d.ellipse(box(cx - 5.5, cy - 5.5, cx + 5.5, cy + 5.5), fill=rgba(col, 235))

    # Title bar text.
    if name == "cyber":
        title_text = f"root@afterburn: ~/{name} — zsh"
    elif name == "phantom":
        title_text = f"ghostty // {name} :: ~"
    elif name == "redline":
        title_text = f"ghostty — {name}@limiter: ~"
    elif name == "lite":
        title_text = f"ghostty — afterburn/{name} · print"
    elif name == "overdrive":
        title_text = f"ghostty — {name} :: neon-run"
    elif name == "voltage":
        title_text = f"ghostty — {name} :: live-wire"
    else:
        title_text = "ghostty — afterburn :: ~"
    tf = font("regular", 13.5)
    if name == "cyber":
        tracked(d, x0 + 108, y0 + title_h / 2 - 8, title_text, tf, rgba(muted, 235), spacing=0.2)
    else:
        draw_text(d, x0 + 108, y0 + title_h / 2, title_text, tf, rgba(muted, 235), anchor="lm")
    meta_txt = f"{W} × {H}   ·   {meta['rotate'].upper()}"
    draw_text(d, x1 - 26, y0 + title_h / 2, meta_txt, font("regular", 12), rgba(dim, 230), anchor="rm")
    base.alpha_composite(layer)

    # ------------------------------------------------------------------ body layout
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    bx0, bx1 = x0 + 48, x1 - 48
    by0 = y0 + title_h + 30
    by1 = y1 - 30
    inner_w = bx1 - bx0
    left_w = inner_w * 0.60 - 32
    rx0 = bx0 + inner_w * 0.63
    rw = bx1 - rx0

    fg_rgba = rgba(fg, 255)
    accent_rgba = rgba(accent, 255)
    if isinstance(muted, str):
        muted_rgba = rgba(muted, 255)
    else:
        muted_rgba = muted

    # Top prompt line.
    prompt_f = font("bold", 17)
    cmd_f = font("regular", 16)
    parts = [("❯ ", accent_rgba), ("afterburn ", muted_rgba), ("edition ", muted_rgba), (name, accent_rgba)]
    if name == "cyber":
        parts = [("$ ", accent_rgba), ("./afterburn ", muted_rgba), ("--edition ", muted_rgba), (name, accent_rgba)]
    elif name == "lite":
        parts = [("❯ ", accent_rgba), ("afterburn ", rgba(INK, 210)), ("edition ", rgba(INK, 150)), (name, accent_rgba)]
    x = bx0
    for txt, col in parts:
        use = prompt_f if txt.strip() in ("❯", "$") else cmd_f
        if txt == "❯ ":
            use = prompt_f
        w = draw_text(d, x, by0, txt, use, col)
        x += w
    # Faint rule extending from command to column edge.
    d.line([(px(x + 14), px(by0 + 11)), (px(bx0 + left_w), px(by0 + 11))], fill=rgba(accent, 46), width=px(1))

    # Big edition display name.
    display = name if name != "afterburn" else "afterburn"
    title_f = fit_font(d, display, "bold", 112 if name not in ("voltage", "overdrive") else 106, left_w - 6)
    title_y = by0 + 42
    if name == "overdrive":
        # Chromatic split echo behind the title.
        draw_text(d, bx0 + 3, title_y + 2, display, title_f, rgba("#8a5cff", 100))
        draw_text(d, bx0 - 2, title_y - 1, display, title_f, rgba(accent, 190))
    elif name == "redline":
        draw_text(d, bx0 + 5, title_y + 3, display, title_f, rgba(accent, 70))
    elif name == "phantom":
        draw_text(d, bx0 + 5, title_y + 4, display, title_f, rgba("#c8a5d9", 65))
    elif name == "cyber":
        draw_text(d, bx0 + 4, title_y + 4, display, title_f, rgba(accent, 55))
    elif name == "lite":
        draw_text(d, bx0 + 4, title_y + 4, display, title_f, rgba(accent, 160))
    draw_text(d, bx0, title_y, display, title_f, fg_rgba)
    title_h_actual = title_f.size / S

    # Accent rule under title.
    rule_y = title_y + title_h_actual + 12
    if name == "redline":
        d.line([(px(bx0), px(rule_y)), (px(bx0 + 128), px(rule_y))], fill=accent_rgba, width=px(4))
        d.line([(px(bx0 + 136), px(rule_y)), (px(bx0 + 176), px(rule_y))], fill=accent_rgba, width=px(1.5))
    elif name == "cyber":
        for i in range(8):
            d.rectangle(box(bx0 + i * 15, rule_y, bx0 + i * 15 + 9, rule_y + 4),
                        fill=rgba(accent, 255 - i * 22))
    elif name == "phantom":
        d.line([(px(bx0), px(rule_y)), (px(bx0 + 30), px(rule_y + 4)), (px(bx0 + 86), px(rule_y))],
               fill=accent_rgba, width=px(2.4))
    elif name == "voltage":
        d.line([(px(bx0), px(rule_y + 2)), (px(bx0 + 38), px(rule_y + 2)), (px(bx0 + 46), px(rule_y - 2)),
                (px(bx0 + 54), px(rule_y + 5)), (px(bx0 + 64), px(rule_y + 1)), (px(bx0 + 112), px(rule_y + 1))],
               fill=accent_rgba, width=px(2.6))
    elif name == "overdrive":
        d.line([(px(bx0), px(rule_y + 1)), (px(bx0 + 150), px(rule_y + 1))], fill=accent_rgba, width=px(3))
        d.line([(px(bx0 + 8), px(rule_y + 7)), (px(bx0 + 106), px(rule_y + 7))], fill=rgba(accent, 110), width=px(1.4))
    elif name == "lite":
        d.line([(px(bx0), px(rule_y + 1)), (px(bx0 + 220), px(rule_y + 1))], fill=accent_rgba, width=px(2))
    else:
        # Afterburn: ember-gradient rule.
        segs = 30
        for i in range(segs):
            col = mix(accent, "#ff4a1c", i / (segs - 1))
            d.line([(px(bx0 + i * 5), px(rule_y)), (px(bx0 + (i + 1) * 5), px(rule_y))],
                   fill=rgba(col, 255 - i * 3), width=px(3))

    # Tagline.
    tag_f = font("regular", 27 if name != "lite" else 26)
    tag_y = rule_y + 24
    tag_lines = wrap(d, meta["tagline"], tag_f, left_w - 8)
    for i, line in enumerate(tag_lines[:2]):
        col = fg_rgba if name != "phantom" else rgba("#e6dcf5", 238)
        draw_text(d, bx0, tag_y + i * 38, line, tag_f, col)
    # If the tagline wrapped to one line, give the pill row a touch more breathing room.
    tag_bottom = tag_y + len(tag_lines[:2]) * 38

    # Motion pills under tagline.
    pill_y = tag_bottom + 14
    pills = [f"fx {meta['cursor_fx']}", f"border {meta['rotate']}", f"embers {meta['ember_style']}"]
    x = bx0
    pill_f = font("regular", 12.5)
    for label in pills:
        tw = text_w(d, label, pill_f)
        pw = tw + 24
        if x + pw > bx0 + left_w:
            break
        if light:
            d.rounded_rectangle(box(x, pill_y, x + pw, pill_y + 28), radius=px(14),
                                fill="#f2e6d4", outline=rgba(INK, 55), width=px(1))
            col = rgba(INK, 220)
        elif name == "cyber":
            d.rectangle(box(x, pill_y, x + pw, pill_y + 28), fill=rgba(accent, 18),
                        outline=rgba(accent, 105), width=px(1))
            col = rgba("#c8f5be", 235)
        else:
            d.rounded_rectangle(box(x, pill_y, x + pw, pill_y + 28), radius=px(14),
                                fill=rgba(accent, 26), outline=rgba(accent, 95), width=px(1))
            col = rgba(mix(meta["foreground"], accent, 0.35), 238)
        draw_text(d, x + pw / 2, pill_y + 14, label, pill_f, col, anchor="mm")
        x += pw + 9

    # Terminal prompt inset near the bottom of the left column.
    inset_y = by1 - 98
    inset_h = 92
    if inset_y < pill_y + 52:
        inset_y = pill_y + 52
        inset_h = max(66, by1 - inset_y)
    if light:
        d.rounded_rectangle(box(bx0, inset_y, bx0 + left_w, inset_y + inset_h), radius=px(8),
                            fill=inset_bg, outline=rgba(INK, 55), width=px(1.2))
    elif name == "cyber":
        d.rectangle(box(bx0, inset_y, bx0 + left_w, inset_y + inset_h), fill=inset_bg,
                    outline=rgba(accent, 82), width=px(1.2))
    elif name == "redline":
        d.polygon([(px(bx0), px(inset_y)), (px(bx0 + left_w - 22), px(inset_y)),
                   (px(bx0 + left_w), px(inset_y + 22)), (px(bx0 + left_w), px(inset_y + inset_h)),
                   (px(bx0), px(inset_y + inset_h))], fill=inset_bg, outline=rgba(accent, 110))
        d.line([(px(bx0), px(inset_y)), (px(bx0 + left_w - 22), px(inset_y)),
                (px(bx0 + left_w), px(inset_y + 22))], fill=rgba(accent, 130), width=px(1.2))
    elif name == "phantom":
        d.rounded_rectangle(box(bx0, inset_y, bx0 + left_w, inset_y + inset_h), radius=px(16),
                            fill=inset_bg, outline=rgba("#c8a5d9", 70), width=px(1))
    else:
        d.rounded_rectangle(box(bx0, inset_y, bx0 + left_w, inset_y + inset_h), radius=px(12),
                            fill=inset_bg, outline=rgba(accent, 82), width=px(1))

    p_font = font("regular", 16 if left_w > 650 else 15)
    p_bold = font("bold", 16 if left_w > 650 else 15)
    line1_y = inset_y + (inset_h * 0.34 if inset_h >= 80 else inset_h * 0.5)
    cursor_style = meta["cursor_fx"]
    if name == "cyber":
        sample = [("root@afterburn", accent_rgba), (":~# ", muted_rgba), ("afterburn set cursor_fx ", fg_rgba),
                  (cursor_style, accent_rgba)]
    elif name == "redline":
        sample = [("❯ ", accent_rgba), ("afterburn launch --edition ", fg_rgba), (name, accent_rgba),
                  (" --fx ", muted_rgba), (cursor_style, accent_rgba)]
    else:
        sample = [("❯ ", accent_rgba), ("afterburn set cursor_fx ", fg_rgba), (cursor_style, accent_rgba)]
    sx = bx0 + 22
    for txt, col in sample:
        use = p_bold if txt in ("❯ ", "root@afterburn") or txt == cursor_style or txt == name else p_font
        if light:
            col = accent_rgba if (txt in ("❯ ", cursor_style, name, "root@afterburn")) else (
                rgba(INK, 235) if txt.startswith("afterburn") else rgba(INK, 160))
        w = draw_text(d, sx, line1_y, txt, use, col, anchor="lm")
        sx += w
    # Block cursor.
    cur_col = accent_rgba if not light else rgba(INK, 230)
    d.rectangle(box(sx + 2, line1_y - 10, sx + 12, line1_y + 10), fill=cur_col)
    # Secondary muted output line.
    out_txt = f"accent {meta['accent']}  ·  {meta['rotate_label']}  ·  {meta['ember_style']} embers"
    draw_text(d, bx0 + 22, inset_y + inset_h - (25 if inset_h >= 80 else 15), out_txt,
              font("regular", 12.5), rgba(muted, 235) if not light else rgba(INK, 145), anchor="lm")

    # ------------------------------------------------------------------ right column
    # Palette block.
    lab_f = font("bold", 11.5)
    lab_col = accent_rgba if not light else rgba(accent, 255)
    tracked(d, rx0, by0 + 2, "PALETTE / 06", lab_f, lab_col, spacing=2.0)
    d.line([(px(rx0 + 132), px(by0 + 10)), (px(bx1), px(by0 + 10))], fill=rgba(accent, 72), width=px(1))
    sw_y = by0 + 32
    sw_gap = 9
    cell_w = (rw - sw_gap * 5) / 6
    chip_h = 52
    keys = ["red", "yellow", "green", "cyan", "blue", "magenta"]
    for i, key in enumerate(keys):
        col = meta["palette"][key]
        cx = rx0 + i * (cell_w + sw_gap)
        if name == "cyber":
            d.rectangle(box(cx, sw_y, cx + cell_w, sw_y + chip_h), fill=rgba(col, 255),
                        outline=rgba("#eaffea", 50), width=px(1))
        elif name == "lite":
            d.rectangle(box(cx, sw_y, cx + cell_w, sw_y + chip_h), fill=rgba(col, 255),
                        outline=rgba(INK, 85), width=px(1))
        elif name == "phantom":
            d.rounded_rectangle(box(cx, sw_y, cx + cell_w, sw_y + chip_h), radius=px(12),
                                fill=rgba(col, 235))
        elif name == "redline":
            d.polygon([(px(cx), px(sw_y + 10)), (px(cx + 10), px(sw_y)),
                       (px(cx + cell_w), px(sw_y)), (px(cx + cell_w), px(sw_y + chip_h - 10)),
                       (px(cx + cell_w - 10), px(sw_y + chip_h)), (px(cx), px(sw_y + chip_h))],
                      fill=rgba(col, 255))
        else:
            d.rounded_rectangle(box(cx, sw_y, cx + cell_w, sw_y + chip_h), radius=px(11),
                                fill=rgba(col, 255), outline=rgba("#ffffff", 26), width=px(1))
        # Hex caption under each swatch, tiny.
        label = col.upper()
        hf = font("regular", 9.8)
        if text_w(d, label, hf) > cell_w:
            hf = font("regular", 8.8)
        draw_text(d, cx + cell_w / 2, sw_y + chip_h + 18, label, hf,
                  rgba(INK, 180) if light else rgba(meta["foreground"], 176), anchor="mm")
        if key == "blue":
            # Tiny underline marks the accent chip (blue carries the accent in every edition).
            d.line([(px(cx + 6), px(sw_y + chip_h + 29)), (px(cx + cell_w - 6), px(sw_y + chip_h + 29))],
                   fill=rgba(accent, 235), width=px(2))

    # Motion/spec block.
    motion_y = sw_y + chip_h + 56
    tracked(d, rx0, motion_y, "EDITION.CONF", lab_f, lab_col, spacing=2.0)
    d.line([(px(rx0 + 140), px(motion_y + 8)), (px(bx1), px(motion_y + 8))], fill=rgba(accent, 72), width=px(1))
    rows = [
        ("CURSOR_FX", meta["cursor_fx"]),
        ("ROTATE", meta["rotate_label"]),
        ("EMBERS", meta["ember_style"]),
        ("FEELING", meta["feeling"]),
    ]
    row_y = motion_y + 28
    row_step = 50 if name not in ("phantom",) else 52
    for i, (key, val) in enumerate(rows):
        ry = row_y + i * row_step
        if i:
            d.line([(px(rx0), px(ry - 15)), (px(bx1), px(ry - 15))],
                   fill=rgba(INK, 40) if light else rgba(muted, 42), width=px(1))
        kf = font("regular", 10.5)
        tracked(d, rx0, ry + 3, key, kf, rgba(INK, 150) if light else rgba(muted, 230), spacing=1.5)
        vf = font("bold", 15.5 if len(val) < 26 else 13.2)
        val_col = rgba(INK, 255) if light else rgba(meta["foreground"], 255)
        if key == "CURSOR_FX":
            val_col = accent_rgba
        # Right-align value to column edge.
        draw_text(d, bx1, ry + 1, val, vf, val_col, anchor="ra")
    # Bottom accent annotation.
    annot_y = row_y + len(rows) * row_step + 4
    if annot_y < by1 - 22:
        annot = meta["feeling"].split(",")[0].strip().upper()
        tracked(d, rx0, annot_y, f"// {annot}", font("bold", 11), rgba(accent, 200), spacing=1.8)

    base.alpha_composite(layer)


def rgba_hex(hex_color: str, factor: float) -> str:
    return mix(hex_color, "#000000", 1 - factor)


# --------------------------------------------------------------------------- foreground motifs + chrome

def motif_afterburn_fg(base, meta):
    rnd = random.Random(707)
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for _ in range(11):
        side = rnd.choice(["l", "r"])
        x = rnd.uniform(10, 76) if side == "l" else rnd.uniform(1522, 1592)
        y = rnd.uniform(120, 850)
        r = rnd.uniform(1.5, 4.4)
        d.ellipse(box(x - r * 2.2, y - r * 2.2, x + r * 2.2, y + r * 2.2), fill=rgba("#ff9b4a", 90))
        d.ellipse(box(x - r, y - r, x + r, y + r), fill=rgba("#ffd39a", 225))
    base.alpha_composite(layer)


def motif_voltage_fg(base, meta):
    accent = meta["accent"]
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    # HUD corner brackets around the card.
    for x, y, sx, sy in [(42, 58, 1, 1), (W - 42, 58, -1, 1), (42, 858, 1, -1), (W - 42, 858, -1, -1)]:
        d.line([(px(x), px(y + sy * 22)), (px(x), px(y)), (px(x + sx * 22), px(y))],
               fill=rgba(accent, 150), width=px(1.5))
    base.alpha_composite(layer)


def motif_cyber_fg(base, meta):
    accent = meta["accent"]
    # Very light scanline texture over the edges only (never over the body text).
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for y in range(56, 850, 4):
        if 92 < y < 746:
            continue
        d.line([(px(0), px(y)), (px(W), px(y))], fill=rgba("#000000", 38), width=px(1))
    d = ImageDraw.Draw(layer)
    for x, y in [(16, 16), (W - 16, 16), (16, H - 16), (W - 16, H - 16)]:
        d.rectangle(box(x - 3, y - 3, x + 3, y + 3), fill=rgba(accent, 210))
    base.alpha_composite(layer)


def motif_overdrive_fg(base, meta):
    accent = meta["accent"]
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    # Long diagonal light trails in the bottom-left corner.
    for i in range(4):
        y = 786 + i * 18
        d.line([(px(10), px(y)), (px(380 - i * 44), px(y - 128 + i * 10))],
               fill=rgba(accent, 130 - i * 24), width=px(2.2 if i == 0 else 1.2))
    base.alpha_composite(layer)


def motif_phantom_fg(base, meta):
    # A single translucent veil sweeps over the bottom-right corner of the glass.
    accent = meta["accent"]
    pts = bezier([(940, 770), (1160, 660), (1340, 790), (1640, 600)], 130)
    xys = [(px(x), px(y)) for x, y in pts]
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.line(xys, fill=rgba("#c8a5d9", 30), width=px(40), joint="curve")
    base.alpha_composite(layer.filter(ImageFilter.GaussianBlur(9 * S)))
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.line(xys, fill=rgba("#e6cff2", 75), width=px(1.2), joint="curve")
    base.alpha_composite(layer)


def motif_redline_fg(base, meta):
    accent = meta["accent"]
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    # Bold slash across the top-left corner and speed dashes along the footer.
    d.line([(px(20), px(108)), (px(108), px(20))], fill=rgba(accent, 220), width=px(3))
    d.line([(px(20), px(128)), (px(128), px(20))], fill=rgba(accent, 110), width=px(1.2))
    for i, ln in enumerate([120, 46, 22]):
        d.line([(px(W - 210 - i * 12), px(852)), (px(W - 210 + ln - i * 12), px(852))],
               fill=rgba(accent, 220 - i * 50), width=px(2))
    base.alpha_composite(layer)


def motif_lite_fg(base, meta):
    accent = meta["accent"]
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    # Fine printed rule and a little ink-dot cluster along the right margin.
    d.line([(px(W - 48), px(70)), (px(W - 48), px(310))], fill=rgba(INK, 70), width=px(1))
    for i in range(5):
        for j in range(3):
            col = accent if (i + j) % 3 == 0 else INK
            d.ellipse(box(W - 54 + j * 7, 690 + i * 9, W - 51 + j * 7, 693 + i * 9),
                      fill=rgba(col, 160))
    base.alpha_composite(layer)


MOTIFS_FG = {
    "afterburn": motif_afterburn_fg,
    "voltage": motif_voltage_fg,
    "cyber": motif_cyber_fg,
    "overdrive": motif_overdrive_fg,
    "phantom": motif_phantom_fg,
    "redline": motif_redline_fg,
    "lite": motif_lite_fg,
}


def draw_chrome(base, meta):
    accent = meta["accent"]
    light = meta["is_light"]
    ink = INK if light else meta["fg"]
    muted = "#776c5d" if light else "#928b81"
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    # Top desktop panel.
    if light:
        d.rectangle(box(0, 0, W, 46), fill="#f9f4ea")
        d.line([(px(0), px(46)), (px(W), px(46))], fill=rgba(INK, 60), width=px(1))
    else:
        d.rectangle(box(0, 0, W, 46), fill=rgba("#060706", 178))
        d.line([(px(0), px(46)), (px(W), px(46))], fill=rgba(accent, 52), width=px(1))
    # Left: little edition glyph + desktop name.
    gx, gy = 86, 23
    if meta["name"] == "cyber":
        d.rectangle(box(gx - 5, gy - 5, gx + 5, gy + 5), outline=rgba(accent, 255), width=px(1.6))
    elif meta["name"] == "redline":
        d.polygon([(px(gx - 6), px(gy + 5)), (px(gx), px(gy - 6)), (px(gx + 6), px(gy + 5))],
                  fill=rgba(accent, 255))
    elif meta["name"] == "phantom":
        d.ellipse(box(gx - 5, gy - 5, gx + 5, gy + 5), outline=rgba(accent, 235), width=px(1.6))
    elif meta["name"] == "lite":
        d.arc(box(gx - 6, gy - 6, gx + 6, gy + 6), start=180, end=360, fill=rgba(accent, 255), width=px(2))
        d.line([(px(gx - 6), px(gy)), (px(gx + 6), px(gy))], fill=rgba(accent, 255), width=px(2))
    else:
        d.ellipse(box(gx - 5, gy - 5, gx + 5, gy + 5), fill=rgba(accent, 255))
    tracked(d, 104, 14, "AFTERBURN", font("bold", 12), rgba(ink, 235), spacing=2.4)
    tracked(d, 214, 14, f"/ DESKTOP {meta['num']}", font("regular", 11.5),
            rgba(muted, 235), spacing=1.6)
    # Right: environment + clock.
    right = "OMARCHY  ·  HYPRLAND  ·  GHOSTTY"
    tracked(d, W - 86, 14, right, font("regular", 11.5), rgba(muted, 235), spacing=1.4, anchor="ra")
    d.line([(px(W - 86 - 300), px(23)), (px(W - 86 - 300 + 250), px(23))], fill=(0, 0, 0, 0), width=1)
    # Clock chip.
    draw_text(d, W - 86 - 372, 23, "23:42", font("bold", 12.5), rgba(accent, 255), anchor="rm")

    # Footer.
    foot_rule_y = 784
    d.line([(px(86), px(foot_rule_y)), (px(W - 86), px(foot_rule_y))],
           fill=rgba(INK, 62) if light else rgba(accent, 58), width=px(1))
    # accent tick on the rule.
    d.line([(px(86), px(foot_rule_y)), (px(154), px(foot_rule_y))], fill=rgba(accent, 255), width=px(2.4))
    # Wordmark.
    wm_f = font("bold", 34)
    wm = "afterburn"
    wm_w = draw_text(d, 86, 810, wm, wm_f, rgba(ink, 255))
    wm_edition = meta["name"] if meta["name"] != "afterburn" else "original"
    draw_text(d, 86 + wm_w + 12, 810, "/", wm_f, rgba(accent, 220))
    draw_text(d, 86 + wm_w + 36, 810, wm_edition, wm_f, rgba(accent, 255))
    # Small build/spec line under wordmark.
    tracked(d, 88, 853, f"OMARCHY THEME  ·  EDITION {meta['num']} / 07", font("regular", 10.2),
            rgba(muted, 220), spacing=1.5)
    # Personality, right aligned, with a small label above.
    tracked(d, W - 86, 805, "PERSONALITY", font("bold", 10.2), rgba(accent, 215), spacing=1.8, anchor="ra")
    pf = font("regular", 18)
    p_lines = wrap(d, meta["personality"], pf, 660)
    py = 824
    for i, line in enumerate(p_lines[:2]):
        draw_text(d, W - 86, py + i * 23, line, pf, rgba(ink, 235), anchor="ra")

    # For dark cards, thin inset card frame for a finished print feel.
    if not light:
        d.rectangle((px(0.5), px(0.5), px(W - 0.5), px(H - 0.5)), outline=rgba(accent, 46), width=px(1))
    base.alpha_composite(layer)


# --------------------------------------------------------------------------- render

def render(meta: dict) -> Image.Image:
    base = prepare_background(meta)
    MOTIFS_BG[meta["name"]](base, meta)
    draw_window(base, meta)
    MOTIFS_FG[meta["name"]](base, meta)
    draw_chrome(base, meta)
    final = base.convert("RGB").resize((W, H), Image.Resampling.LANCZOS)
    return final


README_TEXT = """# Afterburn edition previews

**Generated** by `tools/make-previews.py`; do not hand-edit the PNGs, manifest or this file by hand.
Each 1600×900 card is composited from that edition's real signature wallpaper in `backgrounds/`
(Lite's default still comes from `.editions/lite/backgrounds/1-horizon.jpg`), the accent and ANSI
swatches in its `colors.toml`, and the tagline, personality, cursor effect, border rotation, ember
style and mood in its `edition.conf`. The simulated terminal window is illustrative artwork drawn
with Pillow and JetBrains Mono; it is not a screenshot of a live session.

The manifest `previews.json` records each card's edition name, exact accent from `colors.toml`, tagline
and wallpaper source. The repository root `preview.png` is the native theme-selector thumbnail (a
1200px render of the default wallpaper, checked by `tools/wallpapers/selector-previews.py`); it is
not replaced by these showcase cards. Use `previews/afterburn.png` as the README hero card.

## Rebuild

Requires Python 3.11+ and Pillow; no network access.

```sh
python3 tools/make-previews.py
python3 tools/make-previews.py --check
```

`--check` verifies that all seven cards and `previews.json` exist, that every card is at least
1200×675, that manifest accents match each `colors.toml`, and that the root selector `preview.png` is
still present at 1200px wide. It writes nothing and exits 0 only when everything passes.
"""


def write_all():
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = []
    for name in EDITIONS:
        meta = load_edition(name)
        img = render(meta)
        img.save(OUT / f"{name}.png", format="PNG", optimize=True)
        manifest.append({
            "name": name,
            "accent": meta["accent"],
            "tagline": meta["tagline"],
            "source": meta["source"],
        })
    (OUT / "previews.json").write_text(json.dumps({"previews": manifest}, indent=2) + "\n")
    (OUT / "README.md").write_text(README_TEXT)
    print(f"wrote {len(EDITIONS)} previews to {OUT.relative_to(ROOT)}/ (root preview.png left as the selector thumbnail)")


def accent_for(name: str) -> str:
    base = ROOT if name == "afterburn" else ROOT / ".editions" / name
    return tomllib.loads((base / "colors.toml").read_text()).get("accent", "")


def check_all() -> int:
    from PIL import Image as PILImage

    errors = []
    for name in EDITIONS:
        path = OUT / f"{name}.png"
        if not path.exists():
            errors.append(f"missing {path.relative_to(ROOT)}")
            continue
        try:
            with PILImage.open(path) as im:
                w, h = im.size
            if w < 1200 or h < 675:
                errors.append(f"{path.relative_to(ROOT)} is {w}x{h}, need >= 1200x675")
        except Exception as exc:
            errors.append(f"{path.relative_to(ROOT)} unreadable: {exc}")
    manifest_path = OUT / "previews.json"
    if not manifest_path.exists():
        errors.append("missing previews/previews.json")
    else:
        try:
            data = json.loads(manifest_path.read_text())
            items = data.get("previews", []) if isinstance(data, dict) else []
            if len(items) != 7:
                errors.append(f"previews.json has {len(items)} entries, need 7")
            by_name = {item.get("name"): item for item in items if isinstance(item, dict)}
            for name in EDITIONS:
                item = by_name.get(name)
                if not item:
                    errors.append(f"previews.json missing entry for {name}")
                    continue
                if not item.get("source"):
                    errors.append(f"previews.json entry {name} missing source")
                expected = accent_for(name)
                if item.get("accent", "").lower() != expected.lower():
                    errors.append(f"{name} accent {item.get('accent')!r} != colors.toml {expected!r}")
        except Exception as exc:
            errors.append(f"previews.json unreadable: {exc}")
    hero = ROOT / "preview.png"
    if not hero.exists():
        errors.append("missing selector thumbnail preview.png")
    else:
        try:
            with PILImage.open(hero) as im:
                if im.size[0] != 1200:
                    errors.append(f"selector thumbnail preview.png is {im.size[0]}px wide, expected 1200")
        except Exception as exc:
            errors.append(f"preview.png unreadable: {exc}")
    if errors:
        for err in errors:
            print(f"make-previews --check: {err}", file=sys.stderr)
        return 1
    print(f"make-previews --check: OK ({len(EDITIONS)} previews, manifest accents match, selector preview.png intact)")
    return 0


def main(argv: list[str]) -> int:
    if "--check" in argv[1:]:
        return check_all()
    if len(argv) > 1:
        print(f"usage: {argv[0]} [--check]", file=sys.stderr)
        return 2
    write_all()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
