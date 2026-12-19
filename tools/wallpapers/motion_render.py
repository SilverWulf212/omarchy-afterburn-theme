#!/usr/bin/env python3
"""Afterburn v4 motion renderer: art-directed, periodic layers over the existing stills.

Usage:
  python3 tools/wallpapers/motion_render.py [LOOP ...]   # render named loops (or all)
  python3 tools/wallpapers/motion_render.py --manifest   # write docs/wallpapers/motion_manifest.json only

Design rules (see docs/wallpapers/MOTION.md):
  * frame 0 is the existing still plus phase-zero layers; the companion still is unchanged;
  * every oscillator/particle phase repeats after exactly `duration` seconds (no crossfade);
  * motion is masked to each artwork's focal geometry, with terminal/negative space left calm;
  * delivery is still 2560x1072, 30 fps, H.264 High, yuv420p, faststart, no audio.
"""
from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parents[2]
W, H = 2560, 1072          # internal render canvas (keeps all art/layer geometry unchanged)
OUT_W, OUT_H = 1440, 604    # delivery size: 1440p-class, crisply scaled by the GPU; AV1 10-bit keeps detail
LW, LH = 640, 268
FPS = 30                    # internal timing reference
OUT_FPS = 24                # delivery frame rate (slow ambient motion stays smooth at 24 fps)
TWO_PI = 2.0 * math.pi
F32 = np.float32

# Normalised full-res coordinate grids (row, column), 0..1.
_yy, _xx = np.mgrid[0:H, 0:W].astype(F32)
X = (_xx / (W - 1)).astype(F32)
Y = (_yy / (H - 1)).astype(F32)
# Low-res grids for cheap waves/ghosts.
_ly, _lx = np.mgrid[0:LH, 0:LW].astype(F32)
XL = (_lx / (LW - 1)).astype(F32)
YL = (_ly / (LH - 1)).astype(F32)


# ----------------------------------------------------------------------------------------------- helpers
def hex_rgb(value: str) -> np.ndarray:
    value = value.lstrip("#")
    return np.array([int(value[i:i + 2], 16) for i in (0, 2, 4)], dtype=F32) / 255.0


def mix(a: np.ndarray, b: np.ndarray, t: float) -> np.ndarray:
    return a * (1 - t) + b * t


def resize(arr: np.ndarray, w: int, h: int) -> np.ndarray:
    """Float32 single-channel bilinear resize via Pillow (fast, deterministic)."""
    im = Image.fromarray(np.clip(arr * 255.0, 0, 255).astype(np.uint8), mode="L")
    return (np.asarray(im.resize((w, h), Image.Resampling.BILINEAR), dtype=F32) / 255.0)


def load_still(path: Path) -> np.ndarray:
    im = Image.open(path).convert("RGB")
    # Match the previous renderer's 2592x1088 -> crop 2560x1072 framing.
    im = ImageOps.fit(im, (2592, 1088), method=Image.Resampling.LANCZOS)
    im = im.crop((16, 8, 16 + W, 8 + H))
    return np.asarray(im, dtype=F32) / 255.0


def luminance(img: np.ndarray) -> np.ndarray:
    return (img[..., 0] * 0.2126 + img[..., 1] * 0.7152 + img[..., 2] * 0.0722).astype(F32)


def smoothstep(edge0, edge1, v):
    t = np.clip((v - edge0) / (edge1 - edge0 + 1e-9), 0, 1)
    return t * t * (3 - 2 * t)


def box_mask(x0, x1, y0, y1, feather=0.05):
    """Soft rectangle in normalised coordinates, values 0..1."""
    mx = smoothstep(x0 - feather, x0 + feather, X) * (1 - smoothstep(x1 - feather, x1 + feather, X))
    my = smoothstep(y0 - feather, y0 + feather, Y) * (1 - smoothstep(y1 - feather, y1 + feather, Y))
    return (mx * my).astype(F32)


def ellipse_blob(cx, cy, rx, ry, power=1.0):
    d = ((X - cx) / rx) ** 2 + ((Y - cy) / ry) ** 2
    return np.exp(-d * power).astype(F32)


def bright_mask(img, thresh=0.22, hi=0.75, sat_floor=0.0, region=None):
    lum = luminance(img)
    m = smoothstep(thresh, hi, lum)
    if sat_floor > 0:
        sat = (img.max(2) - img.min(2)) / (img.max(2) + 1e-4)
        m = m * smoothstep(sat_floor, sat_floor + 0.35, sat)
    if region is not None:
        m = m * region
    return np.clip(m, 0, 1).astype(F32)


def dark_mask(img, lo=0.86, hi=0.45, region=None):
    """Ink mask on light paper: bright paper -> 0, darker ink -> 1."""
    lum = luminance(img)
    sat = (img.max(2) - img.min(2)) / (img.max(2) + 1e-4)
    m = (1 - smoothstep(hi, lo, lum)) * smoothstep(0.04, 0.35, sat)
    if region is not None:
        m = m * region
    return np.clip(m, 0, 1).astype(F32)


def wave_low(phase_low, cycles, phase, tfrac, power=1.0):
    """(0.5+0.5*cos(k - 2pi*cycles*t + phase))^power at low res, upsaturated to full res."""
    w = 0.5 + 0.5 * np.cos(phase_low - TWO_PI * cycles * tfrac + phase)
    if power != 1.0:
        w = np.power(w, power, dtype=F32)
    return resize(w.astype(F32), W, H)


# ----------------------------------------------------------------------------------------------- sprites/particles
def make_sprite(sigma: float, radius: int):
    yy, xx = np.mgrid[-radius:radius + 1, -radius:radius + 1].astype(F32)
    g = np.exp(-(xx * xx + yy * yy) / (2 * sigma * sigma))
    return (g / g.max()).astype(F32)


SPRITES = {k: make_sprite(sigma, r) for k, (sigma, r) in {
    "tiny": (1.7, 6), "small": (2.8, 9), "med": (4.5, 14), "large": (7.5, 22),
}.items()}
# Horizontal streak sprite for speed lines.
_streak_yy, _streak_xx = np.mgrid[-5:6, -52:53].astype(F32)
STREAK = np.exp(-(_streak_xx * _streak_xx) / (2 * 9.0 ** 2) - (_streak_yy * _streak_yy) / (2 * 1.1 ** 2)).astype(F32)
STREAK /= STREAK.max()


