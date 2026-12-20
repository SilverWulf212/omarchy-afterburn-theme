"""The CLI's own extras: version, shell completion, NO_COLOR and live-wallpaper control."""
import os
import pathlib
import pty
import select
import shutil
import subprocess
import tempfile
import time
import unittest

from support import AFTERBURN, REPO, Sandbox

BG_SET = '#!/bin/bash\necho "omarchy-theme-bg-set $*" >> "$SB/calls.log"\n'


def run_colors_in_pty(sb, **env_extra):
    """Run `afterburn colors` on a pseudo-terminal, answer the copy prompt with Enter, return output."""
    master, slave = pty.openpty()
    proc = subprocess.Popen(["/bin/bash", str(AFTERBURN), "colors"], stdin=slave, stdout=slave, stderr=slave,
                            env=sb.env(**env_extra), close_fds=True)
    os.close(slave)
    out = b""
    deadline = time.time() + 8
    try:
        while time.time() < deadline:
            ready, _, _ = select.select([master], [], [], 0.1)
            if ready:
                try:
                    chunk = os.read(master, 4096)
                except OSError:
                    break
                if not chunk:
                    break
                out += chunk
                if b"Pick a number" in out:
                    break
            elif proc.poll() is not None:
                break
        try:
            os.write(master, b"\n")
        except OSError:
            pass
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        while select.select([master], [], [], 0)[0]:
            try:
                chunk = os.read(master, 4096)
            except OSError:
                break
            if not chunk:
                break
            out += chunk
    finally:
        os.close(master)
    return proc.returncode, out.decode(errors="replace")


class VersionTests(unittest.TestCase):
    def setUp(self):
        self.sb = Sandbox()
        self.addCleanup(self.sb.cleanup)

    def test_version_reads_the_repo_version_file(self):
        r = self.sb.afterburn("version")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(r.stdout.strip(), (REPO / "VERSION").read_text().strip())

    def test_version_accepts_long_and_short_flags(self):
        for flag in ("--version", "-V"):
            with self.subTest(flag=flag):
                r = self.sb.afterburn(flag)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertEqual(r.stdout.strip(), (REPO / "VERSION").read_text().strip())

    def test_version_needs_no_installed_theme_or_config(self):
        with tempfile.TemporaryDirectory() as td:
            r = self.sb.run(["/bin/bash", str(AFTERBURN), "version"], HOME=td,
                            PATH="/usr/bin:/bin", XDG_CONFIG_HOME=td, XDG_STATE_HOME=td)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn((REPO / "VERSION").read_text().strip(), r.stdout)

    def test_version_works_through_an_installed_local_bin_symlink(self):
        link = self.sb.home / ".local" / "bin" / "afterburn"
        link.parent.mkdir(parents=True)
        link.symlink_to(AFTERBURN)
        r = self.sb.run(["/bin/bash", str(link), "version"])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(r.stdout.strip(), (REPO / "VERSION").read_text().strip())


class CompletionTests(unittest.TestCase):
    def setUp(self):
        self.sb = Sandbox()
        self.addCleanup(self.sb.cleanup)

    def test_bash_completion_is_valid_bash_and_covers_every_command(self):
        r = self.sb.afterburn("completion", "bash")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("complete -F _afterburn afterburn", r.stdout)
        for word in ("status", "doctor", "apply", "level", "quiet", "saver", "laptop", "colors",
                     "locate", "live", "version", "completion"):
            self.assertIn(word, r.stdout)
        self.assertIn("on off next", r.stdout)
        f = self.sb.root / "afterburn-completion.bash"
        f.write_text(r.stdout)
        chk = self.sb.run(["/bin/bash", "-n", str(f)])
        self.assertEqual(chk.returncode, 0, chk.stderr)

    def test_bash_completion_suggests_commands_and_live_arguments(self):
        r = self.sb.afterburn("completion", "bash")
        f = self.sb.root / "afterburn-completion.bash"
        f.write_text(r.stdout)
        run = lambda words: self.sb.run(
            ["/bin/bash", "-c",
             f'source "{f}"; COMP_WORDS=({words}); COMP_CWORD=$(( ${{#COMP_WORDS[@]}} - 1 )); '
             '_afterburn; printf "%s\\n" "${COMPREPLY[@]}"']).stdout.split()
        self.assertIn("live", run('afterburn l'))
        self.assertEqual(sorted(run('afterburn live ""')), ["next", "normal", "off", "on", "slow", "toggle"])
        self.assertEqual(sorted(run('afterburn motion ""')),
                         ["balanced", "focus", "full", "next", "normal", "reduced", "resume", "slow",
                          "soft", "status", "still", "toggle", "typing", "typing-off", "vivid"])
        self.assertEqual(sorted(run('afterburn level ""')), ["cool", "hot", "normal"])

    def test_zsh_completion_starts_with_compdef_and_lists_commands(self):
        r = self.sb.afterburn("completion", "zsh")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(r.stdout.startswith("#compdef afterburn\n"), r.stdout[:40])
        for word in ("live", "version", "completion", "on off next", "bash zsh"):
            self.assertIn(word, r.stdout)
        if shutil.which("zsh"):
            f = self.sb.root / "_afterburn"
            f.write_text(r.stdout)
            chk = self.sb.run([shutil.which("zsh"), "-n", str(f)])
            self.assertEqual(chk.returncode, 0, chk.stderr)

    def test_completion_rejects_a_missing_or_unknown_shell(self):
        for args in (("completion",), ("completion", "fish")):
            with self.subTest(args=args):
                r = self.sb.afterburn(*args)
                self.assertNotEqual(r.returncode, 0)
                self.assertIn("usage: afterburn completion bash|zsh", r.stderr)
                self.assertEqual(r.stdout, "")


