import unittest

import numpy as np

from Pipeline.rig.joint_transition_weights import transition


class TransitionTests(unittest.TestCase):
    def setUp(self):
        self.v = np.array([[x, 0, 0] for x in (-0.1, -0.03, 0, 0.03, 0.1)])
        self.e = np.array([[0, 1], [1, 2], [2, 3], [3, 4]])
        self.labels = np.array([0, 0, 0, 1, 1])

    def test_local_ramp_and_unchanged_far_vertices(self):
        ids, weights = transition(self.v, self.e, self.labels, [2], 0, 1)
        np.testing.assert_array_equal(ids, [1, 2, 3])
        np.testing.assert_allclose(weights, [0.25, 0.5, 0.75])

    def test_other_region_blocks_propagation(self):
        self.labels[3] = 2
        ids, _ = transition(self.v, self.e, self.labels, [2], 0, 1)
        np.testing.assert_array_equal(ids, [1, 2])

    def test_identical_seam_weights_prevent_opening_under_arbitrary_skin_matrices(self):
        ids, weights = transition(self.v, self.e, self.labels, [2], 0, 1)
        w = weights[np.flatnonzero(ids == 2)[0]]
        rest = np.array([0.1, 0.2, 0.3, 1.0])
        rng = np.random.default_rng(12)
        for _ in range(20):
            parent, child = rng.normal(size=(2, 4, 4))
            left = (1 - w) * (parent @ rest) + w * (child @ rest)
            right = (1 - w) * (parent @ rest.copy()) + w * (child @ rest.copy())
            np.testing.assert_array_equal(left, right)

    def test_no_seam_changes_nothing(self):
        ids, weights = transition(self.v, self.e, self.labels, [], 0, 1)
        self.assertEqual(len(ids), 0)
        self.assertEqual(len(weights), 0)


if __name__ == '__main__':
    unittest.main()