class Particles:
    """Periodic particle system: each particle is born and dies once per loop, wrapping phases exactly."""

    def __init__(self, n, seed, area, velocity, wobble=(0.0, 0.0), wobble_cycles=2, sizes=("tiny", "small"),
                 colors=None, gain=0.7, mode="add", streak=False, life_power=1.4):
        rng = np.random.default_rng(seed)
        self.n = n
        self.mode = mode
        self.gain = gain
        self.streak = streak
        self.life_power = life_power
        self.x0 = rng.uniform(area[0], area[2], n).astype(F32)
        self.y0 = rng.uniform(area[1], area[3], n).astype(F32)
        self.vx = rng.uniform(velocity[0], velocity[2], n).astype(F32)
        self.vy = rng.uniform(velocity[1], velocity[3], n).astype(F32)
        self.wx, self.wy = float(wobble[0]), float(wobble[1])
        self.wcycles = wobble_cycles
        self.phase = rng.uniform(0, 1, n).astype(F32)
        self.woff = rng.uniform(0, TWO_PI, n).astype(F32)
        self.sizes = [str(s) for s in rng.choice(list(sizes), n)]
        self.w = rng.uniform(0.55, 1.0, n).astype(F32)
        cols = colors or [np.array([1.0, 0.65, 0.3], F32)]
        self.colors = [np.asarray(c, F32) for c in cols]
        self.ci = rng.integers(0, len(self.colors), n)

    def render(self, frame, tfrac):
        n = self.n
        life = (tfrac + self.phase) % 1.0
        # Gentle ease, zero at birth/death and zero velocity at ends.
        env = np.sin(np.pi * life).astype(F32)
        env = np.power(env, self.life_power, dtype=F32)
        x = self.x0 + self.vx * life + self.wx * np.sin(TWO_PI * self.wcycles * tfrac + self.woff)
        y = self.y0 + self.vy * life + self.wy * np.cos(TWO_PI * self.wcycles * tfrac + self.woff)
        px = np.clip((x * (W - 1)).astype(np.int32), 0, W - 1)
        py = np.clip((y * (H - 1)).astype(np.int32), 0, H - 1)
        for i in range(n):
            a = float(env[i] * self.w[i] * self.gain)
            if a <= 0.003:
                continue
            col = self.colors[int(self.ci[i])]
            if self.streak:
                sp = STREAK
            else:
                sp = SPRITES[self.sizes[i]]
            r = sp.shape[0] // 2
            x0, x1 = px[i] - r, px[i] + r + 1
            y0, y1 = py[i] - r, py[i] + r + 1
            sx0 = max(0, -x0); sy0 = max(0, -y0)
            x0 = max(0, x0); y0 = max(0, y0)
            x1 = min(W, x1); y1 = min(H, y1)
            if x1 <= x0 or y1 <= y0:
                continue
            patch = sp[sy0:sy0 + (y1 - y0), sx0:sx0 + (x1 - x0)]
            if self.mode == "add":
                frame[y0:y1, x0:x1] += patch[..., None] * (a * col)
            else:
                frame[y0:y1, x0:x1] -= patch[..., None] * (a * col)


# ----------------------------------------------------------------------------------------------- overlays/warps
def stroke_mask(paths, width=3, glow=7.0, bounds=None):
    """Pre-render pixel-space polyline strokes into a full-res float mask (0..1)."""
    im = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(im)
    for pts in paths:
        d.line([(int(px), int(py)) for px, py in pts], fill=255, width=width, joint="curve")
    core = im.filter(ImageFilter.GaussianBlur(0.8))
    halo = im.filter(ImageFilter.GaussianBlur(glow))
    a = np.asarray(core, dtype=F32) / 255.0
    b = np.asarray(halo, dtype=F32) / 255.0
    return np.clip(a * 0.9 + b * 0.8, 0, 1).astype(F32)


def jagged(rng, p0, p1, segments=7, jitter=0.022):
    """Lightning-style jagged polyline between two normalised points."""
    pts = []
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    length = math.hypot(dx, dy) + 1e-6
    nx, ny = -dy / length, dx / length
    for i in range(segments + 1):
        t = i / segments
        j = 0 if i in (0, segments) else rng.normal(0, 1) * jitter
        pts.append(((p0[0] + dx * t + nx * j) * W, (p0[1] + dy * t + ny * j) * H))
    return pts


class Pulses:
    """Pre-rendered overlays flashed by periodic envelopes: list of (mask, color, cycles, phase, gain, power)."""

    def __init__(self, items):
        self.items = items

    def render(self, frame, tfrac):
        for mask, color, cycles, phase, gain, power in self.items:
            a = 0.5 + 0.5 * math.cos(TWO_PI * (cycles * tfrac + phase))
            if a <= 0.001:
                continue
            frame += (mask * (a ** power * gain))[..., None] * color


class LowFlow:
    """Flow/ghost of a low-res mask: fractional sinusoidal displacement, bilinear sampled, tinted add."""

    def __init__(self, low_mask, color, gain=0.6, ax=0.0, ay=0.0, fx=1.0, fy=1.0, cycles=2, phase=0.0, power=1.0):
        self.m = np.clip(low_mask, 0, 1).astype(F32)
        self.color = color
        self.gain = gain
        self.ax, self.ay, self.fx, self.fy = ax, ay, fx, fy
        self.cycles, self.phase, self.power = cycles, phase, power
        self.h, self.w = self.m.shape

    def render(self, frame, tfrac):
        ang = TWO_PI * (self.cycles * tfrac) + self.phase
        # Displacements in low-res pixels.
        sx = (_lx + self.ax * np.sin(TWO_PI * (self.fx * YL) + ang)) if self.ax else _lx
        sy = (_ly + self.ay * np.cos(TWO_PI * (self.fy * XL) - ang)) if self.ay else _ly
        sx = np.clip(sx, 0, self.w - 1.001); sy = np.clip(sy, 0, self.h - 1.001)
        x0 = sx.astype(np.int32); y0 = sy.astype(np.int32)
        fx = (sx - x0).astype(F32); fy = (sy - y0).astype(F32)
        m = self.m
        v = (m[y0, x0] * (1 - fx) * (1 - fy) + m[y0, x0 + 1] * fx * (1 - fy) +
             m[y0 + 1, x0] * (1 - fx) * fy + m[y0 + 1, x0 + 1] * fx * fy)
        env = 0.5 + 0.5 * np.cos(ang + 1.3)
        if self.power != 1.0:
            env = env ** self.power
        up = resize((v * env).astype(F32), W, H)
        frame += up[..., None] * (self.gain * self.color)


