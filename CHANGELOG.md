# Changelog

## Unreleased

- Rebuilt all nine AV1 loops with fixed artwork, local light and reflections. The set totals 212,048 bytes. Lossless progressive encoding saves 510,903 bytes across six base JPEGs.
- Added Afterburn Motion, half-speed stream copy, CLI toggle, lock-screen reduced motion and a local preview in `previews/motion.html`.
- The installer refreshes known stock 3.1 edition loops by checksum. Zsh prompt effects also work on minimal builds.
- Added three E2E journeys and checks for repeated frames and tighter loop boundaries.

## 3.1.0 — 2026-12-19

### Added
- **Layered motion graphics v4** for all nine live loops (three orange base loops + six edition signatures). The old global displacement/gamma breath is replaced by art-directed periodic layers: local bloom pulses, flowing light along the existing bright traces, particles/streaks/arcs, masked local heat warps, layered veil flows and paper shadows. The stills are unchanged and frame 0 is the companion still plus phase-zero layers.
- **Motion manifests and verification:** `docs/wallpapers/motion_manifest.json` lists each loop's layers, focal geometry, protected boxes, duration and accent; `tools/wallpapers/motion_render.py` renders loops; `tools/wallpapers/motion_bench.py` measures size caps, decode speed, frame-0 fidelity and protected-zone drift; `tools/motion_score.py` scores ten motion pillars (100 checks); `docs/wallpapers/MOTION.md` documents the programs, budgets and rebuild commands.
- **Remembered live wallpaper:** `afterburn live on`/`next` writes `~/.local/state/afterburn/live-pref`, so theme switches select the new edition's signature loop through the theme-set hook. `afterburn live off` clears it. Nothing auto-plays without opt-in.
- **Reduced motion reaches wallpapers:** with a remembered loop, `MOTION=reduced` swaps the playing loop to its companion still (`live-paused`), restores it on `MOTION=full`, and refuses `live on`/`next` while reduced with a clear message. `live off` always works.
- **22-journey E2E suite** (added live-preference edition switching and reduced-motion pause/restore journeys) and unit tests for the preference.
- **Motion budgets and FOSS encoding:** FFmpeg + libaom-av1, AV1 Main 10-bit (`yuv420p10le`), 1440×604, 24 fps, libaom CRF 63 (CRF 59–60 on three complex loops), faststart, no audio. The nine loops total **0.25 MB** (248,026 bytes) against 26.26 MB for the 3.0 set — **≈106× smaller** — with a hard total cap of 262,604 bytes (one hundredth of 3.0) and per-loop caps in `tools/motion_budgets.json`. No new runtime daemon or dependency.

### Changed
- Motion is encoded with libaom-av1 at CRF 63 from a raw last frame duplicated from frame 0. Decoded boundary noise at 320×134 is 0.56–1.94/255 (cap 2.5/255); this is first-keyframe vs last-inter quality noise, not a content jump.
- `tools/wallpapers/verify.py` now validates AV1 Main 10-bit 1440×604 24 fps loops with a 2.5/255 decoded boundary cap (H.264 2560×1072 30 fps is retired).
- `tools/wallpapers/render.py` now keeps edition stills and delegates motion to `motion_render.py`.
- Version bumped to **3.1.0**.

### Fixed
- Overdrive motion setup no longer multiplies a low-res mask by a full-res box; the reflection flow now uses a low-res box.
- Renderer output paths resolve correctly for edition source/staged/root copies.

### Validation (3.1.0)
- `python3 -m unittest discover -s tests` — full unit suite passes with zsh 5.9.2 (0 skipped); `tests/e2e` — 22 journeys OK.
- `python3 tools/wallpapers/verify.py --check`, `tools/wallpapers/motion_bench.py --check`, `tools/motion_score.py` — pass; motion score **99/100** (blind pillar 9/10: Cyber lost 0–3; all other pillars 10/10).
- FOSS AV1 set: 248,026 bytes total vs 26,260,446 bytes in 3.0 → **105.9× smaller**; local mpv software decode 5.0–5.7% of one core vs 11.0% for old Voltage H.264, RSS ~181 MB vs ~274 MB.
- Live desktop: installed checkout fast-forwarded to 3.1.0, edition loop copies refreshed, `afterburn doctor` clean; OWE measurement was not isolated because a user `mpvpaper` matrix video is running.

## 3.0.0 — 2026-12-19

