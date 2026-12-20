"""Motion v4 manifests, budgets and delivered copies stay in sync."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAMES = ["horizon", "nozzle", "ember", "cyber", "voltage", "overdrive", "redline", "phantom", "lite"]


class MotionAssets(unittest.TestCase):
    def setUp(self):
        self.manifest = json.loads((ROOT / "docs/wallpapers/motion_manifest.json").read_text())
        self.budgets = json.loads((ROOT / "tools/motion_budgets.json").read_text())
        self.verification = {e["loop"]: e for e in json.loads((ROOT / "docs/wallpapers/verification.json").read_text())}

    def test_manifest_lists_nine_programs_with_layers_and_protected_zones(self):
        loops = self.manifest["loops"]
        self.assertEqual(set(loops), set(NAMES))
        for name in NAMES:
            spec = loops[name]
            self.assertGreaterEqual(len(spec["layers"]), 5, name)
            self.assertTrue(spec["focal"], name)
            self.assertTrue(spec["protected_boxes"], name)
            self.assertIn(spec["duration_s"], (8, 12))

    def test_every_loop_fits_its_byte_budget_and_objective_caps(self):
        total = 0
        benches = json.loads((ROOT / "docs/wallpapers/motion_bench.json").read_text())["loops"]
        for name in NAMES:
            spec = self.manifest["loops"][name]
            path = ROOT / spec["output"]
            self.assertTrue(path.is_file(), spec["output"])
            size = path.stat().st_size
            total += size
            self.assertEqual(benches[name]["bytes"], size, name)
            self.assertLessEqual(size, self.budgets["max_bytes"][name], name)
            self.assertGreaterEqual(benches[name]["decode_speed_x"], 10, name)
            self.assertLessEqual(benches[name]["frame0_luma_diff"], 12.0, name)
            self.assertLessEqual(benches[name]["protected_max_delta"], 2.0, name)
        self.assertLessEqual(total, self.budgets["total_max_bytes"])

    def test_staged_and_root_copies_match_the_verified_loop(self):
        for name in NAMES:
            spec = self.manifest["loops"][name]
            prim = ROOT / spec["output"]
            data = prim.read_bytes()
            if spec["edition"] == "afterburn":
                continue
            rel = Path(spec["output"]).relative_to(Path("tools/edition-extras") / spec["edition"] / "files")
            staged = ROOT / ".editions" / spec["edition"] / rel
            self.assertEqual(staged.read_bytes(), data, f"{name}: staged copy differs")
            if spec["edition"] != "lite":
                root_copy = ROOT / "backgrounds" / f"{spec['edition']}-{spec['artwork']}-live.mp4"
                self.assertEqual(root_copy.read_bytes(), data, f"{name}: root copy differs")

    def test_verified_boundary_limit_is_tight(self):
        for name in NAMES:
            out = self.manifest["loops"][name]["output"]
            loop = Path(out).name
            entry = self.verification[loop]
            self.assertEqual(entry["repeated_frames"], 0, name)
            self.assertLessEqual(entry["boundary_step"], 1.5, f"{name}: seam {entry['boundary_step']}")


if __name__ == "__main__":
    unittest.main()
