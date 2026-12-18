"""Visual-theme guarantees: readable edition accents and border motion that follows each edition's ROTATE default."""
import colorsys
import re
import shutil
import subprocess
import tomllib
import unittest

from support import REPO


def luminance(hex_color):
    h = hex_color.lstrip("#")
    rgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(a, b):
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def hue(hex_color):
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return colorsys.rgb_to_hls(r, g, b)[0] * 360


def palette_files():
    return [REPO / "colors.toml"] + sorted((REPO / ".editions").glob("*/colors.toml"))


def read_palette(path):
    return tomllib.loads(path.read_text())


def edition_rotate(edition):
    conf = (REPO / "tools/edition-extras" / edition / "edition.conf").read_text()
    match = re.search(r"^ROTATE=([a-z]+)\s*$", conf, re.M)
    assert match, f"{edition}: no ROTATE default"
    return match.group(1)


class PaletteContrastTests(unittest.TestCase):
    def test_every_edition_foreground_and_accent_clear_wcag_aa(self):
        palettes = palette_files()
        self.assertGreaterEqual(len(palettes), 7)
        for path in palettes:
            palette = read_palette(path)
            name = path.parent.name or "base"
            with self.subTest(edition=name):
                for key in ("foreground", "accent"):
                    ratio = contrast(palette[key], palette["background"])
                    self.assertGreaterEqual(ratio, 4.5, f"{name}: {key} {palette[key]} is {ratio:.2f}:1")

    def test_phantom_and_redline_accents_keep_their_colour_character(self):
        phantom = read_palette(REPO / ".editions/phantom/colors.toml")["accent"]
        redline = read_palette(REPO / ".editions/redline/colors.toml")["accent"]
        self.assertNotEqual(phantom, "#9d45f5")
        self.assertNotEqual(redline, "#e80c1f")
        self.assertTrue(250 <= hue(phantom) <= 290, f"Phantom accent drifted to hue {hue(phantom):.1f}")
        red_hue = hue(redline)
        self.assertTrue(red_hue >= 340 or red_hue <= 10, f"Redline accent drifted to hue {red_hue:.1f}")
        r, g, b = (int(redline.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
        self.assertGreater(r, max(g, b))

    def test_every_palette_colour_is_a_full_six_digit_hex(self):
        for path in palette_files():
            palette = read_palette(path)
            for key in ("background", "foreground", "accent"):
                with self.subTest(edition=path.parent.name or "base", key=key):
                    self.assertRegex(palette[key], r"^#[0-9a-fA-F]{6}$")


class PaletteConsistencyTests(unittest.TestCase):
    def test_lua_and_border_stops_use_the_same_accent_as_colors_toml(self):
        for path in palette_files():
            palette = read_palette(path)
            accent = palette["accent"].lstrip("#")
            lua = (path.parent / "hyprland.lua").read_text()
            with self.subTest(edition=path.parent.name or "base"):
                self.assertIn(f"rgba({accent}ee)", palette["hyprland_active_border"])
                self.assertIn(f"rgba({accent}ee)", lua)
                self.assertIn(f"rgba({accent}55)", lua)


class BorderMotionTests(unittest.TestCase):
    def test_base_hyprland_and_glow_enable_the_slow_border_loop(self):
        expected = 'hl.animation({ leaf = "borderangle", enabled = true, speed = 100, bezier = "linear", style = "loop" })'
        for rel in ("hyprland.lua", "extras/hyprland-glow.lua"):
            with self.subTest(path=rel):
                text = (REPO / rel).read_text()
                self.assertIn(expected, text)

    def test_each_edition_border_animation_matches_its_rotate_default(self):
        speeds = {"slow": "100", "medium": "50", "fast": "25"}
        editions = sorted(p.parent.name for p in (REPO / ".editions").glob("*/colors.toml"))
        self.assertEqual(editions, ["cyber", "lite", "overdrive", "phantom", "redline", "voltage"])
        for edition in editions:
            with self.subTest(edition=edition):
                rotate = edition_rotate(edition)
                lua = (REPO / ".editions" / edition / "hyprland.lua").read_text()
                match = re.search(
                    r'^hl\.animation\(\{ leaf = "borderangle", enabled = (true|false)(?:, speed = (\d+))?', lua, re.M)
                self.assertIsNotNone(match, f"{edition}: no borderangle animation")
                if rotate == "off":
                    self.assertEqual(match.group(1), "false")
                    self.assertIsNone(match.group(2))
                else:
                    self.assertEqual(match.group(1), "true")
                    self.assertEqual(match.group(2), speeds[rotate])

    def test_lite_phantom_redline_ship_a_still_border(self):
        for edition in ("lite", "phantom", "redline"):
            with self.subTest(edition=edition):
                self.assertEqual(edition_rotate(edition), "off")
                lua = (REPO / ".editions" / edition / "hyprland.lua").read_text()
                self.assertIn('hl.animation({ leaf = "borderangle", enabled = false })', lua)

    def test_edition_builder_passes_rotate_into_both_lua_generators(self):
        script = (REPO / "tools/make-editions.sh").read_text()
        self.assertIn("def borderangle_line(rotate):", script)
        self.assertIn("def edition_animation(lua, rotate):", script)
        self.assertIn('"$BASE_ACCENT" "$BG" "$CONF_ROTATE"', script)
        self.assertIn('"$CONF_GLOW_RANGE" "$CONF_ROTATE"', script)
        self.assertIn("lua = edition_animation(lua, sys.argv[11])", script)
        self.assertIn("lua = edition_animation(lua, sys.argv[10])", script)

    def test_all_lua_files_parse_when_luac_is_available(self):
        luac = shutil.which("luac") or shutil.which("luac5.4") or shutil.which("luac5.3")
        if not luac:
            self.skipTest("luac not installed")
        files = sorted(REPO.glob("**/*.lua"))
        files = [p for p in files if ".git" not in p.parts]
        self.assertGreaterEqual(len(files), 12)
        for path in files:
            with self.subTest(path=str(path.relative_to(REPO))):
                r = subprocess.run([luac, "-p", str(path)], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == "__main__":
    unittest.main()
