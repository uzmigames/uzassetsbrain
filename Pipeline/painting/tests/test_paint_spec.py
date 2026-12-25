import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
from paint_spec import SpecError, blender_scale, id_lookup, validate_masks  # noqa: E402


def mask_spec(*masks):
    return {"low": "low.blend", "out": "masks", "masks": list(masks)}


class MaskSpec(unittest.TestCase):
    def test_the_masks_of_a_hoofed_animal_validate(self):
        spec = mask_spec(
            {"name": "hoof", "type": "height_band", "axis": "z", "from": 0.108, "to": 0.100},
            {"name": "tissue_band", "type": "band", "axis": "z", "lo": [0.105, 0.115], "hi": [0.34, 0.26], "export": False},
            {"name": "strips", "type": "noise", "size_cm": 5.5, "stretch": [3, 3, 0.35], "lo": 0.5, "hi": 0.6, "export": False},
            {"name": "tissue", "type": "combine", "op": "multiply", "inputs": ["tissue_band", "strips"]},
            {"name": "pits", "type": "spots", "size_cm": 1.8, "radius": 0.22},
            {"name": "cracks", "type": "cell_edges", "size_cm": 3.1, "width": [0.05, 0.02]},
            {"name": "ears", "type": "material", "names": ["Ear"], "invert": True})
        self.assertIs(validate_masks(spec), spec)

    def test_size_in_cm_maps_to_blender_scale(self):
        self.assertAlmostEqual(blender_scale(10), 10.0)
        self.assertAlmostEqual(blender_scale(1.8), 55.5556, places=3)
        with self.assertRaises(SpecError):
            blender_scale(0)

    def test_rejects_unknown_type_duplicates_and_forward_inputs(self):
        cases = [
            mask_spec({"name": "a", "type": "grunge"}),
            mask_spec({"name": "a", "type": "noise", "size_cm": 5, "lo": 0, "hi": 1},
                      {"name": "a", "type": "noise", "size_cm": 5, "lo": 0, "hi": 1}),
            mask_spec({"name": "c", "type": "combine", "op": "multiply", "inputs": ["a", "b"]},
                      {"name": "a", "type": "noise", "size_cm": 5, "lo": 0, "hi": 1}),
            mask_spec({"name": "a", "type": "height_band", "axis": "w", "from": 0, "to": 1}),
            mask_spec({"name": "a", "type": "noise", "size_cm": 5, "lo": 0, "hi": 1, "export": False}),
            mask_spec({"name": "a", "type": "spots", "size_cm": 2}),
        ]
        for spec in cases:
            with self.assertRaises(SpecError):
                validate_masks(spec)


class GeometryIds(unittest.TestCase):
    MANIFEST = {"schema": "piece-id-manifest-v1", "layers": [{"id": 0, "name": "Cloth"}, {"id": 1, "name": "Leather"}]}

    def test_lookup_names_to_retained_ids(self):
        self.assertEqual(id_lookup(self.MANIFEST, ["Leather", "Cloth"]), [0, 1])
        with self.assertRaises(SpecError):
            id_lookup(self.MANIFEST, ["Brass"])
        with self.assertRaises(SpecError):
            id_lookup({"schema": "other", "layers": []}, ["Cloth"])

    def test_geometry_id_mask_needs_the_manifest(self):
        spec = mask_spec({"name": "cloth", "type": "geometry_id", "names": ["Cloth"]})
        with self.assertRaises(SpecError):
            validate_masks(spec)
        spec["id_manifest"] = "result/id-manifest.json"
        self.assertIs(validate_masks(spec), spec)


if __name__ == "__main__":
    unittest.main()
