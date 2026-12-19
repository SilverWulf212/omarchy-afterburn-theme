# Motion graphics v4: art-directed, periodic, light

The 3.0 live loops animated the whole still with a global displacement field and a gamma "breath".
The v4 loops keep every still untouched and composite motion **only where the artwork has something
to say**: light flowing along the green circuit trace, arcs crawling between cyan threads, the red
ring afterglow, veil layers drifting at different speeds, paper shadows crossing the Lite sheet.

Frame 0 is the companion still plus phase-zero layers; the still itself is unchanged. Every
oscillator and particle phase is an integer harmonic over the loop, so the last encoded frame is a
copy of frame 0 and the decoded loop boundary is effectively zero. There are no crossfades, cuts,
flashes, camera shakes, or global gamma pulses.

## Programs

| Loop | Focal geometry | Motion layers |
| --- | --- | --- |
| Horizon (`9-horizon-live.mp4`, 8 s) | sun x≈0.50 y≈0.37, floor grid | sun/ horizon bloom breathing, perspective grid waves, avenue shimmer, drifting embers |
| Nozzle (`7-nozzle-live.mp4`, 8 s) | tunnel throat x≈0.74 y≈0.52 | tunnel glow breath, radial bright flow, expanding shock rings, throat pulse, sparks, local heat warp |
| Ember (`8-ember-live.mp4`, 8 s) | glowing rock x≈0.70 y≈0.66 | core/glow breath, crack light flow, rising embers (120), local heat warp |
| Cyber (`live-phosphor-path.mp4`, 12 s) | green path lower-left → vanishing point | path pulse wave, scan wave, vanishing/foreground glows, falling data motes, foreground motes, local path warp |
| Voltage (`live-resonance.mp4`, 12 s) | cyan threads x=0.28..0.94 | thread light flow, charge/reflection glows, pre-rendered electric arcs, sparks |
| Overdrive (`live-midnight-ribbon.mp4`, 12 s) | magenta ribbon x=0.08..0.92 y≈0.44..0.64 | ribbon flow, arch/floor glows, reflection drift, 22 speed streaks, rising motes |
| Redline (`live-crimson-turbine.mp4`, 12 s) | turbine ring x≈0.63 y≈0.55 | rotating ring afterglow, blade flow, glow/core pulses, ring arcs, sparks, local heat warp |
| Phantom (`live-spectral-veil.mp4`, 12 s) | violet veil band x=0.18..0.93 | three veil flows at 2/3/4 cycles, left/right glows, drifting/rising motes |
| Lite (`live-heat-shield.mp4`, 12 s) | brown contrail line x=0.30..0.96 | paper shadow drift, contrail ink flow, warm glide, ink motes (subtractive), light motes |

The exact layer lists, focal descriptions and protected boxes live in
[`motion_manifest.json`](motion_manifest.json). The generator is
[`tools/wallpapers/motion_render.py`](../../tools/wallpapers/motion_render.py); `render.py` keeps
stills and delegates motion to it.

## Light by construction

- **FOSS format, ~100× smaller:** FFmpeg + libaom-av1, AV1 Main 10-bit (`yuv420p10le`), 1440×604,
  24 fps, libaom CRF 63 (CRF 59–60 on three complex loops for extra fidelity), faststart, no audio. All nine loops total about 0.25 MB against 26.26 MB for the
  3.0 H.264 set (≈105× smaller). `tools/motion_budgets.json` caps every loop and the total at
  262,604 bytes — one hundredth of the 3.0 total. 10-bit protects the dark gradients; no alpha,
  no extra stream, no runtime daemon or dependency.
- **Decode cost:** AV1 10-bit decodes on the RTX 4050's NVDEC (and modern Intel/AMD hardware) at
  1440×604/24 fps; software fallback is still a small fraction of the 3.0 H.264 bitrate/pixel load.
- **Calm protected zones:** each loop declares boxes where the terminal and negative space live.
  `motion_bench.py` decodes every frame at 320×134 and requires max mean-luma drift there ≤2/255 (measured 0.01–1.36/255).
- **Frame 0 fidelity:** decoded frame 0 (still plus phase-zero glow layers) must stay within 12/255
  of the companion still at 320×134; the artwork itself is never repainted.
- **Decode speed:** every loop must decode at ≥10× realtime locally (measured 72–100×).
- **Loop boundary:** raw last frame duplicates frame 0; with AV1 CRF-63 the decoded 320×134 boundary
  step is capped at 2.5/255 (measured 0.55–1.94/255 — first-keyframe vs last-inter quality noise,
  not a content jump).
