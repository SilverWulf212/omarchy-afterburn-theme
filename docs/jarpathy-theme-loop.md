# Jarpathy keep/revert loop: Afterburn theme 2.0.9

Objective scorer: `python3 tools/score_theme.py .` (run against isolated worktrees during
the loop; it never touches live Hyprland or installed themes). The starting `main`
(`1be4011`, version 2.0.8) scored **8/30** with **307 tests**. Four parallel workers ran
in `/tmp/opencode/ab/wt-*` worktrees with disjoint file ownership, logging each change
and committing kept work. Their branches were merged cleanly into `main`; integration
fixed mismatches surfaced by the merge, then the final score reached **30/30** with
**350 tests**.

## Worker iterations

| Iter | Worker | Change | Worktree score | Tests | Verdict |
| --- | --- | --- | --- | --- | --- |
| 1 | visuals | Added slow `borderangle` loop to base `hyprland.lua` and `extras/hyprland-glow.lua` plus generated edition files; kept Lua valid and tests green. | 8/30 → 9/30 | 307 pass | keep |
| 2 | visuals | Palette AA clamp in `tools/make-editions.sh`: Phantom accent `#9d45f5` → `#a14cf5`, Redline `#e80c1f` → `#f30d21` (hue preserved; generator/staged copies in sync). | 9/30 → 10/30 | 307 pass | keep |
| 1 | fail | Truecolor/24bit `COLORTERM` check with nearest xterm-256 fallback in bash and zsh fail flashes; new `sparks` `FAIL_FX` style (`✦ ✧ · ⋅`, 4 frames, 8-frame timing), included in `random`; 4 bash + 3 zsh tests. | 8/30 → 10/30 | 314 pass locally | keep |
| 1 | verify | Refactored `tools/wallpapers/verify.py`; added 3 base orange 8 s loops (240 frames, fixed 0.6 boundary cap) alongside 6 edition loops; added `--check` and `--write`; refreshed `docs/wallpapers/verification.json` to 9 entries including Lite. | targeted checks green | docs tool pass | keep |
| 2 | verify | Rewrote `docs/wallpapers/README.md` for six editions incl Lite, base loops, thresholds and verify flags; updated `WALLPAPERS.md` with `afterburn live`. | targeted docs checks | pass | keep |
| 3 | verify | Documented 2.0.9 CLI/fail/border/palette capabilities in README; fixed broken spec link. | targeted docs checks | pass | keep |
| 4 | verify | Added `CHANGELOG.md` 2.0.9 entry dated 2026-12-15. | targeted changelog check | pass | keep |
| 5 | verify | Added `tools/check-docs.py` validating local links, advertised settings keys, edition coverage and new-feature docs. | docs validator pass | 12 files / 69 links | keep |
| 6 | verify | Expanded CI workflow: apt zsh/lua5.4/ffmpeg, zsh + Lua + Python syntax checks, wallpaper tool tests, `verify.py --check`, `check-docs.py`; kept bash syntax and full unittest. | verify worktree 8/30 → 20/30 | 307 pass | keep |
| 1 | cli | Added `VERSION` (`2.0.9`) and `afterburn version`/`--version`/`-V` resolving checkout or installed symlink; 4 tests. | 8/30 → 9/30 | 311 pass locally | keep |
| 2 | cli | Added bash and zsh `afterburn completion` output (commands, keys, live args), help extraction, invalid-shell rejection; 5 tests. | 9/30 → 10/30 | 316 pass locally | keep |
| 3 | cli | Added `afterburn live on|off|next` over active theme backgrounds (base still→loop mapping, edition signature/default still, Lite heat-shield mapping, sorted wrap, idempotent states, non-Afterburn/missing-setter/no-loop errors) and `NO_COLOR` in CLI swatches + installer; 16 tests. | 10/30 → 12/30 | 332 pass locally | keep |

No reverts were needed during the worker loop; every kept worker commit passed its
targeted suite and improved or completed an owned check.

## Integration iterations

| Step | Change | Result | Verdict |
| --- | --- | --- | --- |
| Merge | Merged `loop/cli`, `loop/fail`, `loop/visuals`, `loop/verify` into `main` with no conflicts. | combined tree built | keep |
| 1 | Fixed `afterburn set FAIL_FX sparks` validation and default-conf hint (`sparks` was supported by the shell hooks but rejected by the CLI); added 3 tests. | CLI/config consistency | keep |
| 2 | Corrected edition border motion to respect each edition's `ROTATE` default (Cyber slow, Overdrive medium 50, Voltage fast 25; Phantom/Redline/Lite off with still border), updated generator and README/CHANGELOG, added 8 visual regression tests (palette AA/hue/hex, border policy, Lua parse, generator wiring). | final scorer **30/30**, **350 tests** | keep |
| 3 | Added reproducible `tools/score_theme.py` and this ledger; re-ran full scorer, docs check and verification. | **30/30**, 350 tests, 9 verified loops | keep |

## Final verification

- `python3 -m unittest discover -s tests -q` — 350 tests OK (9 skipped, zsh unavailable locally; CI installs zsh).
- `python3 -m unittest discover -s tools/wallpapers -p 'test_*.py' -q` — OK.
- `python3 tools/wallpapers/verify.py --check` — verified 9 loops against `docs/wallpapers/verification.json`.
- `python3 tools/check-docs.py` — OK (12 markdown files, 69 local links, 16 settings keys, 6 editions).
- `python3 tools/score_theme.py .` — **30/30**, 350 tests.
- Bash syntax, zsh syntax (inspection locally; CI gate), Lua `luac -p`, Python compile, TOML/JSON validation all pass.
- Live desktop and `~/.config/omarchy/themes/afterburn*` were not modified; all loop work used git worktrees and sandbox tests.