class LocalWarp:
    """Bilinear local heat/atmosphere warp with a soft mask that vanishes at the ROI edges."""

    def __init__(self, orig, bbox, center, radii, amp_x, amp_y, cycles, phase=0.0, spatial=(1.0, 1.0)):
        x0 = max(0, int(bbox[0] * W)); x1 = min(W, int(bbox[2] * W))
        y0 = max(0, int(bbox[1] * H)); y1 = min(H, int(bbox[3] * H))
        self.box = (x0, y0, x1, y1)
        self.orig = orig[y0:y1, x0:x1].astype(F32)
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(F32)
        xn = xx / (W - 1); yn = yy / (H - 1)
        self.xx, self.yy = xx, yy
        self.xn, self.yn = xn.astype(F32), yn.astype(F32)
        # Soft ellipse mask within ROI, forced to zero at ROI border by the smoothstep box.
        d = ((xn - center[0]) / radii[0]) ** 2 + ((yn - center[1]) / radii[1]) ** 2
        m = np.exp(-d * 1.6).astype(F32)
        m *= smoothstep(0, 0.08, xn - bbox[0]) * smoothstep(0, 0.08, bbox[2] - xn)
        m *= smoothstep(0, 0.08, yn - bbox[1]) * smoothstep(0, 0.08, bbox[3] - yn)
        self.mask = m
        self.ax, self.ay = amp_x * m, amp_y * m
        self.cycles, self.phase = cycles, phase
        self.sx, self.sy = spatial
        self.h, self.w = self.orig.shape[:2]

    def render(self, frame, tfrac):
        ang = TWO_PI * (self.cycles * tfrac) + self.phase
        dx = self.ax * np.sin(TWO_PI * (self.sx * self.yn + 2.0 * self.xn) + ang)
        dy = self.ay * np.cos(TWO_PI * (self.sy * self.xn + 1.5 * self.yn) - ang)
        # Work in ROI-local pixel coordinates.
        x0, y0, _, _ = self.box
        sx = np.clip(self.xx - x0 + dx, 0, self.w - 1.001)
        sy = np.clip(self.yy - y0 + dy, 0, self.h - 1.001)
        ix = sx.astype(np.int32); iy = sy.astype(np.int32)
        fx = (sx - ix)[..., None]; fy = (sy - iy)[..., None]
        o = self.orig
        val = (o[iy, ix] * (1 - fx) * (1 - fy) + o[iy, ix + 1] * fx * (1 - fy) +
               o[iy + 1, ix] * (1 - fx) * fy + o[iy + 1, ix + 1] * fx * fy)
        frame[y0:y0 + self.h, x0:x0 + self.w] = val


class LowShadow:
    """Paper shadow / light band: multiplicative low-frequency field on a light (or dark) still."""

    def __init__(self, strength=0.035, phase_x=0.8, phase_y=0.35, cycles=2, phase=0.0, region=None):
        self.phase_low = (TWO_PI * (phase_x * XL + phase_y * YL)).astype(F32)
        self.strength = strength; self.cycles = cycles; self.phase = phase
        self.mask_low = None
        if region is not None:
            # Keep the paper light drift out of the declared calm boxes (left margin / bottom).
            self.mask_low = np.asarray(Image.fromarray((region * 255).astype(np.uint8)).resize((LW, LH), Image.Resampling.BILINEAR), dtype=F32) / 255.0

    def render(self, frame, tfrac):
        w = 0.5 + 0.5 * np.cos(self.phase_low - TWO_PI * self.cycles * tfrac + self.phase)
        if self.mask_low is not None:
            w = w * self.mask_low
        up = resize(w.astype(F32), W, H)
        frame *= (1 - self.strength * up)[..., None]


# ----------------------------------------------------------------------------------------------- program builders
def accent_masks(img, accent, region=None):
    hot = mix(accent, np.array([1.0, 1.0, 1.0], F32), 0.55)
    return hot


def prog_horizon(orig, accent):
    hot = mix(accent, np.ones(3, F32), 0.55)
    bright = bright_mask(orig, 0.10, 0.55, 0.20)
    floor = box_mask(0.04, 0.96, 0.56, 1.0, 0.06)
    sun = ellipse_blob(0.5, 0.37, 0.10, 0.13, 2.0)
    grid = bright * floor
    # Travelling light down the perspective grid, plus integer-periodic sun/horizon breathing.
    phases = {
        "grid_flow": (TWO_PI * (9.0 * YL + 1.5 * XL)).astype(F32),
        "avenue": (TWO_PI * np.abs(XL - 0.5) * 16.0).astype(F32),
    }
    low_bright = np.asarray(Image.fromarray((bright * 255).astype(np.uint8)).resize((LW, LH), Image.Resampling.BILINEAR), dtype=F32) / 255.0
    returns = {
        "sun_glow": ellipse_blob(0.5, 0.36, 0.16, 0.19, 2.2),
        "horizon_glow": ellipse_blob(0.5, 0.49, 0.46, 0.045, 2.0),
        "sun_core": ellipse_blob(0.5, 0.355, 0.075, 0.105, 3.0),
    }
    parts = Particles(80, 41, (0.22, 0.58, 0.78, 0.93), (-0.012, -0.22, 0.012, -0.06),
                      wobble=(0.018, 0.0), wobble_cycles=2, sizes=("tiny", "small", "med"),
                      colors=[accent, hot, mix(accent, np.array([1, .9, .6], F32), .5)], gain=0.82)
    return {"returns": returns, "phases": phases, "grid": grid, "bright": bright, "low_bright": low_bright,
            "parts": parts, "accent": accent, "hot": hot}


def render_horizon(frame, tfrac, s):
    accent, hot = s["accent"], s["hot"]
    # 1) sun + horizon breathing bloom (no global gamma)
    a = 0.5 + 0.5 * math.sin(TWO_PI * (2 * tfrac) - 0.5)
    frame += (s["returns"]["sun_glow"] * (0.10 + 0.20 * a))[..., None] * accent
    frame += (s["returns"]["sun_core"] * (0.06 + 0.10 * (0.5 + 0.5 * math.sin(TWO_PI * (3 * tfrac)))))[..., None] * hot
    b = 0.5 + 0.5 * math.cos(TWO_PI * (1 * tfrac))
    frame += (s["returns"]["horizon_glow"] * (0.12 + 0.20 * b))[..., None] * hot
    # 2) grid pulses rolling toward the viewer (4 waves per 8 s)
    w = wave_low(s["phases"]["grid_flow"], 4, 0.0, tfrac, power=9.0)
    frame += (s["grid"] * w * 0.85)[..., None] * hot
    # 3) subtle vertical avenue shimmer on the centre perspective lines
    w2 = wave_low(s["phases"]["avenue"], 2, 1.0, tfrac, power=12.0)
    frame += (s["grid"] * w2 * 0.35)[..., None] * accent
    # 4) drifting embers in the lower negative space
    s["parts"].render(frame, tfrac)


def prog_nozzle(orig, accent):
    hot = mix(accent, np.ones(3, F32), 0.5)
    bright = bright_mask(orig, 0.10, 0.62, 0.15)
    cx, cy = 0.74, 0.52
    r = np.sqrt(((XL - cx) * 2.39) ** 2 + (YL - cy) ** 2)
    # Radial pulses + bright mechanical mask.
    low_center = box_mask(0.40, 0.98, 0.12, 0.95, 0.08)
    low_b = np.asarray(Image.fromarray((bright * low_center * 255).astype(np.uint8)).resize((LW, LH), Image.Resampling.BILINEAR), dtype=F32) / 255.0
    # Pre-render concentric energy rings around the tunnel throat.
    rings = []
    for i, rad in enumerate((0.16, 0.24, 0.33, 0.43)):
        d = np.sqrt(((XL - cx) * 2.39) ** 2 + (YL - cy) ** 2)
        ring = np.exp(-((d - rad) / 0.011) ** 2).astype(F32)
        rings.append(resize(ring, W, H) * bright)
    warp = LocalWarp(orig, (0.50, 0.20, 0.98, 0.90), (cx, cy), (0.30, 0.45), 2.6, 2.2, 3, 0.4, (3.0, 2.0))
    parts = Particles(55, 72, (0.48, 0.28, 0.92, 0.80), (-0.045, -0.03, 0.01, 0.025),
                      wobble=(0.012, 0.012), wobble_cycles=2, sizes=("tiny", "small"), colors=[accent, hot], gain=0.7)
    return {"bright": bright, "low_b": low_b, "low_center": low_center, "rings": rings, "warp": warp, "parts": parts,
            "accent": accent, "hot": hot, "cx": cx, "cy": cy, "r_low": r.astype(F32)}


