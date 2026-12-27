"""FBX out of a scene by UzToolbox, read back by UzToolbox. Run: python -m unittest discover -s Pipeline/scene/tests"""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[1]), str(HERE.parents[2] / "creature")]
import fbx  # noqa: E402
import high_fbx  # noqa: E402
import low_fbx  # noqa: E402
import toolbox  # noqa: E402
import uzsource  # noqa: E402

try:
    TOOL = fbx.tool()
except FileNotFoundError:
    TOOL = None


def box(name, extra=()):
    p = np.array([[x, y, z] for x in (0, 1) for y in (0, 1) for z in (0, 2)], float)
    f = np.array([[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]], np.int32)
    n = np.array([[-1, 0, 0], [1, 0, 0], [0, -1, 0], [0, 1, 0], [0, 0, -1], [0, 0, 1]], float)
    return {"name": name, "positions": p, "face_sizes": np.full(6, 4, np.int32), "corners": f.ravel(), "corner_normals": np.repeat(n, 4, 0),
            "face_smooth": np.ones(6, np.int32), "materials": [0], "face_materials": np.zeros(6, np.int32), **dict(extra)}


def scene():
    return {"schema": "uzasset.source/2", "units": "metres", "frame": "z_up", "name": "two", "materials": [{"name": "Clay"}], "bones": [], "meshes": [box("High"), box("Other")], "clips": []}


