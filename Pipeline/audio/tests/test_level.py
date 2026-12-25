"""python -m unittest discover -s Pipeline/audio/tests"""
import json
import shutil
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'AGENTS.override.md').is_file())
sys.path.insert(0, str(ROOT / 'Pipeline/audio'))
import level as tool  # noqa: E402

RATE = 48000


def tone(seconds, size, hz=1000):
    return size * np.sin(2 * np.pi * hz * np.arange(int(seconds * RATE)) / RATE)[:, None]


def loudest(x, seconds=.4):
    n = int(seconds * RATE)
    return 10 * np.log10(max((x[i:i + n] ** 2).mean() for i in range(0, len(x) - n + 1, 480)))


class Level(unittest.TestCase):
    def test_quiet_and_loud_come_out_alike(self):
        for size in (.02, .9):
            self.assertAlmostEqual(loudest(tool.ready(tone(2, size), RATE)[0]), tool.TARGET, delta=.2)

    def test_a_deep_sound_is_made_stronger_as_the_ear_wants(self):
        gain = lambda hz: tool.ready(tone(2, .05, hz), RATE)[1]
        self.assertAlmostEqual(gain(100) - gain(1000), 5.6, delta=.2)
        self.assertAlmostEqual(gain(50) - gain(1000), 11.6, delta=.2)

    def test_silence_goes_and_the_hit_moves_with_it(self):
        x = np.concatenate([np.zeros((24000, 1)), tone(.5, .1), tone(.05, .8), tone(.5, .1), np.zeros((48000, 1))])
        y, _, hit = tool.ready(x, RATE)
        self.assertAlmostEqual(len(y) / RATE, 1.085, delta=.01)
        self.assertAlmostEqual(hit, .53, delta=.03)

    def test_a_crack_is_held_down_and_the_rest_comes_up(self):
        x = np.concatenate([tone(1, .004), tone(.004, .5), tone(1, .004)])
        y, gain, _ = tool.ready(x, RATE)
        self.assertLessEqual(20 * np.log10(np.abs(y).max()), tool.PEAK + .01)
        self.assertAlmostEqual(gain, tool.PEAK + tool.HELD - 20 * np.log10(.5), delta=.1)      # by HELD dB and no more
        np.testing.assert_allclose(y[4800:40000], x[4800:40000] * 10 ** (gain / 20), rtol=1e-2)

    def test_a_loop_keeps_its_length_and_ends(self):
        x = np.concatenate([np.zeros((4800, 1)), tone(1, .1)])
        y, gain, _ = tool.ready(x, RATE, loop=True, level_db=-14)
        self.assertEqual(len(y), len(x))
        np.testing.assert_allclose(y, x * 10 ** (gain / 20), rtol=2e-2)
        self.assertAlmostEqual(loudest(y), tool.TARGET - 14, delta=.2)

    def test_muffled_takes_the_high_part_and_moves_nothing(self):
        t = np.arange(RATE)[:, None] / RATE
        low, high = np.sin(2 * np.pi * 200 * t), np.sin(2 * np.pi * 8000 * t)
        size = lambda x, hz: 2 * abs((x[:, 0] * np.exp(-2j * np.pi * hz * t[:, 0])).mean())
        for loop in (True, False):
            y = tool.muffled(low + high, RATE, 2000, loop)
            self.assertAlmostEqual(size(y, 200), 1, delta=.02)
            self.assertAlmostEqual(20 * np.log10(size(y, 8000)), -24, delta=.5)
        x = np.zeros((RATE, 1))
        x[12000] = 1
        self.assertEqual(int(np.abs(tool.muffled(x, RATE, 2000)).argmax()), 12000)

    def test_the_hit_is_that_of_the_sound_as_it_came(self):
        t = np.arange(RATE)[:, None] / RATE
        x = .2 * np.sin(2 * np.pi * 100 * t) * (t > .6) + .8 * np.sin(2 * np.pi * 9000 * t) * (abs(t - .2) < .02)
        self.assertAlmostEqual(tool.ready(x, RATE)[2] - tool.ready(x, RATE, lowpass_hz=1500)[2], 0, delta=.02)

    def test_the_takes_hit_at_the_same_place(self):
        blow = np.zeros((4800, 1))
        blow[2400] = 1
        got = tool.aligned([(blow, .05), (blow[1200:], .025)], RATE)
        self.assertEqual([(int(x.argmax()), hit) for x, hit in got], [(2400, .05)] * 2)

    def test_an_empty_sound_is_refused(self):
        with self.assertRaises(SystemExit):
            tool.ready(np.zeros((4800, 2)), RATE)


