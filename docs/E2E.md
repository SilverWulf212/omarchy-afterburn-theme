# End-to-end tests

The ten journeys in `tests/e2e/test_e2e.py` install and drive the real theme in a throwaway desktop. Run them from the repository root:

```bash
python3 -m unittest discover -s tests/e2e -v
```

`bash` and `zsh` are needed for the shell-flash journey (`zsh` is skipped if absent). `luac` is used for Lua syntax checks and that assertion is skipped if absent.

## Real vs shimmed

**Real:** the theme is cloned from this repository into the sandbox's HOME and installed by the real `extras/install.sh`; all theme scripts, the `afterburn` CLI and watcher, `extras/uninstall.sh`, the theme-set hook, bash/zsh/login-style prompts in a pty, Python, and `luac` syntax checks run for real. Files are inspected byte-for-byte against snapshots.

**Shimmed:** only the desktop boundary in `tests/e2e/harness.py` and `tests/support.py`:

- `omarchy` records calls, maintains the current theme symlink/background and runs the installed theme-set hook the way Omarchy does; `omarchy-plugin-*` manage a fake plugin state directory.
- `cursor-fx`, `omarchy-theme-bg-set`, `systemctl`, `hyprctl`, `busctl`, `pkill`, `ghostty` and the shell helpers are stubs that edit the fake configs and append to `calls.log`.
- `/sys/class/power_supply` is a fake tree; no real Hyprland, systemd user bus, network or desktop session is touched.

## The ten scenarios

1. `test_01_fresh_full_stack_install` — fresh install writes the hook, editions, shell lines, Lua glow and state.
2. `test_02_apply_and_reinstall_are_idempotent` — re-applying and re-running the installer do not duplicate lines or change results.
3. `test_03_upgrade_from_released_main_preserves_custom_settings` — updating a checkout in place then rerunning the installer keeps user settings.
4. `test_04_theme_round_trip_and_stale_switches` — switching away restores the previous cursor effect, lock, palette and watcher; stale hooks do nothing; a user's own choice survives.
5. `test_05_all_editions_and_live_wallpapers` — every edition installs, follows its palette/cursor/Lua, and live-wallpaper control switches loops and stills.
6. `test_06_heat_quiet_saver_laptop_survive_theme_round_trip` — heat levels, fullscreen quiet, saver and laptop mode hold across theme switches and restore the cursor effect.
7. `test_07_real_login_shells_flash_on_failure` — real bash and zsh in a pty flash on failure with truecolor/256-colour fallback, honour `NO_MOTION`, and stay silent on other themes.
8. `test_08_lock_screen_lifecycle` — lock-screen embers install, park and unpark with themes, survive failure recovery and uninstall cleanly.
9. `test_09_faults_concurrency_and_recovery` — failed plugin operations, held state locks and partial failures leave state intact and recoverable.
10. `test_10_uninstall_restores_dotfiles_and_keeps_user_files` — uninstall restores user dotfiles byte-for-byte and keeps user files and colliding edition folders.

## Sandbox guarantees

Each test gets a fresh temporary root with its own HOME, a restricted PATH containing only declared stub commands plus symlinks to coreutils, a fake `/sys` power-supply tree, and a fake Omarchy install/plugin root. Every stub call is logged to `calls.log`. The real PATH is never used, so real `omarchy`, `hyprctl`, `systemctl` or `cursor-fx` binaries cannot run by accident, and writes outside the sandbox HOME fail. `Desktop.snapshot()` compares every regular file and symlink under HOME before and after operations.

## Negative controls / mutants

The suite's ability to catch regressions was checked with three injected faults (mutants). Each mutant was run in a throwaway git clone, never in the working tree, and was reverted/discarded with the clone:

- Mutant 1: the uninstaller skipped removal of the `.bashrc` fail-effect line → `test_10_uninstall_restores_dotfiles_and_keeps_user_files` failed.
- Mutant 2: `afterburn laptop on` did not set the saver flag → `test_06_heat_quiet_saver_laptop_survive_theme_round_trip` failed.
- Mutant 3: the theme-set hook skipped restoring the previous cursor effect on leaving Afterburn → `test_04_theme_round_trip_and_stale_switches` failed.
