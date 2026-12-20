# Wallpaper motion

Open **Afterburn Motion** in the app launcher or run `afterburn motion` with the subtle pack installed. The menu shows the current wallpaper and speed. Escape cancels without writing a preference. To compare the nine clips without changing Omarchy, open [the offline player](../../previews/motion.html) from a local checkout in a browser with AV1 support. It starts with Voltage and respects the browser's reduced-motion preference.

| Command | Result |
| --- | --- |
| `afterburn motion slow` | Play at half speed. The first use for each MP4 needs FFmpeg. |
| `afterburn motion normal` | Play the original 24 fps loop. |
| `afterburn motion next` | Advance to the next loop at the chosen speed. |
| `afterburn motion still` | Return to the starting still or the selected loop’s companion and clear autoplay. |
| `afterburn motion toggle` | Alternate between still and live. Returning from still starts at normal speed. |
| `afterburn motion reduced` | Pause remembered video and disable border spin, cursor effects, prompt flashes and lock embers. |
| `afterburn motion full` | Restore enabled effects and resume a remembered loop. |
| `afterburn motion typing` | Enable the typing glow for this session on a supported wallpaper. |
| `afterburn motion typing-off` | Stop the glow and remove its keyboard callback. |
| `afterburn motion soft`, `balanced`, `vivid` | Change glow strength without switching the effect on or restarting it. |
| `afterburn motion focus` | Pause the active Afterburn loop, border spin, cursor effects, lock embers and typing glow. |
| `afterburn motion resume` | Leave Focus. Restore the same loop and speed only if the original companion still is selected. |
| `afterburn motion status` | Show the current file, playback mode, glow strength and pause reason. |

`afterburn live on|off|next` remains available. Choosing live playback opts into automatic playback across Afterburn editions. The CLI records `on` or `slow` in `$XDG_STATE_HOME/afterburn/live-pref` (default root `~/.local/state`). A reduced-motion pause keeps this preference. Manually selected videos without the preference remain under Omarchy's control. Lock changes appear the next time the lock opens.

Half speed doubles each compressed packet's presentation time, decode time and duration. It creates one silent, stream-copied MP4 per selected loop under `afterburn/slow/<theme>/` in the state directory. The player reads 12 frames each second. Normal playback and stills need no additional process. Omarchy controls fullscreen pauses and hardware acceleration.

## Artwork and timing

The camera stays fixed. [The renderer](../../tools/wallpapers/motion_render.py) scales the whole still once, then derives local light masks from it. A narrow wave lights a trace while a broader, later wave illuminates the surrounding surface. Each layer repeats an integer number of times in the clip. For N frames the last sample is (N−1)/N, so wrapping to zero advances one frame.

| Loop | Motion |
| --- | --- |
| Horizon | The sun catches the horizon and a light wave accelerates down the perspective grid. |
| Nozzle | Rings move from the throat across the engine and catch the outer lip. |
| Ember | Two currents of light meet along the glowing cracks. |
| Cyber | A green pulse follows the circuit toward the actual vanishing point on the right. |
| Voltage | A charge climbs the blue strands. Its reflection follows on the water. |
| Overdrive | Two highlights chase each other along the neon strip and across the wet floor. |
| Redline | Highlights travel around opposite sides of the tilted turbine rim. |
| Phantom | A countercurrent of light moves through the violet folds. |
| Lite | Warm ink deepens along the Contrail curve on a stationary paper field. |

## Measurements

Nine distinct silent AV1 Main 10-bit clips, 1440×604, 24 fps, **212,048 bytes** in total. The base clips run eight seconds each. The six edition clips run twelve seconds each. Packaging copies are checked separately. The previous set at `6a54142` was 248,026 bytes. The 262,604-byte total cap and all individual budgets are unchanged.

[Verification](verification.json) checks 2,304 decoded frames at 320×134. No consecutive frames are identical at that resolution, including across the wrap. The previous Overdrive had 36 repeated steps. The highest mean absolute brightness step at a restart fell from 1.94 to 1.36 on a 0–255 scale. Compression still introduces small differences. The new limit is 1.5. [Protected areas](motion_bench.json) changed by at most 0.25 in mean brightness.

[Local playback sample](motion_live_bench.json) on an i5-13500HX, medians across nine four-second FFmpeg software decodes including startup. Each clip was measured once per mode. Process RSS includes decoder overhead.

| Mode | CPU, one core | Peak RSS |
| --- | ---: | ---: |
| Previous release | 4.79% | 95.5 MiB |
| Normal | 4.31% | 97.0 MiB |
| Slow | 2.89% | 96.9 MiB |

The null output omits compositor, display and GPU costs. Actual OWE memory, power use and frame pacing need a live desktop. The [archived visual review](motion_review.json) compares 3.0 with 3.1 only. No new judge ratings were collected.

## Focus and preview

Focus adds a temporary override in `$XDG_STATE_HOME/afterburn/focus`. It survives a reload until Resume. It leaves the saved motion setting untouched. Changing the wallpaper while focused takes priority. Unpaired personal wallpapers are never replaced. The glow strength is saved in `typing-strength` beside this file. Changing it does not enable the keyboard callback.

The offline player includes a use case and energy level for every edition. Choose **Still** for a stationary image with an optional manual pulse. **Reduce motion** pauses both effects. The player honors the system preference, pauses when hidden and resumes at your chosen speed when visible. Use Tab and Space to operate the buttons. The preview uses the real masks and a browser approximation of the Qt timing. It listens only for button activation.

## Typing glow

This optional overlay works with each of the nine video loops and their matching stills. It leaves the wallpaper link, video speed and autoplay preference alone. A single press raises the glow in 85 ms. A second press builds on the current brightness. The effect fades to zero within 950 ms of the last accepted pulse. Each output uses a transparent, input-transparent bottom layer below application windows. When idle, the layer hides and the animation stops.

When enabled, Afterburn includes `extras/typing/pulse.lua` in the generated theme. Hyprland supplies a key identifier, time and state. The callback ignores the identifier, skips releases and accepts at most one press every 120 ms. Opening and closing an existing empty mode-0600 file at `$XDG_RUNTIME_DIR/afterburn-typing` signals the renderer. No per-key command runs. Anyone with access to the same user session can observe activity timing. Turning the effect off removes the file and reloads the theme without the callback.

Quickshell watches with `inotifywait`, resolving a new light mask only on startup and wallpaper changes. The nine WebP masks together take 99,472 bytes. Lite uses the contrail on 1-horizon.jpg and live-heat-shield.mp4. The unrelated tiled still has no matching effect. Regenerate with `python3 tools/wallpapers/typing_masks.py`. For the offscreen animation tests, run `QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software /usr/lib/qt6/bin/qmltestrunner -input tests/qml`. Before release, check click-through, full-screen suppression, monitor framing and power draw in a real Hyprland session.

## Rebuild and check

Use Python with NumPy and Pillow, FFmpeg with libaom-av1 and FFprobe. Run from the repository root. The renderer updates the manifest, primary outputs, staged editions and picker copies. Omit clip names to build all nine.

```sh
python3 tools/wallpapers/motion_render.py voltage
python3 tools/wallpapers/verify.py --write
python3 tools/wallpapers/motion_bench.py
python3 tools/wallpapers/verify.py --check
python3 tools/wallpapers/motion_bench.py --check
```

To repeat the CPU sample, run each input with `ffmpeg -nostdin -v error -re -readrate_initial_burst 0.001 -threads 2 -i FILE -an -t 4 -f null -`. Divide the child process's user plus system CPU time by elapsed wall time. Use the cached file for slow playback. Repeat on an idle machine before drawing conclusions about small differences.
