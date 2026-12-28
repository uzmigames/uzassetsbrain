"""Tests of change.py: python -m unittest discover -s Pipeline/screenshots/tests -p test_change.py"""
import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'Pipeline/screenshots'))
import change   # noqa: E402

PLAN = {
    'format': 'uz.photo-set/1', 'model': 'Beasts/Beast',
    'pieces': {'Fire': {'brazier 1': {'what': 'Brazier', 'at': [2, 0], 'turn': 0, 'may_go': True}, 'brazier 2': {'what': 'Brazier', 'at': [-4, 0]}},
               'Room': {'table': {'what': 'Altar', 'at': [0, 3], 'turn': 14, 'scale': 2}, 'cage': {'what': 'Cage', 'at': [1, 5], 'hang': 2.35}, 'pot': {'what': 'Pot', 'at': [3, 3], 'z': 1.5}}},
    'coals': [[2, .1, .5], [6, 6, .4]], 'sparks': [{'from': [[2, 0, 1.2]], 'count': 70}, {'from': 'stream', 'count': 9}],
    'fires': {'brazier 1': {'at': [2, 0, 1.5], 'power': 70}, 'brazier 2': {'at': [-4, 0, 1.5], 'power': 50}},
    'lamps': {'Shaft': {'at': [0, 8, 14], 'to': [0, 4, 0], 'size': 1, 'power': 900, 'colour': 'cold', 'spread': 24}},
    'lights': {'back': [160, 22, 5, .8, 520, 'cold']}, 'footlights': [[-34, 3.4, .45, 20, 'amber'], [30, 3.6, .45, 11, 'amber']],
    'shots': [{'name': '01', 'title': 'One', 'creatures': [{'clip': 'idle', 'frame': 60, 'at': [0, 0], 'turn': -26, 'glow': 1.1}], 'camera': {'at': [1, -8, 1], 'target': [0, 0, 1], 'lens': 45, 'stop': 2.8, 'focus': [0, 0, 1]},
               'lights': {'key': [-48, 46, 6, 1.6, 957, 'white'], 'narrow': [0, 10, 6, 1, 100, 'white', 30]}},
              {'name': '02', 'title': 'Two', 'without': ['Fire'], 'pieces': {'skull': {'what': 'Skull', 'at': [1, 1]}}, 'creatures': [{'clip': 'walk', 'frame': 0, 'at': [0, 0], 'turn': 0}], 'camera': {}, 'lights': {}}]}