### Added
- **`afterburn editions [--json]`** lists the base theme and all six editions with accent, cursor effect, rotation, ember style, tagline, installed state and active marker. JSON output is one object `{editions, active}`; unknown flags fail with usage. Bash and zsh completions and `afterburn help` cover the command.
- **Reduced motion (`MOTION=reduced`)**. Off by default (`MOTION=full`). It disables border spin in the generated Lua, holds the cursor effect off while saving your own effect for when you leave Afterburn, and silences the bash/zsh fail flash. `afterburn set MOTION reduced|full` applies it live; `afterburn status` reports it.
- **Edition preview cards** for Afterburn and all six editions: generated 1600×900 PNGs in `previews/`, a machine-readable manifest, `previews/README.md`, and `tools/make-previews.py --check`. The root `preview.png` stays the 1200px native theme-selector thumbnail so the picker still matches each default wallpaper.
- **Twenty hermetic E2E journeys** in `tests/e2e/`, documented in `docs/E2E.md`, run as their own CI step. They cover install, reinstall, upgrade from the previous release, theme round trips, all editions, live wallpapers, reduced motion, state transitions, lock screen, missing tools, interrupted install, blocked subtle pack, double uninstall/reinstall, doctor read-only checks and uninstall byte-for-byte snapshots.
- **Performance budgets**: `tools/bench_theme.py` (`--json`, `--check`, `--write-baseline`), `tools/perf_budgets.json`, `docs/perf_baseline.json`, `docs/performance.md` and a CI step.
- **Wallpaper gallery**: generated `docs/wallpapers/GALLERY.md` covering all 19 background files, with `tools/wallpapers/make-gallery.py --check` in CI. `tools/wallpapers/verify.py --json` returns one `{ok, count, loops}` object.
- **60-second quickstart** (`docs/QUICKSTART.md`) linked from the top of the README, plus `docs/E2E.md`, `docs/performance.md`, `previews/README.md` and the generated gallery.
- **v3 objective scorer** `tools/score_theme_v3.py`: ten pillars × ten frozen checks, `--json`, and hard gates for unit tests, E2E, docs and wallpaper verification.

### Changed
- `afterburn help`, `--help` and `-h` now work before the theme is installed, like `version` and `completion`.
- The README opens with a New here? quickstart callout and a preview gallery showing the base card and all six editions.
- Version bumped to **3.0.0**.

### Fixed
- The selector thumbnail `preview.png` is kept as the real default-wallpaper render; an earlier v3 draft overwrote it with the showcase card, which broke `test_selector_previews` (theme picker would show artwork unrelated to its wallpaper). The showcase card lives at `previews/afterburn.png`.
- `selector-previews.py` now uses ImageMagick 7's `magick`, or falls back to ImageMagick 6's `convert`; CI installs `imagemagick`.
- Version unit tests now read `VERSION` instead of hardcoding 2.0.9.
- `afterburn editions` plain output stays plain (no ANSI), keeping pipelines and `NO_COLOR` predictable; an attempted ANSI swatch change was rejected and reverted.

### Validation
- `python3 -m unittest discover -s tests` — 393 tests, 0 skipped (run locally with zsh 5.9.2 from the Omarchy package).
- `python3 -m unittest discover -s tests/e2e -p 'test_*.py'` — 20 tests OK.
- `python3 tools/score_theme_v3.py . --gates` — **100/100**, all hard gates pass.
- `python3 tools/check-docs.py`, `tools/wallpapers/verify.py --check`, `tools/wallpapers/verify.py --json --check`, `tools/make-previews.py --check`, `tools/wallpapers/make-gallery.py --check`, `tools/bench_theme.py --check` — pass.

## 2.0.9 — 2026-12-15

