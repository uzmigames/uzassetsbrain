"""chain_quadruped_rig_stage: the pose set follows the skeleton's chain names; bad input is refused before Blender."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import chain_quadruped_rig_stage as stage  # noqa: E402

HERE = Path(__file__).resolve().parent


class ChainQuadrupedRigStage(unittest.TestCase):
    def test_pose_set_covers_every_chain_bone(self):
        bones = {f'chain_01_{s}_{k:02d}': {} for s in 'lr' for k in range(1, 5)}
        bones.update({'chain_01_l_tip': {}, 'chain_01_r_tip': {}, 'head': {}})
        poses = stage.poses(bones, 4)
        self.assertEqual(poses['rest'], {})
        self.assertEqual(set(poses['chains_back']), {b for b in bones if b.startswith('chain_') and not b.endswith('_tip')})
        self.assertEqual(poses['chains_spread']['chain_01_l_02'], ('Y', 7))
        self.assertEqual(poses['chains_spread']['chain_01_r_02'], ('Y', -7))
        json.dumps(poses)

    def test_bad_input_exits_2(self):
        with tempfile.TemporaryDirectory(dir=HERE) as folder:
            contract = Path(folder) / 'contract.json'
            contract.write_text(json.dumps({'construction_counts': {'legs': 4}}), encoding='utf8')
            code = stage.main(['--out', str(Path(folder) / 'out'), '--low', str(Path(folder) / 'none.blend'),
                               '--contract', str(contract)])
            self.assertEqual(code, 2)
            self.assertFalse((Path(folder) / 'out').exists())


if __name__ == '__main__':
    unittest.main()
