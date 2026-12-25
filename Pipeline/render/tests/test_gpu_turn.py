"""The turn on the graphics card (gpu_turn.py): python -m unittest discover -s Pipeline/render/tests"""
import re
import subprocess
import sys
import time
import unittest
from pathlib import Path
from types import SimpleNamespace as Of

RENDER = Path(__file__).resolve().parents[1]
PIPELINE = RENDER.parent
sys.path.insert(0, str(RENDER))
import gpu_turn  # noqa: E402

KEEPS = 'import sys, time; sys.path.insert(0, sys.argv[1]); import gpu_turn; gpu_turn.take(sys.argv[2]); print("mine", flush=True); time.sleep(60)'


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
        loose = [str(p.relative_to(PIPELINE)) for p in PIPELINE.rglob('*.py') if p.parent.name != 'tests' and p.name != 'gpu_turn.py'
                 and re.search(r'compute_device_type\s*=', text := p.read_text(encoding='utf8', errors='replace')) and 'gpu_turn.queue()' not in text]
        self.assertEqual(loose, [])

    def test_their_bakes_take_the_turn(self):
        """A bake started by a script raises no event, so it has to go through gpu_turn.bake."""
        loose = [str(p.relative_to(PIPELINE)) for p in PIPELINE.rglob('*.py') if p.parent.name != 'tests' and p.name != 'gpu_turn.py'
                 and re.search(r'gpu_turn\.queue\(\)|import use_gpu|stage\.engine\(\)', text := p.read_text(encoding='utf8', errors='replace'))
                 and 'bpy.ops.object.bake(' in text]
        self.assertEqual(loose, [])


if __name__ == '__main__':
    unittest.main()
