"""ROM reference limits: extraction from a report and the limits a pose gets."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import rom_gate  # noqa: E402
import rom_reference  # noqa: E402


def pose(volume=None, section=None, armpit=None):
    bands = {}
    if volume is not None or section is not None:
        bands['elbow_l'] = {'volume_loss_percent': volume, 'section_ratio_min': section, 'all_sections_valid': section is not None}
    return {'id': 'elbow_120_l', 'pose': {'volume_bands': ['elbow_l'] if volume is not None else [], 'section_bands': ['elbow_l'] if section is not None else []},
            'bands': bands, 'inverted_triangles': 24, 'degenerate_triangles': 0, 'edge_stretch': {'max': 3.6},
            'armpits': {'l': {'max_mm': armpit}} if armpit is not None else {},
            'intersections': {'visible_pair_count': 0, 'depth_lower_bound_mm': 5.4}}


class RomReferenceTests(unittest.TestCase):
    def test_limits_take_only_the_measures_the_reference_produced(self):
        full = rom_reference.limits(pose(volume=-2.4, section=0.9, armpit=4.0))
        self.assertEqual((full['volume_loss_percent'], full['section_ratio_min'], full['armpit_collapse_mm']), (0.0, 0.9, 4.0))
        bare = rom_reference.limits(pose())
        self.assertNotIn('volume_loss_percent', bare)
        self.assertNotIn('armpit_collapse_mm', bare)
        self.assertEqual((bare['inverted_triangles'], bare['edge_stretch_max'], bare['intersection_depth_mm']), (24, 3.6, 5.4))

    def test_missing_reference_measures_fall_back_to_decision_04(self):
        lim = rom_gate.pose_limits(rom_reference.limits(pose()))
        self.assertEqual((lim['volume_loss_percent'], lim['section_ratio_min'], lim['armpit_collapse_mm']), (10.0, 0.8, 3.0))
        self.assertEqual((lim['inverted_triangles'], lim['edge_stretch_max']), (24, 3.6))
        self.assertEqual(rom_gate.pose_limits({})['from_reference'], [])

    def test_build_records_provenance(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp, 'ref.fbx')
            src.write_bytes(b'fbx')
            data = rom_reference.build({'tool_sha256': 'abc', 'poses': [pose(volume=7.3)]}, src)
            self.assertEqual((data['gate_sha256'], len(data['source_sha256'])), ('abc', 64))
            self.assertEqual(data['poses']['elbow_120_l']['volume_loss_percent'], 7.3)
            self.assertEqual(data['sides'], 'stricter')

    def test_each_side_takes_the_stricter_value_of_the_pair(self):
        poses = {'elbow_120_l': {'inverted_triangles': 24, 'edge_stretch_max': 3.6, 'volume_loss_percent': 7.3, 'section_ratio_min': 0.7},
                 'elbow_120_r': {'inverted_triangles': 1278, 'edge_stretch_max': 27.0, 'section_ratio_min': 0.75, 'armpit_collapse_mm': 5.1},
                 'crouch': {'inverted_triangles': 808}}
        out = rom_reference.stricter_sides(poses)
        expected = {'inverted_triangles': 24, 'edge_stretch_max': 3.6, 'volume_loss_percent': 7.3, 'section_ratio_min': 0.75, 'armpit_collapse_mm': 5.1}
        self.assertEqual(out['elbow_120_l'], expected)
        self.assertEqual(out['elbow_120_r'], expected)
        self.assertEqual(out['crouch'], {'inverted_triangles': 808})


if __name__ == '__main__':
    unittest.main()
