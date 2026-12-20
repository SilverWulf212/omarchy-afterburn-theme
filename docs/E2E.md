# End-to-end tests

The 25 journeys in `tests/e2e/test_e2e.py` install and drive the real theme in a throwaway
desktop. Run them from the repository root:

```bash
python3 -m unittest discover -s tests/e2e -p 'test_*.py' -v
```

Expect about 35 seconds on a laptop. `bash` is required. The half-speed journey needs FFmpeg and FFprobe. `zsh` and `luac` assertions are skipped
when those tools are not installed (CI installs zsh, Lua and ffmpeg).

## Real vs shimmed

**Real:** the theme is cloned from this repository into the sandbox's HOME and installed by the
real `extras/install.sh`; all theme scripts, the `afterburn` CLI, `extras/uninstall.sh`, the
theme-set hook, bash and zsh prompts in a pty, Python and `luac` syntax checks run for real.
Dotfiles are compared byte-for-byte against snapshots.

**Shimmed:** only the desktop boundary in `tests/e2e/harness.py` and `tests/support.py`:

- `omarchy` records calls, updates the current theme symlink/background, and runs the installed
  theme-set hook the way Omarchy does; `omarchy-plugin-*` manage a fake plugin state directory.
- `cursor-fx`, `omarchy-theme-bg-set`, `systemctl`, `hyprctl`, `busctl`, `pkill`, `ghostty` and
  `omarchy-theme-bg-set` are stubs that edit the fake configs and append to `calls.log`.
- `/sys/class/power_supply` is a fake tree. No real Hyprland, systemd user bus, network or desktop
  session is touched.

Each test gets a fresh temporary root with its own HOME and a restricted PATH made of declared
stubs plus symlinks to coreutils. The real PATH is never used, so real desktop commands cannot run
by accident.

## The 25 scenarios

1. `test_01_fresh_full_stack_install` — fresh install writes the hook, six editions, shell lines, Lua glow, lock and state; `editions --json` reports the active base theme.
2. `test_02_apply_and_reinstall_are_idempotent` — re-applying and re-running the installer do not duplicate lines or change results.
3. `test_03_upgrade_from_released_main_preserves_custom_settings` — updating a checkout in place then rerunning the installer keeps user settings.
4. `test_04_theme_round_trip_and_stale_switches` — switching away restores the previous cursor effect, lock, palette and watcher; stale hooks do nothing; a user's own effect survives.
5. `test_05_all_editions_and_live_wallpapers` — every edition follows its palette, cursor effect and Lua motion; live on/off switches between its loop and still.
6. `test_06_heat_quiet_saver_laptop_survive_theme_round_trip` — heat, quiet, saver and laptop mode hold across theme switches and restore the cursor effect.
7. `test_07_real_login_shells_flash_on_failure` — real bash and zsh in a pty flash on failure with truecolor/256-colour output, honour `NO_MOTION`, and stay silent on other themes.
8. `test_08_lock_screen_lifecycle` — ember lock installs, parks/unparks with themes, survives an unreadable plugin list, never takes over a user-picked lock, and uninstalls cleanly.
9. `test_09_faults_concurrency_and_recovery` — missing cursor-fx/Ghostty skips cleanly, a held state lock blocks without changing state, and a SIGTERM-interrupted install recovers on rerun.
10. `test_10_uninstall_restores_dotfiles_and_keeps_user_files` — uninstall restores dotfiles byte-for-byte and keeps unrelated files and colliding user edition folders.
11. `test_11_editions_cli_follows_active_theme_and_completion` — plain and JSON edition lists follow the active theme; unknown flags fail; bash/zsh completion parses.
12. `test_12_set_unset_validation_and_reinstall_persistence` — invalid values leave the conf untouched, `unset` returns edition defaults, saved values survive reinstall.
13. `test_13_live_next_cycles_base_loops_and_returns_to_still` — `live next` cycles base loops, `on` is idempotent while live, and `off` returns the matching still.
14. `test_14_doctor_reports_state_without_changing_anything` — `doctor` reports every subsystem including Hyprland config errors and writes nothing to HOME.
15. `test_15_completions_load_in_real_shells` — bash completion completes commands and `--json`; zsh completion passes `zsh -n` when zsh is present.
16. `test_16_savepoints_migrate_and_survive_uninstall` — old `~/ghostty-savepoints` migrate to state, unrelated user files stay, and uninstall keeps the migrated backups.
17. `test_17_missing_optional_tools_fail_cleanly` — without `jq`, plain `editions` and `status` still work and `--json` explains the dependency; a missing wallpaper setter leaves the background unchanged.
18. `test_18_subtle_pack_blocked_by_foreign_binary_still_glows` — an existing foreign `afterburn` binary is untouched, the subtle pack is skipped, and glow still applies and follows editions through the hook.
19. `test_19_uninstall_twice_then_reinstall` — a second uninstall is harmless; a fresh reinstall creates each line and edition folder exactly once.
20. `test_20_cli_works_without_an_installed_theme` — `version`, `help` and `completion` work in a blank HOME, while theme commands fail with a clear message and write nothing.
21. `test_21_live_preference_follows_edition_switches` — opting in with `live on` is remembered; switching themes resumes each edition's signature loop; `live off` clears it and never auto-plays again.
22. `test_22_reduced_motion_pauses_and_restores_remembered_live_loop` — `MOTION=reduced` swaps a playing loop for its companion still, refuses `live on`, survives theme switches silently, restores the loop on `MOTION=full`, and `live off` still works.

23. `test_23_motion_menu_retimes_and_follows_editions` — cancel the menu, compare every FFmpeg packet hash at half speed, switch editions, pause lock embers, resume and uninstall.
24. `test_24_upgrade_refreshes_only_known_stock_loops` — refresh a stock Voltage video while preserving an edited Cyber video.
25. `test_25_motion_failures_leave_preferences_and_personal_wallpaper_alone` — missing FFmpeg, failed setter and a user wallpaper sharing a stock filename.

## Negative controls / mutants

The suite's ability to catch regressions was checked with three injected faults (mutants). Each
mutant ran in a throwaway git clone, never in the working tree:

- Mutant 1: the uninstaller skipped removal of the `.bashrc` fail-effect line → `test_10_uninstall_restores_dotfiles_and_keeps_user_files` failed.
- Mutant 2: `afterburn laptop on` did not set the saver flag → `test_06_heat_quiet_saver_laptop_survive_theme_round_trip` failed.
- Mutant 3: the theme-set hook skipped restoring the previous cursor effect on leaving Afterburn → `test_04_theme_round_trip_and_stale_switches` failed.

CI runs all 25 journeys as their own workflow step.