### Added
- **Glow applied automatically on install.** `extras/install.sh` writes and reloads the active theme's generated `hyprland.lua` before returning (via `afterburn apply` when the subtle pack is installed, or the shared glow renderer when it is skipped), instead of relying on Omarchy running the theme-set hook synchronously. The theme-set hook's no-CLI fallback now uses the same renderer, so edition `ROTATE`/`DIM`/`GLOW_RANGE` defaults and quiet/saver state apply even without the CLI.
- **Live wallpaper control.** `afterburn live on|off|next` switches the current wallpaper to its live loop, returns to the matching still, or steps to the next live loop. It accepts every video format Omarchy's wallpaper engine does (`.mp4`, `.m4v`, `.mov`, `.webm`, `.mkv`, `.avi`) and serialises with the other state-changing `afterburn` commands.
- **Version command.** `afterburn version`, `afterburn --version` and `afterburn -V` print the installed version from the repository's `VERSION` file.
- **Shell completion.** `afterburn completion bash` and `afterburn completion zsh` print completion scripts for the CLI.
- **`NO_COLOR` support.** Setting `NO_COLOR` disables ANSI colour in the `afterburn` CLI and `extras/install.sh` output.
- **Sparks fail-flash style.** `FAIL_FX=sparks` joins `burn`, `cascade`, `dissolve` and `random` in both the bash and zsh fail flashes. On terminals without truecolor (no `COLORTERM=truecolor`/`24bit`), the flash falls back to 256-color ANSI codes.
- **Theme border motion.** Base Afterburn and the turning editions (Cyber, Overdrive, Voltage) include their looping `borderangle` border spin directly in `hyprland.lua`, matching each edition's `ROTATE` default; Phantom, Redline and Lite keep `ROTATE=off` and ship a still border. The subtle pack's `ROTATE` and quiet/saver modes still control the generated glow turn.
- **Expanded wallpaper verification and CI.** `tools/wallpapers/verify.py` now verifies the three 8-second orange base live loops (`7-nozzle-live.mp4`, `8-ember-live.mp4`, `9-horizon-live.mp4`) alongside the six edition loops, and adds `--check` (compare with `docs/wallpapers/verification.json`, nonzero on mismatch/missing) and `--write` (refresh it). CI checks Lua syntax, zsh syntax, Python compilation, wallpaper tool tests, `verify.py --check` and `tools/check-docs.py`.
- **Docs validation.** `tools/check-docs.py` checks local Markdown links, README settings keys, edition coverage and new-feature docs.
- **More tests** covering the new CLI commands, fail-flash styles and fallbacks, border spin, palette contrast and docs.

### Fixed
- Phantom and Redline accent colours were adjusted to meet WCAG AA contrast (at least 4.5:1) against their backgrounds.
- Fixed the malformed starship link syntax in the subtle-pack spec.

## 2.0.8 — 2026-11-30