def render_nozzle(frame, tfrac, s):
    accent, hot = s["accent"], s["hot"]
    s["warp"].render(frame, tfrac)
    # breathing tunnel glow
    a = 0.5 + 0.5 * math.cos(TWO_PI * (2 * tfrac))
    frame += (ellipse_blob(0.74, 0.52, 0.20, 0.28, 2.0) * (0.08 + 0.15 * a))[..., None] * accent
    # flow on the mechanical bright areas
    low_w = (0.5 + 0.5 * np.cos(s["low_b"] * 0 + TWO_PI * (s["r_low"] * 7.0 - 4 * tfrac))).astype(F32) ** 6
    up = resize((low_w * s["low_b"]).astype(F32), W, H)
    frame += (up * 0.9)[..., None] * hot
    # expanding shock rings (each flashes at its own phase, 2 cycles per loop)
    for i, ring in enumerate(s["rings"]):
        ph = i * 0.22
        c = 0.5 + 0.5 * math.cos(TWO_PI * (2 * tfrac - ph))
        if c > 0.01:
            frame += (ring * (c ** 7 * 0.85))[..., None] * hot
    # inner throat glow pulse
    frame += (ellipse_blob(0.745, 0.52, 0.085, 0.12, 2.5) * (0.12 + 0.18 * (0.5 + 0.5 * math.sin(TWO_PI * (3 * tfrac) + 0.6))))[..., None] * hot
    s["parts"].render(frame, tfrac)


def prog_ember(orig, accent):
    hot = mix(accent, np.ones(3, F32), 0.5)
    bright = bright_mask(orig, 0.11, 0.62, 0.15)
    rock = box_mask(0.42, 0.99, 0.36, 0.95, 0.07)
    low_b = np.asarray(Image.fromarray((bright * rock * 255).astype(np.uint8)).resize((LW, LH), Image.Resampling.BILINEAR), dtype=F32) / 255.0
    warp = LocalWarp(orig, (0.42, 0.28, 0.99, 0.93), (0.72, 0.66), (0.34, 0.30), 3.0, 2.4, 4, 0.5, (5.0, 3.0))
    parts = Particles(120, 123, (0.50, 0.55, 0.92, 0.86), (-0.022, -0.30, 0.022, -0.08),
                      wobble=(0.024, 0.0), wobble_cycles=2, sizes=("tiny", "small", "med", "large"),
                      colors=[accent, hot, mix(accent, np.array([1, .35, .1], F32), .5)], gain=0.95, life_power=1.25)
    return {"bright": bright, "rock": rock, "low_b": low_b, "warp": warp, "parts": parts, "accent": accent, "hot": hot,
            "glow": ellipse_blob(0.72, 0.67, 0.22, 0.20, 2.2), "core": ellipse_blob(0.67, 0.70, 0.10, 0.09, 2.5)}


def render_ember(frame, tfrac, s):
    accent, hot = s["accent"], s["hot"]
    s["warp"].render(frame, tfrac)
    a = 0.5 + 0.5 * math.cos(TWO_PI * (2 * tfrac) + 0.3)
    frame += (s["glow"] * (0.08 + 0.20 * a))[..., None] * accent
    frame += (s["core"] * (0.06 + 0.14 * (0.5 + 0.5 * math.sin(TWO_PI * (3 * tfrac) + 1.1))))[..., None] * hot
    # flowing light through the cracks in the rock
    low_w = (0.5 + 0.5 * np.cos((TWO_PI * (3.0 * XL - 0.8 * YL)).astype(F32) - TWO_PI * 3 * tfrac)).astype(F32) ** 5
    up = resize((low_w * s["low_b"]).astype(F32), W, H)
    frame += (s["bright"] * s["rock"] * up * 0.9)[..., None] * hot
    s["parts"].render(frame, tfrac)


def prog_cyber(orig, accent):
    hot = mix(accent, np.ones(3, F32), 0.62)
    bright = bright_mask(orig, 0.12, 0.55, 0.22)
    # path occupies a diagonal band from lower-left to the vanishing point; mask broad
    low_b = np.asarray(Image.fromarray((bright * 255).astype(np.uint8)).resize((LW, LH), Image.Resampling.BILINEAR), dtype=F32) / 255.0
    phase_path = (TWO_PI * (1.35 * XL + 0.95 * YL)).astype(F32)
    phase_scan = (TWO_PI * (XL - 0.15 * YL)).astype(F32)
    warp = LocalWarp(orig, (0.30, 0.30, 0.75, 0.62), (0.52, 0.46), (0.24, 0.12), 1.3, 1.3, 2, 0.0, (4.0, 2.0))
    # data motes falling slowly in the dark pockets near the path
    parts = Particles(42, 203, (0.14, 0.16, 0.88, 0.80), (-0.006, 0.075, 0.006, 0.16),
                      wobble=(0.003, 0.0), wobble_cycles=2, sizes=("tiny",), colors=[accent, hot], gain=0.42, life_power=1.6)
    # close motes rising near the foreground trace
    parts2 = Particles(24, 204, (0.12, 0.55, 0.68, 0.88), (-0.008, -0.07, 0.008, -0.018),
                       wobble=(0.012, 0.0), wobble_cycles=3, sizes=("tiny",), colors=[hot, accent], gain=0.62)
    return {"bright": bright, "low_b": low_b, "phase_path": phase_path, "phase_scan": phase_scan, "warp": warp,
            "parts": parts, "parts2": parts2, "accent": accent, "hot": hot,
            "vp": ellipse_blob(0.48, 0.33, 0.085, 0.10, 2.4), "fg": ellipse_blob(0.30, 0.66, 0.20, 0.055, 2.2)}


def render_cyber(frame, tfrac, s):
    accent, hot = s["accent"], s["hot"]
    s["warp"].render(frame, tfrac)
    low_w = (0.5 + 0.5 * np.cos(s["phase_path"] - TWO_PI * 5 * tfrac)).astype(F32) ** 12
    up = resize((low_w * s["low_b"]).astype(F32), W, H)
    frame += (s["bright"] * up * 0.95)[..., None] * hot
    # soft scanning wave crossing the green path
    scan = (0.5 + 0.5 * np.cos(s["phase_scan"] - TWO_PI * 2 * tfrac + 0.7)).astype(F32) ** 26
    scan_up = resize((scan * s["low_b"]).astype(F32), W, H)
    frame += (scan_up * 0.50)[..., None] * accent
    # vanishing-point and foreground-trace glows (kept tight so the dark floor stays crisp)
    a = 0.5 + 0.5 * math.cos(TWO_PI * (3 * tfrac) + 0.2)
    frame += (s["vp"] * (0.025 + 0.05 * a))[..., None] * accent
    b = 0.5 + 0.5 * math.sin(TWO_PI * (4 * tfrac))
    frame += (s["fg"] * (0.02 + 0.04 * b))[..., None] * hot
    s["parts"].render(frame, tfrac)
    s["parts2"].render(frame, tfrac)


