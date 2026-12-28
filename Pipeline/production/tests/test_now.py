"""What is being made at this moment (Pipeline/panel/now.py): the note must name the entry of the catalogue, or no sign turns there."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'panel'))
import now  # noqa: E402


class NowCase(unittest.TestCase):
    def setUp(self):
        scratch = Path(__file__).resolve().parents[3] / '_tmp'   # temporary files stay inside the project
        scratch.mkdir(exist_ok=True)
        tmp = tempfile.TemporaryDirectory(dir=scratch)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        for name, value in (('ROOT', self.root), ('NOTES', self.root / 'now')):
            change = patch.object(now, name, value)
            change.start()
            self.addCleanup(change.stop)

    def noted(self, item, pieces=()):
        now.write('a.json', item, 'low_uv', 'the low', pieces, pid=0)
        note = json.loads((now.NOTES / 'a.json').read_text(encoding='utf8'))
        return note['item'], note['pieces']

    def test_a_player_is_noted_as_a_piece_of_its_race(self):
        self.assertEqual(self.noted('Races/Humans/Male'), ('Races/Humans', ['Male']))   # the catalogue has one entry per race
        self.assertEqual(self.noted('Races/Humans/Male', ['Skin']), ('Races/Humans', ['Male', 'Skin']))
        self.assertEqual(self.noted('Races/Humans'), ('Races/Humans', []))

    def test_a_creature_and_a_map_keep_their_name(self):
        self.assertEqual(self.noted('Creatures/Mounts/War Horse', ['War saddle']), ('Creatures/Mounts/War Horse', ['War saddle']))
        self.assertEqual(self.noted('Environments/Farm'), ('Environments/Farm', []))

    def test_a_script_signs_for_the_player_its_file_belongs_to(self):
        self.assertEqual(now.home(self.root / 'Races/Humans/Male/Temp/live/x.glb'), 'Races/Humans/Male')
        self.assertEqual(now.home(self.root / 'Creatures/Mounts/War Horse/Temp/x.glb'), 'Creatures/Mounts/War Horse')
        self.assertIsNone(now.home(self.root / 'Races/races.json'))


    def test_scratch_of_a_race_is_no_model(self):
        self.assertEqual(self.noted('Races/Mannequins/Temp'), ('Races/Mannequins', []))

    def test_what_is_over_its_time_is_told_once(self):
        now.write('known.json', 'Creatures/A/B', 'bake', 'maps', about=200, pid=now.os.getpid())
        now.write('unknown.json', 'Creatures/A/B', 'paint', 'coat', pid=now.os.getpid())
        now.write('queue.json', 'Races/Humans', 'high', 'waits', waiting=True, pid=now.os.getpid())
        now.write('hand.json', 'Environments/Farm', 'rig', 'agent', pid=0, seconds=600)
        t, seen = now.time.time(), set()
        steps = lambda minutes, **more: [x.split('[')[1].split(']')[0] for x in now.alarms(seen, t=t + 60 * minutes, **more)]
        self.assertEqual(steps(4), [])
        self.assertEqual(steps(8), ['bake'])                       # twice its usual time
        self.assertEqual(steps(8), [])                             # once is enough
        self.assertEqual(steps(11), ['rig'])                       # the promise of whoever wrote it by hand
        self.assertEqual(steps(21, only=['Creatures/']), [])
        self.assertEqual(steps(21), ['high'])
        self.assertEqual(steps(46), ['paint'])

    def test_a_dead_program_is_not_late(self):
        now.write('dead.json', 'Creatures/A/B', 'bake', 'maps', about=1, pid=2 ** 22 - 3)
        self.assertEqual(now.alarms(set(), t=now.time.time() + 9999), [])

    def test_a_note_over_its_time_leaves_the_list_but_the_alarm_sees_it(self):
        now.write('hand.json', 'Creatures/A/B', 'rig', 'agent', pid=0, seconds=-1)
        self.assertEqual(now.notes(), [])
        self.assertEqual(len(now.alarms(set())), 1)


if __name__ == '__main__':
    unittest.main()