The power-profile saver from Brams-s (#9).

### Changed
- **The laptop saver follows the power profile**, not just the power source. **Power-saver**: no shadow, no spin, and the cursor effect held off the way fullscreen quiet holds it (it comes back when you leave power-saver). **Balanced**: the effect stays, but Ghostty stops animating shaders (`custom-shader-animation = false` under a marker comment at the end of the Ghostty config), so effects move only when the terminal changes. **Performance**: fully animated. Any animated Ghostty shader redraws every frame: about 17 W extra measured on a 120 Hz laptop panel. Omarchy already switches to power-saver on battery, so unplugged laptops behave as before minus the effect. Without power-profiles-daemon, battery still means saver.
- The saver no longer turns on cursor-fx's subtle version; a subtle that an older saver turned on is turned off once.
- The watcher also listens to power-profiles-daemon over D-Bus, and `afterburn cursor-sync` re-checks the effect after a profile switch.

### Fixed (review of the saver)
- The Ghostty config is written to a temp file and moved into place, so an interrupted write never leaves half a config.
- `afterburn laptop` re-checks the animation even when the saver itself does not change, and the watcher re-checks the cursor once at start (an install upgraded with the saver on now drops the old subtle effect).
- Profile switches are still picked up every 30 seconds when the D-Bus monitor is missing.

### Added
- **`CURSOR_FX=off`** keeps cursor-fx out of the way, for people with their own `custom-shader` lines.

## 2.0.7 — 2026-11-30

Thanks to Brams-s for the zsh and Lock Screen Explorer work (#9).

### Added
- **Fail flash in zsh.** `extras/afterburn-fail.zsh` is the zsh version of the bash flash, with the same effects and skips. The installer adds one guarded line to `~/.zshrc` only if you have one; uninstall removes it (a symlinked rc file stays a link).
- **Lock embers with Lock Screen Explorer.** When the explorer is your lock screen, Afterburn adds an `Afterburn` design (ember layer, clock, password field) to `~/.config/omarchy/lock-designs/`, selects it and remembers your previous design. Leaving Afterburn gives your design back; uninstall restores it. The explorer's own files are never touched.
- **`afterburn doctor` says when the hook or watcher copy is out of date** after an `omarchy theme update`, and to re-run the installer.

### Fixed
- **A failed lock-screen uninstall keeps what a retry needs** (the mode, parked state and the design to give back) and exits with an error instead of reporting success.
- **Uninstall never removes the explorer design when Omarchy's plugin list cannot be read**, since it might still be on screen.
- **Re-running the installer while cursor-fx cannot be downloaded keeps the existing checkout**, so uninstall can still tell Afterburn installed it. A successful run replaces it, which also retires the dead download address in older checkouts.
- Maximizing a window no longer counts as fullscreen for quiet mode.

## 2.0.6 — 2026-11-29

Follow-ups to #5, reported from a real Omarchy machine. Thanks to anmolsharma152 for testing it.

### Added
- **Cursor effects play on Enter in bash.** Every cursor-fx effect has an Enter moment, but a hook has to tell it Enter was pressed, and cursor-fx ships one for zsh only. In bash (Omarchy's default), changing the effect changed the typing look while Enter played nothing. The installer's cursor-fx step now offers `extras/cursor-fx-enter.bash`: one guarded line in `~/.bashrc` that sends the Enter signal as each command starts and the done signal after one that ran over 5 seconds. It prints nothing, keeps `$?` and your `PS0`, and follows no theme. `uninstall.sh` removes the line.

### Fixed
- **The extras install works again.** The original ghostty-cursor-fx repository (Avarce) went offline, so every new install stopped at the cursor-fx download (#10). Afterburn now clones an unchanged mirror, [SilverWulf212/ghostty-cursor-fx](https://github.com/SilverWulf212/ghostty-cursor-fx), at the same pinned commit `252df6c`, so you get the exact same code. If the download ever fails again, the installer skips cursor-fx and finishes the rest (#11, thanks to sanskarjaiswal2001).
- **The lock-screen embers show again.** The ember loader built its path as folder + name, and Quickshell gives that folder without a trailing slash, so it looked for `…/afterburn.lockembers.<n>/Embers.qml` and showed only the blurred wallpaper. It now takes the folder's own URL from the file list. Your next theme change (or installer run) puts the new loader in place; **log out and back in once** after that, because the shell keeps the old one loaded until then. `afterburn doctor` now says whether the loader is current.
- **Other themes get Omarchy's own lock screen back.** Leaving Afterburn now switches the active lock to `omarchy.lock` (the clone stays installed), and coming back switches the ember lock on again. If you pick a different lock screen while away, it stays yours. At every step one lock stays enabled: the clone is only switched off once the built-in lock is confirmed on, and a failed switch leaves things as they were. `afterburn doctor` shows which lock is on and whether it is parked.
- **The fail flash and the red prompt stay with Afterburn.** The failed-command flash plays only on Afterburn and its editions. The red `❯` in starship.toml is taken out when you leave Afterburn and put back when you return; if you changed your own `error_symbol` meanwhile, that one is what comes back. The file is rewritten only when something actually changes, so switching between editions never touches it.
- **cursor-fx's own installer failing no longer stops Afterburn's.** The rest of the install finishes and says to re-run it later. **Installed during the outage (19-29 November)?** Re-run `~/.config/omarchy/themes/afterburn/extras/install.sh` to add cursor-fx.
- **Uninstall keeps `~/.local/bin` and `~/.local/share`**, even when removing cursor-fx leaves them empty. It used to delete them as empty folders, and other tools expect them to exist.
- **Uninstall can remove cursor-fx.** If Afterburn installed it, `uninstall.sh` asks (Enter means yes; with no terminal it keeps it). It runs `cursor-fx off`, takes cursor-fx's lines out of the Ghostty config, and moves `~/.local/bin/cursor-fx`, the shader and effect files cursor-fx ships, and its pi extension into `~/.local/state/afterburn/cursor-fx-removed-<time>/`, so nothing is lost. Files of your own in those folders stay. `--remove-cursor-fx` and `--keep-cursor-fx` skip the question. A cursor-fx you had before Afterburn is never touched.
- **Quick theme switches can't leave the wrong state behind.** A hook run for a theme you have already switched away from now stops before each step that changes something (prompt, cursor, glow, watcher), not only at its start. The lock-screen steps never go on without their lock: if they cannot get it, nothing changes and the next theme change tries again. The `afterburn` commands that change something (`apply`, `set`, `level`, `quiet`, `saver`, `laptop`) now run one at a time, so the watcher's loops and the hook can't save each other's state.
- **A cursor effect you pick yourself stays yours.** Leaving Afterburn (or uninstalling) puts your old effect back only over Afterburn's own: one you picked while on Afterburn stays. A failed switch no longer records the effect as Afterburn's, and a failed restore is tried again at the next switch. An indented or quoted cursor-fx line in the Ghostty config is read correctly.
- **Lock screen:** a lock clone you made yourself with `omarchy plugin clone omarchy.lock` (named after your user, like Afterburn's old one) is never taken over or removed: only one with Afterburn's embers in it counts. If Omarchy's plugin list cannot be read when you come back to Afterburn, the ember lock is restored at the next theme change instead of being given up.
- **Starship:** an indented `error_symbol` is replaced instead of getting a second one (which made the TOML invalid). Restoring touches only `[character]`, and a `[character]` section Afterburn had to add goes away again.
- **Uninstall:** cursor-fx removal finds its checkout when `XDG_DATA_HOME` is set, finds the shaders next to a symlinked Ghostty config, and keeps the checkout when a step fails, so `--remove-cursor-fx` can finish the job later. Open bash shells stop flashing on failed commands once Afterburn is uninstalled.
- **`afterburn laptop on` survives a theme round trip** (leaving Afterburn cleared the saver flag, and nothing set it again).
- The theme hook runs only Afterburn's own `afterburn` command, never another program of that name on your `PATH`.

## 2.0.5 — 2026-11-13

### Fixed
- Moving old Ghostty backups out of your home folder can no longer stop the installer halfway. If a backup cannot be moved (for example, Afterburn's state folder is read-only), or an entry is a link rather than a folder, it is left where it is and the rest carries on.

## 2.0.4 — 2026-11-13

### Changed
- The CPU heat source (`HEAT_SOURCE=pressure`) checks every 10 seconds instead of every minute, so the glow answers a busy machine in about 20 seconds instead of about 2 minutes. It still waits for two readings in a row to agree, so a short spike does not flicker it. The time and weather sources still check once a minute.

## 2.0.3 — 2026-11-12

### Fixed
- No more `~/ghostty-savepoints` folder in your home (#7). cursor-fx backs up your Ghostty config before every effect switch, and Afterburn switches it on edition, quiet and saver changes, so the folder kept coming back. Those backups now go to `~/.local/state/afterburn/ghostty-savepoints/`, and the existing ones move there on your next theme change or installer run. Each backup's `rollback.sh` still works after the move. Set `CURSOR_FX_SAVEPOINTS` yourself to choose another place. Uninstall keeps the backups.

## 2.0.2 — 2026-11-12

### Fixed
- Fullscreen quiet follows the screen: leaving fullscreen on one monitor keeps quiet on while a window on another visible workspace is still fullscreen, and the watcher's start-up check looks at every visible workspace.
- The theme-set hook ignores a theme switch that was already superseded by a newer one.
- `afterburn apply` always puts the cursor effect back in line with quiet and saver, so an interrupted mode change can no longer leave it off.
- A Ghostty config named `config.ghostty` is found, and Omarchy's own state is read from where Omarchy keeps it even when `XDG_STATE_HOME` is moved.
- Battery saver leaves a mixed per-shader subtle setting alone.
- A heat wallpaper swap only replaces the theme's own wallpapers, never a personal one with the same file name.

## 2.0.1 — 2026-11-12

### Added
- **Afterburn Lite**, the first light edition: burnt-orange ink on warm paper. Its own palette (body text, the accent and the ANSI colours and their bright variants are at least 4.5:1 on the paper, checked by the build; muted and secondary text is deliberately fainter at about 3:1, and `orange` is 3.75:1), eight wallpapers, the live loop `live-heat-shield`, and boot and login art. Install it with the other editions, then `omarchy theme set afterburn-lite`.
- `afterburn doctor`: a read-only report of why effects are on or off (theme, quiet and saver flags with the reason, every power supply and whether it counts, watcher state, cursor-fx and Ghostty, Hyprland config errors).
- `afterburn status` now says why quiet or saver mode is on.
- A test suite for the code that runs on your machine (lock screen, battery detection, the light edition, the installer's edition list).
- A signature wallpaper and a 12-second live loop made for each colour edition: Resonance (Voltage), Phosphor Path (Cyber), Midnight Ribbon (Overdrive), Crimson Turbine (Redline) and Spectral Veil (Phantom). They replace recoloured copies of the orange art.
- All nineteen wallpapers in the shared `backgrounds/` folder, and `WALLPAPERS.md` with direct links to every still and loop at full resolution.
- `tools/wallpapers/selector-previews.py install`, which refreshes the theme-selector previews of an existing install.

### Fixed
- **Watcher.** It re-applies the heat level after a Hyprland config reload (while a cool or hot level is set) and after a reconnect. It skips dead Hyprland instances (leftover sockets) and talks to the live one. The user service now stops with the graphical session (`PartOf=graphical-session.target`).
- `afterburn set LAPTOP_MODE` now behaves like `afterburn laptop`. `EVENING_HOURS` must be 0-23, `LAT` -90 to 90 and `LON` -180 to 180.
- **Uninstall and re-install.** Uninstall restores the default terminal for a user who had no terminal list before install: it removes the list the installer created, only if Ghostty is its only entry. Terminal and font are left alone if you changed them since. A failed starship or `.bashrc` restore keeps the original and reports "not restored". Preview backups are kept. The watcher stops before the cursor effect is restored. Uninstall restores the cursor effect from before install; it does not detect one you picked afterwards. Re-installing restarts an already-running watcher.
- **Lock embers.** They change on the next lock after a theme switch or `afterburn set EMBER_STYLE`, with no restart or re-login (the clone now has a small loader, `EmberLayer.qml`, and each set of embers in a new `embers.<n>/` folder). An install made before 2.0.1 gets the new loader at its next recolour (a theme switch, `afterburn set EMBER_STYLE` or re-running the installer). The lock keeps the previous embers until your next login; from then on they change at each lock. Uninstall leaves no hidden `.afterburn.lock.bak.*` folder.
- **Heat levels.** On current Hyprland (a Lua config) the cool and hot levels never reached the screen: the border and glow stayed at normal while `afterburn status` reported the new level. The level is now sent in the form Hyprland accepts and shows at once.
- **Lock screen (#5).** With the login name `omarchy`, saying yes to lock-screen embers could leave you with no lock screen. The clone is now always `afterburn.lock`, and any failure re-enables the built-in lock before the script exits. Another lock screen you use is detected from its plugin manifest and left alone.
- **Desktops losing their effects (#3, #4).** A wireless mouse or keyboard battery was mistaken for a laptop battery, which switched the battery saver on. Only the machine's own battery counts now, and a saver left on by the old behaviour is cleared.
- Cursor effect on battery: it comes back after fullscreen ends, and a new edition's cursor effect or `afterburn set CURSOR_FX` applies on battery.
- The heat wallpaper now swaps in battery saver and fullscreen too; only the glow change waits.
- `afterburn laptop auto` puts the saver in line with the power source at once, and leaving fullscreen always ends quiet mode.
- The installer saves the heat source even if the config lacks the line.
- Uninstalling lock-screen embers no longer reports a false "no lock screen" or skips its cleanup.
- `afterburn locate` works in locales that use a decimal comma.
- The fail flash no longer replays when you press Enter on an empty line after a failed command, and no longer plays on the first prompt of a new shell.
- Uninstall keeps your settings as `afterburn.conf.bak` instead of deleting them, and removes only the exact line the installer added to `~/.bashrc` (it used to remove any line ending in `# afterburn`).
- `afterburn apply` writes the glow file in one step, so Hyprland can never read half a file.
- The light and dark cursor effect: switching between a dark edition and Lite re-applies the effect so it is drawn for the right background.
- README and the first-run config comment now match the code: what the installer asks about, what Super + Ctrl + Space does, which shell the fail flash needs, and the border turn times (10 s, 5 s, 2.5 s).
- Border turn speeds stay inside Hyprland 0.56's limit, so switching editions no longer raises config errors.

### Changed
- **History rewrite (12 Nov 2026).** `omarchy theme update` fails on installs from before that day. One-time fix in the README's Update section.
- The watcher and the `afterburn` command start far fewer helper processes: the theme name, power supplies and settings are read by bash itself, the weather cache needs one helper process per sample instead of four, and the battery check runs once per watcher start (`afterburn status` takes about half the time).
- The watcher ignores compositor events it does not need before doing any work (it used to re-read its config on every window focus change).
- The installer builds its list of editions from the folders that exist, so a new edition needs no code change there.
- README: install, requirements, undo and update come first, with a note on what live wallpapers cost in memory.
- On a light edition the hot heat level deepens the border colour instead of whitening it, and unfocused windows get a faint warm shadow instead of a black one. Dark editions are unchanged.
- Theme-selector previews show each edition's real default wallpaper instead of the wordmark.
- Cyber's cursor effect is `cyber` (data rain) instead of `phosphor`.

## 1.0.0 (8 November)

First release: the orange base theme, five colour editions (Voltage, Cyber, Overdrive, Redline, Phantom), the optional extras installer (Ghostty, cursor effects, glow, the subtle pack with heat levels, quiet fullscreen and battery saver, the fail flash, lock-screen embers), live wallpapers, and an uninstaller that undoes each change.
