#!/usr/bin/env python3
"""Render the nine locked-camera Afterburn loops from their companion JPEGs.

python3 tools/wallpapers/motion_render.py [LOOP ...]  # defaults to all
python3 tools/wallpapers/motion_render.py --manifest
"""
import argparse
import json
import math
import subprocess
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parents[2]
OUT_W, OUT_H, OUT_FPS = 1440, 604, 24
W, H = OUT_W // 2, OUT_H // 2
Y, X = np.mgrid[:H, :W].astype("f")
X /= W - 1
Y /= H - 1


def ramp(start, end, x):
    u = np.clip((x - start) / (end - start), 0, 1)
    return u * u * (3 - 2 * u)


def spot(x, y, rx, ry):
    return np.exp(-((X - x) / rx) ** 2 - ((Y - y) / ry) ** 2)


def blur(mask, radius):
    im = Image.fromarray((mask * 255).astype("uint8"))
    return np.asarray(im.filter(ImageFilter.GaussianBlur(radius)), dtype="f") / 255


def lighting(name, still):
    # Keep highlights registered to the artwork. Each tuple carries a light mask,
    # position in turns, integer traversals per loop and falloff exponent.
    im = np.asarray(still.resize((W, H), Image.Resampling.LANCZOS), dtype="f") / 255
    r, g, b = im.transpose(2, 0, 1)
    if name == "lite":
        signal = ramp(.86, .49, b) * ramp(.28, .45, X)
    elif name == "redline":
        signal = ramp(.04, .8, r - g)
    elif name == "cyber":
        signal = ramp(.03, .58, g - b)
    else:
        signal = ramp(.06, .69, im.max(2))
    edge = blur(signal, 2)
    halo = blur(signal, 12)
    if name == "voltage":
        # A charge runs up the strands. Its mirror lags behind on the water.
        path = .93 * X - .58 * Y
        mirror = ramp(.77, .83, Y)
        return [
            (.42 * edge * (1 - mirror), path * 1.45, 2, 14),
            (.43 * halo, path * 1.45 + .08, 2, 6),
            (.21 * halo, X + Y * .52, -1, 5),
            (.45 * edge * mirror, 1.45 * X + .9, 2, 8),
            (.12 * spot(.66, .45, .17, .20), .49, 2, 3),
        ]
    if name == "horizon":
        # The original sun sits on y=.58. Faster spacing toward the foreground
        # makes the reflected wave accelerate with the perspective of the grid.
        grid = ramp(.62, .68, Y) * ramp(.05, .17, r) * ramp(.50, .18, abs(X - .5))
        depth = np.sqrt(np.maximum(Y - .58, 0))
        return [
            (.15 * spot(.5, .50, .14, .21), .0, 1, 2),
            (.19 * spot(.5, .58, .32, .035), 1.9 * abs(X - .5), 2, 6),
            (.24 * spot(.5, .56, .12, .08) * edge, Y * 3, 2, 4),
            (.50 * grid, 2.7 * depth, 2, 9),
            (.13 * blur(grid, 5), 2.7 * depth + .08, 2, 4),
        ]
    if name == "cyber":
        # Follow the actual road into the vanishing point, including vertical jogs.
        path = .85 * X - .49 * Y
        return [
            (.61 * edge, path * 1.36, 2, 20),
            (.75 * halo, path * 1.36 + .075, 2, 8),
            (.22 * edge, path * 1.36 + .22, 2, 16),
            (.14 * spot(.83, .38, .08, .06), .73, 2, 4),
            (.09 * spot(.53, .72, .12, .21), .20, 2, 3),
        ]
    if name == "overdrive":
        lane = X - .46 * Y
        floor = ramp(.63, .82, Y)
        return [
            (.61 * edge, lane * 1.24, 2, 18),
            (.67 * halo, lane * 1.24 + .07, 2, 7),
            (.25 * edge, lane * 1.24 + .22, 2, 18),
            (.39 * halo * floor, X * 1.6 + Y * .24, 2, 5),
            (.16 * spot(.81, .62, .094, .10), .69, 2, 3),
        ]
    if name == "redline":
        # Project onto the tilted ring. Only the reflections rotate.
        dx, dy = (X - .71) * 2.38, Y - .57
        angle = np.arctan2(dy + .55 * dx, dx) / math.tau
        return [
            (.65 * edge, angle, 2, 14),
            (.52 * halo, angle + .07, 2, 4),
            (.27 * edge, angle + .50, 2, 10),
            (.19 * halo, angle + .56, 2, 5),
            (.12 * spot(.57, .91, .12, .10), .39, 2, 4),
        ]
    if name == "nozzle":
        radius = np.hypot(2.38 * (X - .82), Y - .73)
        return [
            (.32 * edge, radius * 1.75, 2, 10),
            (.42 * halo, radius * 1.75 + .075, 2, 5),
            (.16 * spot(.82, .73, .075, .17), .01, 2, 4),
            (.12 * spot(.61, .79, .11, .20), .65, 2, 4),
            (.14 * edge, radius * 1.75 + .34, 2, 8),
        ]
    if name == "ember":
        path = 1.16 * X - .64 * Y
        return [
            (.45 * edge, path * 2, 2, 8),
            (.52 * halo, path * 2 + .08, 2, 4),
            (.32 * edge, X + 1.8 * Y, -2, 7),
            (.17 * spot(.74, .75, .14, .18), .05, 2, 3),
            (.12 * spot(.84, .64, .09, .19), .29, 2, 4),
        ]
    if name == "phantom":
        fold = 1.65 * X - .6 * Y + .09 * np.sin(12 * X + 4 * Y)
        return [
            (.24 * edge, fold, 2, 9),
            (.29 * halo, fold + .09, 2, 5),
            (.18 * halo, 1.2 * X + Y, -1, 6),
            (.10 * spot(.58, .59, .13, .17), .55, 1, 2),
            (.11 * spot(.78, .37, .12, .22), .08, 1, 3),
        ]
    if name == "lite":
        trail = X - .45 * Y
        return [
            (.38 * edge, trail, 1, 10),
            (.44 * halo, trail + .09, 1, 6),
            (.14 * edge, trail + .32, 1, 9),
            (.07 * spot(.65, .64, .17, .11), .43, 1, 3),
            (.06 * spot(.84, .39, .09, .14), .73, 1, 3),
        ]
    raise ValueError(name)


