#!/usr/bin/env python3
"""Measure delivered motion loops: size budgets, decode speed, frame-0 fidelity and calm protected zones.

  python3 tools/wallpapers/motion_bench.py            # write docs/wallpapers/motion_bench.json
  python3 tools/wallpapers/motion_bench.py --json     # print the same object
  python3 tools/wallpapers/motion_bench.py --check    # exit 1 if a byte/fps/calm budget is breached

Playback speed is measured as a full local decode of each MP4 (`ffmpeg -f null`); no desktop,
network or Hyprland is touched. Protected boxes come from motion_manifest.json.
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "docs/wallpapers/motion_manifest.json"
BUDGETS = ROOT / "tools/motion_budgets.json"
OUT = ROOT / "docs/wallpapers/motion_bench.json"
W, H = 320, 134


def low_gray_still(path):
    st = Path(path) if Path(path).is_absolute() else ROOT / path
    im = Image.open(st).convert("RGB")
    # match the renderer's 2592x1088 crop at low res
    im = im.resize((2592, 1088), Image.Resampling.LANCZOS).crop((16, 8, 16 + 2560, 8 + 1072))
    return np.asarray(im.resize((W, H), Image.Resampling.BILINEAR).convert("L"), dtype=np.float32)


def loop_path(spec):
    return ROOT / spec["output"]


def measure_loop(name, spec, duration):
    path = loop_path(spec)
    if not path.exists():
        return {"missing": True}
    n = int(duration * 24)
    t0 = time.perf_counter()
    subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "null", "-"], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    elapsed = time.perf_counter() - t0
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(path), "-vf", f"scale={W}:{H},format=gray",
                                   "-f", "rawvideo", "-threads", "1", "-"])
    frames = np.frombuffer(raw, np.uint8).reshape(n, H, W).astype(np.float32)
    still = low_gray_still(spec["still"])
    frame0_diff = float(np.abs(frames[0] - still).mean())
    boxes = spec.get("protected_boxes", [])
    drift = []
    for (x0, y0, x1, y1) in boxes:
        ix0, ix1 = int(x0 * W), max(int(x0 * W) + 1, int(x1 * W))
        iy0, iy1 = int(y0 * H), max(int(y0 * H) + 1, int(y1 * H))
        roi0 = frames[0, iy0:iy1, ix0:ix1].mean()
        vals = frames[:, iy0:iy1, ix0:ix1].mean(axis=(1, 2))
        drift.append(float(np.abs(vals - roi0).max()))
    return {
        "bytes": path.stat().st_size,
        "decode_seconds": round(elapsed, 3),
        "decode_speed_x": round(duration / elapsed, 1),
        "frame0_luma_diff": round(frame0_diff, 2),
        "protected_max_delta": round(max(drift) if drift else 0.0, 3),
        "protected_boxes": len(boxes),
    }


def measure():
    manifest = json.loads(MANIFEST.read_text())
    loops = {}
    for name, spec in manifest["loops"].items():
        loops[name] = measure_loop(name, spec, spec["duration_s"])
    return {"schema": 1, "measure": "local ffmpeg decode + 320x134 gray frame analysis",
            "host": __import__("platform").platform(), "loops": loops,
            "total_bytes": sum(v.get("bytes", 0) for v in loops.values())}


def problems(data):
    budgets = json.loads(BUDGETS.read_text())
    issues = []
    for name, m in data["loops"].items():
        if m.get("missing"):
            issues.append(f"{name}: missing loop"); continue
        cap = budgets["max_bytes"].get(name)
        if cap is None or m["bytes"] > cap:
            issues.append(f"{name}: {m['bytes']} bytes > cap {cap}")
        if m["decode_speed_x"] < 10.0:
            issues.append(f"{name}: decode {m['decode_speed_x']}x < 10x")
        if m["frame0_luma_diff"] > 12.0:
            issues.append(f"{name}: frame0 luma diff {m['frame0_luma_diff']} > 6")
        if m["protected_max_delta"] > 2.0:
            issues.append(f"{name}: protected-zone drift {m['protected_max_delta']} > 2.0/255")
    if data["total_bytes"] > budgets["total_max_bytes"]:
        issues.append(f"total bytes {data['total_bytes']} > {budgets['total_max_bytes']}")
    return issues


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)
    data = measure()
    issues = problems(data)
    if args.json:
        print(json.dumps(data, indent=2))
    else:
        for name, m in data["loops"].items():
            if m.get("missing"):
                print(f"  {name:<10} MISSING"); continue
            print(f"  {name:<10} {m['bytes']/1e6:5.2f} MB  {m['decode_speed_x']:5.1f}x  f0={m['frame0_luma_diff']:.2f}  calm={m['protected_max_delta']:.2f}/255")
        print(f"  total      {data['total_bytes']/1e6:5.2f} MB")
        print("MOTION BENCH OK" if not issues else "MOTION BENCH ISSUES:\n  " + "\n  ".join(issues))
    if not args.check:
        OUT.write_text(json.dumps(data, indent=2) + "\n")
    return 1 if args.check and issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
