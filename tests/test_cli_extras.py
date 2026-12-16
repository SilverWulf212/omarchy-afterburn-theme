"""The CLI's own extras: version, shell completion, NO_COLOR and live-wallpaper control."""
import os
import pathlib
import tempfile
import unittest

from support import AFTERBURN, REPO, Sandbox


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
                self.assertEqual(r.stdout.strip(), "2.0.9")

    def test_version_needs_no_installed_theme_or_config(self):
        with tempfile.TemporaryDirectory() as td:
            r = self.sb.run(["/bin/bash", str(AFTERBURN), "version"], HOME=td,
                            PATH="/usr/bin:/bin", XDG_CONFIG_HOME=td, XDG_STATE_HOME=td)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("2.0.9", r.stdout)

    def test_version_works_through_an_installed_local_bin_symlink(self):
        link = self.sb.home / ".local" / "bin" / "afterburn"
        link.parent.mkdir(parents=True)
        link.symlink_to(AFTERBURN)
        r = self.sb.run(["/bin/bash", str(link), "version"])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(r.stdout.strip(), "2.0.9")


if __name__ == "__main__":
    unittest.main()
