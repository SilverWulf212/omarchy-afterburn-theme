"""Remembered live wallpaper: opt-in preference, reduced-motion pause/restore, and live off."""
import os
import unittest

from support import REPO, Sandbox

BG_SET = '#!/bin/bash\necho "set $*" >> "$SB/calls.log"\nln -sfn "$1" "$HOME/.local/state/omarchy/current/background"\n'


class LivePreferenceTests(unittest.TestCase):
    def setUp(self):
        self.sb = Sandbox()
        self.addCleanup(self.sb.cleanup)
        bg = self.sb.bin / "omarchy-theme-bg-set"
        bg.write_text(BG_SET); bg.chmod(0o755)
        self.cur = self.sb.home / ".local/state/omarchy/current"
        # A real theme dir with a linked backgrounds folder: `afterburn apply` writes hyprland.lua into
        # the sandbox, never into the repository checkout.
        (self.cur / "theme").mkdir(parents=True)
        (self.cur / "theme/backgrounds").symlink_to(REPO / "backgrounds")
        (self.cur / "background").symlink_to(REPO / "backgrounds/1-horizon.jpg")

    def bg(self):
        return os.path.basename(os.path.realpath(self.cur / "background"))

    def state(self, name):
        return (self.sb.state_dir / name).exists()

    def test_on_remembers_and_off_clears_preference(self):
        r = self.sb.afterburn("live", "on")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.bg(), "9-horizon-live.mp4")
        self.assertTrue(self.state("live-pref"))
        r = self.sb.afterburn("live", "off")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.bg(), "1-horizon.jpg")
        self.assertFalse(self.state("live-pref"))
        self.assertFalse(self.state("live-paused"))

    def test_shared_loop_returns_to_the_starting_still(self):
        link = self.cur / "background"
        link.unlink()
        link.symlink_to(REPO / "backgrounds/2-prompt.jpg")
        for action in ("normal", "reduced", "full", "still"):
            result = self.sb.afterburn("motion", action)
            self.assertEqual(result.returncode, 0, result.stderr)
            expected = "2-prompt.jpg" if action in ("still", "reduced") else "7-nozzle-live.mp4"
            self.assertEqual(self.bg(), expected)
        self.assertFalse(self.state("live-origin"))

    def test_reduced_motion_pauses_loop_and_full_restores_it(self):
        self.sb.afterburn("live", "on")
        r = self.sb.afterburn("set", "MOTION", "reduced")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.bg(), "1-horizon.jpg")
        self.assertTrue(self.state("live-paused"))
        r = self.sb.afterburn("live", "on")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("motion is reduced", r.stderr)
        self.assertEqual(self.bg(), "1-horizon.jpg")
        r = self.sb.afterburn("set", "MOTION", "full")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.bg(), "9-horizon-live.mp4")
        self.assertFalse(self.state("live-paused"))

    def test_without_preference_reduced_motion_never_touches_a_manual_loop(self):
        # A user who started a loop by hand before this release: live-pref exists after their next `live`;
        # without live-pref, changing MOTION must not swap their wallpaper.
        bg = self.sb.bin / "omarchy-theme-bg-set"
        bg.write_text('#!/bin/bash\nln -sfn "$1" "$HOME/.local/state/omarchy/current/background"\n'); bg.chmod(0o755)
        (self.cur / "background").unlink()
        (self.cur / "background").symlink_to(REPO / "backgrounds/9-horizon-live.mp4")
        r = self.sb.afterburn("set", "MOTION", "reduced")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.bg(), "9-horizon-live.mp4")
        self.assertFalse(self.state("live-paused"))


if __name__ == "__main__":
    unittest.main()
