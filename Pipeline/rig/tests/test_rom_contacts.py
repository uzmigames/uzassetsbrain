"""ROM contact rule: rest proximity alone never excuses a crossing."""
import math
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import rom_contacts  # noqa: E402

TRI = np.array([[0.0, 0.0, 0.001], [0.1, 0.0, 0.001], [0.0, 0.1, 0.001]])    # 1 mm above the first piece's surface


def turn(deg):
    a = math.radians(deg)
    m = np.eye(4)
    m[:3, :3] = [[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]]
    return m


class RomContactsTest(unittest.TestCase):
    def test_pieces_moving_together_repeat_the_rest_contact(self):
        m = turn(30)                                       # both pieces turned by the same bone
        posed = (np.c_[TRI, np.ones(3)] @ m.T)[:, :3]
        self.assertTrue(rom_contacts.repeats_rest_contact(0.001, TRI, posed, m))

    def test_unrelated_pieces_1mm_apart_then_crossing_deeply_count(self):
        posed = TRI - [0, 0, 0.03]                         # the second piece sank 30 mm through the first, which stayed
        self.assertFalse(rom_contacts.repeats_rest_contact(0.001, TRI, posed, np.eye(4)))

    def test_hair_card_1mm_from_bone_then_swung_through_counts(self):
        m = turn(0)
        posed = (np.c_[TRI, np.ones(3)] @ turn(25).T)[:, :3]   # the card turned with its own bone, the bone did not
        self.assertFalse(rom_contacts.repeats_rest_contact(0.001, TRI, posed, m))

    def test_far_at_rest_never_repeats(self):
        self.assertFalse(rom_contacts.repeats_rest_contact(0.01, TRI, TRI, np.eye(4)))


if __name__ == '__main__':
    unittest.main()
