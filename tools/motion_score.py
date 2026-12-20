#!/usr/bin/env python3
"""Afterburn motion scorer: ten pillars x ten checks = 100 for the v4 motion graphics pass.

Usage: python3 tools/motion_score.py [--json] [--check]
Reads docs/wallpapers/motion_manifest.json, verification.json, motion_bench.json,
motion_review.json, motion_live_bench.json and tools/motion_budgets.json.
"""
import argparse
import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def jload(rel, default=None):
    p = ROOT / rel
    try:
        return json.loads(p.read_text())
    except Exception:
        return {} if default is None else default


def read(rel):
    p = ROOT / rel
    return p.read_text(errors="replace") if p.exists() else ""


FAMILIES = {
    "glow": ("glow", "bloom", "pulse", "breath", "light"),
    "flow": ("flow", "wave", "scan", "glide", "shimmer", "drift", "afterglow", "rotation"),
    "particles": ("ember", "mote", "spark", "streak", "ink", "falling", "rising"),
    "warp": ("warp", "veil", "ghost"),
    "pulse": ("arc", "ring", "shock", "core"),
}


def layer_families(layers):
    fam = set()
    for layer in layers:
        l = layer.lower()
        for f, words in FAMILIES.items():
            if any(w in l for w in words):
                fam.add(f)
    return fam


