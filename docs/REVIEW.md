# Afterburn review · 20 December 2026

These 50 follow-ups are separate from the new motion controls, renderer and media changes. The first five address user files or misleading feedback. The rest are grouped by where to make the change. Each row gives a way to check the result.

## First five

| # | Where | Change and acceptance check |
|---|---|---|
| 1 | `extras/uninstall.sh`, edition removal | Track files installed per edition. After adding a personal wallpaper, uninstall should remove shipped files and keep the personal one. The current removal works at folder level. |
| 2 | `extras/uninstall.sh`, final state cleanup | Replace the short keep list with explicit owned paths. A new, unrelated file under the state directory should survive uninstall. |
| 3 | `extras/install.sh`, `extras/uninstall.sh`, colors launcher | Apply the motion launcher's ownership check to `afterburn-colors.desktop`. Pre-existing files and symlinks should survive both operations. |
| 4 | `extras/bin/afterburn`, `cmd_doctor` | Report a failed `hyprctl configerrors` connection as unavailable. With the compositor disconnected, an empty response can currently look like zero errors. |
| 5 | `extras/bin/afterburn` and `afterburn-watch`, `load_conf` | Read settings as data using the existing edition parser and one shared validator. An invalid hand edit should produce the same default in both processes and never execute shell syntax. |

## Setup and recovery

| # | Where | Change and acceptance check |
|---|---|---|
| 6 | `extras/install.sh`, first-run wizard | Add a read-only plan showing which shell files, theme folders, services and launchers would change. Verify with a before/after HOME snapshot. |
| 7 | `extras/install.sh`, subtle pack | Offer a CLI-only path for wallpaper controls. It should work without changing the terminal, font, prompt, boot theme or lock screen. |
| 8 | `extras/install.sh`, `add_missing` | Report copy failures by path. An unwritable subdirectory should produce an incomplete result instead of an “already installed” summary. |
| 9 | `extras/install.sh`, edition ownership | Deduplicate the editions ledger when a previously removed folder is installed again. Repeating that cycle should leave one line per edition. |
| 10 | `extras/install.sh`, user service | Detect a locally edited `afterburn-watch.service` before refreshing it. Preserve edits and print a file comparison command. |
| 11 | `extras/afterburn-theme.sh`, `ab_move_savepoints` | Show count and disk usage in doctor. Offer an explicit preview of old savepoints before any manual cleanup. |
| 12 | `README.md`, history migration | Put a local-change and backup check ahead of the history reset example. Demonstrate restoring a locally edited wallpaper. |

## Everyday controls

| # | Where | Change and acceptance check |
|---|---|---|
| 13 | `cmd_editions` | Add a keyboard picker using the existing installed flags. Cancelling should leave the theme and live preference unchanged. |
| 14 | `cmd_status` | Offer JSON with active theme, effective settings, origins, wallpaper and pause reason. Test values containing spaces. |
| 15 | `cmd_status` | Omit ZIP and coordinates from ordinary status output. A screenshot should be safe to share without editing. |
| 16 | `cmd_doctor` | Add a strict exit mode for automation. Missing optional cursor effects should be informational while a broken required hook should fail. |
| 17 | `cmd_completion` | Complete values after `set MOTION`, `set EMBER_STYLE` and other bounded keys from the same lists used for validation. |
| 18 | `cmd_set` and `cmd_apply` | Avoid a compositor reload for prompt-only changes. Setting `FAIL_FX` should produce no `hyprctl reload` call. |
| 19 | `set_key` | Collapse duplicate non-edition keys when saving, including indented lines. CLI, hook and both shells should agree after saving a previously duplicated setting. |
| 20 | `cmd_get` | Make a settings query in an empty profile read-only. Move initial file creation to installation or the first write. |

## Wallpapers and visual consistency

