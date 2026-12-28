"""The turn on the graphics card (gpu_turn.py): python -m unittest discover -s Pipeline/render/tests"""
import json
import os
import re
import shutil
import subprocess
import sys
import time
import unittest
from pathlib import Path
from types import SimpleNamespace as Of
from unittest.mock import patch

RENDER = Path(__file__).resolve().parents[1]
PIPELINE = RENDER.parent
sys.path.insert(0, str(RENDER))
import gpu_turn  # noqa: E402

KEEPS = 'import sys, time; sys.path.insert(0, sys.argv[1]); import gpu_turn; gpu_turn.take(sys.argv[2]); print("mine", flush=True); time.sleep(60)'
# takes a turn of a moment and writes its word into a file: lock, file, word, name, first, how many times
TURNS = '''import sys, time
sys.path.insert(0, sys.argv[1])
import gpu_turn
for _ in range(int(sys.argv[7])):
    gpu_turn.take(sys.argv[2], name=sys.argv[5] or None, first=sys.argv[6] == '1')
    open(sys.argv[3], 'a').write(sys.argv[4] + ' ')
    time.sleep(.1)
    gpu_turn.give()'''
# an older code, which knows no tickets
OLD = '''import json, msvcrt, os, sys, time
def grab():
    f = os.fdopen(os.open(sys.argv[2], os.O_RDWR | os.O_CREAT | os.O_BINARY), 'r+b')
    f.seek(1 << 20)
    try: msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        f.close()
        return None
    return f
held = grab()
while not held:
    time.sleep(.05)
    held = grab()
held.seek(0); held.truncate(); held.write(json.dumps({'pid': os.getpid(), 'since': '', 'session': '', 'command': 'old'}).encode()); held.flush()
open(sys.argv[3], 'a').write(sys.argv[4] + ' ')
time.sleep(.3)'''


class Turn(unittest.TestCase):
    def setUp(self):
        self.lock = RENDER / '__pycache__' / f'gpu-turn-test-{time.time_ns()}.lock'
        self.other = subprocess.Popen([sys.executable, '-c', KEEPS, str(RENDER), str(self.lock)], stdout=subprocess.PIPE, text=True,
                                      creationflags=subprocess.CREATE_NO_WINDOW)
        self.assertEqual(self.other.stdout.readline().strip(), 'mine')

    def tearDown(self):
        gpu_turn.give()
        self.other.kill()
        self.other.wait()
        self.other.stdout.close()
        self.lock.unlink(missing_ok=True)
        shutil.rmtree(str(self.lock) + '.line', ignore_errors=True)

    def test_a_second_program_waits_and_sees_who_has_it(self):
        self.assertIsNone(gpu_turn.grab(self.lock))
        self.assertEqual(gpu_turn.holder(self.lock)['pid'], self.other.pid)

    def test_a_killed_program_gives_the_turn_back(self):
        self.other.kill()
        self.other.wait()
        gpu_turn.take(self.lock, every=.05)
        self.assertEqual(gpu_turn.holder(self.lock)['pid'], gpu_turn.os.getpid())

    def test_given_back_it_is_free(self):
        self.other.kill()
        self.other.wait()
        gpu_turn.take(self.lock, every=.05)
        gpu_turn.take(self.lock)                    # twice is once
        gpu_turn.give()
        free = gpu_turn.grab(self.lock)
        self.assertIsNotNone(free)
        free.close()