- **Playback cost:** `docs/wallpapers/motion_live_bench.json` records a local mpv software-decode
  benchmark (`--vo=null --hwdec=no`): the new AV1 loops use 5.0–5.7% of one core and ~181 MB RSS
  against 11.0% and ~274 MB RSS for the old 3.0 Voltage H.264 loop. A live OWE desktop measurement
  was not isolated because a user `mpvpaper` matrix video was running; RTX 4050 NVDEC AV1 decode
  is expected to be lower still.


## Measurements (2026-12-19, 13th Gen Intel i5-13500HX)

| Loop | Bytes | Decode | Frame-0 Δ | Calm Δ | Seam |
| --- | ---: | ---: | ---: | ---: | ---: |
| horizon | 11,932 | 75.4× | 4.1 | 0.037/255 | 0.7519 |
| nozzle | 20,968 | 67.0× | 5.25 | 0.008/255 | 1.1039 |
| ember | 26,683 | 71.0× | 4.26 | 0.009/255 | 0.9146 |
| cyber | 35,292 | 85.0× | 1.38 | 0.426/255 | 0.3866 |
| voltage | 38,751 | 83.5× | 7.26 | 0.104/255 | 1.9364 |
| overdrive | 17,431 | 86.0× | 4.14 | 0.118/255 | 0.5851 |
| redline | 45,330 | 75.9× | 5.69 | 0.027/255 | 0.6567 |
| phantom | 39,324 | 75.9× | 7.73 | 1.364/255 | 1.7551 |
| lite | 12,315 | 78.4× | 1.49 | 0.219/255 | 0.5594 |
| **total** | **248,026** | | | | |

All nine loops together are 248,026 bytes vs 26,260,446 bytes for the 3.0 H.264 set: **105.9× smaller** — the 100× target is met.
The per-loop caps in `tools/motion_budgets.json` leave headroom and sum to 259,500 bytes; the hard total cap is 262,604 bytes (3.0 ÷ 100).

## Rebuild and verify

```bash
python3 tools/wallpapers/motion_render.py [loop ...]        # render named loops or all
python3 tools/wallpapers/motion_render.py --manifest        # manifests only
python3 tools/wallpapers/verify.py --write                  # refresh spec/motion verification
python3 tools/wallpapers/motion_bench.py                    # refresh motion_bench.json
python3 tools/wallpapers/motion_bench.py --check            # budgets/calm/decode
python3 tools/motion_score.py --check                       # 100-point motion scorer
```

`motion_render.py` needs Python 3.11+, numpy, Pillow, ffmpeg/libx264 and ffprobe; these are
offline authoring tools, not runtime dependencies of the installed theme.

## How motion is applied

- **Opt-in, remembered:** `afterburn live on` writes `~/.local/state/afterburn/live-pref`. After
  that the theme-set hook selects the active edition's signature loop on every switch. `live off`
  clears the preference. A user without the preference keeps plain stills.
- **Reduced motion:** with a remembered loop, `MOTION=reduced` swaps it to the companion still and
  records `live-paused`; setting `MOTION=full` restores the loop. `live on`/`next` refuse while
  reduced and say why; `live off` always works.
- **Default stays still:** live loops keep OWE's renderer cost (~350 MB RAM / ~500 MB VRAM; OWE
  pauses in fullscreen and applies its battery policy). Motion is one command away, not forced on
  every install.
- **Previews:** still cards stay in `previews/`; the gallery links each loop.

## Review

The blind review record and three independent judge scores are in
[`motion_review.json`](motion_review.json), produced from side-by-side contact sheets of four
frames per loop (old 3.0 vs final v4.1). Judges saw labels A/B in shuffled order and rated
"impressive", "fits artwork", "calm behind terminal" and "would use daily" from 1 to 5.

Result: the new loops win a majority on **8 of 9 loops** (horizon 2–1, nozzle 3–0, ember 2–1,
voltage 2–1, overdrive 3–0, redline 2–1, phantom 2–1, lite 2–1). **Cyber lost 0–3** on the final
pass: judges found its pulsing glow less calm than the old loop even after two reworks. That one
unmet blind criterion is why `tools/motion_score.py` reports **99/100** (all other nine pillars
are 10/10 and the hard gates pass); we did not overwrite the votes.
