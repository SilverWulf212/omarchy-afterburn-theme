#!/usr/bin/env python3
"""Measure Afterburn's user-facing startup checks against generous wall-clock budgets.

  python3 tools/bench_theme.py            human-readable table
  python3 tools/bench_theme.py --json     machine-readable object
  python3 tools/bench_theme.py --check    exit 1 if any measurement exceeds tools/perf_budgets.json
  python3 tools/bench_theme.py --write-baseline  refresh docs/perf_baseline.json

Only local processes are started: no network, no Hyprland, no writes to your desktop.
"""
import argparse
import json
import platform
import statistics
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUDGETS = ROOT / "tools/perf_budgets.json"
BASELINE = ROOT / "docs/perf_baseline.json"


def cpu_model():
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or "unknown"


def time_ms(argv, repeats=1):
    samples = []
    for _ in range(repeats):
        start = time.perf_counter()
        r = subprocess.run(argv, cwd=str(ROOT), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        elapsed = (time.perf_counter() - start) * 1000
        if r.returncode != 0:
            raise SystemExit(f"benchmark command failed ({r.returncode}): {' '.join(map(str, argv))}")
        samples.append(elapsed)
    return round(statistics.median(samples), 2)


def measure():
    py = sys.executable
    return {
        "host": platform.platform(),
        "python": platform.python_version(),
        "cpu": cpu_model(),
        "measured_ms": {
            "version_ms": time_ms([str(ROOT / "extras/bin/afterburn"), "version"], 3),
            "help_ms": time_ms([str(ROOT / "extras/bin/afterburn"), "help"], 3),
            "docs_check_ms": time_ms([py, str(ROOT / "tools/check-docs.py")], 1),
            "verify_check_ms": time_ms([py, str(ROOT / "tools/wallpapers/verify.py"), "--check"], 1),
        },
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--json", action="store_true", help="print the measurement object")
    ap.add_argument("--check", action="store_true", help="fail when a measurement exceeds its budget")
    ap.add_argument("--write-baseline", action="store_true", help="write docs/perf_baseline.json")
    args = ap.parse_args(argv)
    data = measure()
    budgets = json.loads(BUDGETS.read_text())
    if args.write_baseline:
        BASELINE.write_text(json.dumps(data, indent=2) + "\n")
        print(f"wrote {BASELINE.relative_to(ROOT)}")
        return 0
    over = {k: (v, budgets.get(k)) for k, v in data["measured_ms"].items() if k not in budgets or v > budgets[k]}
    data["budgets_ms"] = budgets
    data["ok"] = not over
    if args.json:
        print(json.dumps(data, indent=2))
    else:
        print(f"host: {data['cpu']} / {data['host']} / Python {data['python']}")
        for k, v in data["measured_ms"].items():
            print(f"  {k:<18} {v:>8.2f} ms   budget {budgets.get(k, '?'):>6} ms")
        print("BENCH OK" if not over else "BENCH OVER BUDGET: " + ", ".join(over))
    if args.check and over:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