class Line(unittest.TestCase):
    """One program holds the card (this one), others come one after the other."""
    def setUp(self):
        self.lock = RENDER / '__pycache__' / f'gpu-turn-test-{time.time_ns()}.lock'
        self.told, self.others = self.lock.with_suffix('.txt'), []
        gpu_turn.take(self.lock, name='tests')

    def tearDown(self):
        gpu_turn.give()
        for p in self.others:
            p.kill()
            p.wait()
        self.lock.unlink(missing_ok=True)
        self.told.unlink(missing_ok=True)
        shutil.rmtree(str(self.lock) + '.line', ignore_errors=True)

    def comes(self, word, name='', first=False, times=1, code=TURNS):
        """Starts one more and waits until it stands in the line."""
        before = len(gpu_turn.line(self.lock))
        self.others.append(subprocess.Popen([sys.executable, '-c', code, str(RENDER), str(self.lock), str(self.told), word, name, '1' if first else '0', str(times)],
                                            stdout=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW))
        if code is OLD:
            return time.sleep(.6)
        end = time.time() + 20
        while len(gpu_turn.line(self.lock)) == before:
            self.assertLess(time.time(), end, 'it never came into the line')
            time.sleep(.02)

    def order(self):
        gpu_turn.give()
        for p in self.others:
            p.wait(30)
        return self.told.read_text().split()

    def test_first_come_first_served(self):
        for word in 'abcd':
            self.comes(word, name=word)
        self.assertEqual([t['name'] for t in gpu_turn.line(self.lock)], list('abcd'))
        self.assertEqual(self.order(), list('abcd'))
        self.assertEqual(gpu_turn.line(self.lock), [])

    def test_who_takes_turn_after_turn_goes_behind_the_others(self):
        self.comes('a', name='a', times=3)
        self.comes('b', name='b')
        self.assertEqual(self.order(), ['a', 'b', 'a', 'a'])

    def test_no_more_than_two_in_a_row_while_others_wait(self):
        for word, name in (('a1', 'a'), ('a2', 'a'), ('a3', 'a'), ('b', 'b')):
            self.comes(word, name=name)
        self.assertEqual(self.order(), ['a1', 'a2', 'b', 'a3'])

    def test_first_goes_before_the_line(self):
        self.comes('a')
        self.comes('b', first=True)
        self.assertEqual(self.order(), ['b', 'a'])

    def test_a_dead_one_is_passed_over_at_once(self):
        self.comes('dead')
        self.comes('b')
        self.others[0].kill()
        self.others[0].wait()
        self.assertEqual(len(gpu_turn.line(self.lock)), 1)
        self.assertEqual(self.order(), ['b'])

    def test_a_number_that_belongs_to_another_program_now_is_a_dead_one(self):
        self.comes('a')
        ticket, = Path(str(self.lock) + '.line').glob('*.json')
        other = ticket.with_name(f'1-{os.getpid()}.json')
        other.write_text(json.dumps({**json.loads(ticket.read_text()), 'pid': os.getpid(), 'at': 1, 'born': 1}))
        self.assertEqual([t['pid'] for t in gpu_turn.line(self.lock)], [self.others[0].pid])
        self.assertFalse(other.exists())

    def test_a_paused_one_does_not_stop_the_line(self):
        self.comes('b')
        ticket, = Path(str(self.lock) + '.line').glob('*.json')
        paused = ticket.with_name(f'1-{os.getpid()}.json')
        paused.write_text(json.dumps({**json.loads(ticket.read_text()), 'pid': os.getpid(), 'at': 1, 'born': gpu_turn.born(os.getpid())}))
        self.assertEqual(len(gpu_turn.line(self.lock)), 2)
        os.utime(paused, (time.time() - 60, time.time() - 60))
        self.assertEqual(self.order(), ['b'])
        self.assertTrue(paused.exists())       # it may go on

    def test_the_old_code_works_on_beside_it(self):
        self.comes('old', code=OLD)
        self.comes('a')
        self.comes('b')
        words = self.order()
        self.assertEqual(sorted(words), ['a', 'b', 'old'])
        self.assertLess(words.index('a'), words.index('b'))


class Owner(unittest.TestCase):
    """The free card is not taken while the owner works in a 3D program in front."""
    def setUp(self):
        self.lock = RENDER / '__pycache__' / f'gpu-turn-test-{time.time_ns()}.lock'

    def tearDown(self):
        gpu_turn.give()
        self.lock.unlink(missing_ok=True)
        shutil.rmtree(str(self.lock) + '.line', ignore_errors=True)

    def take(self, sights):
        """Seconds that a turn waited; sights: what stands in front at one look after the other, then nothing."""
        sights, start = iter(sights), time.time()
        with patch.object(gpu_turn, 'LOCK', self.lock), patch.object(gpu_turn, 'AFTER', .5), patch.object(gpu_turn, 'in_front', lambda: next(sights, '')):
            gpu_turn.take(self.lock)
        self.assertTrue(gpu_turn.held)
        return time.time() - start

    def test_a_turn_waits_for_the_owner_and_then_begins(self):
        self.assertGreater(self.take(['uzeditor', 'uzeditor']), .5)

    def test_with_nothing_in_front_it_begins_at_once(self):
        self.assertLess(self.take([]), .3)

    def test_it_can_be_told_to_begin_all_the_same(self):
        with patch.dict(os.environ, GPU_TURN_ALWAYS='1'):
            self.assertLess(self.take(['uzeditor'] * 9), .3)


class Coverage(unittest.TestCase):
    def test_only_work_on_the_card_waits(self):
        def uses(engine, device, kind):
            cycles = Of(preferences=Of(compute_device_type=kind))
            return gpu_turn.uses_card(Of(render=Of(engine=engine), cycles=Of(device=device)), Of(addons={'cycles': cycles}))
        self.assertTrue(uses('CYCLES', 'GPU', 'OPTIX'))
        self.assertFalse(uses('CYCLES', 'GPU', 'NONE'))      # factory settings: Cycles falls back to the processor
        self.assertFalse(uses('CYCLES', 'CPU', 'OPTIX'))
        self.assertTrue(uses('BLENDER_EEVEE', 'CPU', 'NONE'))
        self.assertFalse(uses('BLENDER_WORKBENCH', 'GPU', 'OPTIX'))

    def test_every_script_that_switches_the_card_on_queues(self):
        loose = [str(p.relative_to(PIPELINE)) for p in PIPELINE.rglob('*.py') if p.relative_to(PIPELINE).parts[0] != 'archive' and p.parent.name != 'tests' and p.name != 'gpu_turn.py'
                 and re.search(r'compute_device_type\s*=', text := p.read_text(encoding='utf8', errors='replace')) and 'gpu_turn.queue()' not in text]
        self.assertEqual(loose, [])

    def test_their_bakes_take_the_turn(self):
        """A bake started by a script raises no event, so it has to go through gpu_turn.bake."""
        loose = [str(p.relative_to(PIPELINE)) for p in PIPELINE.rglob('*.py') if p.relative_to(PIPELINE).parts[0] != 'archive' and p.parent.name != 'tests' and p.name != 'gpu_turn.py'
                 and re.search(r'gpu_turn\.queue\(\)|import use_gpu|stage\.engine\(\)', text := p.read_text(encoding='utf8', errors='replace'))
                 and 'bpy.ops.object.bake(' in text]
        self.assertEqual(loose, [])


if __name__ == '__main__':
    unittest.main()
