import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dye_mask_pack as dye  # noqa: E402

N = 64


class DyePack(unittest.TestCase):
    """A fake feature-mask report: the left half of the atlas is used, split into cloth (top) and trim (bottom), with
    a skin strip inside the cloth that must be excluded."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        m = self.tmp / "masks"
        m.mkdir()
        used = np.zeros((N, N), np.float32)
        used[:, :32] = 1
        cloth = np.zeros_like(used)
        cloth[:32, :32] = 1
        trim = np.zeros_like(used)
        trim[32:, :32] = 1
        skin = np.zeros_like(used)
        skin[:8, :32] = 1
        empty = np.zeros_like(used)
        for name, a in (("used", used), ("M_cloth", cloth), ("M_trim", trim), ("M_skin", skin), ("M_empty", empty),
                        ("M_both", cloth + trim)):
            cv2.imwrite(str(m / f"{name}.png"), (np.clip(a, 0, 1) * 65535).astype(np.uint16))
        report = {"low": "low.blend", "low_sha256": "aa", "uv_sha256": "uv1", "used_file": "used.png",
                  "masks": {n: {"file": f"M_{n}.png", "type": "material"} for n in ("cloth", "trim", "skin", "empty", "both")}}
        (m / "mask-report.json").write_text(json.dumps(report), encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def spec(self, **kw):
        s = {"mask_report": "masks/mask-report.json", "out": "out/T_Dye.png", "resolution": 32,
             "channels": {"R": "cloth", "G": "trim"}, "exclude": ["skin"]}
        s.update(kw)
        p = self.tmp / "dye.json"
        p.write_text(json.dumps(s), encoding="utf-8")
        return p

    def test_pack_rgb_with_exclusion_and_manifest(self):
        manifest, path = dye.pack(self.spec())
        img = cv2.imread(str(self.tmp / "out/T_Dye.png"), cv2.IMREAD_UNCHANGED)
        self.assertEqual(img.shape, (32, 32, 4))            # always RGBA
        self.assertEqual(int(img[..., 3].max()), 0)          # unassigned A is 0, not the default 1
        self.assertEqual(img.dtype, np.uint8)
        r, g = img[..., 2], img[..., 1]
        self.assertEqual(int(r[:4, :16].max()), 0)          # skin strip excluded from the cloth
        self.assertEqual(int(r[8:16, :16].min()), 255)
        self.assertEqual(int(g[16:, :16].min()), 255)
        self.assertEqual(int(img[..., 0].max()), 0)          # unassigned B stays 0
        self.assertGreater(manifest["channels"]["R"]["excluded_texels"], 0)
        self.assertEqual(manifest["sources"]["uv_sha256"], "uv1")
        self.assertTrue((self.tmp / "out" / manifest["preview"]).is_file())
        self.assertTrue(dye.verify(path)["ok"])

    def test_alpha_channel_when_assigned(self):
        dye.pack(self.spec(channels={"R": "cloth", "A": "trim"}))
        img = cv2.imread(str(self.tmp / "out/T_Dye.png"), cv2.IMREAD_UNCHANGED)
        self.assertEqual(img.shape, (32, 32, 4))
        self.assertEqual(int(img[16:, :16, 3].min()), 255)

    def test_refusals(self):
        cases = [
            self.spec(channels={"R": "cloth", "G": "both"}),            # overlap with policy error
            self.spec(channels={"R": "empty"}),                         # empty region
            self.spec(channels={"R": "painted_red"}),                   # not a geometry mask
            self.spec(channels={"R": "cloth", "G": "cloth"}),           # same region twice
            self.spec(channels={"R": "skin"}),                          # region also excluded
            self.spec(resolution=48),
        ]
        for p in cases:
            with self.assertRaises(dye.DyeError):
                dye.pack(p)

    def test_first_wins_resolves_overlap(self):
        manifest, _ = dye.pack(self.spec(channels={"R": "cloth", "G": "both"}, overlap="first_wins", exclude=[]))
        img = cv2.imread(str(self.tmp / "out/T_Dye.png"), cv2.IMREAD_UNCHANGED)
        self.assertGreater(manifest["overlap_texels"], 0)
        self.assertEqual(int(img[..., 1][:16, :16].max()), 0)     # G loses the cloth texels to R
        self.assertEqual(int(img[..., 1][16:, :16].min()), 255)

    def test_neutral_tint_returns_source(self):
        base = np.random.default_rng(1).random((8, 8, 3)).astype(np.float32)
        mask = np.random.default_rng(2).random((8, 8, 3)).astype(np.float32)
        out = dye.apply_tints(base, mask, [(1, 1, 1)] * 3)
        self.assertTrue(np.array_equal(out, base))

    def test_geometry_id_provenance_is_verified(self):
        rep_path = self.tmp / "masks/mask-report.json"
        rep = json.loads(rep_path.read_text(encoding="utf-8"))
        idm = self.tmp / "id-manifest.json"
        idm.write_text('{"schema": "piece-id-manifest-v1"}', encoding="utf-8")
        rep["geometry_ids"] = {"id_manifest": str(idm), "id_manifest_sha256": dye.sha256(idm),
                               "per_corner_uv_id_sha256": "c1"}
        rep_path.write_text(json.dumps(rep), encoding="utf-8")
        manifest, path = dye.pack(self.spec())
        self.assertEqual(manifest["sources"]["geometry_ids"]["per_corner_uv_id_sha256"], "c1")
        other = self.tmp / "other.json"
        other.write_text(json.dumps({"uv_sha256": "uv1", "geometry_ids": {"per_corner_uv_id_sha256": "c2"}}), encoding="utf-8")
        r = dye.verify(path, other)
        self.assertFalse(r["reusable_on_other"])
        other.write_text(json.dumps({"uv_sha256": "uv1", "geometry_ids": {"per_corner_uv_id_sha256": "c1"}}), encoding="utf-8")
        self.assertTrue(dye.verify(path, other)["ok"])
        idm.write_text('{"schema": "changed"}', encoding="utf-8")
        self.assertIn("id manifest changed", dye.verify(path)["problems"])

    def test_verify_detects_changes_and_uv_reuse(self):
        _, path = dye.pack(self.spec())
        other = self.tmp / "other.json"
        other.write_text(json.dumps({"uv_sha256": "uv1"}), encoding="utf-8")
        self.assertTrue(dye.verify(path, other)["reusable_on_other"])
        other.write_text(json.dumps({"uv_sha256": "uv2"}), encoding="utf-8")
        self.assertFalse(dye.verify(path, other)["ok"])
        cv2.imwrite(str(self.tmp / "masks/M_trim.png"), np.zeros((N, N), np.uint16))
        self.assertIn("source mask trim changed", dye.verify(path)["problems"])


if __name__ == "__main__":
    unittest.main()
