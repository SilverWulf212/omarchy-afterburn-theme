"""v3 CLI surface: afterburn editions, completion and status motion."""
import json
import unittest

from support import REPO, Sandbox


class EditionsCommandTests(unittest.TestCase):
    def setUp(self):
        self.sb = Sandbox()
        self.addCleanup(self.sb.cleanup)
        current = self.sb.home / ".local/state/omarchy/current"
        self.sb.write_state_text(current / "theme.name", "afterburn-cyber\n")
        (current / "theme").mkdir(parents=True)
        themes = self.sb.home / ".config/omarchy/themes"
        for e in ("cyber", "lite", "overdrive", "phantom", "redline", "voltage"):
            (themes / f"afterburn-{e}").mkdir(parents=True, exist_ok=True)

    def test_editions_plain_lists_all_six_with_active_marker(self):
        r = self.sb.afterburn("editions")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for name in ("afterburn", "afterburn-cyber", "afterburn-lite", "afterburn-overdrive",
                     "afterburn-phantom", "afterburn-redline", "afterburn-voltage"):
            self.assertIn(name, r.stdout)
        active = [line for line in r.stdout.splitlines() if line.lstrip().startswith("●")]
        self.assertEqual(len(active), 1, r.stdout)
        self.assertIn("afterburn-cyber", active[0])
        self.assertIn("Acid green. The grid is listening.", r.stdout)
        self.assertNotIn("\x1b[", r.stdout)

    def test_editions_json_is_valid_and_matches_config(self):
        r = self.sb.afterburn("editions", "--json")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        data = json.loads(r.stdout)
        self.assertEqual(data["active"], "afterburn-cyber")
        self.assertEqual(len(data["editions"]), 7)
        by = {e["name"]: e for e in data["editions"]}
        self.assertEqual(by["afterburn-cyber"]["accent"], "#54f545")
        self.assertEqual(by["afterburn-cyber"]["cursor_fx"], "cyber")
        self.assertEqual(by["afterburn-cyber"]["ember_style"], "fall")
        self.assertTrue(by["afterburn-cyber"]["active"])
        self.assertTrue(by["afterburn"]["installed"])   # sandbox links the base theme into themes/
        self.assertTrue(by["afterburn-cyber"]["installed"])
        self.assertEqual(by["afterburn"]["accent"], "#f59145")
        self.assertEqual(by["afterburn"]["cursor_fx"], "embers")
        self.assertEqual(by["afterburn"]["rotate"], "slow")
        self.assertEqual(by["afterburn"]["ember_style"], "rise")

    def test_editions_rejects_unknown_option(self):
        r = self.sb.afterburn("editions", "--bogus")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("usage: afterburn editions [--json]", r.stderr)

    def test_completion_and_help_list_editions(self):
        bash = self.sb.afterburn("completion", "bash").stdout
        zsh = self.sb.afterburn("completion", "zsh").stdout
        self.assertIn("editions", bash)
        self.assertIn("--json", bash)
        self.assertIn("editions", zsh)
        self.assertIn("editions:list Afterburn editions", zsh)
        self.assertIn("afterburn editions", self.sb.afterburn("help").stdout)

    def test_status_reports_motion_mode(self):
        r = self.sb.afterburn("status")
        self.assertEqual(r.returncode, 0)
        self.assertIn("motion:   full", r.stdout)
        self.assertEqual(self.sb.afterburn("set", "MOTION", "reduced").returncode, 0)
        self.assertIn("motion:   reduced", self.sb.afterburn("status").stdout)


if __name__ == "__main__":
    unittest.main()
