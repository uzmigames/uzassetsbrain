"""Linear-blend weights: bone classification, helper drivers, influence cap."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import lbs_weights as lbs  # noqa: E402


class Bone:
    def __init__(self, name, parent=None):
        self.name, self.parent = name, parent


class LbsWeightsTests(unittest.TestCase):
    def test_primary_bones_are_the_fk_bones_and_helpers_are_not(self):
        for name in ('root', 'pelvis', 'spine_05', 'head', 'clavicle_l', 'upperarm_r', 'lowerarm_twist_02_l', 'thigh_twist_01_r',
                     'hand_l', 'index_metacarpal_r', 'thumb_03_l', 'pinky_01_r', 'ball_l', 'bigtoe_02_r', 'littletoe_01_l'):
            self.assertTrue(lbs.PRIMARY.match(name), name)
        for name in ('calf_knee_l', 'calf_kneeBack_r', 'calf_correctiveRoot_l', 'upperarm_twistCor_01_l', 'upperarm_bicep_r',
                     'lowerarm_fwd_l', 'thigh_bck_lwr_r', 'clavicle_pec_l', 'clavicle_scap_r', 'spine_04_latissimus_l', 'wrist_inner_l',
                     'ankle_fwd_r', 'index_metacarpal_slide_l', 'index_02_pip_l', 'middle_01_half_r', 'ring_03_bulge_l',
                     'thumb_01_side_out_r', 'pinky_02_dip_l', 'FACIAL_C_Jaw'):
            self.assertFalse(lbs.PRIMARY.match(name), name)

    def test_helper_weight_goes_to_its_nearest_primary_ancestor(self):
        calf = Bone('calf_l', Bone('thigh_l'))
        knee = Bone('calf_knee_l', Bone('calf_correctiveRoot_l', calf))
        twist = Bone('upperarm_twistCor_02_l', Bone('upperarm_twist_02_l', Bone('upperarm_l')))
        pip = Bone('index_02_pip_l', Bone('index_02_half_l', Bone('index_02_l')))
        self.assertEqual([lbs.driver_of(b) for b in (knee, twist, pip)], ['calf_l', 'upperarm_twist_02_l', 'index_02_l'])
        self.assertIsNone(lbs.driver_of(Bone('FACIAL_L_Eye', Bone('FACIAL_C_FacialRoot', Bone('head')))))

    def test_half_helpers_split_between_the_two_bones_of_their_joint(self):
        meta = Bone('index_metacarpal_l', Bone('hand_l'))
        first = Bone('index_01_l', meta)
        second = Bone('index_02_l', first)
        palm = Bone('index_01_palm_l', Bone('index_01_half_l', first))
        pip = Bone('index_02_pip_l', Bone('index_02_half_l', second))
        self.assertEqual(lbs.targets_of(palm), [('index_metacarpal_l', 0.5), ('index_01_l', 0.5)])
        self.assertEqual(lbs.targets_of(pip), [('index_01_l', 0.5), ('index_02_l', 0.5)])
        self.assertEqual(lbs.targets_of(Bone('index_02_bulge_l', second)), [('index_02_l', 1.0)])

    def test_cap_keeps_the_largest_and_normalizes(self):
        class W:
            weights = np.array([[0.4, 0.3, 0.2, 0.1], [0.0, 0.0, 2.0, 0.0]])
        w = W()
        lbs.cap(w, 2)
        np.testing.assert_allclose(w.weights, [[4 / 7, 3 / 7, 0, 0], [0, 0, 1, 0]])

    def test_side_names_keep_centre_bones(self):
        self.assertEqual(lbs.side_name('upperarm_twist_01', 'l'), 'upperarm_twist_01_l')
        self.assertEqual(lbs.side_name('*spine_05', 'r'), 'spine_05')


if __name__ == '__main__':
    unittest.main()