class HelpTests(unittest.TestCase):
    def setUp(self):
        self.sb = Sandbox()
        self.addCleanup(self.sb.cleanup)

    def test_help_lists_version_and_completion(self):
        r = self.sb.afterburn("--help")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("afterburn version", r.stdout)
        self.assertIn("afterburn completion bash|zsh", r.stdout)

    def test_help_lists_live_command(self):
        r = self.sb.afterburn("--help")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("afterburn live on|off|next", r.stdout)


class NoColorTests(unittest.TestCase):
    def setUp(self):
        self.sb = Sandbox()
        self.addCleanup(self.sb.cleanup)

    def test_colors_tty_swatches_are_truecolor_without_no_color(self):
        rc, out = run_colors_in_pty(self.sb)
        self.assertEqual(rc, 0, out)
        self.assertIn("\x1b[48;2;", out)
        self.assertIn("#f59145", out)

    def test_colors_tty_swatches_drop_ansi_when_no_color_is_set(self):
        rc, out = run_colors_in_pty(self.sb, NO_COLOR="1")
        self.assertEqual(rc, 0, out)
        self.assertNotIn("\x1b[", out)
        self.assertIn("#f59145", out)
        self.assertIn("accent", out)

    def test_installer_honours_no_color(self):
        r = self.sb.install(NO_COLOR="1")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("\x1b[", r.stdout + r.stderr)
        self.assertIn("✓", r.stdout)

    def test_installer_keeps_colour_when_no_color_is_unset(self):
        r = self.sb.install()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("\x1b[38;2;245;145;69m", r.stdout)


class SparkSettingTests(unittest.TestCase):
    def setUp(self):
        self.sb = Sandbox()
        self.addCleanup(self.sb.cleanup)
        (self.sb.home / ".local/state/omarchy/current/theme").mkdir(parents=True)

    def conf(self):
        return (self.sb.home / ".config/afterburn/afterburn.conf").read_text()

    def test_set_accepts_the_sparks_fail_fx_and_saves_it(self):
        r = self.sb.afterburn("set", "FAIL_FX", "sparks")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertRegex(self.conf(), r"(?m)^FAIL_FX=sparks\b")

    def test_set_rejects_an_unknown_fail_fx_and_lists_sparks(self):
        r = self.sb.afterburn("set", "FAIL_FX", "nebula")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("bad value for FAIL_FX", r.stderr)
        self.assertIn("sparks", r.stderr)

    def test_default_conf_and_usage_advertise_sparks(self):
        self.assertEqual(self.sb.afterburn("get", "FAIL_FX").returncode, 0)
        self.assertIn("sparks", self.conf())
        self.assertIn("sparks", self.sb.afterburn("set", "FAIL_FX", "nope").stderr)


