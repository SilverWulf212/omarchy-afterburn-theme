# Afterburn 3.0: Karpathy-style keep/revert loop

The v3 scorer (`tools/score_theme_v3.py`) has ten pillars × ten checks = 100 points. It was written
and calibrated against the 2.0.9 baseline before the improvement work. Baseline under the original
freeze (**sha256 888f65fa58e16f56**) was **10/100**. After the user asked for 20 E2E validations
mid-loop, the E2E count check changed from exactly ten to at least twenty (amended freeze
**sha256 aa20c7e90b486781**); the baseline is still **10/100** under the amended rubric. A later
calibration fix (freeze **sha256 c1298bdda9307f1f**) replaced the flawed `hero-refreshed` check
(which required root `preview.png` to equal the showcase card) with `selector-preview-intact`:
root `preview.png` must remain the 1200px selector thumbnail matching the default wallpaper. That
fix came from CI catching `test_selector_previews` after the loop; the baseline remains **10/100**.

Workers can edit product code, tests and docs, but not the scorer. Every kept change had to pass
the hard gates: the unit suite, the E2E suite, `tools/check-docs.py` and `verify.py --check`.
Experiments ran as real git commits; the rejected experiment ran in a throwaway worktree and was
never committed.

## Experiments

| # | Worker | Hypothesis / change | Checkpoint score | Gates | Verdict |
| --- | --- | --- | --- | --- | --- |
| 1 | visual subagent | Generated 1600×900 preview cards for base + six editions, manifest, `make-previews.py --check`, refreshed `preview.png` | 10 → checkpoint 62 (rows 1-5 combined) | preview check pass | keep |
| 2 | docs subagent | 60-second quickstart, honest E2E docs, generated wallpaper gallery (`make-gallery.py --check`), non-colour edition identity tests | part of 62 | docs/gallery pass | keep |
| 3 | integrator | `afterburn editions [--json]` with active marker, completion, help and plain output | part of 62 | CLI tests pass | keep |
| 4 | integrator | `MOTION=reduced` across generated Lua, theme-set hook, CLI sync/status and bash/zsh fail flash | part of 62 | motion tests pass | keep |
| 5 | integrator | README gallery/quickstart links, `check-docs` 3.0 checks, `verify.py --json`, config key docs | 62/100 | docs + verify pass | keep |
| 6 | integrator | Performance benchmark + budgets + baseline doc, CI E2E/bench/preview/gallery steps, version 3.0.0 | 62 → 95/100 | all gates pass | keep |
| 7 | integrator | Add ANSI truecolor swatches to plain `afterburn editions` output | 95 → 95/100 (no gain) | `test_editions_plain_lists_all_six_with_active_marker` failed (ESC bytes in plain output) | **revert** |
| 8 | integrator | Expand E2E from ten to twenty journeys; make `help` work without an installed theme; fix version tests to read `VERSION`; amend scorer E2E check to ≥20 | 95/100 under amended rubric | 20/20 E2E pass, unit tests fixed | keep |
| 9 | integrator | CHANGELOG 3.0.0 and this ledger | 95 → 100/100 | full gates + scorer | keep |
| 10 | integrator | Keep root `preview.png` as the 1200px selector thumbnail; showcase card stays `previews/afterburn.png`; selector tool falls back to ImageMagick 6 `convert`; amend the affected visual check | 100/100 under freeze c1298bdda9307f1f | wallpaper tool tests + full gates pass | keep |

Intermediate per-row scores for rows 1-5 were not separately sampled: those changes landed in one
checkpoint commit and were scored together at 62/100. Row 6 was scored at 95/100. Row 8's score
was unchanged at 95/100 under the amended rubric because only the five release-ledger/changelog
checks were still missing. No score was rounded.

## Final verification

- `python3 tools/score_theme_v3.py . --gates` — **100/100**, hard gates PASS.
- `python3 -m unittest discover -s tests -q` — 393 tests OK, 0 skipped (with zsh 5.9.2).
- `python3 -m unittest discover -s tests/e2e -p 'test_*.py' -q` — 20 tests OK (with zsh 5.9.2, 35 s).
- Live desktop smoke after updating the installed theme to 3.0.0: `editions --json`, `MOTION=reduced` -> cursor off, `MOTION=full` -> cursor cyber, `apply`, `doctor` (0 Hyprland config errors), real 3440×1440 `grim` capture.
- Negative controls: three mutants in throwaway clones were caught by the relevant E2E journeys
  (details in `docs/E2E.md`); the ANSI row above is the in-loop revert.
- No live desktop or installed theme file was modified by the loop; everything ran in sandboxes
  and throwaway worktrees.
