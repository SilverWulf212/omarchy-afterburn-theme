"""Reduced motion (MOTION=reduced): no border spin, cursor animation or fail flash; colour stays."""
import os
import shutil
import unittest

from support import REPO, Sandbox

HOOK = REPO / "extras" / "afterburn-theme-set-hook"
CURSOR_FX = r'''#!/bin/bash
echo "cursor-fx $*" >> "$SB/calls.log"
cfg="$HOME/.config/ghostty/config"
case ${1:-} in
  off) sed -i '/config-file.*cursor-effects\//d' "$cfg" ;;
  "") exit 0 ;;
  *) sed -i '/config-file.*cursor-effects\//d' "$cfg"; echo "config-file = cursor-effects/$1.conf" >> "$cfg" ;;
esac
'''


class MotionCliTests(unittest.TestCase):
    def setUp(self):
        self.sb = Sandbox()
        self.addCleanup(self.sb.cleanup)
        (self.sb.home / ".local/state/omarchy/current/theme").mkdir(parents=True)
        (self.sb.bin / "cursor-fx").write_text(CURSOR_FX)
        (self.sb.bin / "cursor-fx").chmod(0o755)
        self.sb.write_state_text(self.sb.home / ".config/ghostty/config", "config-file = cursor-effects/aurora.conf\n")

    def lua(self):
        return (self.sb.home / ".local/state/omarchy/current/theme/hyprland.lua").read_text()

    def effect(self):
        text = (self.sb.home / ".config/ghostty/config").read_text()
        return text.split("cursor-effects/")[1].split(".")[0] if "cursor-effects/" in text else "off"

    def test_motion_key_validation_and_apply(self):
        self.assertIn("MOTION=full", self.sb.afterburn("get").stdout)
        self.assertNotEqual(self.sb.afterburn("set", "MOTION", "sometimes").returncode, 0)
        r = self.sb.afterburn("set", "MOTION", "reduced")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("motion-reduced", self.lua())
        self.assertIn('leaf = "borderangle", enabled = false', self.lua())
        self.assertEqual(self.effect(), "off")
        self.assertIn("motion:   reduced", self.sb.afterburn("status").stdout)
        r = self.sb.afterburn("set", "MOTION", "full")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("motion-reduced", self.lua())
        self.assertEqual(self.effect(), "embers")
        self.assertIn("motion:   full", self.sb.afterburn("status").stdout)

    def test_hook_skips_cursor_animation_and_leaving_restores_user_effect(self):
        self.sb.write_state_text(self.sb.home / ".config/afterburn/afterburn.conf", "MOTION=reduced\n")
        cur = self.sb.home / ".local/state/omarchy/current"
        self.sb.write_state_text(cur / "theme.name", "afterburn\n")
        r = self.sb.run(["/bin/bash", str(HOOK), "afterburn"])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.effect(), "off")
        self.assertEqual((self.sb.state_dir / "prev-cursor-fx").read_text().strip(), "aurora")
        self.assertEqual((self.sb.state_dir / "cursor-fx-set").read_text().strip(), "off")
        self.assertIn("motion-reduced", self.lua())
        # Leaving Afterburn gives the user's own effect back despite reduced motion.
        self.sb.write_state_text(cur / "theme.name", "tokyo-night\n")
        r = self.sb.run(["/bin/bash", str(HOOK), "tokyo-night"])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.effect(), "aurora")


class MotionFlashTests(unittest.TestCase):
    def test_bash_flash_is_silent_when_motion_is_reduced(self):
        from test_fail_flash import interactive
        sb = Sandbox()
        self.addCleanup(sb.cleanup)
        sb.write_state_text(sb.home / ".config/afterburn/afterburn.conf", "MOTION=reduced\n")
        out = interactive(sb, ["false\n"])
        self.assertNotIn("\x1b[2K", "".join(out[1:]))

    @unittest.skipUnless(shutil.which("zsh"), "zsh not installed")
    def test_zsh_flash_is_silent_when_motion_is_reduced(self):
        from test_fail_flash_zsh import interactive
        sb = Sandbox()
        self.addCleanup(sb.cleanup)
        sb.write_state_text(sb.home / ".config/afterburn/afterburn.conf", "MOTION=reduced\n")
        out = interactive(sb, ["false\n"])
        self.assertNotIn("\x1b[2K", "".join(out[1:]))


if __name__ == "__main__":
    unittest.main()
