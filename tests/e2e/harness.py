"""End-to-end harness: a throwaway desktop with real theme files, real shells and an isolated HOME.

Only the desktop boundary is shimmed. The theme is installed from a local git clone, and the fake
`omarchy theme set` runs the installed theme-set hook like Omarchy does. Anything outside the sandbox
is denied by the restricted PATH.
"""
import os
import pathlib
import shutil
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from support import REPO, Sandbox, STUBS  # noqa: E402

OMARCHY = r'''#!/bin/bash
echo "omarchy $*" >> "$SB/calls.log"
case "$1 $2" in
  "font current") cat "$SB/font" 2>/dev/null ;;
  "font set") printf '%s\n' "$3" > "$SB/font" ;;
  "theme set")
    name=$3
    cur="$HOME/.local/state/omarchy/current"
    mkdir -p "$cur"
    printf '%s\n' "$name" > "$cur/theme.name"
    dest="$HOME/.config/omarchy/themes/$name"
    [[ -d $dest ]] || { mkdir -p "$dest/backgrounds"; cp "$HOME/.config/omarchy/themes/afterburn/colors.toml" "$dest/colors.toml"; }
    rm -rf "$cur/theme" && ln -s "$dest" "$cur/theme"
    first=$(find -L "$dest/backgrounds" -maxdepth 1 -type f \( -name '*.jpg' -o -name '*.png' \) 2>/dev/null | sort | head -1)
    [[ -n $first ]] && ln -sfn "$first" "$cur/background"
    hook="$HOME/.config/omarchy/hooks/theme-set.d/50-afterburn-extras"
    if [[ -x $hook ]]; then "$hook" "$name" >> "$SB/hook.log" 2>&1 || true; fi
    ;;
  "default terminal")
    list="$HOME/.config/xdg-terminals.list"
    mkdir -p "$(dirname "$list")"
    grep -qxF "$3.desktop" "$list" 2>/dev/null || printf '%s.desktop\n' "$3" >> "$list"
    ;;
  "hook install")
    mkdir -p "$HOME/.config/omarchy/hooks/theme-set.d"
    cp "$4" "$HOME/.config/omarchy/hooks/theme-set.d/afterburn-theme-set-hook"
    ;;
esac
exit 0
'''


CURSOR_FX = r'''#!/bin/bash
echo "cursor-fx $*" >> "$SB/calls.log"
case "$1" in
  subtle|signal|"") exit 0 ;;
  off) sed -i '/config-file[[:space:]]*=[[:space:]]*.*cursor-effects\//d' "$HOME/.config/ghostty/config" ;;
  *)
    sed -i '/config-file[[:space:]]*=[[:space:]]*.*cursor-effects\//d' "$HOME/.config/ghostty/config"
    printf 'config-file = cursor-effects/%s.conf\n' "$1" >> "$HOME/.config/ghostty/config"
    ;;
esac
exit 0
'''

BG_SET = r'''#!/bin/bash
echo "omarchy-theme-bg-set $*" >> "$SB/calls.log"
ln -sfn "$1" "$HOME/.local/state/omarchy/current/background"
'''


class Desktop(Sandbox):
    """Sandbox plus a git-cloned installed theme and an Omarchy-like theme setter."""

    def __init__(self):
        super().__init__()
        self.theme = self.home / ".config" / "omarchy" / "themes" / "afterburn"
        if self.theme.is_symlink():
            self.theme.unlink()
        subprocess.run(["git", "clone", "-q", "--no-hardlinks", str(REPO), str(self.theme)], check=True,
                       env={"PATH": os.environ["PATH"], "HOME": str(self.root)})
        (self.bin / "omarchy").write_text(OMARCHY)
        (self.bin / "omarchy").chmod(0o755)
        (self.bin / "cursor-fx").write_text(CURSOR_FX)
        (self.bin / "omarchy-theme-bg-set").write_text(BG_SET)
        for name in ("cursor-fx", "omarchy-theme-bg-set"):
            (self.bin / name).chmod(0o755)
        self.hook = self.home / ".config" / "omarchy" / "hooks" / "theme-set.d" / "50-afterburn-extras"
        self.ghostty = self.home / ".config" / "ghostty" / "config"
        self.ghostty.parent.mkdir(parents=True, exist_ok=True)
        self.ghostty.write_text("# user ghostty config\n")
        (self.home / ".bashrc").write_text("export USER_BASHRC=1\n")
        (self.home / ".zshrc").write_text("export USER_ZSHRC=1\n")
        self.write_state_text(self.root / "font", "JetBrainsMono Nerd Font\n")

    def install(self, **extra):
        return self.run(["/bin/bash", str(self.theme / "extras" / "install.sh"), "--yes"], **extra)

    def uninstall(self, *args, **extra):
        return self.run(["/bin/bash", str(self.theme / "extras" / "uninstall.sh"), *args], **extra)

    def hook_run(self, theme, **extra):
        return self.run(["/bin/bash", str(self.hook), theme], **extra)

    def switch(self, theme, *, run_hook=True, **extra):
        self.write_state_text(self.home / ".local/state/omarchy/current/theme.name", theme)
        if run_hook and self.hook.exists():
            return self.hook_run(theme, **extra)
        return None

    def cli(self, *args, **extra):
        return self.run([str(self.home / ".local" / "bin" / "afterburn"), *args], **extra)

    def snapshot(self):
        """Every regular file and symlink under HOME, keyed by relative path."""
        out = {}
        for p in sorted(self.home.rglob("*")):
            rel = str(p.relative_to(self.home))
            if p.is_symlink():
                out[rel] = ("link", os.readlink(p))
            elif p.is_file():
                out[rel] = ("file", p.read_bytes())
        return out

    def call_lines(self, prefix):
        return [line for line in self.call_log() if line.startswith(prefix)]
