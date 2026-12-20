# Afterburn quickstart

Afterburn is an orange-on-black Omarchy theme with optional glow, cursor effects, heat levels and six colour editions. Full manual and design notes: [README.md](../README.md).

## Install

```bash
omarchy theme install https://github.com/silverwulf212/omarchy-afterburn-theme && ~/.config/omarchy/themes/afterburn/extras/install.sh
```

The installer asks before each optional step; add `--yes` to answer yes to all but the sudo boot-screen step and heat-source question. Re-running it after an update keeps your settings and refreshes the hook. `afterburn` and the subtle pack are part of the installer.

## First 60 seconds

```bash
afterburn status    # settings, heat level, quiet/saver (and why), cursor effect
afterburn doctor    # read-only checkup: why effects might be off
```

`afterburn get [KEY]` prints a setting, `afterburn set KEY VALUE` validates and applies an override, and `afterburn unset KEY` returns it to the edition default. `afterburn apply` regenerates `hyprland.lua` and reloads Hyprland.

## Editions

`afterburn editions` lists each edition with its accent, cursor effect and tagline. `afterburn editions --json` prints the same data for scripts. Switch with `omarchy theme set afterburn-<name>` (or the theme picker).

| Edition | Accent | Cursor effect | Character |
| --- | --- | --- | --- |
| afterburn-cyber | #54f545 | cyber | Acid green. The grid is listening. |
| afterburn-lite | #c2410c | embers | The same fire, printed on paper (light edition). |
| afterburn-overdrive | #f545c9 | neon | Midnight highway. Magenta past the limiter. |
| afterburn-phantom | #a14cf5 | hologram | Here, then gone. |
| afterburn-redline | #f30d21 | katana | Blood red at the limiter. Hold it. |
| afterburn-voltage | #45e6f5 | lightning | Live wire on black glass. |

Reduced motion: set `MOTION=reduced` in `~/.config/afterburn/afterburn.conf` (or `afterburn set MOTION reduced`). It disables border spin, cursor-fx animation, lock embers and the fail flash, pauses a remembered live wallpaper onto its still, and refuses `live on`/`next` until full. Default is `MOTION=full`.

## Everyday

Open **Afterburn Motion** in the launcher or run `afterburn motion`. Choose **Slow playback** for half speed (requires FFmpeg on first use), **Normal playback** for 24 fps, or **Still wallpaper** to clear autoplay. `afterburn motion toggle` makes a convenient shortcut. `afterburn motion status` shows the active file. See the [controls and offline preview](wallpapers/MOTION.md).

- `afterburn level cool|normal|hot` — heat level: border, shadow, optional wallpaper swap.
- `afterburn live on|off|next` — switch to the live wallpaper loop, return to the still, or step to the next loop. `on` and `next` remember live motion so switching editions picks that edition's loop; `off` clears the preference. Motion is opt-in and is now 24 fps AV1 10-bit at 1440×604, about 124× smaller than the 3.0 loops; see [motion graphics](wallpapers/MOTION.md).
- `afterburn quiet on|off` — fullscreen quiet: no shadow, no spin, cursor effect off.
- `afterburn saver on|off` — power-saver mode; `afterburn laptop auto|on|off` sets laptop mode and saver.
- `afterburn colors [--menu]` — preview the palette; `afterburn cursor-sync` re-checks the cursor effect against quiet, saver and the power profile.

## Undo

```bash
~/.config/omarchy/themes/afterburn/extras/uninstall.sh
```

It restores your previous cursor effect, terminal, font, prompt and lock screen, removes installer-owned links and edition folders, and keeps your config as `afterburn.conf.bak`. Add `--keep-cursor-fx` or `--remove-cursor-fx` to skip the cursor-fx question. Switching to another theme already parks Afterburn's effects and brings your previous ones back.

## Learn more

- [Wallpaper gallery](wallpapers/GALLERY.md) — every still and live loop in `backgrounds/`.
- [End-to-end tests](E2E.md) — the 25 real-install journeys and how to run them.
- [Performance](performance.md) — budgets and measurements.
- [Repository README](../README.md) — full settings, editions, lock screen and wallpaper details.
- [All wallpapers](../WALLPAPERS.md) — editions, sources and build notes.