def render_frames(name, spec):
    still = Image.open(ROOT / spec["still"]).convert("RGB")
    # Match the still's framing exactly, including when switching to reduced motion.
    base = np.asarray(still.resize((OUT_W, OUT_H), Image.Resampling.LANCZOS), dtype="f")
    light = np.array(list(bytes.fromhex(spec["accent"][1:])), dtype="f") / 255
    tint = .7 * light + .3
    if name == "lite":
        tint = light - 1
    layers = lighting(name, still)
    tint *= spec["gain"]
    # Feather away from the protected margins. Keep the broad washes local.
    field = {
        "voltage": spot(.62, .57, .34, .53),
        "cyber": ramp(.1, .32, X),
        "overdrive": spot(.59, .68, .46, .19),
        "ember": spot(.76, .75, .24, .32),
        "nozzle": spot(.79, .72, .21, .32),
        "phantom": spot(.66, .59, .35, .35),
    }.get(name, 1)
    frames = spec["duration"] * OUT_FPS
    for i in range(frames):
        # Half-open interval: the restart advances exactly one more sample.
        t = i / frames
        gain = np.zeros((H, W), dtype="f")
        for mask, position, cycles, power in layers:
            wave = .5 + .5 * np.cos(math.tau * (position - cycles * t))
            gain += mask * wave ** power
        glow = np.asarray(Image.fromarray(gain * field).resize((OUT_W, OUT_H), Image.Resampling.BILINEAR))
        frame = base + glow[..., None] * (255 * tint)
        yield np.clip(frame + .5, 0, 255).astype("uint8").tobytes()


