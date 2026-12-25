"""The worker processes that author clips side by side. Several sessions share this machine, so a pool has at most MOST
processes, they run below normal priority, and the matrix library of each keeps to one thread: OpenBLAS otherwise reserves
1.6 GB per process for 24 threads that the small matrices of a clip never use (measured: 1,730 MB against 179 MB,
the same time and the same numbers)."""
import os
from concurrent.futures import ProcessPoolExecutor

MOST = 8
BELOW_NORMAL = 0x4000


def _start(hold, s):
    if os.name == 'nt':
        import ctypes
        kernel = ctypes.windll.kernel32
        kernel.GetCurrentProcess.restype = ctypes.c_void_p
        kernel.SetPriorityClass(ctypes.c_void_p(kernel.GetCurrentProcess()), BELOW_NORMAL)
    hold(s)


def clip_pool(hold, s, workers=None):
    """A pool whose processes have called hold(s). workers: fewer than MOST, when the caller wants fewer."""
    os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')             # read by the workers when they import numpy
    return ProcessPoolExecutor(max(1, min(workers or MOST, MOST, (os.cpu_count() or 2) // 2)), initializer=_start, initargs=(hold, s))
