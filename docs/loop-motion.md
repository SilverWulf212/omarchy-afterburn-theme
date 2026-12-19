# Afterburn motion v4.1 keep/revert loop

Objective scorer: `tools/motion_score.py` (10 pillars × 10 checks). Plan and measurements:
[wallpapers/MOTION.md](wallpapers/MOTION.md).

## Starting point

Afterburn 3.0.0 shipped nine H.264 High loops (2560×1072, 30 fps): 26,260,446 bytes total. Motion
was a global displacement field plus gamma breathing over each still; blind review and the user
both called it underwhelming. Target for this pass: art-directed, calm behind a terminal, and
~100× smaller with high fidelity, using FOSS tools.

## Experiments

| # | Experiment | Outcome | Verdict |
| --- | --- | --- | --- |
| 1 | Replace global displace/gamma with layered periodic programs (glow pulses, bright-mask light flow, particles/streaks/arcs, masked local warp, veil flows, paper shadows) | 9 programs × 5–7 layers; frame 0 = still + phase-zero layers | keep |
| 2 | H.264 constant-QP + forced last keyframe to make decoded seam exact | seam passed at 0.25/255, but loops stayed 16.8 MB total | superseded |
| 3 | First blind review (3 judges, 9 loops) | new won 6/9; redline lost 0–3 (giant arc beams), phantom split, lite split | rework |
| 4 | Redline: replaced arcs with narrow rim ring afterglow + blade flow + fewer tiny sparks; Phantom: preserved crisp base, added crest flow + more motes, softer ghosts; Lite: gentler shadow/ink | accepted changes; later judged again | keep |
| 5 | FOSS codec pivot: FFmpeg + SVT-AV1 then libaom-av1, AV1 Main 10-bit, 1440×604, 24 fps, CRF 63, per-loop caps | total 198,030 bytes (132.6× smaller); decode 74–96× realtime; calm ≤1.1/255 | keep |
| 6 | Final AV1 blind review | new won horizon/nozzle/ember/voltage/overdrive/lite; cyber/redline/phantom lost | rework |
| 7 | Cyber rework 1 (tighter glows, less haze); redline/phantom tweaks; per-loop CRF 59–60 for more fidelity under 100× total cap | total 248,026 bytes (105.9× smaller); cyber still lost 0–3, redline and phantom flipped to 2–1 wins | keep |
| 8 | Cyber rework 2 (crisper path pulses, fewer motes, lower glow oscillation) + tiebreak judges | cyber lost 0–3; recorded honestly | keep (no more churn) |
| 9 | Application: remembered `live-pref` on `live on|next`, hook resumes edition loop, `MOTION=reduced` pauses to companion still (`live-paused`) and restores on full, `live on` refused while reduced | unit + E2E journeys 21–22 pass | keep |
| 10 | Measurements, budgets, CI (`motion_bench.py --check`, `motion_score.py --check`), docs | 9 loops 248,026 bytes; mpv software decode 5.0–5.7% of one core vs 11.0% old Voltage, RSS ~181 vs ~274 MB | keep |

## Final state

- Motion score: **99/100** (pillars: choreography 10, seamless 10, fidelity 10, terminal calm 10,
  character 10, codec 10, playback 10, application 10, verification 10, blind 9). Only unmet check:
  `win_cyber` — all three final blind judges preferred the old 3.0 Cyber loop's calm over the new
  pulsing glow. Votes were not rewritten.
- Total delivered loop bytes: **248,026** vs **26,260,446** in 3.0 → **105.9× smaller**; hard total
  cap 262,604 bytes (3.0 ÷ 100) met. Per-loop caps sum to 259,500.
- Hard gates: unit suite (393 tests, zsh 5.9.2, 0 skipped), 22 E2E journeys, docs check, wallpaper
  verify, motion bench check.
- Live desktop: installed theme fast-forwarded, edition loop copies refreshed, `doctor` clean;
  live OWE measurement not isolated because a user `mpvpaper` matrix video is running. Local mpv
  software decode benchmark recorded in `wallpapers/motion_live_bench.json`.