def prog_voltage(orig, accent):
    hot = mix(accent, np.ones(3, F32), 0.6)
    bright = bright_mask(orig, 0.12, 0.6, 0.22)
    region = box_mask(0.12, 0.98, 0.05, 0.95, 0.08)
    low_b = np.asarray(Image.fromarray((bright * region * 255).astype(np.uint8)).resize((LW, LH), Image.Resampling.BILINEAR), dtype=F32) / 255.0
    phase_thread = (TWO_PI * (1.15 * XL + 0.75 * YL)).astype(F32)
    rng = np.random.default_rng(311)
    # Jagged electric arcs between points along the glowing threads.
    arcs = []
    anchors = [(0.44, 0.72, 0.68, 0.36), (0.56, 0.62, 0.84, 0.24), (0.34, 0.78, 0.62, 0.52),
               (0.62, 0.46, 0.76, 0.14), (0.48, 0.56, 0.74, 0.60)]
    for i, (x0, y0, x1, y1) in enumerate(anchors):
        pts = jagged(rng, (x0, y0), (x1, y1), 8, 0.018)
        mask = stroke_mask([pts], width=2, glow=7.0)
        arcs.append((mask, hot if i % 2 else accent, 6, i / 5.0, 0.95, 16.0))
    pulses = Pulses(arcs)
    parts = Particles(56, 377, (0.28, 0.18, 0.92, 0.85), (-0.014, -0.08, 0.014, 0.02),
                      wobble=(0.014, 0.008), wobble_cycles=3, sizes=("tiny", "small"), colors=[accent, hot], gain=0.75)
    return {"bright": bright, "low_b": low_b, "phase_thread": phase_thread, "pulses": pulses, "parts": parts,
            "accent": accent, "hot": hot, "glow": ellipse_blob(0.62, 0.48, 0.29, 0.30, 2.0),
            "refl": ellipse_blob(0.62, 0.82, 0.34, 0.12, 2.0)}


def render_voltage(frame, tfrac, s):
    accent, hot = s["accent"], s["hot"]
    low_w = (0.5 + 0.5 * np.cos(s["phase_thread"] - TWO_PI * 6 * tfrac)).astype(F32) ** 10
    up = resize((low_w * s["low_b"]).astype(F32), W, H)
    frame += (s["bright"] * up * 1.0)[..., None] * hot
    a = 0.5 + 0.5 * math.cos(TWO_PI * (3 * tfrac) + 0.9)
    frame += (s["glow"] * (0.07 + 0.16 * a))[..., None] * accent
    frame += (s["refl"] * (0.05 + 0.11 * (0.5 + 0.5 * math.sin(TWO_PI * (3 * tfrac) - 0.7))))[..., None] * accent
    s["pulses"].render(frame, tfrac)
    s["parts"].render(frame, tfrac)


def prog_overdrive(orig, accent):
    hot = mix(accent, np.ones(3, F32), 0.6)
    bright = bright_mask(orig, 0.12, 0.58, 0.20)
    low_b = np.asarray(Image.fromarray((bright * 255).astype(np.uint8)).resize((LW, LH), Image.Resampling.BILINEAR), dtype=F32) / 255.0
    phase_ribbon = (TWO_PI * (0.95 * XL + 0.12 * YL)).astype(F32)
    # fast horizontal light streaks along the ribbon band; wrap through lifetime
    streaks = Particles(22, 431, (0.06, 0.48, 0.92, 0.64), (0.45, -0.012, 0.95, 0.012),
                        wobble=(0.0, 0.01), wobble_cycles=4, sizes=("tiny",), colors=[hot, accent, mix(hot, np.array([1,1,1], F32), .4)],
                        gain=0.55, streak=True, life_power=1.1)
    # rising reflection motes in the magenta floor reflection
    parts = Particles(44, 432, (0.08, 0.58, 0.92, 0.86), (-0.03, -0.08, 0.02, -0.02),
                      wobble=(0.015, 0.0), wobble_cycles=2, sizes=("tiny", "small"), colors=[accent, hot], gain=0.5)
    low_box = np.asarray(Image.fromarray((box_mask(0.0, 0.62, 0.40, 0.90, 0.1) * 255).astype(np.uint8)).resize((LW, LH), Image.Resampling.BILINEAR), dtype=F32) / 255.0
    flows = LowFlow((low_b * low_box).astype(F32), accent, gain=0.16, ax=10.0, ay=0.0,
                    fx=2.0, fy=1.0, cycles=3, phase=0.4, power=2.0)
    return {"bright": bright, "low_b": low_b, "phase_ribbon": phase_ribbon, "streaks": streaks, "parts": parts,
            "flows": flows, "accent": accent, "hot": hot,
            "arch_glow": ellipse_blob(0.74, 0.42, 0.30, 0.22, 2.0), "floor_glow": ellipse_blob(0.68, 0.64, 0.30, 0.12, 2.0)}


def render_overdrive(frame, tfrac, s):
    accent, hot = s["accent"], s["hot"]
    low_w = (0.5 + 0.5 * np.cos(s["phase_ribbon"] - TWO_PI * 6 * tfrac)).astype(F32) ** 11
    up = resize((low_w * s["low_b"]).astype(F32), W, H)
    frame += (s["bright"] * up * 1.05)[..., None] * hot
    a = 0.5 + 0.5 * math.cos(TWO_PI * (3 * tfrac) + 0.4)
    frame += (s["arch_glow"] * (0.06 + 0.15 * a))[..., None] * accent
    b = 0.5 + 0.5 * math.sin(TWO_PI * (4 * tfrac) - 0.3)
    frame += (s["floor_glow"] * (0.05 + 0.13 * b))[..., None] * accent
    s["flows"].render(frame, tfrac)
    s["streaks"].render(frame, tfrac)
    s["parts"].render(frame, tfrac)


