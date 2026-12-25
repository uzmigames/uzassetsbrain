"""Rig stage driver: board layout, input checks, influence limit of the weight hygiene."""
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import rig_stage as stage  # noqa: E402
import rom_gate as rom  # noqa: E402


class RigStageTests(unittest.TestCase):
    def test_board_layout_rows_of_six_in_pose_order(self):
        layout = stage.board_layout([f'p{i}' for i in range(8)])
        self.assertEqual(layout[0], ('p0', 0, 0))
        self.assertEqual(layout[5], ('p5', 5, 0))
        self.assertEqual(layout[6], ('p6', 0, 1))
        self.assertEqual(len(layout), 8)

    def test_main_rejects_bad_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(stage.main(['--out', tmp, '--low', f'{tmp}/none.blend', '--name', 'Wanderer']), 2)
            Path(tmp, 'low.blend').write_bytes(b'x')
            self.assertEqual(stage.main(['--out', tmp, '--low', f'{tmp}/low.blend', '--name', 'bad name']), 2)
            self.assertEqual(stage.main(['--out', tmp, '--low', f'{tmp}/low.blend', '--name', 'Wanderer', '--influences', '0']), 2)

    def test_weight_hygiene_uses_the_declared_influence_limit(self):
        weights = np.zeros((2, 10))
        weights[0, :8] = 1 / 8
        weights[1, :5] = 1 / 5
        names = [f'b{i}' for i in range(10)]
        self.assertEqual(rom.weight_hygiene(weights, names)['over_influence_limit_vertices'], 2)          # default 4
        eight = rom.weight_hygiene(weights, names, influence_limit=8)
        self.assertEqual((eight['over_influence_limit_vertices'], eight['influence_limit'], eight['max_influences']), (0, 8, 8))


if __name__ == '__main__':
    unittest.main()
