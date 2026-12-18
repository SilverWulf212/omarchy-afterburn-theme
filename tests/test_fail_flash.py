import os
import pty
import select
import time
import unittest

from support import REPO, Sandbox

FAIL_BASH = REPO / "extras" / "afterburn-fail.bash"


# Every flash frame starts with an erase-line escape; the glyph itself is not in every frame.
def interactive(sb, keys, histcontrol="ignoreboth", after="", conf=True, env_extra=None):
    """Run a real interactive bash in a pty; return the output after sourcing, then after each key line.
    conf: the subtle pack's afterburn.conf exists (install writes it; uninstall renames it)."""
    c = sb.home / ".config/afterburn/afterburn.conf"
    if conf and not c.exists():
        sb.write_state_text(c, "")
    env = sb.env(HISTCONTROL=histcontrol, PS1="PRMT> ", **(env_extra or {}))
    pid, fd = pty.fork()
    if pid == 0:
        os.execve(str(sb.bin / "bash"), ["bash", "--norc", "--noprofile", "-i"], env)

    def read():
        """Everything up to the next prompt (which prints after PROMPT_COMMAND), at most 5 s."""
        out = b""
        end = time.monotonic() + 5
        while not out.endswith(b"PRMT> ") and (left := end - time.monotonic()) > 0:
            if select.select([fd], [], [], left)[0]:
                try:
                    chunk = os.read(fd, 65536)
                except OSError:
                    break
                if not chunk:
                    break
                out += chunk
        return out.decode(errors="replace")

    read()
    os.write(fd, f"source {FAIL_BASH}{after}\n".encode())
    seen = [read()]   # [0] = what the first prompt after sourcing printed
    for k in keys:
        os.write(fd, k.encode())
        seen.append(read())
    os.write(fd, b"exit\n")
    os.waitpid(pid, 0)
    return seen