| # | Where | Change and acceptance check |
|---|---|---|
| 21 | `live_target_for_still` | For an unpaired still such as Prompt, name the proposed fallback before switching. Today the first sorted loop changes the artwork to Nozzle. |
| 22 | `live_target_for_loop`, Lite | Clarify the historical Heat Shield filename for manual videos. When a user starts one through Omarchy without a recorded origin, present the Contrail still used by the renderer alongside the filename-based match. |
| 23 | `live_loops` | Add a direct picker for all eight base loops. Picking Phantom should take one selection without stepping past other videos. |
| 24 | `swap_wallpaper` | Restore the saved heat variant on returning from video to still. A hot Nozzle should stay hot across the round trip. |
| 25 | `motion_wallpaper_sync` | Remember a deliberate switch to a different still during a pause. Restoring full motion should respect that later choice. |
| 26 | `live_slow` | Tie cached timing copies to the source content. Replacing a video with an older timestamp should invalidate the previous copy. |
| 27 | `live_loops` | Discover uppercase video extensions consistently with `live_is_video`. Include a mixed-case local video in the cycle test. |
| 28 | `tools/wallpapers/selector-previews.py` | Preview center crops at 16∶9 and 16∶10 next to ultrawide. Check that the Voltage crest and Nozzle throat stay visible. |
| 29 | `docs/wallpapers/GALLERY.md` | Show dimensions, duration and exact byte size at the download link using metadata already recorded by verification. |
| 30 | `extras/wallpaper-gen.py` | Make lossless progressive JPEG packing reproducible in the still build. Compare decoded RGB bytes and keep the smaller file. |

## Power, weather and fullscreen

| # | Where | Change and acceptance check |
|---|---|---|
| 31 | `afterburn-watch`, `screen_fullscreen` | Treat unavailable monitor or client data as unknown. Keep the existing quiet state across a transient IPC failure. |
| 32 | `fullscreen_event` | Recheck visible workspaces on monitor and workspace changes. Leaving a fullscreen workspace without closing its app should release quiet mode. |
| 33 | `watch_fullscreen` | Back off after repeated socket failures and reset the delay after reconnect. Count attempts over a five-minute compositor outage. |
| 34 | `power_events` | Restart a dead power-profile monitor even when the polling timer survives. A second profile change should arrive before the next 30-second tick. |
| 35 | `watch_heat` | Reset the two-sample pressure history on a heat-source change. A time-based reading should never count as the first pressure sample. |
| 36 | `time_level` | Define equal start/end hours in the CLI hint and test that case alongside midnight and daylight-saving boundaries. |
| 37 | `value_ok` | Reject inverted or equal hot and cool thresholds. Explain the conflict and keep the previous pair. |
| 38 | `fetch_weather` | Keep the last valid observation and a separate retry timestamp. A transient failure should retain the last temperature and expose its age. |
| 39 | `fetch_weather` | Cache the station and hourly forecast URLs by coordinates. Repeated observations should skip location discovery until the location changes. |
| 40 | `weather_level` | Require both coordinates before making any requests. Selecting weather with an incomplete location should give one actionable diagnostic. |

## Lock, terminal and release checks

| # | Where | Change and acceptance check |
|---|---|---|
| 41 | `EmberLoader.qml`, `newest()` | Select the greatest numeric generation explicitly. A leftover nonnumeric folder with an ember prefix should never become the source. |
| 42 | `extras/lock/EmberLayer.qml` | Set a lower particle ceiling on battery. Compare count and CPU during a 30-second locked interval on AC and battery. |
| 43 | `extras/lock/lock-embers.sh` | Record the upstream lock plugin version at clone time. Doctor should report when a newer source needs review. |
| 44 | `extras/afterburn-fail.bash` and `.zsh` | Add a command-free failure display for screen sharing. Verify the exit code appears without replaying the command text. |
| 45 | Both fail-flash scripts | Invalidate the settings cache after two edits within one second. Reduced motion should suppress the very next failure. |
| 46 | Both fail-flash scripts | Bound the flash to terminal display width, including double-width characters. A narrow terminal should never leave a wrapped fragment behind. |
| 47 | `tools/wallpapers/make-gallery.py --check` | Compare the entire generated document. A stale caption or removed file link should fail even when all current filenames are present. |
| 48 | `tools/wallpapers/verify.py` | Make verification independent of Python assertions. A malformed fixture should fail under both standard Python and `python -O`. |
| 49 | `tests/e2e/harness.py` | Model Omarchy staging with an actual copied directory and delayed background link update. Test two rapid menu selections in order. |
| 50 | `docs/wallpapers/motion_review.json` | Run a fresh blinded comparison keyed to video hashes. The archived ratings compare 3.0 with 3.1 and cannot establish a preference for the new clips. |
