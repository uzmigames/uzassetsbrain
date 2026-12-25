import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ue_variants as uv  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402


class Variants(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        for k in ("BaseColor", "Normal", "ORM", "Opacity"):
            (self.tmp / f"{k}.png").write_bytes(b"x")
        dye = np.zeros((10, 10, 4), np.uint8)
        dye[:, :5, 0] = 255                                  # left half R, right half nothing
        Image.fromarray(dye, "RGBA").save(self.tmp / "DyeMask.png")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def spec(self, **kw):
        s = {"name": "Fixture", "set": "Outfit", "namespace": "/Game/PipelineChecks/ColourVariants/t1", "out": "out",
             "textures": {k: f"{k}.png" for k in ("BaseColor", "Normal", "ORM", "DyeMask")},
             "variants": [{"name": "V1", "tints": {"R": [200, 40, 40]}}],
             "probe_points": [{"name": "left", "uv": [0.25, 0.5]}, {"name": "right", "uv": [0.75, 0.5]}]}
        s.update(kw)
        return s

    def test_srgb_to_linear(self):
        self.assertEqual(uv.srgb_to_linear(0), 0.0)
        self.assertAlmostEqual(uv.srgb_to_linear(255), 1.0)
        self.assertAlmostEqual(uv.srgb_to_linear(128), 0.2158605, places=6)

    def test_untinted_channels_are_white(self):
        t = uv.linear_tints({"G": [255, 0, 0]})
        self.assertEqual(t["Tint_R"], [1.0, 1.0, 1.0, 1.0])
        self.assertEqual(t["Tint_G"], [1.0, 0.0, 0.0, 1.0])
        with self.assertRaises(uv.VariantError):
            uv.linear_tints({"R": [300, 0, 0]})

    def test_expected_math_neutral_and_per_channel(self):
        base = [0.4, 0.5, 0.6]
        neutral = uv.linear_tints({})
        self.assertEqual(uv.expected_linear(base, [1, 1, 1, 1], neutral), base)
        tints = uv.linear_tints({"R": [255, 0, 0]})
        self.assertEqual(uv.expected_linear(base, [0, 1, 0, 0], tints), base)       # mask outside R: unchanged
        self.assertEqual(uv.expected_linear(base, [1, 0, 0, 0], tints), [0.4, 0.0, 0.0])

    def test_validate_resolves_and_refuses(self):
        cfg = uv.validate(self.spec(), self.tmp)
        self.assertEqual(cfg["variants"][0]["params"]["Tint_G"], [1.0, 1.0, 1.0, 1.0])
        self.assertTrue(Path(cfg["textures"]["DyeMask"]).is_absolute())
        bad = [self.spec(namespace="/Engine/X"), self.spec(masked=True),
               self.spec(variants=[{"name": "V", "tints": {}}, {"name": "V", "tints": {}}]),
               self.spec(textures={"BaseColor": "BaseColor.png"})]
        for s in bad:
            with self.assertRaises(uv.VariantError):
                uv.validate(s, self.tmp)
        self.assertTrue(uv.validate(self.spec(masked=True, textures={k: f"{k}.png" for k in
                        ("BaseColor", "Normal", "ORM", "DyeMask", "Opacity")}), self.tmp)["masked"])


class ReviewFixes(Variants):
    def test_probe_points_read_the_mask(self):
        cfg = uv.validate(self.spec(), self.tmp)
        pts = {p["name"]: p["mask"] for p in cfg["probe_points"]}
        self.assertEqual(pts["left"], [1.0, 0.0, 0.0, 0.0])
        self.assertEqual(pts["right"], [0.0, 0.0, 0.0, 0.0])

    def test_rgb_dye_mask_refused(self):
        Image.fromarray(np.zeros((10, 10, 3), np.uint8)).save(self.tmp / "DyeMask.png")
        with self.assertRaises(uv.VariantError):
            uv.validate(self.spec(), self.tmp)

    def test_stale_report_or_nonzero_exit_never_passes(self):
        out = self.tmp / "out"
        out.mkdir()
        (out / "variants-build.json").write_text('{"result": "ok", "run_id": "old"}', encoding="utf-8")
        self.assertEqual(uv.collect(out, "build", "new", 0)["result"], "fail")
        (out / "variants-build.json").write_text('{"result": "ok", "run_id": "new"}', encoding="utf-8")
        self.assertEqual(uv.collect(out, "build", "new", 0)["result"], "ok")
        self.assertEqual(uv.collect(out, "build", "new", 3)["result"], "fail")
        (out / "variants-build.json").unlink()
        self.assertEqual(uv.collect(out, "build", "new", 0)["result"], "fail")


if __name__ == "__main__":
    unittest.main()
