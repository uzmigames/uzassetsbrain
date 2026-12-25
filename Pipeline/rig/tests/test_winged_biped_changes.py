"""winged_biped_changes on the skeleton measured on the winged biped: a cut that jumps is found and named, one that does not is
left alone, the clips hand over their speed, and every blend and every way of the actor is there for the boards."""
import sys
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parents[1] / 'engine'), str(HERE)]
import winged_biped_changes as wx  # noqa: E402
import winged_biped_clips as wc  # noqa: E402
import winged_biped_passages as wb  # noqa: E402
from test_winged_biped import skeleton  # noqa: E402


class Changes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = skeleton()
        cls.records, cls.arrays = wc.author(cls.s)
        more, arrays = wb.author(cls.s)
        cls.records += more
        cls.arrays.update(arrays)
        wx.joins(cls.s, cls.records, cls.arrays)
        cls.by = {r['name']: r for r in cls.records}

    def test_every_join_is_measured_and_only_a_blow_may_jump(self):
        got = wx.report(self.records)
        self.assertEqual((got['count'], got['unmeasured']), (sum(len(r['joins'] or {}) for r in self.records), 0))
        self.assertLessEqual(got['worst_jump_of_speed_m_s'], 0.6, got['worst_at'])
        self.assertLessEqual(got['worst_gap_m'], 1e-4)
        self.assertEqual(got['impacts'], len(got['impact_clips']))
        self.assertTrue(all(n.startswith(wx.STRUCK) for n in got['impact_clips']))

    def test_a_cut_that_jumps_is_found(self):
        record = {**self.by['walk_start'], 'measured': {}}
        arrays = dict(self.arrays)
        late = arrays['walk_start__turn'].copy()
        late[1:-1] = late[2:]                                       # it starts a frame too late in: the first step is twice as long
        arrays['walk_start__turn'] = late
        bent = arrays['walk_start__shift'].copy()
        bent[-1, 0, 2] += 0.02
        arrays['walk_start__shift'] = bent
        wx.joins(self.s, [record, self.by['idle'], self.by['walk']], arrays)
        self.assertGreater(record['measured']['joins']['end']['excess_m_s'], 0.5)
        self.assertAlmostEqual(record['measured']['joins']['end']['gap_m'], 0.02, places=3)

    def test_a_start_from_the_loop_goes_on_with_what_the_loop_does(self):
        still, going = (wc.Clip(self.s, 'c', 30) for _ in range(2))
        for c in (still, going):
            wc.mix(c, wc.start_of(wc.hover, self.s), wc.start_of(wc.hover, self.s), 0.0)
        wc.going_on(going, wc.hover, 'start')
        loop = wc.hover(self.s)
        step = lambda c: c.move[1] - c.move[0]
        np.testing.assert_allclose(step(going), step(loop), atol=1e-3)
        np.testing.assert_allclose(step(still), 0, atol=1e-12)
        np.testing.assert_allclose(going.move[13:], still.move[13:], atol=1e-12)
        np.testing.assert_allclose(wc.going_on(still, wc.hover, 'end').move[-1], loop.move[0], atol=1e-12)

    def test_the_reviewer_gets_every_blow_and_the_worst_of_the_rest(self):
        numbers, _ = wx.blends(self.s, self.records, self.arrays)
        cuts = [(r['joins']['start'][0], n, 'start') for n, r in self.by.items() if 'start' in (r['joins'] or {})]
        cuts += [(n, r['joins']['end'][0], 'end') for n, r in self.by.items() if 'end' in (r['joins'] or {})]
        cut, mix, left = wx.worst(self.records, cuts, numbers)
        blows = {n for n in wx.report(self.records)['impact_clips'] if not any(a in n for a in wx.AGAIN)}
        self.assertLessEqual(blows, {b for _, b, _ in cut})
        self.assertEqual(len(cut) + len(mix), len(blows) + wx.PANEL_WORST)
        self.assertEqual(left['changes_shown'], len(cut) + len(mix))
        self.assertIn(numbers['into_the_ground_at'], mix)
        self.assertLessEqual(left['largest_left_out_m_s'], min(numbers['each'][n]['excess_m_s'] for n in mix))
        self.assertGreater(left['left_out'], 0)

    def test_the_actor_goes_where_the_game_has_it(self):
        ways = wx.ways(self.records, self.arrays)
        self.assertEqual({n: len(w) for n, w in ways.items()}, {n: r['frames'] + 1 for n, r in self.by.items()})
        np.testing.assert_allclose(ways['walk'][-1], [0, -1.3 * 33 / 30, 0, 0], atol=1e-6)
        self.assertGreater(ways['walk_turn_left'][-1, 3], 0.5)
        self.assertAlmostEqual(ways['takeoff'][-1, 2], ways['hover'][0, 2], places=2)
        self.assertAlmostEqual(ways['land'][0, 2], ways['hover'][0, 2], places=2)
        fall = np.diff(ways['land'][:, 2]) * 30                      # out of the hover without a jolt, and down at walking pace
        self.assertGreater(fall[0], -0.5)

    def test_the_blends_are_those_of_the_blueprint_and_leave_no_clip_out(self):
        numbers, shown = wx.blends(self.s, self.records, self.arrays)
        self.assertEqual(numbers['count'], len(wc.BLENDS))
        self.assertEqual({n for b in wc.BLENDS for n in b[:2]} - set(self.by), set())
        self.assertLessEqual(numbers['worst_jump_of_speed_m_s'], 1.0, numbers['worst_at'])
        self.assertIn('turn', numbers['worst_in_a_blend_space_at'])
        self.assertEqual(numbers['into_the_ground_at'], 'death_air_loop -> death_air_land')
        for a, b, seconds in wc.BLENDS:                              # the record tells the Animation Blueprint what is measured here
            asked = self.by[b].get('blend_s') or (self.by[a].get('blend_s') if a.startswith('turn_') else None)
            if seconds != wc.SPACE and asked and 'swim' not in a + b:
                self.assertEqual(seconds, asked, (a, b))
        for title, _, turn, shift, place in shown.values():
            self.assertEqual({len(turn), len(shift), len(place)}, {17}, title)


if __name__ == '__main__':
    unittest.main()
