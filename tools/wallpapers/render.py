#!/usr/bin/env python3
"""Render curated edition stills and delegate motion loops to the layered v4 renderer.

  python3 tools/wallpapers/render.py all
  python3 tools/wallpapers/render.py cyber voltage ...

Stills are generated from tools/wallpapers/sources/<edition>.png (normal/cool/hot gamma copies).
Motion loops are produced by tools/wallpapers/motion_render.py: art-directed periodic layers
(glow, flowing light, particles, local warp) rather than a global displacement field.
"""
import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EDITIONS = ["cyber", "lite", "overdrive", "phantom", "redline", "voltage"]
SOURCES = {"cyber": "cyber", "overdrive": "overdrive", "phantom": "phantom", "redline": "redline", "voltage": "voltage"}


def run(*args):
    subprocess.run(args, check=True)


def render_stills(edition):
    source = ROOT / "tools/wallpapers/sources" / (SOURCES[edition] + ".png")
    target = ROOT / "tools/edition-extras" / edition / "files"
    backgrounds = target / "backgrounds"
    backgrounds.mkdir(parents=True, exist_ok=True)
    fit = ("scale=3440:1440:force_original_aspect_ratio=increase:flags=lanczos,crop=3440:1440,"
           "setsar=1,eq=gamma={gamma}")
    # Lite keeps its hand-painted paper still; only dark editions are gamma-varied from the source.
    for level, gamma in [("normal", 1), ("cool", 0.86), ("hot", 1.12)]:
        if edition == "lite":
            break
        folder = backgrounds if level == "normal" else target / "heat-wallpapers" / level
        folder.mkdir(parents=True, exist_ok=True)
        run("ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(source),
            "-vf", fit.format(gamma=gamma), "-frames:v", "1", "-q:v", "2", "-map_metadata", "-1",
            str(folder / "1-horizon.jpg"))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("edition", nargs="?", default="all", help="edition name or all")
    args = ap.parse_args(argv)
    names = EDITIONS if args.edition == "all" else [args.edition]
    if any(n not in EDITIONS for n in names):
        ap.error(f"choose from {', '.join(EDITIONS)} or all")
    for n in names:
        if n in SOURCES:
            render_stills(n)
        subprocess.run([sys.executable, str(ROOT / "tools/wallpapers/motion_render.py"), n], check=True)


if __name__ == "__main__":
    main()