class LiveWallpaperTests(unittest.TestCase):
    def setUp(self):
        self.sb = Sandbox()
        self.addCleanup(self.sb.cleanup)
        bg = self.sb.bin / "omarchy-theme-bg-set"
        bg.write_text(BG_SET)
        bg.chmod(0o755)
        self.current = self.sb.home / ".local/state/omarchy/current"
        (self.current / "theme").symlink_to(REPO)

    def set_bg(self, name):
        link = self.current / "background"
        if link.is_symlink() or link.exists():
            link.unlink()
        target = self.current / "theme/backgrounds" / name
        self.assertTrue(target.is_file(), f"missing fixture background {name}")
        link.symlink_to(target)

    def make_theme(self, theme, names):
        root = self.sb.home / ".config/omarchy/themes" / theme
        (root / "backgrounds").mkdir(parents=True)
        for name in names:
            (root / "backgrounds" / name).write_text(name)
        link = self.current / "theme"
        if link.is_symlink() or link.exists():
            link.unlink()
        link.symlink_to(root)
        self.sb.write_state_text(self.current / "theme.name", theme)
        return root

    def bg_calls(self):
        return [c for c in self.sb.call_log() if c.startswith("omarchy-theme-bg-set ")]

    def run_live(self, action, *args, **extra):
        r = self.sb.afterburn("live", action, *args, **extra)
        return r

    def test_live_on_maps_each_base_still_to_its_live_loop(self):
        pairs = {
            "1-horizon.jpg": "9-horizon-live.mp4",
            "4-nozzle.jpg": "7-nozzle-live.mp4",
            "6-ember.jpg": "8-ember-live.mp4",
            "cyber-phosphor-path.jpg": "cyber-phosphor-path-live.mp4",
        }
        for still, loop in pairs.items():
            with self.subTest(still=still):
                self.sb.calls.write_text("")
                self.set_bg(still)
                r = self.run_live("on")
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertEqual(self.bg_calls(), [f"omarchy-theme-bg-set {REPO / 'backgrounds' / loop}"])
                self.assertIn(f"live: on ({loop})", r.stdout)

    def test_live_off_returns_each_base_loop_to_its_still(self):
        pairs = {
            "9-horizon-live.mp4": "1-horizon.jpg",
            "7-nozzle-live.mp4": "4-nozzle.jpg",
            "8-ember-live.mp4": "6-ember.jpg",
            "cyber-phosphor-path-live.mp4": "cyber-phosphor-path.jpg",
        }
        for loop, still in pairs.items():
            with self.subTest(loop=loop):
                self.sb.calls.write_text("")
                self.set_bg(loop)
                r = self.run_live("off")
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertEqual(self.bg_calls(), [f"omarchy-theme-bg-set {REPO / 'backgrounds' / still}"])
                self.assertIn(f"live: off ({still})", r.stdout)

    def test_live_next_steps_through_base_loops_and_wraps(self):
        self.set_bg("8-ember-live.mp4")
        r = self.run_live("next")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.bg_calls(), [f"omarchy-theme-bg-set {REPO / 'backgrounds/9-horizon-live.mp4'}"])

        self.sb.calls.write_text("")
        self.set_bg("voltage-resonance-live.mp4")
        r = self.run_live("next")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.bg_calls(), [f"omarchy-theme-bg-set {REPO / 'backgrounds/7-nozzle-live.mp4'}"])

    def test_live_next_from_a_still_starts_at_the_first_loop(self):
        self.set_bg("4-nozzle.jpg")
        r = self.run_live("next")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.bg_calls(), [f"omarchy-theme-bg-set {REPO / 'backgrounds/7-nozzle-live.mp4'}"])

    def test_edition_theme_uses_its_own_signature_loop_and_default_still(self):
        root = self.make_theme("afterburn-cyber", ["1-horizon.jpg", "live-phosphor-path.mp4"])
        self.set_bg("1-horizon.jpg")
        r = self.run_live("on")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.bg_calls(), [f"omarchy-theme-bg-set {root.resolve() / 'backgrounds/live-phosphor-path.mp4'}"])

        self.sb.calls.write_text("")
        self.set_bg("live-phosphor-path.mp4")
        r = self.run_live("off")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.bg_calls(), [f"omarchy-theme-bg-set {root.resolve() / 'backgrounds/1-horizon.jpg'}"])

    def test_lite_loop_returns_to_its_heat_shield_still(self):
        root = self.make_theme("afterburn-lite", ["1-horizon.jpg", "8-heat-shield.jpg", "live-heat-shield.mp4"])
        self.set_bg("live-heat-shield.mp4")
        r = self.run_live("off")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.bg_calls(), [f"omarchy-theme-bg-set {root.resolve() / 'backgrounds/8-heat-shield.jpg'}"])

    def test_single_loop_edition_stays_put_on_next(self):
        self.make_theme("afterburn-cyber", ["1-horizon.jpg", "live-phosphor-path.mp4"])
        self.set_bg("live-phosphor-path.mp4")
        r = self.run_live("next")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("already live", r.stdout)
        self.assertEqual(self.bg_calls(), [])

    def test_live_on_off_are_idempotent_without_calling_the_setter(self):
        self.set_bg("4-nozzle.jpg")
        r = self.run_live("off")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("already on a still", r.stdout)
        self.set_bg("7-nozzle-live.mp4")
        r = self.run_live("on")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("already live", r.stdout)
        self.assertEqual(self.bg_calls(), [])

    def test_live_rejects_unknown_action_and_non_afterburn_theme(self):
        r = self.run_live("sideways")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("usage: afterburn live on|off|next", r.stderr)
        self.sb.write_state_text(self.current / "theme.name", "omarchy")
        r = self.run_live("on")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("Afterburn themes", r.stderr)
        self.assertEqual(self.bg_calls(), [])

    def test_live_on_and_next_fail_cleanly_without_loops(self):
        root = self.make_theme("afterburn-empty", ["1-horizon.jpg"])
        self.set_bg("1-horizon.jpg")
        for action in ("on", "next"):
            with self.subTest(action=action):
                r = self.run_live(action)
                self.assertNotEqual(r.returncode, 0)
                self.assertIn("no live loops", r.stderr)
        self.assertEqual(self.bg_calls(), [])
        self.assertTrue((root / "backgrounds/1-horizon.jpg").is_file())

    def test_live_reports_a_missing_wallpaper_setter(self):
        (self.sb.bin / "omarchy-theme-bg-set").unlink()
        self.set_bg("4-nozzle.jpg")
        r = self.run_live("on")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("omarchy-theme-bg-set not found", r.stderr)
        self.assertEqual(self.bg_calls(), [])


if __name__ == "__main__":
    unittest.main()
