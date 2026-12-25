"""clip_pool.py: how many processes author clips, and how they run."""
import ctypes
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import clip_pool

held = None


def hold(s):
    global held
    held = s


def tell(_):
    priority = None
    if os.name == 'nt':
        kernel = ctypes.windll.kernel32
        kernel.GetCurrentProcess.restype = ctypes.c_void_p
        priority = kernel.GetPriorityClass(ctypes.c_void_p(kernel.GetCurrentProcess()))
    return held, os.environ.get('OPENBLAS_NUM_THREADS'), priority


class ClipPool(unittest.TestCase):
    def test_a_worker_holds_the_skeleton_on_one_thread_below_normal_priority(self):
        with patch.dict(os.environ):
            os.environ.pop('OPENBLAS_NUM_THREADS', None)
            with clip_pool.clip_pool(hold, 'skeleton', 1) as pool:
                s, threads, priority = pool.submit(tell, 0).result()
        self.assertEqual((s, threads), ('skeleton', '1'))
        if os.name == 'nt':
            self.assertEqual(priority, clip_pool.BELOW_NORMAL)

    def test_the_number_of_processes_has_a_ceiling(self):
        for cpus, workers, wanted in ((32, None, 8), (32, 14, 8), (32, 3, 3), (6, None, 3), (1, None, 1), (None, None, 1)):
            with patch.object(clip_pool, 'ProcessPoolExecutor') as pool, patch.object(os, 'cpu_count', return_value=cpus), patch.dict(os.environ):
                clip_pool.clip_pool(hold, None, workers)
            self.assertEqual(pool.call_args.args[0], wanted, (cpus, workers))


if __name__ == '__main__':
    unittest.main()