class Change(unittest.TestCase):
    def merge(self, name='01', **what):
        before = copy.deepcopy(PLAN)
        plan = change.merge(PLAN, name, what)
        self.assertEqual(PLAN, before)
        shot = next(s for s in plan['shots'] if s['name'] == name)
        self.assertEqual([s for s in plan['shots'] if s is not shot], [s for s in PLAN['shots'] if s['name'] != name])      # nobody else is touched
        self.assertEqual({k: v for k, v in plan.items() if k != 'shots'}, {k: v for k, v in PLAN.items() if k != 'shots'})
        return shot

    def test_a_piece_moves_and_its_fire_goes_along(self):
        s = self.merge(pieces={'brazier 1': {'at': [2.0000001, 1], 'turn': 90.00001, 'scale': 1, 'up': 0}})
        self.assertEqual(s['moved'], {'brazier 1': {'at': [2, 1], 'turn': 90}})
        self.assertEqual(s['fires'], {'brazier 1': {'at': [2, 1, 1.5], 'power': 70}})
        self.assertEqual(s['coals'], [[1.9, 1, .5], [6, 6, .4]])                       # .1 behind it, now .1 to its left
        self.assertEqual([p['from'] for p in s['sparks']], [[[2, 1, 1.2]], 'stream'])

    def test_heights_go_into_the_field_the_piece_has(self):
        up = {'at': [0, 3], 'turn': 14, 'scale': 2, 'up': .3}
        self.assertEqual(self.merge(pieces={'table': up})['moved'], {'table': {'sink': -.3}})
        self.assertEqual(self.merge(pieces={'cage': {'at': [1, 5], 'turn': 0, 'scale': 1, 'up': -.35}})['moved'], {'cage': {'hang': 2}})
        self.assertEqual(self.merge(pieces={'pot': {'at': [3, 3], 'turn': 0, 'scale': 1, 'up': .25}})['moved'], {'pot': {'z': 1.75}})

    def test_a_piece_goes_and_comes_back(self):
        s = self.merge(pieces={'brazier 1': None})
        self.assertEqual((s['without'], s['fires'], s['coals'], len(s['sparks'])), (['brazier 1'], {'brazier 1': None}, [[6, 6, .4]], 1))
        self.assertNotIn('pieces', self.merge('02', pieces={'skull': None}))
        self.assertEqual(self.merge('02', back=['brazier 2'])['without'], ['brazier 1'])                              # its group was away
        self.assertEqual([p['name'] for p in change.left_out(PLAN, PLAN['shots'][1])], ['brazier 1', 'brazier 2'])

    def test_a_new_piece(self):
        s = self.merge(add={'table 2': {'like': 'table', 'at': [1.23456, 2], 'turn': 14, 'scale': 2}, 'eggs 1': {'what': 'Eggs', 'at': [0, 1], 'turn': 0, 'scale': 1}})
        self.assertEqual(s['pieces'], {'table 2': {'what': 'Altar', 'at': [1.235, 2], 'turn': 14, 'scale': 2}, 'eggs 1': {'what': 'Eggs', 'at': [0, 1], 'turn': 0, 'scale': 1}})
        with self.assertRaises(SystemExit):
            self.merge(add={'table': {'what': 'Altar', 'at': [0, 0]}})
        self.assertEqual(self.merge('02', pieces={'skull': {'at': [2, 1], 'turn': 5, 'scale': 1, 'up': 0}})['pieces'], {'skull': {'what': 'Skull', 'at': [2, 1], 'turn': 5}})

    def test_creatures(self):
        one = {'from': 0, 'clip': 'idle', 'frame': 60.4, 'at': [0, 0], 'turn': -26, 'scale': 1, 'glow': 1}
        s = self.merge(creatures=[one, {**one, 'clip': 'walk', 'at': [2.5, 1.2], 'scale': .95}])
        self.assertEqual(s['creatures'], [{'clip': 'idle', 'frame': 60, 'at': [0, 0], 'turn': -26, 'glow': 1}, {'clip': 'walk', 'frame': 60, 'at': [2.5, 1.2], 'turn': -26, 'glow': 1, 'scale': .95}])

    def test_a_creature_on_a_piece(self):
        """It keeps its piece; a place kept in the file goes with the pose it was found for."""
        plan = copy.deepcopy(PLAN)
        was = {'on': 'table', 'clip': 'walk', 'frame': 5, 'near': [0, 3, 1.3], 'facing': [0, -1, 0], 'search': {'reach': .2, 'stands': [[1, 0, 0, 0], [0, 1, 0, 3], [0, 0, 1, 1]]}}
        plan['shots'][0]['creatures'] = [was]
        same = {'from': 0, 'clip': 'walk', 'frame': 5, 'at': [0, 3], 'turn': 0, 'scale': 1, 'glow': 1}
        one = lambda **new: change.merge(plan, '01', {'creatures': [{**same, **new}]})['shots'][0]['creatures'][0]
        self.assertEqual(one(), was)
        self.assertEqual(one(glow=1.2)['search'], was['search'])
        for new in {'at': [.4, 3]}, {'frame': 9}, {'turn': 90}, {'scale': 1.1}:
            c = one(**new)
            self.assertEqual((c['on'], c['near'][2], c['facing'], c['search']), ('table', 1.3, [1, 0, 0] if 'turn' in new else [0, -1, 0], {'reach': .2}))

    def test_lamps(self):
        s = self.merge(lights={'key': [-50.02, 46, 6, 1.6, 1203.7, None, 70], 'back': [160, 22, 5, .8, 0, [1, .5, .25], 70], 'narrow': [0, 10, 6, 1, 100, None, 45]},
                       footlights=[[1, 30, 3.6, .45, 7.25, None], [-1, 0, 3, .4, 9, [1, 0, 0]]], lamps={'Shaft': {'power': 500, 'colour': None}}, fires={'brazier 2': {'power': 12.5}})
        self.assertEqual(s['lights'], {'key': [-50, 46, 6, 1.6, 1204, 'white'], 'narrow': [0, 10, 6, 1, 100, 'white', 45], 'back': [160, 22, 5, .8, 0, [1, .5, .25]]})
        self.assertEqual(s['footlights'], [[30, 3.6, .45, 7.2, 'amber'], [0, 3, .4, 9, [1, 0, 0]]])
        self.assertEqual(s['lamps'], {'Shaft': {**PLAN['lamps']['Shaft'], 'power': 500}})
        self.assertEqual(s['fires'], {'brazier 2': {'at': [-4, 0, 1.5], 'power': 12.5}})

    def test_the_camera_takes_its_light_along(self):
        camera = {'at': [1.00001, -8, 1], 'target': [0, 0, 1], 'lens': 50.04, 'stop': 4, 'focus': [0, 0, 1]}
        s = self.merge(camera=camera, light=.5)
        self.assertEqual((s['camera'], s['exposure']), ({**camera, 'at': [1, -8, 1], 'lens': 50}, .5))

    def test_the_file_keeps_its_form(self):
        for file in ROOT / 'Pipeline/screenshots/examples/scene.json', *(ROOT / 'Creatures').glob('*/*/Screenshots/scene.json'):
            raw = file.read_text(encoding='utf8')
            self.assertEqual(change.text(json.loads(raw)) + '\n', raw)
        self.assertEqual(json.loads(change.text(PLAN)), PLAN)


if __name__ == '__main__':
    unittest.main()