PROGRAMS = {
    "horizon": {
        "edition": "afterburn", "artwork": "horizon", "still": "backgrounds/1-horizon.jpg",
        "out": "backgrounds/9-horizon-live.mp4", "duration": 8, "accent": "#f59145",
        "crf": 62, "gain": 0.80,
        "layers": ["sun_bloom", "horizon_glide", "band_light", "grid_flow", "grid_afterglow"],
        "focal": ["sun around x=0.50 y=0.46", "perspective floor grid y>0.55"],
        "protected": ["upper-left and upper-right sky", "top 30% of frame"],
    },
    "nozzle": {
        "edition": "afterburn", "artwork": "nozzle", "still": "backgrounds/4-nozzle.jpg",
        "out": "backgrounds/7-nozzle-live.mp4", "duration": 8, "accent": "#f59145",
        "crf": 63, "gain": 0.83,
        "layers": ["radial_flow", "shell_afterglow", "throat_pulse", "lip_glow", "echo_ring"],
        "focal": ["nozzle throat around x=0.82 y=0.73"],
        "protected": ["left half negative space", "top edge"],
    },
    "ember": {
        "edition": "afterburn", "artwork": "ember", "still": "backgrounds/6-ember.jpg",
        "out": "backgrounds/8-ember-live.mp4", "duration": 8, "accent": "#f59145",
        "crf": 62, "gain": 0.73,
        "layers": ["crack_flow", "crack_afterglow", "cross_flow", "coal_pulse", "tip_glow"],
        "focal": ["glowing rock around x=0.70 y=0.66"],
        "protected": ["left half black negative space", "top 35%"],
    },
    "cyber": {
        "edition": "cyber", "artwork": "phosphor-path", "still": "tools/edition-extras/cyber/files/backgrounds/1-horizon.jpg",
        "out": "tools/edition-extras/cyber/files/backgrounds/live-phosphor-path.mp4", "duration": 12, "accent": "#54f545",
        "crf": 54, "gain": 0.42,
        "layers": ["trace_flow", "trace_afterglow", "echo_glide", "vanishing_glow", "floor_light"],
        "focal": ["green path from lower-left to vanishing point x=0.83 y=0.38"],
        "protected": ["left sky", "top band", "lower-left dark floor"],
    },
    "voltage": {
        "edition": "voltage", "artwork": "resonance", "still": "tools/edition-extras/voltage/files/backgrounds/1-horizon.jpg",
        "out": "tools/edition-extras/voltage/files/backgrounds/live-resonance.mp4", "duration": 12, "accent": "#45e6f5",
        "crf": 62, "gain": 0.56,
        "layers": ["thread_flow", "blue_afterglow", "counter_glide", "mirror_flow", "crossing_glow"],
        "focal": ["glowing cyan threads x=0.28..0.94 y=0.12..0.85"],
        "protected": ["left margin", "top-left dark sky", "bottom corners"],
    },
    "overdrive": {
        "edition": "overdrive", "artwork": "midnight-ribbon", "still": "tools/edition-extras/overdrive/files/backgrounds/1-horizon.jpg",
        "out": "tools/edition-extras/overdrive/files/backgrounds/live-midnight-ribbon.mp4", "duration": 12, "accent": "#f545c9",
        "crf": 63, "gain": 0.34,
        "layers": ["lane_flow", "lane_afterglow", "tail_streak", "reflection_glide", "bend_glow"],
        "focal": ["magenta ribbon x=0.08..0.92 y=0.44..0.64"],
        "protected": ["left sky", "top band", "bottom edge"],
    },
    "redline": {
        "edition": "redline", "artwork": "crimson-turbine", "still": "tools/edition-extras/redline/files/backgrounds/1-horizon.jpg",
        "out": "tools/edition-extras/redline/files/backgrounds/live-crimson-turbine.mp4", "duration": 12, "accent": "#f30d21",
        "crf": 54, "gain": 1,
        "layers": ["rim_rotation", "rim_afterglow", "opposite_arc", "blade_glow", "floor_pulse"],
        "focal": ["turbine ring around x=0.71 y=0.57"],
        "protected": ["left 30% black negative space", "top corners"],
    },
    "phantom": {
        "edition": "phantom", "artwork": "spectral-veil", "still": "tools/edition-extras/phantom/files/backgrounds/1-horizon.jpg",
        "out": "tools/edition-extras/phantom/files/backgrounds/live-spectral-veil.mp4", "duration": 12, "accent": "#a14cf5",
        "crf": 55, "gain": 1,
        "layers": ["veil_flow", "veil_afterglow", "counter_flow", "fold_glow", "crest_glow"],
        "focal": ["violet veil band from x=0.18..0.93 y=0.28..0.92"],
        "protected": ["top-left corner", "top band", "left margin"],
    },
    "lite": {
        "edition": "lite", "artwork": "heat-shield", "still": "tools/edition-extras/lite/files/backgrounds/1-horizon.jpg",
        "out": "tools/edition-extras/lite/files/backgrounds/live-heat-shield.mp4", "duration": 12, "accent": "#c2410c",
        "crf": 63, "gain": 0.98,
        "layers": ["ink_flow", "ink_afterglow", "trailing_ink", "paper_shadow", "wing_glide"],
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
def render_loop(name):
    spec = PROGRAMS[name]
    outs = edition_paths(name, spec)
    prim = outs[0]
    prim.parent.mkdir(parents=True, exist_ok=True)
    tmp = prim.with_name("." + prim.stem + ".tmp.mp4")
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{OUT_W}x{OUT_H}", "-r", str(OUT_FPS), "-i", "-", "-an", "-map_metadata", "-1",
           "-c:v", "libaom-av1", "-cpu-used", "4", "-crf", str(spec["crf"]), "-b:v", "0", "-g", "999",
           "-threads", "4", "-row-mt", "1", "-pix_fmt", "yuv420p10le", "-movflags", "+faststart", str(tmp)]
    t0 = time.time()
    try:
        with subprocess.Popen(cmd, stdin=subprocess.PIPE) as enc:
            for frame in render_frames(name, spec):
                enc.stdin.write(frame)
        if enc.returncode:
            raise subprocess.CalledProcessError(enc.returncode, cmd)
        tmp.replace(prim)
    finally:
        tmp.unlink(missing_ok=True)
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