class Fbx(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory(dir=HERE.parent)      # inside the project
        self.addCleanup(self.folder.cleanup)
        self.at = Path(self.folder.name)

    def test_without_a_build_the_command_is_named(self):
        with mock.patch.dict(os.environ, {"UZASSET3D": str(self.at / "none.exe")}), self.assertRaisesRegex(FileNotFoundError, "cmake --build Toolbox/out/fbx"):
            fbx.tool()

    def test_an_old_build_is_passed_over(self):
        old, new = self.at / "old.exe", self.at / "new.exe"
        for p in (old, new):
            p.write_bytes(b"")
        with mock.patch.object(fbx, "places", lambda: [old, new]), mock.patch.object(fbx, "able", lambda p, _: p == new):
            self.assertEqual(fbx.tool(), new)

    def test_only_the_named_object_stays(self):
        self.assertEqual([m["name"] for m in fbx.pick(scene(), "Other")["meshes"]], ["Other"])
        with self.assertRaisesRegex(ValueError, "no object"):
            fbx.pick(scene(), "Hihg")

    def test_a_modifier_is_never_lost_in_silence(self):
        lossy = scene() | {"not_carried": ["object High: modifier Subdivision (SUBSURF)", "object Other: 2 constraints"]}
        with self.assertRaisesRegex(ValueError, "apply it first"):
            fbx.pick(dict(lossy), "High")
        fbx.pick(dict(lossy), "Other")

    @unittest.skipUnless(TOOL, "no UzAsset3D.exe with export.fbx on this machine")
    def test_a_high_in_the_colours_of_its_regions(self):
        uzsource.write(self.at / "high.uzsource", scene())
        (self.at / "regions").mkdir()
        np.save(self.at / "regions/labels.npy", np.array([0, 0, 1, 1, 1, 0]))
        legend = {"layers": [{"material": "Skin", "rgb": [255, 0, 51]}, {"material": "Horn", "rgb": [0, 102, 255]}]}
        (self.at / "regions/legend.json").write_text(json.dumps(legend), encoding="utf-8")
        fbx.high(self.at / "high.uzsource", "High", self.at / "out/high.fbx", lambda s: high_fbx.regions(s, self.at / "regions"))
        self.assertEqual([p.name for p in (self.at / "out").iterdir()], ["high.fbx"])
        fbx.run([TOOL, "op", "import.fbx", self.at / "out/high.fbx", "--output-dir", self.at / "back"], "read back")
        back = uzsource.read(next((self.at / "back").glob("*.uzsource")))
        self.assertEqual([m["name"] for m in back["meshes"]], ["High"])
        self.assertEqual([m["name"] for m in back["materials"]], ["Skin", "Horn"])
        np.testing.assert_allclose([m["base_color"][:3] for m in back["materials"]], [[1, 0, .2], [0, .4, 1]], atol=1e-6)
        np.testing.assert_allclose(back["meshes"][0]["positions"], box("High")["positions"], atol=1e-6)
        self.assertEqual(back["meshes"][0]["face_materials"].tolist(), [0, 0, 1, 1, 1, 0])

    @unittest.skipUnless(TOOL, "no UzAsset3D.exe with export.fbx on this machine")
    def test_labels_of_another_high_are_refused(self):
        uzsource.write(self.at / "high.uzsource", scene())
        np.save(self.at / "labels.npy", np.zeros(5, int))
        (self.at / "legend.json").write_text(json.dumps({"layers": [{"material": "Skin", "rgb": [1, 2, 3]}]}), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "5 labels"):
            fbx.high(self.at / "high.uzsource", "High", self.at / "h.fbx", lambda s: high_fbx.regions(s, self.at))
        self.assertFalse((self.at / "h.fbx").exists())

    @unittest.skipUnless(TOOL, "no UzAsset3D.exe with export.fbx on this machine")
    def test_the_low_of_a_bake_keeps_tangents_flags_and_texture_sets(self):
        uv = np.tile([[0, 0], [1, 0], [1, 1], [0, 1]], (6, 1)).astype(np.float32)
        flags = np.array([1, 0, 1, 1, 0, 1], np.int32)
        low = box("Small Humanoid_Low", {"uv": [{"name": "UVMap", "values": uv}], "materials": [0, 1], "face_materials": np.array([0, 0, 1, 1, 0, 1], np.int32), "face_smooth": flags})
        uzsource.write(self.at / "low.uzsource", scene() | {"meshes": [box("High"), low], "materials": [{"name": "Body"}, {"name": "Eyes"}]})
        low_fbx.low(self.at / "low.uzsource", self.at / "out/Small Humanoid_Low.fbx")
        self.assertEqual([p.name for p in (self.at / "out").iterdir()], ["Small Humanoid_Low.fbx"])
        fbx.run([TOOL, "op", "import.fbx", self.at / "out/Small Humanoid_Low.fbx", "--output-dir", self.at / "back"], "read back")
        back = uzsource.read(next((self.at / "back").glob("*.uzsource")))
        mesh = back["meshes"][0]
        self.assertEqual([m["name"] for m in back["meshes"]], ["Small Humanoid_Low"])
        self.assertEqual([m["name"] for m in back["materials"]], ["Body", "Eyes"])
        self.assertEqual(mesh["face_smooth"].tolist(), flags.tolist())
        self.assertEqual(mesh["face_materials"].tolist(), [0, 0, 1, 1, 0, 1])
        self.assertEqual(len(mesh["corner_tangents"]), 24)
        np.testing.assert_allclose(mesh["positions"], low["positions"], atol=1e-6)
        np.testing.assert_allclose(mesh["uv"][0]["values"], uv, atol=1e-6)

    def test_a_zero_normal_of_the_low_is_named(self):
        low = box("Small Humanoid_Low")
        low["corner_normals"][9] = 0
        with self.assertRaisesRegex(ValueError, "corner 9, face 2, point 4 "):
            fbx.sound(low)
        fbx.sound(box("Small Humanoid_Low"))

    def test_a_document_of_triangles_alone_gets_the_sizes_of_its_faces(self):
        uzsource.write(self.at / "three.uzsource", toolbox.triangles("Small Humanoid_Low", [[0, 0, 0], [1, 0, 0], [0, 1, 0]], [0, 1, 2]))
        self.assertEqual(fbx.load(self.at / "three.uzsource", self.at)["meshes"][0]["face_sizes"].tolist(), [3])

    def test_a_file_without_a_low_is_an_error(self):
        uzsource.write(self.at / "none.uzsource", scene())
        with self.assertRaisesRegex(ValueError, "ends with _Low"):
            low_fbx.low(self.at / "none.uzsource", self.at / "l.fbx")


if __name__ == "__main__":
    unittest.main()
