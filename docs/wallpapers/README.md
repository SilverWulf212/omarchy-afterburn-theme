> Browse every still and live loop with captions in the generated [wallpaper gallery](GALLERY.md).

# Edition wallpaper refresh

Afterburn ships six themes in total, or six colours: orange Afterburn plus
Voltage, Cyber, Overdrive, Redline, Phantom and the light edition Lite. Orange
Afterburn keeps its six original stills, three 8-second base live loops and film
assets. The five colour editions and Lite have original signature art rather than
recoloured orange live loops, giving six edition signature loops in all. Their
alternative stills remain available. Full-resolution copies of each dark edition
signature still and MP4 also live directly in the root `backgrounds/` folder,
named `<edition>-<artwork>.jpg` and `<edition>-<artwork>-live.mp4`. The base
theme picker can select these colours too; its original default remains first.
Lite is the light edition: its art stays in `.editions/lite/` so it never leaks
into the dark picker.

![Cyber, Overdrive, Phantom, Redline and Voltage signature wallpapers](preview.jpg)

| Edition | Signature | Motion |
| --- | --- | --- |
| Voltage | Resonance: blue/cyan charged-glass threads | Travelling electrical ripple, soft luminous breath |
| Cyber | Phosphor Path: acid-green engraved circuit plane | Very small optical drift and slow phosphor pulse |
| Overdrive | Midnight Ribbon: magenta highway through black architecture | Gliding reflection ripple and neon breath |
| Redline | Crimson Turbine: black titanium and a razor-red ring | Restrained heat shimmer and tight red glow |
| Phantom | Spectral Veil: translucent violet folds | Wider, slow flowing displacement and fading light |
| Lite (light) | Contrail and Heat Shield: warm ink on paper | Slow shimmer in the heat-shield seams and settling glow |

The default still retains the filename `1-horizon.jpg` for wallpaper selection
and heat-level compatibility. Matching cool/hot versions use the same new art.
The three orange base live loops are `7-nozzle-live.mp4`, `8-ember-live.mp4` and
`9-horizon-live.mp4`: 8 seconds, 240 frames, 2560×1072, 30 fps, H.264 High,
yuv420p, no audio. Each of the six editions has one signature `live-*.mp4`:
12 seconds, 360 frames, 2560×1072, 30 fps, H.264 High, yuv420p, no audio,
fast-start metadata. Animation is rendered with FFmpeg displacement fields and
gently changing gamma that preserves black; the camera moves only a few pixels.
All motion terms are periodic over the loop length, so the last-to-first step
continues the motion. There are no cuts, flashes or shake. OWE controls playback,
fullscreen pausing and battery policy as before.

## Live wallpaper control

Use `afterburn live on|off|next` to manage playback from the terminal: `on`
switches the current wallpaper to its live loop, `off` returns to its matching
still, and `next` steps to the next live loop. The command requires the subtle
pack's `afterburn` CLI. Heat levels leave live loops untouched; fullscreen quiet
and the laptop saver pause or restore playback through OWE's normal policy.

## Sources and build

The built-in Codex image generation tool created the original PNGs in
`tools/wallpapers/sources/`. Full generation prompts are in `prompts.json`.
These are generated images, not native-resolution 3440px renders; delivery
stills are resized and cropped to 3440×1440. Loops use a small overscan crop.

```sh
python3 tools/wallpapers/render.py all
tools/make-editions.sh
python3 tools/wallpapers/verify.py --write
python3 tools/wallpapers/verify.py --check
```

The first command renders assets into `tools/edition-extras/<edition>/files/`.
The edition builder copies those into `.editions/` and publishes the signature
still/loop copies to root `backgrounds/`, skips the old default
horizon and its heat variants, and keeps the orange live loops exclusive to
the base. It does not invoke image generation or need an API key. FFmpeg with
libx264 is required; edition rebuilding keeps its existing dependencies.

`verify.py` with no arguments prints the JSON verification table to stdout.
`verify.py --write` recomputes all nine loops (three orange base loops and six
edition loops), checks staged/source copies and writes
`docs/wallpapers/verification.json`. `verify.py --check` recomputes the same
table and compares it with that stored file, exiting nonzero on a stale, missing
or invalid record; run it in CI after any wallpaper change. Each record includes
the encoded spec, byte size, median and p95 frame steps, quarter-loop motion and
the boundary step (mean luma difference between the last and first frame at
320×134). Motion must exceed 0.1/255. Edition loop boundaries are capped at
0.5/255 and tightened to twice the p95 frame step; the shorter 8-second orange
base loops use a fixed 0.6/255 boundary cap (their measured seams are
0.41–0.52/255), still far below a visible jump.

The older edition-specific arcgrid, glyph rain, speed streaks, tachometer,
heat-haze and ghost-aurora loops were retired after visual review. Historical
render scripts remain for provenance, but their outputs are not shipped.

## Updating an installed theme

GitHub assets and installed desktop files are separate copies. This refresh
does not activate a theme or change a running desktop. The current extras
installer preserves existing files, so rerunning it will not replace an older
installed `1-horizon.jpg` or remove retired videos. Back up an installed edition
and replace its `backgrounds/` and `heat-wallpapers/` folders with the matching
folders from this checkout to adopt the complete set, then select its theme.
Do not copy these edition folders over the orange base folders.

## Review and rollback

`verify.py` checks encoded specifications, decodes every frame, measures motion
and the loop boundary, and checks source/staged asset equality; use `--check`
against `docs/wallpapers/verification.json` and `--write` to refresh it. It does
not establish real-desktop GPU performance. Native OWE playback still needs a
desktop check. Revert the wallpaper-refresh commit and rebuild editions to
restore the old repository artwork. Restore the saved installed folders to
undo a manual desktop update.

## Selector artwork

`preview.png` is a 1200px-wide PNG made from that theme's real default
`backgrounds/1-horizon.jpg`, preserving its full framing. It has no wordmark or
caption overlay. Omarchy prefers `preview.png` over scanning the wallpaper folder,
so each edition's builder now generates this file after copying its curated art.
`unlock.png` and `preview-unlock.png` remain separate branded boot/login artwork.

Rebuild just selector previews with `python3 tools/wallpapers/selector-previews.py build`.
Validate with `python3 tools/wallpapers/test_selector_previews.py`. Existing installs
can run the same tool's `install` command after pulling the update; it backs up
changed previews, replaces files atomically to refresh the selector's directory
signature, skips custom symlinks, and uses installed wallpaper art instead of
changing the desktop wallpaper. Restore the printed backup files to undo.