def prog_redline(orig, accent):
    hot = mix(accent, np.ones(3, F32), 0.55)
    bright = bright_mask(orig, 0.10, 0.58, 0.20)
    cx, cy = 0.615, 0.53
    dx = (XL - cx) * (W / H)               # aspect-correct: the bright ring is ~circular here
    dy = (YL - cy)
    rad = np.sqrt(dx * dx + dy * dy)
    theta = np.arctan2(dy, dx) / TWO_PI        # -0.5..0.5
    # Narrow ring at the measured bright-rim radius (~0.36 of frame height); 0.028 sigma keeps
    # angular light waves as arcs on the rim instead of radial wedges across the turbine face.
    ring_mask = (np.exp(-((rad - 0.355) / 0.028) ** 2)).astype(F32)
    low_ring = (bright * 0)  # placeholder; use full ring mask
    low_ring = np.asarray(Image.fromarray((np.clip(ring_mask, 0, 1) * 255).astype(np.uint8)).resize((LW, LH), Image.Resampling.BILINEAR), dtype=F32) / 255.0
    # angular phase for a rotating afterglow on the ring
    phase_theta = (TWO_PI * theta * 6.0).astype(F32)
    # wide bright mask focused on turbine
    low_b = np.asarray(Image.fromarray((bright * box_mask(0.25, 0.95, 0.18, 0.95, 0.08) * 255).astype(np.uint8)).resize((LW, LH), Image.Resampling.BILINEAR), dtype=F32) / 255.0
    rng = np.random.default_rng(512)
    pulses = Pulses([])   # v4.1 review: rim afterglow + blade flow read cleaner than extra arcs
    warp = LocalWarp(orig, (0.34, 0.16, 0.93, 0.94), (cx, cy), (0.28, 0.36), 2.0, 1.6, 3, 0.8, (3.0, 3.0))
    parts = Particles(18, 514, (0.52, 0.46, 0.76, 0.78), (-0.04, -0.035, 0.04, 0.015),
                      wobble=(0.012, 0.0), wobble_cycles=3, sizes=("tiny",), colors=[accent, hot], gain=0.34)
    return {"bright": bright, "low_b": low_b, "low_ring": low_ring, "phase_theta": phase_theta, "pulses": pulses,
            "warp": warp, "parts": parts, "accent": accent, "hot": hot,
            "glow": ellipse_blob(cx, cy, 0.23, 0.31, 2.0), "core": ellipse_blob(cx, cy, 0.10, 0.14, 2.5)}


def render_redline(frame, tfrac, s):
    accent, hot = s["accent"], s["hot"]
    s["warp"].render(frame, tfrac)
    # rotating band of hot light around the turbine ring
    low_w = (0.5 + 0.5 * np.cos(s["phase_theta"] - TWO_PI * 5 * tfrac)).astype(F32) ** 6
    up = resize((low_w * s["low_ring"]).astype(F32), W, H)
    frame += (up * 1.25)[..., None] * hot
    # a second, slower counter-band keeps the ring alive without touching the black surround
    low_w2r = (0.5 + 0.5 * np.cos(s["phase_theta"] + TWO_PI * 2 * tfrac + 1.1)).astype(F32) ** 10
    frame += (resize((low_w2r * s["low_ring"]).astype(F32), W, H) * 0.55)[..., None] * accent
    # flow on bright turbine blades
    low_b = s["low_b"]
    phase = (TWO_PI * (XL * 2.0 + YL * 2.0)).astype(F32)
    low_w2 = (0.5 + 0.5 * np.cos(phase - TWO_PI * 4 * tfrac)).astype(F32) ** 10
    up2 = resize((low_w2 * low_b).astype(F32), W, H)
    frame += (s["bright"] * up2 * 0.55)[..., None] * accent
    a = 0.5 + 0.5 * math.cos(TWO_PI * (3 * tfrac) + 0.3)
    frame += (s["glow"] * (0.07 + 0.16 * a))[..., None] * accent
    frame += (s["core"] * (0.05 + 0.10 * (0.5 + 0.5 * math.sin(TWO_PI * (5 * tfrac) + 0.9))))[..., None] * hot
    s["pulses"].render(frame, tfrac)
    s["parts"].render(frame, tfrac)


def prog_phantom(orig, accent):
    hot = mix(accent, np.ones(3, F32), 0.62)
    bright = bright_mask(orig, 0.09, 0.55, 0.12)
    low_b = np.asarray(Image.fromarray((bright * 255).astype(np.uint8)).resize((LW, LH), Image.Resampling.BILINEAR), dtype=F32) / 255.0
    # three veils of the violet highlight drift at different periods
    flows = [
        LowFlow(low_b, accent, gain=0.16, ax=11.0, ay=7.0, fx=1.0, fy=0.8, cycles=2, phase=0.0, power=1.0),
        LowFlow(low_b, hot, gain=0.10, ax=18.0, ay=4.0, fx=0.7, fy=1.2, cycles=3, phase=0.7, power=1.0),
        LowFlow(low_b, mix(accent, np.array([0.6, 0.4, 1.0], F32), .5), gain=0.07, ax=26.0, ay=10.0, fx=1.4, fy=0.6, cycles=4, phase=1.1, power=1.0),
    ]
    edge_phase = (TWO_PI * (0.95 * XL + 0.55 * YL)).astype(F32)
    parts = Particles(86, 631, (0.18, 0.32, 0.93, 0.92), (-0.035, -0.06, 0.035, 0.03),
                      wobble=(0.022, 0.012), wobble_cycles=2, sizes=("tiny", "small", "med"), colors=[accent, hot], gain=0.75, life_power=1.7)
    parts2 = Particles(34, 632, (0.36, 0.28, 0.86, 0.78), (-0.02, -0.10, 0.02, -0.03),
                       wobble=(0.016, 0.0), wobble_cycles=3, sizes=("tiny", "small"), colors=[hot], gain=0.68)
    return {"bright": bright, "low_b": low_b, "edge_phase": edge_phase, "flows": flows, "parts": parts, "parts2": parts2,
            "accent": accent, "hot": hot,
            "glow_l": ellipse_blob(0.34, 0.66, 0.26, 0.20, 2.0), "glow_r": ellipse_blob(0.72, 0.42, 0.28, 0.26, 2.0)}


def render_phantom(frame, tfrac, s):
    accent, hot = s["accent"], s["hot"]
    for f in s["flows"]:
        f.render(frame, tfrac)
    # crisp travelling light on the bright veil ridges (keeps the artwork's definition)
    low_w = (0.5 + 0.5 * np.cos(s["edge_phase"] - TWO_PI * 4 * tfrac + 0.5)).astype(F32) ** 9
    up = resize((low_w * s["low_b"]).astype(F32), W, H)
    frame += (up * 0.90)[..., None] * s["hot"]
    a = 0.5 + 0.5 * math.cos(TWO_PI * (2 * tfrac) + 0.2)
    frame += (s["glow_l"] * (0.05 + 0.12 * a))[..., None] * accent
    b = 0.5 + 0.5 * math.sin(TWO_PI * (3 * tfrac) - 0.4)
    frame += (s["glow_r"] * (0.05 + 0.11 * b))[..., None] * hot
    s["parts"].render(frame, tfrac)
    s["parts2"].render(frame, tfrac)


