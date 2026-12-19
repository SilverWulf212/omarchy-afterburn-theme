"""Edition identity tests: prove editions differ by more than colour (colorblind-safe identity).

Each edition must be recognisable without seeing its accent colour: a unique cursor effect,
a unique tagline, varied lock-screen ember motion, its own live wallpaper loop and a preview.
"""
import json
import re
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EDITIONS = ["cyber", "lite", "overdrive", "phantom", "redline", "voltage"]


def read_edition_conf(name):
    text = (ROOT / ".editions" / name / "edition.conf").read_text()
    values = {}
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("#"):
            continue
        m = re.match(r"^([A-Z_]+)=(.*)$", line)
        if m:
            value = m.group(2).strip()
            if len(value) >= 2 and value[0] == value[-1] == '"':
                value = value[1:-1]
            values[m.group(1)] = value
    return values


def read_tagline(name):
    conf = (ROOT / ".editions" / name / "edition.conf").read_text()
    colors = (ROOT / ".editions" / name / "colors.toml").read_text()
    m = re.search(r'^TAGLINE="([^"]+)"', conf + "\n" + colors, re.M)
    return m.group(1) if m else ""


def read_accent(name):
    return tomllib.loads((ROOT / ".editions" / name / "colors.toml").read_text()).get("accent", "")


class EditionIdentityTest(unittest.TestCase):
    """Non-color identity: these checks stay meaningful for a colorblind viewer (no colour alone)."""

    def test_cursor_fx_distinct_per_edition(self):
        values = [read_edition_conf(e).get("CURSOR_FX", "") for e in EDITIONS]
        self.assertTrue(all(values), values)
        self.assertEqual(len(set(values)), len(EDITIONS), values)

    def test_taglines_unique_and_non_empty(self):
        tags = [read_tagline(e) for e in EDITIONS]
        self.assertTrue(all(tags), tags)
        self.assertEqual(len(set(tags)), len(EDITIONS), tags)

    def test_ember_style_variety(self):
        styles = [read_edition_conf(e).get("EMBER_STYLE", "") for e in EDITIONS]
        self.assertTrue(all(styles), styles)
        self.assertGreaterEqual(len(set(styles)), 4, styles)

    def test_each_edition_has_preview_png(self):
        for e in EDITIONS:
            p = ROOT / "previews" / f"{e}.png"
            self.assertTrue(p.is_file(), f"missing preview PNG: {p}")

    def test_each_edition_has_live_loop(self):
        for e in EDITIONS:
            loops = list((ROOT / ".editions" / e / "backgrounds").glob("*.mp4"))
            self.assertTrue(loops, f"{e} has no live loop (.mp4)")

    def test_all_edition_names_in_quickstart(self):
        text = (ROOT / "docs" / "QUICKSTART.md").read_text()
        for e in EDITIONS:
            self.assertIn(f"afterburn-{e}", text)

    def test_previews_json_accents_match_colors_toml(self):
        manifest = json.loads((ROOT / "previews" / "previews.json").read_text())
        items = manifest.get("previews", [])
        by_name = {item.get("name"): item for item in items if isinstance(item, dict)}
        for e in EDITIONS:
            self.assertIn(e, by_name, f"previews.json missing edition {e}")
            accent = read_accent(e)
            self.assertTrue(accent, f"{e} colors.toml has no accent")
            self.assertEqual(
                str(by_name[e].get("accent", "")).lower(),
                accent.lower(),
                f"preview accent for {e} does not match colors.toml",
            )


if __name__ == "__main__":
    unittest.main()
