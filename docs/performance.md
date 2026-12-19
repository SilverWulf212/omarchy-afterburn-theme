# Performance budgets

Afterburn should stay invisible at rest: fast commands, no extra daemon, and no new runtime
dependencies. `tools/bench_theme.py` measures the user-facing startup path locally and compares
it with the generous budgets in `tools/perf_budgets.json`.

| Measurement | What it covers | Budget |
| --- | --- | --- |
| `version_ms` | `afterburn version` process + version lookup | 500 ms |
| `help_ms` | `afterburn help` usage extraction | 500 ms |
| `docs_check_ms` | `tools/check-docs.py` | 1500 ms |
| `verify_check_ms` | `tools/wallpapers/verify.py --check` | 15000 ms |

Budgets are wall-clock ceilings, not targets: they catch accidental loops, network waits or
desktop calls in startup paths. CI runs `python3 tools/bench_theme.py --check`.

## Measured baseline (host)

| Measurement | Measured |
| --- | --- |
| host | 13th Gen Intel(R) Core(TM) i5-13500HX · Linux-7.3.8-4-omarchy-x86_64-with-glibc2.44 |
| Python | 3.14.10 |
| `version_ms` | 4.58 ms |
| `help_ms` | 13.93 ms |
| `docs_check_ms` | 33.44 ms |
| `verify_check_ms` | 7594.12 ms |

`docs/perf_baseline.json` is the recorded snapshot from `--write-baseline`; refresh it when the
benchmark itself changes. Numbers vary by machine, which is why the budgets are wide.

## Re-run

```bash
python3 tools/bench_theme.py            # table
python3 tools/bench_theme.py --json     # machine-readable
python3 tools/bench_theme.py --check    # exit 1 on any budget breach
python3 tools/bench_theme.py --write-baseline  # refresh docs/perf_baseline.json
```

The benchmark starts only local processes. It never opens a network connection, talks to
Hyprland, or writes to your desktop. `tests/test_bench_theme.py` keeps those properties checked.