def prog_lite(orig, accent):
    # warm ink/contrail accent read on paper
    ink = mix(accent, np.array([0.42, 0.16, 0.04], F32), 0.55)
    warm = np.array([1.0, 0.82, 0.62], F32)
    line = dark_mask(orig, 0.88, 0.58, region=box_mask(0.28, 0.97, 0.20, 0.86, 0.06))
    low_b = np.asarray(Image.fromarray((line * 255).astype(np.uint8)).resize((LW, LH), Image.Resampling.BILINEAR), dtype=F32) / 255.0
    phase_line = (TWO_PI * (1.0 * XL - 0.45 * YL)).astype(F32)
    # ink motes drifting along the contrail; subtractive dark specks on paper
    parts = Particles(34, 742, (0.34, 0.36, 0.86, 0.72), (-0.05, -0.055, 0.045, -0.015),
                      wobble=(0.010, 0.008), wobble_cycles=2, sizes=("tiny", "small"), colors=[ink, mix(ink, warm, .35)],
                      gain=0.30, mode="sub", life_power=1.6)
    light = Particles(28, 743, (0.28, 0.22, 0.92, 0.80), (-0.02, -0.055, 0.02, -0.012),
                      wobble=(0.02, 0.0), wobble_cycles=2, sizes=("tiny", "small"), colors=[warm, mix(warm, ink, .2)],
                      gain=0.15, life_power=1.8)
    shadow = LowShadow(strength=0.024, phase_x=0.70, phase_y=0.50, cycles=2, phase=0.2,
                       region=box_mask(0.27, 1.0, 0.0, 0.82, 0.08))
    return {"line": line, "low_b": low_b, "phase_line": phase_line, "parts": parts, "light": light, "shadow": shadow,
            "ink": ink, "warm": warm}


def render_lite(frame, tfrac, s):
    # paper light drifts once across twice per loop (subtle shadow bands)
    s["shadow"].render(frame, tfrac)
    # a soft shimmer of warm light travels along the contrail
    low_w = (0.5 + 0.5 * np.cos(s["phase_line"] - TWO_PI * 4 * tfrac + 0.6)).astype(F32) ** 9
    up = resize((low_w * s["low_b"]).astype(F32), W, H)
    frame += (s["line"] * up * 0.34)[..., None] * s["ink"]
    # warm highlight glides along existing curly line (keeps paper mostly untouched)
    low_w2 = (0.5 + 0.5 * np.cos(s["phase_line"] * 1.15 - TWO_PI * 3 * tfrac + 1.7)).astype(F32) ** 14
    up2 = resize((low_w2 * s["low_b"]).astype(F32), W, H)
    frame += (up2 * 0.10)[..., None] * s["warm"]
    s["parts"].render(frame, tfrac)
    s["light"].render(frame, tfrac)


# ----------------------------------------------------------------------------------------------- registry
PROGRAMS = {
    "horizon": {
        "edition": "afterburn", "artwork": "horizon", "still": "backgrounds/1-horizon.jpg",
        "out": "backgrounds/9-horizon-live.mp4", "duration": 8, "accent": "#f59145",
        "build": prog_horizon, "render": render_horizon, "qp": 26,
        "layers": ["sun_bloom_pulse", "horizon_glow_pulse", "grid_flow_waves", "avenue_shimmer", "floating_embers"],
        "focal": ["sun around x=0.50 y=0.37", "perspective floor grid y>0.55"],
        "protected": ["upper-left and upper-right sky", "top 30% of frame"],
    },
    "nozzle": {
        "edition": "afterburn", "artwork": "nozzle", "still": "backgrounds/4-nozzle.jpg",
        "out": "backgrounds/7-nozzle-live.mp4", "duration": 8, "accent": "#f59145",
        "build": prog_nozzle, "render": render_nozzle, "qp": 29,
        "layers": ["tunnel_glow_breath", "radial_bright_flow", "expanding_shock_rings", "throat_pulse", "tunnel_sparks", "local_heat_warp"],
        "focal": ["nozzle throat around x=0.74 y=0.52"],
        "protected": ["left half negative space", "top edge"],
    },
    "ember": {
        "edition": "afterburn", "artwork": "ember", "still": "backgrounds/6-ember.jpg",
        "out": "backgrounds/8-ember-live.mp4", "duration": 8, "accent": "#f59145",
        "build": prog_ember, "render": render_ember, "qp": 32,
        "layers": ["rock_glow_pulse", "ember_core_breath", "crack_light_flow", "rising_embers", "local_heat_warp"],
        "focal": ["glowing rock around x=0.70 y=0.66"],
        "protected": ["left half black negative space", "top 35%"],
    },
    "cyber": {
        "edition": "cyber", "artwork": "phosphor-path", "still": "tools/edition-extras/cyber/files/backgrounds/1-horizon.jpg",
        "out": "tools/edition-extras/cyber/files/backgrounds/live-phosphor-path.mp4", "duration": 12, "accent": "#54f545",
        "build": prog_cyber, "render": render_cyber, "qp": 24, "crf": 59,
        "layers": ["path_pulse_wave", "scan_wave", "vanishing_glow", "foreground_trace_glow", "falling_data_motes", "foreground_motes", "local_path_warp"],
        "focal": ["green path from lower-left to vanishing point x=0.48 y=0.33"],
        "protected": ["left sky", "top band", "lower-left dark floor"],
    },
    "voltage": {
        "edition": "voltage", "artwork": "resonance", "still": "tools/edition-extras/voltage/files/backgrounds/1-horizon.jpg",
        "out": "tools/edition-extras/voltage/files/backgrounds/live-resonance.mp4", "duration": 12, "accent": "#45e6f5",
        "build": prog_voltage, "render": render_voltage, "qp": 25,
        "layers": ["thread_light_flow", "charge_glow", "reflection_glow", "electric_arcs", "thread_sparks"],
        "focal": ["glowing cyan threads x=0.28..0.94 y=0.12..0.85"],
        "protected": ["left margin", "top-left dark sky", "bottom corners"],
    },
    "overdrive": {
        "edition": "overdrive", "artwork": "midnight-ribbon", "still": "tools/edition-extras/overdrive/files/backgrounds/1-horizon.jpg",
        "out": "tools/edition-extras/overdrive/files/backgrounds/live-midnight-ribbon.mp4", "duration": 12, "accent": "#f545c9",
        "build": prog_overdrive, "render": render_overdrive, "qp": 23,
        "layers": ["ribbon_light_flow", "arch_glow", "floor_reflection_glow", "reflection_drift", "speed_streaks", "rising_motes"],
        "focal": ["magenta ribbon x=0.08..0.92 y=0.44..0.64"],
        "protected": ["left sky", "top band", "bottom edge"],
    },
    "redline": {
        "edition": "redline", "artwork": "crimson-turbine", "still": "tools/edition-extras/redline/files/backgrounds/1-horizon.jpg",
        "out": "tools/edition-extras/redline/files/backgrounds/live-crimson-turbine.mp4", "duration": 12, "accent": "#f30d21",
        "build": prog_redline, "render": render_redline, "qp": 28, "crf": 60,
        "layers": ["ring_afterglow_rotation", "blade_light_flow", "turbine_glow", "turbine_core_pulse", "ring_arcs", "turbine_sparks", "local_heat_warp"],
        "focal": ["turbine ring around x=0.63 y=0.55"],
        "protected": ["left 30% black negative space", "top corners"],
    },
    "phantom": {
        "edition": "phantom", "artwork": "spectral-veil", "still": "tools/edition-extras/phantom/files/backgrounds/1-horizon.jpg",
        "out": "tools/edition-extras/phantom/files/backgrounds/live-spectral-veil.mp4", "duration": 12, "accent": "#a14cf5",
        "build": prog_phantom, "render": render_phantom, "qp": 25, "crf": 59,
        "layers": ["veil_flow_slow", "veil_flow_mid", "veil_flow_far", "violet_glow_left", "violet_glow_right", "drifting_motes", "rising_motes"],
        "focal": ["violet veil band from x=0.18..0.93 y=0.28..0.92"],
        "protected": ["top-left corner", "top band", "left margin"],
    },
    "lite": {
        "edition": "lite", "artwork": "heat-shield", "still": "tools/edition-extras/lite/files/backgrounds/1-horizon.jpg",
        "out": "tools/edition-extras/lite/files/backgrounds/live-heat-shield.mp4", "duration": 12, "accent": "#c2410c",
        "build": prog_lite, "render": render_lite, "qp": 24,
        "layers": ["paper_shadow_drift", "contrail_ink_flow", "contrail_warm_glide", "ink_motes", "light_motes"],
        "focal": ["contrail line x=0.30..0.96 y=0.20..0.82"],
        "protected": ["upper-left paper field", "lower-left paper field", "paper margins"],
    },
}


