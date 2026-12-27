"""The container of the scene document as Python writes and reads it. Run: python -m unittest discover -s Pipeline/scene/tests"""
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[1]))
import uzsource  # noqa: E402


def scene():
    return {"schema": "uzasset.source/2", "units": "metres", "frame": "z_up", "name": "Peça", "materials": [{"name": "Skin", "alpha_cutoff": 0.333}],
            "bones": [{"name": "root", "parent": -1, "deform": False}], "rest": np.eye(4)[None],
            "meshes": [{"name": "m", "positions": np.arange(9.0).reshape(3, 3), "corners": np.array([0, 1, 2], np.int32),
                        "uv": [{"name": "UVMap", "values": np.zeros((3, 2), np.float32)}],
                        "attributes": [{"name": "UV_region", "domain": "face", "values": np.array([-7], np.int32)},
                                       {"name": "rib_cage", "domain": "vertex", "values": np.array([True, False, True])}],
                        "properties": {"part_names": '["a", "é"]'}, "materials": [0]}],
            "clips": [{"name": "idle", "fps": 30, "frames": 1, "translation": np.zeros((2, 1, 3)), "rotation": np.tile([0.0, 0, 0, 1], (2, 1, 1)),
                       "markers": [{"name": "foot", "frame": 1}]}]}


class Container(unittest.TestCase):
    def setUp(self):
        # Inside the project: nothing of ours is written elsewhere.
        self.folder = tempfile.TemporaryDirectory(dir=HERE.parent)
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name) / "a.uzsource"

    def test_what_is_written_comes_back(self):
        uzsource.write(self.path, scene())
        back, want = uzsource.read(self.path), scene()
        self.assertEqual({k: back[k] for k in ("schema", "name", "materials", "bones")}, {k: want[k] for k in ("schema", "name", "materials", "bones")})
        mesh, other = back["meshes"][0], want["meshes"][0]
        np.testing.assert_array_equal(mesh["positions"], other["positions"])
        self.assertEqual(mesh["uv"][0]["values"].shape, (3, 2))
        self.assertEqual(mesh["attributes"][0]["values"].tolist(), [-7])
        self.assertEqual(mesh["attributes"][1]["values"].tolist(), [1, 0, 1])
        self.assertEqual(mesh["properties"], other["properties"])
        self.assertEqual(back["rest"].shape, (1, 4, 4))
        self.assertEqual(back["clips"][0]["rotation"].shape, (2, 1, 4))
        self.assertEqual(back["clips"][0]["markers"], want["clips"][0]["markers"])

    def test_a_damaged_file_is_refused(self):
        uzsource.write(self.path, scene())
        whole = self.path.read_bytes()
        for bad in (b"nothing at all, really", whole[:-8], whole[:40]):
            self.path.write_bytes(bad)
            with self.assertRaises(ValueError):
                uzsource.read(self.path)

    def test_a_type_without_a_name_is_refused(self):
        with self.assertRaises(TypeError):
            uzsource.write(self.path, {"a": np.zeros(2, np.int64)})


if __name__ == "__main__":
    unittest.main()