class FailFlashTests(unittest.TestCase):
    def flashes(self, keys, **kw):
        sb = Sandbox()
        self.addCleanup(sb.cleanup)
        return ["\x1b[2K" in out for out in interactive(sb, keys, **kw)[1:]]

    def test_empty_enter_after_a_failure_does_not_replay(self):
        self.assertEqual(self.flashes(["false\n", "\n", "\n", "true\n"]), [True, False, False, False])

    def test_same_failing_command_twice_still_flashes_with_ignoredups(self):
        # Omarchy sets HISTCONTROL=ignoreboth: the second `false` is not a new history entry.
        self.assertEqual(self.flashes(["false\n", "false\n"]), [True, True])
        self.assertEqual(self.flashes(["false\n", "false\n"], histcontrol="ignoreboth:erasedups"), [True, True])

    def theme_flashes(self, theme):
        sb = Sandbox()
        self.addCleanup(sb.cleanup)
        name = sb.home / ".local/state/omarchy/current/theme.name"
        if theme is None:
            name.unlink()
        else:
            sb.write_state_text(name, theme + "\n")
        return ["\x1b[2K" in out for out in interactive(sb, ["false\n"])[1:]]

    def test_flashes_on_afterburn_and_its_editions(self):
        self.assertEqual(self.theme_flashes("afterburn"), [True])
        self.assertEqual(self.theme_flashes("afterburn-redline"), [True])

    def test_no_flash_on_other_themes(self):  # issue #5 follow-up
        self.assertEqual(self.theme_flashes("nord"), [False])
        self.assertEqual(self.theme_flashes("afterburnish"), [False])
        self.assertEqual(self.theme_flashes(None), [False])

    def test_first_prompt_does_not_flash(self):
        sb = Sandbox()
        self.addCleanup(sb.cleanup)
        # the line that installs the hook ends with $? = 1, as when the last line of a bashrc fails
        out = interactive(sb, [], after="; false")[0]
        self.assertNotIn("\x1b[2K", out)

    def test_fail_fx_off_plays_nothing(self):
        sb = Sandbox()
        self.addCleanup(sb.cleanup)
        sb.write_state_text(sb.home / ".config/afterburn/afterburn.conf", "FAIL_FX=off\n")
        self.assertEqual(["\x1b[2K" in out for out in interactive(sb, ["false\n", "true\n"])[1:]], [False, False])

    def test_open_shells_stop_flashing_after_uninstall(self):  # Codex review C5
        sb = Sandbox()
        self.addCleanup(sb.cleanup)
        conf = sb.home / ".config/afterburn/afterburn.conf"
        out = interactive(sb, ["false\n", f"mv {conf} {conf}.bak\n", "false\n"])[1:]
        self.assertEqual(["\x1b[2K" in o for o in out], [True, False, False])

    def play_output(self, fx, env_extra=None, palette=None):
        sb = Sandbox()
        self.addCleanup(sb.cleanup)
        sb.write_state_text(sb.home / ".config/afterburn/afterburn.conf", f"FAIL_FX={fx}\n")
        if palette is not None:
            sb.write_state_text(sb.home / ".local/state/afterburn/palette.env", palette)
        return interactive(sb, ["false\n"], env_extra=env_extra)[1]

    def test_truecolor_terminals_keep_24bit_output(self):
        out = self.play_output("burn", env_extra={"COLORTERM": "truecolor"})
        self.assertIn("\x1b[38;2;255;196;138m", out)
        self.assertIn("\x1b[38;2;255;90;31m", out)
        self.assertNotIn("38;5;", out)

    def test_256_color_fallback_uses_nearest_afterburn_palette_colors(self):
        # No COLORTERM (or an empty one) means no truecolor: base FLARE/EMBER/RUST/ASH map to xterm 222/202/94/240.
        out = self.play_output("burn", env_extra={"COLORTERM": ""})
        for n in (222, 202, 94, 240):
            self.assertIn(f"\x1b[38;5;{n}m", out)
        self.assertNotIn("38;2;", out)

    def test_256_color_fallback_maps_palette_overrides(self):
        palette = "FLARE=ffffff\nEMBER=000000\nRUST=ff0000\nASH=808080\n"
        out = self.play_output("burn", env_extra={"COLORTERM": ""}, palette=palette)
        for n in (231, 16, 196, 244):
            self.assertIn(f"\x1b[38;5;{n}m", out)
        # The same overrides still use truecolor on a capable terminal.
        tc = self.play_output("burn", env_extra={"COLORTERM": "24bit"}, palette=palette)
        self.assertIn("\x1b[38;2;255;0;0m", tc)
        self.assertNotIn("38;5;", tc)

    def test_changing_colorterm_recomputes_the_cached_palette(self):
        sb = Sandbox()
        self.addCleanup(sb.cleanup)
        seen = interactive(sb, ["false\n", "unset COLORTERM\n", "false\n"], env_extra={"COLORTERM": "truecolor"})
        self.assertIn("\x1b[38;2;", seen[1])
        self.assertNotIn("\x1b[38;5;", seen[1])
        self.assertIn("\x1b[38;5;", seen[3])
        self.assertNotIn("\x1b[38;2;", seen[3])

    def test_fail_fx_sparks_plays_ember_sparks(self):
        out = self.play_output("sparks", env_extra={"COLORTERM": "truecolor"})
        self.assertIn("\x1b[2K", out)
        self.assertTrue(any(ch in out for ch in "✦✧·⋅"), out[-200:])
        self.assertIn("\x1b[38;2;255;196;138m", out)   # flare colour starts the sparks
        self.assertIn("\x1b[38;2;94;91;85m", out)      # ash cools them

    def test_the_hook_goes_first_in_an_array_or_a_string_also_under_set_u(self):
        sb = Sandbox()
        self.addCleanup(sb.cleanup)
        again = f"unset __AFTERBURN_FAIL_HOOKED; set -u; source {FAIL_BASH}; declare -p PROMPT_COMMAND; set +u\n"
        out = interactive(sb, ["PROMPT_COMMAND=(mine); " + again, "unset PROMPT_COMMAND; " + again,
                               "PROMPT_COMMAND=mine; " + again])[1:]
        self.assertIn('declare -a PROMPT_COMMAND=([0]="__afterburn_fail_hook" [1]="mine")', out[0])
        self.assertIn('declare -- PROMPT_COMMAND="__afterburn_fail_hook"', out[1])
        self.assertIn('declare -- PROMPT_COMMAND="__afterburn_fail_hook; mine"', out[2])
        self.assertNotIn("unbound variable", "".join(out))


if __name__ == "__main__":
    unittest.main()
