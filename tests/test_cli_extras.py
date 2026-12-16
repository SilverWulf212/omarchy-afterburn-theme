"""The CLI's own extras: version, shell completion, NO_COLOR and live-wallpaper control."""
import os
import pathlib
import shutil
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
        self.assertEqual(sorted(run('afterburn live ""')), ["next", "off", "on"])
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


if __name__ == "__main__":
    unittest.main()