# ----------------------------------------------------------------------------------------------- output paths / manifests
def edition_paths(name, spec):
    """Return [primary output, staged copy, root copy] paths for a program."""
    prim = ROOT / spec["out"]
    if spec["edition"] == "afterburn":
        return [prim]
    rel = Path(spec["out"]).relative_to(Path("tools/edition-extras") / spec["edition"] / "files")
    staged = ROOT / ".editions" / spec["edition"] / rel
    if (ROOT / "tools/edition-extras" / spec["edition"] / "colors.toml").exists():
        # light edition: source + staged only (not in the shared dark picker)
        return [prim, staged]
    root_copy = ROOT / "backgrounds" / f"{spec['edition']}-{spec['artwork']}-live.mp4"
    return [prim, staged, root_copy]


PROTECTED_BOXES = {
    "horizon": [[0.0, 0.0, 0.30, 0.30], [0.70, 0.0, 1.0, 0.30]],
    "nozzle": [[0.0, 0.0, 0.40, 1.0], [0.0, 0.0, 1.0, 0.10]],
    "ember": [[0.0, 0.0, 0.40, 1.0], [0.0, 0.0, 1.0, 0.30]],
    "cyber": [[0.0, 0.0, 0.12, 1.0], [0.0, 0.0, 1.0, 0.10]],
    "voltage": [[0.0, 0.0, 0.10, 1.0], [0.0, 0.0, 0.22, 0.15]],
    "overdrive": [[0.0, 0.0, 0.08, 0.35], [0.0, 0.0, 1.0, 0.08]],
    "redline": [[0.0, 0.0, 0.28, 1.0], [0.85, 0.0, 1.0, 0.25]],
    "phantom": [[0.0, 0.0, 0.14, 1.0], [0.0, 0.0, 1.0, 0.12]],
    "lite": [[0.0, 0.0, 0.26, 1.0], [0.0, 0.82, 1.0, 1.0]],
}


def manifest_data():
    loops = {}
    for name, spec in PROGRAMS.items():
        loops[name] = {
            "edition": spec["edition"], "artwork": spec["artwork"], "still": spec["still"],
            "output": spec["out"], "duration_s": spec["duration"], "fps": OUT_FPS,
            "width": OUT_W, "height": OUT_H, "codec": "AV1 Main 10-bit (libaom-av1, yuv420p10le)",
            "layers": spec["layers"], "focal": spec["focal"], "protected": spec["protected"],
            "protected_boxes": PROTECTED_BOXES.get(name, []),
            "accent": spec["accent"], "loop_type": "integer-periodic layered composite",
        }
    return {"schema": 1, "title": "Afterburn motion programs", "loops": loops}


def write_manifest():
    path = ROOT / "docs/wallpapers/motion_manifest.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest_data(), indent=2) + "\n")
    return path


# ----------------------------------------------------------------------------------------------- renderer
def render_loop(name, seed_frame=False):
    spec = PROGRAMS[name]
    still = ROOT / spec["still"]
    if not still.exists():
        raise SystemExit(f"motion_render: missing still {still}")
    orig = load_still(still)
    accent = hex_rgb(spec["accent"])
    state = spec["build"](orig, accent)
    durations = spec["duration"]
    frames = durations * OUT_FPS
    outs = edition_paths(name, spec)
    prim = outs[0]
    prim.parent.mkdir(parents=True, exist_ok=True)
    tmp = prim.with_suffix(".tmp.mp4")
    # FOSS stack: FFmpeg + libaom-av1 (royalty-free AV1 Main 10-bit). At CRF 63 this is ~100x smaller
    # than the 3.0 H.264 loops while staying 1440px wide; 10-bit protects dark gradients.
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(OUT_FPS), "-i", "-", "-an", "-map_metadata", "-1",
           "-vf", f"scale={OUT_W}:{OUT_H}:flags=lanczos",
           "-c:v", "libaom-av1", "-cpu-used", "6", "-crf", str(spec.get("crf", 63)), "-b:v", "0", "-row-mt", "1",
           "-pix_fmt", "yuv420p10le", "-movflags", "+faststart", str(tmp)]
    enc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
    t0 = time.time()
    for i in range(frames):
        # N-1 distinct phases; the last encoded frame is a copy of frame 0 so the decoded
        # loop boundary is exact (30 fps duplicate is imperceptible, loop seam is zero).
        tf = 0.0 if i == frames - 1 else i / (frames - 1)
        frame = orig.copy()
        spec["render"](frame, tf, state)
        np.clip(frame, 0.0, 1.0, out=frame)
        enc.stdin.write((frame * 255.0 + 0.5).astype(np.uint8).tobytes())
        if seed_frame and i == 0:
            Image.fromarray((frame * 255 + 0.5).astype(np.uint8)).save("/tmp/opencode/motion-frame0.jpg", quality=92)
    enc.stdin.close()
    rc = enc.wait()
    if rc != 0:
        raise SystemExit(f"motion_render: ffmpeg failed for {name} ({rc})")
    tmp.replace(prim)
    for other in outs[1:]:
        other.parent.mkdir(parents=True, exist_ok=True)
        other.write_bytes(prim.read_bytes())
    print(f"motion_render: {name} -> {prim.relative_to(ROOT)} ({prim.stat().st_size / 1e6:.2f} MB, {time.time() - t0:.1f}s)", flush=True)
    return prim


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("loops", nargs="*", help="loop names (default: all)")
    ap.add_argument("--manifest", action="store_true", help="only write docs/wallpapers/motion_manifest.json")
    args = ap.parse_args(argv)
    if args.manifest:
        p = write_manifest()
        print(f"wrote {p.relative_to(ROOT)} ({len(PROGRAMS)} loops)")
        return 0
    names = args.loops or list(PROGRAMS)
    for n in names:
        if n not in PROGRAMS:
            ap.error(f"unknown loop {n!r}; choose from {', '.join(PROGRAMS)}")
    write_manifest()
    for n in names:
        render_loop(n)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