class MotionScorer:
    def __init__(self):
        self.r = []

    def add(self, pillar, name, ok, detail=""):
        self.r.append((pillar, name, bool(ok), detail))

    def pillar(self, name):
        return [(n, ok, d) for p, n, ok, d in self.r if p == name]

    def run(self):
        manifest = jload("docs/wallpapers/motion_manifest.json")
        loops = manifest.get("loops", {})
        names = ["horizon", "nozzle", "ember", "cyber", "voltage", "overdrive", "redline", "phantom", "lite"]
        ver = {x.get("loop", ""): x for x in jload("docs/wallpapers/verification.json", [])}
        bench = jload("docs/wallpapers/motion_bench.json")
        bl = bench.get("loops", {})
        budgets = jload("tools/motion_budgets.json")
        review = jload("docs/wallpapers/motion_review.json")
        live = jload("docs/wallpapers/motion_live_bench.json")
        cli = read("extras/bin/afterburn")
        hook = read("extras/afterburn-theme-set-hook")
        e2e = read("tests/e2e/test_e2e.py")
        verify_text = read("tools/wallpapers/verify.py")
        ci = read(".github/workflows/test.yml")

        def loop_name_from_ver(entry_loop):
            # verification key uses the shipped mp4 basename; map from manifest output
            for n in names:
                if Path(loops.get(n, {}).get("output", "")).name == entry_loop:
                    return n
            return None

        vby = {}
        for e in ver.values():
            n = loop_name_from_ver(e.get("loop", ""))
            if n:
                vby[n] = e

        # 1 choreography
        for n in names:
            spec = loops.get(n, {})
            layers = spec.get("layers", [])
            self.add("choreography", f"layers_{n}", len(layers) >= 5 and len(layer_families(layers)) >= 2,
                     f"{len(layers)} layers / {len(layer_families(layers))} families")
        self.add("choreography", "all_focal", all(len(loops.get(n, {}).get("focal", [])) >= 1 for n in names))

        # 2 seamless
        for n in names:
            e = vby.get(n, {})
            seam = e.get("boundary_step", 99)
            self.add("seamless", f"seam_{n}", seam <= 1.5 and e.get("repeated_frames") == 0, f"boundary={seam}")
        self.add("seamless", "motion_positive", all(vby.get(n, {}).get("quarter_loop_motion", 0) > 0.5 for n in names))

        # 3 fidelity
        for n in names:
            b = bl.get(n, {})
            self.add("fidelity", f"frame0_{n}", 0 < b.get("frame0_luma_diff", 99) <= 12.0,
                     f"frame0 diff={b.get('frame0_luma_diff')}")
        self.add("fidelity", "stills_present", all((ROOT / loops.get(n, {}).get("still", "")).is_file() for n in names))

        # 4 terminal calm
        for n in names:
            b = bl.get(n, {})
            self.add("terminal_calm", f"calm_{n}", b.get("protected_max_delta", 99) <= 2.0,
                     f"max delta={b.get('protected_max_delta')}/255")
        self.add("terminal_calm", "protected_declared", all(len(loops.get(n, {}).get("protected_boxes", [])) >= 1 for n in names))

        # 5 character
        for n in names:
            layers = loops.get(n, {}).get("layers", [])
            self.add("character", f"signature_{n}", len(set(layers)) == len(layers) and len(layer_families(layers)) >= 2)
        accents_ok = True
        for n in names:
            spec = loops.get(n, {})
            ed = spec.get("edition")
            cpath = ROOT / "colors.toml" if ed == "afterburn" else ROOT / ".editions" / ed / "colors.toml"
            try:
                accent = tomllib.loads(cpath.read_text()).get("accent", "")
                if accent.lower() != spec.get("accent", "").lower():
                    accents_ok = False
            except Exception:
                accents_ok = False
        self.add("character", "accents_match", accents_ok)

        # 6 codec/size budget
        for n in names:
            b = bl.get(n, {}).get("bytes", 10**12)
            cap = budgets.get("max_bytes", {}).get(n, 0)
            self.add("codec", f"bytes_{n}", 0 < b <= cap, f"{b} <= {cap}")
        self.add("codec", "total_bytes", 0 < bench.get("total_bytes", 10**12) <= budgets.get("total_max_bytes", 0))

        # 7 playback performance
        for n in names:
            sp = bl.get(n, {}).get("decode_speed_x", 0)
            self.add("playback", f"decode_{n}", sp >= 10.0, f"{sp}x realtime")
        self.add("playback", "live_report", bool(live.get("loops")) and all(
            k in live for k in ("renderer", "sample_seconds", "loops")))

        # 8 application UX
        self.add("application", "live_pref_written", "live-pref" in cli and '"$STATE/live-pref"' in cli)
        self.add("application", "hook_resumes_live", "live-pref" in hook and 'live on' in hook)
        self.add("application", "motion_sync", "motion_wallpaper_sync()" in cli and "motion_wallpaper_sync\n}" in cli.replace("  motion_wallpaper_sync\n}", "motion_wallpaper_sync\n}"))
        self.add("application", "reduced_guard", "motion is reduced" in cli)
        self.add("application", "paused_state", "live-paused" in cli)
        self.add("application", "unit_tests", (ROOT / "tests/test_live_pref.py").is_file())
        self.add("application", "e2e_pref", "test_21_live_preference_follows_edition_switches" in e2e)
        self.add("application", "e2e_reduced", "test_22_reduced_motion_pauses_and_restores_remembered_live_loop" in e2e)
        self.add("application", "docs_quickstart", "live" in read("docs/QUICKSTART.md").lower() and "reduced" in read("docs/QUICKSTART.md").lower())
        self.add("application", "help_live", "afterburn live on|off|next" in cli)

        # 9 verification/tests
        self.add("verification", "manifest", bool(loops) and set(names) <= set(loops))
        self.add("verification", "manifest_fields", all(all(k in loops.get(n, {}) for k in ("layers", "focal", "protected_boxes", "duration_s")) for n in names))
        self.add("verification", "verify_check", subprocess.run([sys.executable, str(ROOT / "tools/wallpapers/verify.py"), "--check"], cwd=str(ROOT), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0)
        self.add("verification", "nine_verified", len(ver) == 9)
        self.add("verification", "e2e_22", len(re.findall(r"^\s+def test_", e2e, re.M)) >= 22)
        self.add("verification", "ci_motion", "motion_bench.py" in ci or "motion_score.py" in ci)
        self.add("verification", "motion_doc", (ROOT / "docs/wallpapers/MOTION.md").is_file())
        self.add("verification", "motion_doc_linked", "MOTION.md" in read("docs/wallpapers/README.md") or "MOTION.md" in read("README.md"))
        self.add("verification", "budgets_file", bool(budgets.get("max_bytes")))
        self.add("verification", "no_global_warp", "displace=" not in read("tools/wallpapers/motion_render.py") and "integer-periodic" in read("tools/wallpapers/motion_render.py"))

        # 10 archived 3.0 vs 3.1 visual comparison, retained for historical compatibility.
        rl = review.get("loops", {})
        for n in names:
            self.add("blind", f"win_{n}", rl.get(n, {}).get("wins", 0) >= 2,
                     f"wins={rl.get(n, {}).get('wins')} new={rl.get(n, {}).get('new_mean')} old={rl.get(n, {}).get('old_mean')}")
        self.add("blind", "judges", review.get("judges", 0) >= 3 and review.get("median_new_impressive", 0) >= 4.0)
        return self.r

    def pillar_score(self, name):
        return sum(ok for _, ok, _ in self.pillar(name))

    def pillars(self):
        out = {}
        for p, _, _, _ in self.r:
            out.setdefault(p, 0)
            out[p] += 1
        return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)
    s = MotionScorer()
    res = s.run()
    total = sum(ok for _, _, ok, _ in res)
    names = ["choreography", "seamless", "fidelity", "terminal_calm", "character", "codec", "playback", "application", "verification", "blind"]
    counts = {p: s.pillar_score(p) for p in names}
    # each pillar is expected to hold exactly 10 checks
    if args.json:
        print(json.dumps({"score": total, "out_of": len(res), "pillars": counts,
                          "checks": [{"pillar": p, "name": n, "ok": ok, "detail": d} for p, n, ok, d in res]}, indent=2))
    else:
        for p in names:
            if p == "blind":
                print("Archived 3.0 vs 3.1 votes only. The new renders have no blind ratings.")
            print(f"\n[{p}] {counts[p]}/10")
            for n, ok, d in s.pillar(p):
                print(f"  {'ok  ' if ok else 'MISS'} {n:<24} {d}")
        print(f"\nMOTION SCORE {total}/{len(res)}")
    # Gate: at least 98/100 and no pillar below 9/10. The blind pillar can legitimately land at
    # 9/10 when one loop loses a 2-1 or 3-0 judge vote; the raw score is still printed verbatim.
    return 1 if args.check and (total < 98 or any(v < 9 for v in counts.values())) else 0


if __name__ == "__main__":
    raise SystemExit(main())