class Cues(unittest.TestCase):
    def setUp(self):
        self.file = ROOT / '_tmp/test-level-clips.json'
        self.addCleanup(self.file.unlink, missing_ok=True)
        marks = [{'name': 'footstep_back_l', 'frame': 0}, {'name': 'footstep_front_l', 'frame': 15}]
        self.file.write_text(json.dumps({'clips': [{'name': 'walk', 'frames': 30, 'fps': 30, 'loop': True, 'markers': marks}, {'name': 'bite', 'frames': 60, 'fps': 30, 'markers': [marks[0], {'name': 'contact', 'frame': 30}]},
                                                   {'name': 'idle', 'frames': 90, 'fps': 30, 'loop': True}]}), encoding='utf-8')
        self.plan = {'timing': '_tmp/test-level-clips.json', 'sounds': [{'name': 'step'}, {'name': 'snap'}, {'name': 'breath'}, {'name': 'roar'}],
                     'everywhere': [{'sound': 'step', 'mark': 'footstep'}], 'clips': {'bite': [{'sound': 'snap', 'mark': 'contact'}, {'sound': 'roar', 'at': 1}], 'idle': [{'sound': 'breath'}]}}
        self.files = {'step-1.wav': {'sound': 'step', 'hit_s': .1, 'loop': False}, 'step-2.wav': {'sound': 'step', 'hit_s': .2, 'loop': False}, 'snap-1.wav': {'sound': 'snap', 'hit_s': .25, 'loop': False},
                      'breath-1.wav': {'sound': 'breath', 'hit_s': 3, 'loop': True}}

    def test_the_loudest_moment_falls_on_the_mark(self):
        got = tool.cues(self.plan, self.files)
        starts = lambda clip: [(q['sound'], [t['start'] for t in q['takes']]) for q in got[clip]]
        self.assertEqual(starts('walk'), [('step', [.9, .8]), ('step', [.4, .3])])     # the step of frame 0 begins at the end of the round before
        self.assertEqual(starts('bite'), [('step', [0, 0]), ('snap', [.75])])          # a clip that does not go round has no round before; the roar is not made yet
        self.assertEqual(got['idle'], [{'sound': 'breath', 'loop': True, 'takes': [{'file': 'breath-1.wav', 'start': 0}]}])

    def test_a_sound_may_begin_at_a_second(self):
        got = tool.cues({**self.plan, 'clips': {'bite': [{'sound': 'snap', 'from': .6}]}}, self.files)
        self.assertEqual(got['bite'][-1]['takes'], [{'file': 'snap-1.wav', 'start': .6}])

    def test_a_wrong_name_is_refused(self):
        for wrong in ({'clips': {'bit': []}}, {'everywhere': [{'sound': 'stp', 'mark': 'footstep'}]}):
            with self.assertRaises(SystemExit):
                tool.cues({**self.plan, **wrong}, self.files)

    def test_final_holds_what_is_named_and_nothing_older(self):
        base = ROOT / '_tmp/test-level-creature'
        self.addCleanup(shutil.rmtree, base, ignore_errors=True)
        (base / 'Audios').mkdir(parents=True)
        for name in ('a-1.wav', 'b-1.wav'):
            (base / 'Audios' / name).write_text(name)
        note = lambda *names: (base / 'Audios/sounds.json').write_text(json.dumps({'files': dict.fromkeys(names), 'clips': {}}))
        note('a-1.wav', 'b-1.wav')
        tool.deliver(base / 'Audios')
        note('a-1.wav')
        tool.deliver(base / 'Audios')
        self.assertEqual(sorted(f.name for f in (base / 'Final/Audios').iterdir()), ['a-1.wav', 'sounds.json'])


if __name__ == '__main__':
    unittest.main()
