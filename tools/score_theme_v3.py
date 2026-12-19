#!/usr/bin/env python3
"""Afterburn 3.0 objective scorer: ten pillars, ten checks each, 100 points.

Usage:
  python3 tools/score_theme_v3.py [ROOT] [--json] [--gates]

The 100 checks are frozen before the v3 keep/revert loop. `--gates` additionally runs the
hard gates (unit tests, E2E suite, documentation, wallpaper verification). Workers may not
edit this file or its fixtures during the loop; the loop ledger records its checksum.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

EDITION_FX = {"cyber": "cyber", "lite": "embers", "overdrive": "neon",
              "phantom": "hologram", "redline": "katana", "voltage": "lightning"}
PILLARS = [
    ("visual", "Visual presentation"),
    ("editions", "Edition showcase"),
    ("quickstart", "First-run path"),
    ("motion", "Reduced motion"),
    ("identity", "Edition identity"),
    ("e2e", "End-to-end proof"),
    ("performance", "Performance budgets"),
    ("cli", "CLI polish"),
    ("wallpapers", "Wallpaper gallery"),
    ("release", "3.0 release"),
]


def run(argv, cwd, timeout=240):
    try:
        return subprocess.run(argv, cwd=str(cwd), capture_output=True, text=True, timeout=timeout)
    except Exception as exc:  # timeout or missing tool
        class R:
            returncode = 124
            stdout = stderr = str(exc)
        return R()


class Scorer:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.results = []          # (pillar, name, ok, detail)
        self.notes = []

    def read(self, rel):
        p = self.root / rel
        return p.read_text(errors="replace") if p.exists() else ""

    def exists(self, rel):
        return (self.root / rel).exists()

    def add(self, pillar, name, ok, detail=""):
        self.results.append((pillar, name, bool(ok), detail))

    def tool(self, rel, *args):
        p = self.root / rel
        if not p.exists():
            return 127, ""
        return run([sys.executable, str(p), *args], self.root, timeout=60).returncode, ""

    def pillar(self, name):
        return [(n, ok, d) for p, n, ok, d in self.results if p == name]

    # ------------------------------------------------------------------ 1 visual
    def check_visual(self):
        from PIL import Image
        p = "visual"
        editions = ["afterburn", *EDITION_FX]
        self.add(p, "previews-complete", all(self.exists(f"previews/{e}.png") for e in editions),
                 f"{sum(self.exists(f'previews/{e}.png') for e in editions)}/7")
        dims_ok = True
        detail = ""
        for e in editions:
            f = self.root / f"previews/{e}.png"
            if not f.exists():
                dims_ok = False
                detail = f"missing {e}"
                continue
            try:
                w, h = Image.open(f).size
                if w < 1200 or h < 675:
                    dims_ok, detail = False, f"{e}: {w}x{h}"
            except Exception as exc:
                dims_ok, detail = False, str(exc)
        self.add(p, "preview-size", dims_ok, detail or "all >= 1200x675")
        self.add(p, "preview-tool", self.exists("tools/make-previews.py"))
        rc, _ = self.tool("tools/make-previews.py", "--check")
        self.add(p, "preview-tool-check", rc == 0, f"--check rc={rc}")
        try:
            manifest = json.loads(self.read("previews/previews.json") or "{}")
        except Exception:
            manifest = {}
        items = manifest.get("previews", []) if isinstance(manifest, dict) else []
        self.add(p, "preview-manifest", len(items) == 7 and all(i.get("source") for i in items))
        accents_ok = len(items) == 7
        for e in EDITION_FX:
            item = next((i for i in items if i.get("name") == e), {})
            accent = tomllib.loads(self.read(f".editions/{e}/colors.toml") or "accent = ''").get("accent", "")
            if item.get("accent", "").lower() != accent.lower():
                accents_ok = False
        self.add(p, "preview-accents-match", accents_ok)
        readme = self.read("README.md")
        self.add(p, "readme-gallery", "previews/afterburn.png" in readme and
                 sum(f"previews/{e}.png" in readme for e in EDITION_FX) >= 3)
        self.add(p, "previews-readme", "make-previews.py" in self.read("previews/README.md") and
                 "generated" in self.read("previews/README.md").lower())
        # Root preview.png is the native theme-selector thumbnail (1200px wallpaper render), not the
        # showcase card; keep it intact so selector-previews.py still matches the default wallpaper.
        selector_ok = False
        if self.exists("preview.png") and self.exists("previews/afterburn.png"):
            try:
                with Image.open(self.root / "preview.png") as im:
                    selector_ok = im.size[0] == 1200
            except Exception:
                selector_ok = False
        self.add(p, "selector-preview-intact", selector_ok)
        docs = self.read("tools/check-docs.py")
        self.add(p, "previews-doc-checked", "previews" in docs and rc == 0)

    # ------------------------------------------------------------------ 2 editions
    def check_editions(self):
        p = "editions"
        ab = self.read("extras/bin/afterburn")
        tests = "\n".join(self.read(str(f.relative_to(self.root))) for f in sorted((self.root / "tests").glob("test_*.py")))
        e2e = "\n".join(self.read(str(f.relative_to(self.root))) for f in sorted((self.root / "tests/e2e").glob("*.py")))
        self.add(p, "editions-command", bool(re.search(r"^\s*editions\)", ab, re.M)))
        self.add(p, "editions-dispatch", "cmd_editions" in ab and bool(re.search(r"\beditions\)\s+cmd_editions", ab)))
        self.add(p, "editions-all", all(e in ab for e in EDITION_FX) or "editions_dir" in ab or ".editions" in ab)
        self.add(p, "editions-json", "--json" in ab and "cmd_editions" in ab and "json" in ab.lower())
        self.add(p, "editions-active", "active" in ab and "is_active" in ab.lower() or "active" in ab)
        self.add(p, "editions-tests", "editions --json" in tests or '"editions", "--json"' in tests or
                 "editions --json" in tests)
        self.add(p, "editions-e2e", "editions" in e2e and "--json" in e2e)
        self.add(p, "editions-completion", bool(re.search(r"editions\).*--json|editions\)\s+", ab)) or
                 "editions --json" in ab)
        self.add(p, "editions-help", "afterburn editions" in ab)
        self.add(p, "editions-docs", "afterburn editions" in self.read("docs/QUICKSTART.md"))

    # ------------------------------------------------------------------ 3 quickstart
    def check_quickstart(self):
        p = "quickstart"
        q = self.read("docs/QUICKSTART.md")
        readme = self.read("README.md")
        self.add(p, "quickstart-exists", bool(q))
        lines = q.splitlines()
        self.add(p, "quickstart-short", 0 < len(lines) <= 130, f"{len(lines)} lines")
        self.add(p, "quickstart-install", "## Install" in q)
        self.add(p, "quickstart-first", "First 60 seconds" in q and "afterburn status" in q and "afterburn doctor" in q)
        self.add(p, "quickstart-editions", "## Editions" in q and "afterburn editions" in q)
        self.add(p, "quickstart-everyday", "## Everyday" in q and "afterburn level" in q and "afterburn live" in q)
        self.add(p, "quickstart-undo", "## Undo" in q and "uninstall.sh" in q)
        head = "\n".join(readme.splitlines()[:120])
        self.add(p, "readme-links-quickstart", "docs/QUICKSTART.md" in head)
        self.add(p, "readme-start-here", bool(re.search(r"new here|start here", head, re.I)))
        cd = self.read("tools/check-docs.py")
        self.add(p, "quickstart-checked", "QUICKSTART.md" in cd and "afterburn editions" in cd and "MOTION" in cd)

    # ------------------------------------------------------------------ 4 motion
    def check_motion(self):
        p = "motion"
        ab = self.read("extras/bin/afterburn")
        theme = self.read("extras/afterburn-theme.sh")
        hook = self.read("extras/afterburn-theme-set-hook")
        fb, fz = self.read("extras/afterburn-fail.bash"), self.read("extras/afterburn-fail.zsh")
        tests = "\n".join(self.read(str(f.relative_to(self.root))) for f in sorted((self.root / "tests").glob("test_*.py")))
        self.add(p, "motion-key", bool(re.search(r'^KEYS="[^"]*\bMOTION\b', ab, re.M)))
        self.add(p, "motion-default", bool(re.search(r"MOTION=.*(full|reduced)", ab)))
        self.add(p, "motion-validation", bool(re.search(r"MOTION\)\s+re='\^\(full\|reduced\)\$'", ab)))
        self.add(p, "motion-helper", "ab_motion_reduced()" in theme and "MOTION" in theme)
        self.add(p, "motion-border", "motion-reduced" in ab or "ab_motion_reduced" in ab and "borderangle" in ab)
        self.add(p, "motion-cursor", "ab_motion_reduced" in hook and "CURSOR" in hook)
        self.add(p, "motion-bash-flash", "MOTION" in fb and "reduced" in fb)
        self.add(p, "motion-zsh-flash", "MOTION" in fz and "reduced" in fz)
        self.add(p, "motion-tests", "MOTION" in tests and "reduced" in tests and "test_motion" in tests.lower())
        self.add(p, "motion-docs", "MOTION" in self.read("README.md") and "MOTION=reduced" in self.read("docs/QUICKSTART.md"))

    # ------------------------------------------------------------------ 5 identity
    def check_identity(self):
        p = "identity"
        fx, tags, styles, loops = [], [], [], []
        for e in EDITION_FX:
            conf = self.read(f".editions/{e}/edition.conf")
            colors = self.read(f".editions/{e}/colors.toml")
            kv = dict(re.findall(r"^([A-Z_]+)=(.*)$", conf, re.M))
            fx.append(kv.get("CURSOR_FX", ""))
            tags.append(re.search(r'^TAGLINE="([^"]+)"', colors + "\n" + conf, re.M).group(1)
                        if re.search(r'^TAGLINE="([^"]+)"', colors + "\n" + conf, re.M) else "")
            styles.append(kv.get("EMBER_STYLE", ""))
            loops.append(any((self.root / f".editions/{e}/backgrounds").glob("*.mp4")))
        self.add(p, "identity-fx-unique", len(set(fx)) == 6 and all(fx))
        self.add(p, "identity-taglines-unique", len(set(t for t in tags if t)) == 6)
        self.add(p, "identity-ember-variety", len({s for s in styles if s}) >= 4)
        self.add(p, "identity-previews", all(self.exists(f"previews/{e}.png") for e in EDITION_FX))
        self.add(p, "identity-loops", all(loops))
        self.add(p, "identity-editions-table", all(e in self.read("docs/QUICKSTART.md") for e in EDITION_FX))
        tests = self.read("tests/test_theme_visuals.py") + "\n" + self.read("tests/test_identity.py")
        self.add(p, "identity-non-color-test", "colorblind" in tests.lower() or "non-color" in tests.lower() or
                 "not colour alone" in tests.lower())
        self.add(p, "identity-personality-doc", "PERSONALITY" in self.read(".editions/README.md") or
                 all(e in self.read(".editions/README.md").lower() for e in EDITION_FX))
        self.add(p, "identity-no-extra-daemon", len(list((self.root / "extras").glob("*.service"))) == 1)
        self.add(p, "identity-tests", self.exists("tests/test_identity.py") or "identity" in tests.lower())

    # ------------------------------------------------------------------ 6 e2e
    def check_e2e(self):
        p = "e2e"
        t = self.read("tests/e2e/test_e2e.py")
        n = len(re.findall(r"^\s+def test_", t, re.M))
        self.add(p, "e2e-file", bool(t))
        self.add(p, "e2e-twenty", n >= 20, f"{n} tests")
        self.add(p, "e2e-harness", self.exists("tests/e2e/harness.py"))
        self.add(p, "e2e-doc", self.exists("docs/E2E.md") and "tests/e2e" in self.read("docs/E2E.md"))
        wf = self.read(".github/workflows/test.yml")
        self.add(p, "e2e-ci", "tests/e2e" in wf or "e2e" in wf)
        self.add(p, "e2e-fresh", "test_01_fresh_full_stack_install" in t)
        self.add(p, "e2e-upgrade", "test_03_upgrade" in t)
        self.add(p, "e2e-uninstall", "test_10_uninstall" in t)
        self.add(p, "e2e-shells", "test_07_real_login_shells" in t and "pty" in t)
        self.add(p, "e2e-mutants", "mutant" in self.read("docs/E2E.md").lower() and
                 len(re.findall(r"mutant", self.read("docs/E2E.md"), re.I)) >= 3)

    # ------------------------------------------------------------------ 7 performance
    def check_performance(self):
        p = "performance"
        bench = self.read("tools/bench_theme.py")
        self.add(p, "perf-tool", bool(bench))
        self.add(p, "perf-json", "--json" in bench)
        self.add(p, "perf-check-flag", "--check" in bench)
        budgets = {}
        try:
            budgets = json.loads(self.read("tools/perf_budgets.json") or "{}")
        except Exception:
            pass
        self.add(p, "perf-budgets", bool(budgets) and all(isinstance(v, (int, float)) for v in budgets.values()))
        ok = "host" in self.read("docs/performance.md").lower() and "budget" in self.read("docs/performance.md").lower()
        self.add(p, "perf-doc", ok)
        self.add(p, "perf-doc-linked", "docs/performance.md" in self.read("README.md"))
        self.add(p, "perf-ci", "bench_theme.py" in self.read(".github/workflows/test.yml"))
        self.add(p, "perf-tests", self.exists("tests/test_bench_theme.py"))
        self.add(p, "perf-baseline", self.exists("docs/perf_baseline.json"))
        rc, _ = self.tool("tools/bench_theme.py", "--check")
        self.add(p, "perf-check-passes", rc == 0, f"--check rc={rc}")

    # ------------------------------------------------------------------ 8 cli
    def check_cli(self):
        p = "cli"
        ab = self.read("extras/bin/afterburn")
        tests = "\n".join(self.read(str(f.relative_to(self.root))) for f in sorted((self.root / "tests").glob("test_*.py")))
        self.add(p, "cli-editions-tested", "editions" in tests and "--json" in tests)
        self.add(p, "cli-editions-help", "afterburn editions" in ab)
        self.add(p, "cli-status-motion", "motion:" in ab and "cmd_status" in ab)
        self.add(p, "cli-status-motion-tested", "motion:" in tests or "motion:" in tests.lower())
        self.add(p, "cli-completion-editions", bool(re.search(r"\beditions\)", ab)))
        self.add(p, "cli-editions-usage", "usage: afterburn editions" in ab)
        self.add(p, "cli-editions-plain-json", "editions_json" in ab or "afterburn editions --json" in ab)
        self.add(p, "cli-quickstart-commands", all(c in self.read("docs/QUICKSTART.md") for c in
                                                   ("afterburn status", "afterburn doctor", "afterburn editions",
                                                    "afterburn level", "afterburn live")))
        self.add(p, "cli-editions-no-color", "NO_COLOR" in ab and "cmd_editions" in ab)
        self.add(p, "cli-tests-version", "afterburn version" in tests.lower() or "test_version" in tests.lower())

    # ------------------------------------------------------------------ 9 wallpapers
    def check_wallpapers(self):
        p = "wallpapers"
        bg = sorted(f.name for f in (self.root / "backgrounds").glob("*") if f.is_file())
        gallery = self.read("docs/wallpapers/GALLERY.md")
        self.add(p, "wall-count-19", len(bg) == 19, f"{len(bg)} files")
        self.add(p, "gallery-exists", bool(gallery))
        self.add(p, "gallery-complete", all(name in gallery for name in bg))
        self.add(p, "gallery-tool", self.exists("tools/wallpapers/make-gallery.py"))
        rc, _ = self.tool("tools/wallpapers/make-gallery.py", "--check")
        self.add(p, "gallery-check", rc == 0, f"--check rc={rc}")
        self.add(p, "gallery-linked", "GALLERY.md" in self.read("docs/wallpapers/README.md"))
        verify = self.read("tools/wallpapers/verify.py")
        self.add(p, "verify-json", "--json" in verify)
        rj = run([sys.executable, str(self.root / "tools/wallpapers/verify.py"), "--json", "--check"], self.root, 180)
        try:
            data = json.loads(rj.stdout)
        except Exception:
            data = {}
        loops = data.get("loops", []) if isinstance(data, dict) else []
        self.add(p, "verify-json-9", rj.returncode == 0 and len(loops) == 9, f"rc={rj.returncode}, {len(loops)} loops")
        self.add(p, "gallery-wallpapers-md", "GALLERY.md" in self.read("WALLPAPERS.md"))
        self.add(p, "gallery-ci", "make-gallery.py" in self.read(".github/workflows/test.yml"))

    # ------------------------------------------------------------------ 10 release
    def check_release(self):
        p = "release"
        readme = self.read("README.md")
        self.add(p, "version-3.x", bool(re.fullmatch(r"3\.\d+\.\d+", self.read("VERSION").strip())))
        self.add(p, "changelog-3.0.0", "## 3.0.0" in self.read("CHANGELOG.md"))
        ledger = self.read("docs/loop-v3.md")
        self.add(p, "ledger-exists", bool(ledger))
        rows = [l for l in ledger.splitlines() if re.match(r"^\|\s*\d+\s*\|", l)]
        self.add(p, "ledger-experiments", len(rows) >= 6, f"{len(rows)} rows")
        self.add(p, "ledger-revert", bool(re.search(r"\brevert\b", ledger, re.I)))
        self.add(p, "ledger-baseline-final", bool(re.search(r"baseline.*\d+/100", ledger, re.I)) and "100/100" in ledger)
        self.add(p, "readme-3-features", "afterburn editions" in readme and "MOTION" in readme and
                 "docs/QUICKSTART.md" in readme)
        rc, _ = self.tool("tools/check-docs.py")
        self.add(p, "docs-check", rc == 0, f"rc={rc}")
        wf = self.read(".github/workflows/test.yml")
        self.add(p, "ci-v3-checks", all(x in wf for x in ("tests/e2e", "bench_theme.py", "make-gallery.py", "make-previews.py")))
        self.add(p, "scorer-json", "--json" in self.read("tools/score_theme_v3.py"))

    def gates(self):
        checks = []
        commands = [
            ("unit-tests", [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-q"], 300),
            ("e2e-tests", [sys.executable, "-m", "unittest", "discover", "-s", "tests/e2e", "-q"], 300),
            ("docs-check", [sys.executable, "tools/check-docs.py"], 60),
            ("wallpaper-verify", [sys.executable, "tools/wallpapers/verify.py", "--check"], 180),
        ]
        for name, argv, timeout in commands:
            r = run(argv, self.root, timeout)
            checks.append((name, r.returncode == 0, (r.stderr or r.stdout).strip().splitlines()[-1] if (r.stderr or r.stdout).strip() else f"rc={r.returncode}"))
        return checks

    def run_all(self):
        for fn in (self.check_visual, self.check_editions, self.check_quickstart, self.check_motion,
                   self.check_identity, self.check_e2e, self.check_performance, self.check_cli,
                   self.check_wallpapers, self.check_release):
            fn()
        return self.results

    def checksum(self):
        return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()[:16]

    def report(self, gates=None):
        for key, title in PILLARS:
            items = self.pillar(key)
            got = sum(ok for _, ok, _ in items)
            print(f"\n[{key}] {title}: {got}/{len(items)}")
            for name, ok, detail in items:
                print(f"  {'ok  ' if ok else 'MISS'} {name:<26} {detail}")
        total = sum(ok for _, _, ok, _ in self.results)
        print(f"\nSCORE {total}/100 (rubric sha256 {self.checksum()})")
        if gates is not None:
            print("\nHARD GATES")
            for name, ok, detail in gates:
                print(f"  {'ok  ' if ok else 'FAIL'} {name:<20} {detail}")
            print(f"GATES {'PASS' if all(ok for _, ok, _ in gates) else 'FAIL'}")
        return total


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root", nargs="?", default=str(Path(__file__).resolve().parents[1]))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--gates", action="store_true")
    args = ap.parse_args()
    s = Scorer(args.root)
    s.run_all()
    gates = s.gates() if args.gates else None
    if args.json:
        total = sum(ok for _, _, ok, _ in s.results)
        print(json.dumps({"score": total, "checksum": s.checksum(),
                          "pillars": {k: sum(ok for _, ok, _ in s.pillar(k)) for k, _ in PILLARS},
                          "checks": [{"pillar": p, "name": n, "ok": ok, "detail": d} for p, n, ok, d in s.results],
                          "gates": [{"name": n, "ok": ok, "detail": d} for n, ok, d in (gates or [])]}, indent=2))
    else:
        s.report(gates)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
