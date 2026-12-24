"""Keeps a local generator from taking the computer away from the other programs.

Why: an editor went down while a generation was starting beside Unreal. Pipeline/render/gpu_turn.py only orders the programs that ask for a turn; Unreal, VS Code and the desktop never ask. This looks at what they all use together:

  the memory of the card, what the card borrows from the RAM ("shared"), and the memory Windows can still promise ("commit"; at zero, programs fall).

room()   before an object: waits while Unreal compiles or while there is too little free, says why, and gives up with a clear message after a while
turn()   the same together with the turn of gpu_turn.py: nobody holds the card while waiting for memory
Watch    during an object: reads the three every second, keeps the peaks, and names the reason when a limit is passed
What is running is stopped by asking it (interrupt), never by killing it: a program killed in the middle of its work on the card makes the driver report an error (event 153)."""
import csv
import ctypes
import subprocess
import sys
import threading
import time
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[3] / 'Pipeline/render'))
import gpu_turn  # noqa: E402

GIB = 1 << 30
KEEP_FREE = 5                   # GiB of the card that the generator leaves alone, whoever uses the rest (--vram-headroom). The last step, voxels to mesh, takes more: CARD_LEFT holds it
CARD_LEFT = 2.5                 # GiB: less than this free on the card during an object stops it
FREE_BEFORE = 14                # GiB free on the card before an object starts
COMMIT_BEFORE, COMMIT_LEFT = 45, 12
COMMIT_CLEAN = 25               # the same before a cleaning, which loads no model
RAM_FREE = 45                   # GiB of RAM: under it ComfyUI drops the models it no longer needs (--cache-ram); with its own limit of 10 it left Windows 12 to promise
SHARED_MOST = 24                # GiB more than before the object: the generator keeps its own weights there (pinned), 10 to 16 seen; the RAM behind them is watched by COMMIT_LEFT
BUSY = ('UnrealEditor-Cmd.exe', 'ShaderCompileWorker.exe')
QUIET = subprocess.CREATE_NO_WINDOW


class Status(ctypes.Structure):
    _fields_ = [('size', ctypes.c_ulong), ('load', ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in ('ram', 'ram_free', 'commit', 'commit_free', 'v', 'v_free', 'x')]


def commit_free():
    s = Status(size=ctypes.sizeof(Status))
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s))
    return s.commit_free / GIB


def card():
    """Used and total GiB of the card, all programs together."""
    out = subprocess.run(['nvidia-smi', '--query-gpu=memory.used,memory.total', '--format=csv,noheader,nounits'], capture_output=True, text=True, creationflags=QUIET).stdout
    used, total = (float(x) / 1024 for x in out.splitlines()[0].split(','))
    return used, total


def running(names):
    out = subprocess.run(['tasklist', '/fo', 'csv', '/nh'], capture_output=True, text=True, errors='replace', creationflags=QUIET).stdout
    return sorted({r[0] for r in csv.reader(out.splitlines()) if r and r[0] in names})


def lack(warm=False, commit=COMMIT_BEFORE):
    """Why an object must not start now, or an empty text. `warm`: the generator already holds its models, so only the others are looked at."""
    used, total = card()
    if busy := running(BUSY):
        return f'{", ".join(busy)} is working'
    if warm:
        return '' if commit_free() > COMMIT_LEFT + 6 else f'Windows can promise only {commit_free():.0f} GiB more'
    if total - used < FREE_BEFORE:
        return f'only {total - used:.1f} of {total:.1f} GiB of the card are free, {FREE_BEFORE} are needed'
    if commit_free() < commit:
        return f'Windows can promise only {commit_free():.0f} GiB more, {commit} are needed'
    return ''


def room(stop=lambda: False, longest=1800, every=5., warm=False, commit=COMMIT_BEFORE):
    """True when there is room. Waits for it, and gives up after `longest` seconds."""
    start = said = 0.
    while why := lack(warm, commit):
        now = time.time()
        start = start or now
        if stop():
            return False
        if now - start > longest:
            raise SystemExit(f'GUARD: no room for {longest / 60:.0f} minutes ({why}); nothing was started. Close something and run it again: what is made is kept.')
        if now - said > 60:
            said = now
            print(f'GUARD: waiting, {why}', flush=True)
        time.sleep(every)
    return True


def turn(stop=lambda: False, commit=COMMIT_BEFORE):
    """The turn of the card with room on it, True when both are there. Who waits for room does not hold the turn: otherwise the ones that could free the memory wait for it."""
    while room(stop, commit=commit):
        gpu_turn.take()
        if not lack(commit=commit):
            return True
        gpu_turn.give()
        time.sleep(6)
    return False


class Watch(threading.Thread):
    """The three memories, every second. `why` is the reason to stop, empty as long as all is well."""
    def __init__(self):
        super().__init__(daemon=True)
        self.why, self.on = '', True
        used, self.total = card()
        self.peak = {'card_gib': used, 'shared_gib': 0., 'commit_free_gib': commit_free()}
        self.program = subprocess.Popen(['typeperf', r'\GPU Adapter Memory(*)\Shared Usage', '-si', '1'], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, errors='replace', creationflags=QUIET)
        self.shared, self.before = 0., None
        threading.Thread(target=self.read_shared, daemon=True).start()
        self.start()

    def read_shared(self):
        for line in self.program.stdout:
            try:
                self.shared = sum(float(x) for x in next(csv.reader([line]))[1:]) / GIB
            except (ValueError, StopIteration):
                continue
            self.before = self.shared if self.before is None else self.before

    def run(self):
        while self.on:
            used, commit, shared = card()[0], commit_free(), self.shared
            p = self.peak
            p['card_gib'], p['shared_gib'], p['commit_free_gib'] = max(p['card_gib'], used), max(p['shared_gib'], shared), min(p['commit_free_gib'], commit)
            if self.total - used < CARD_LEFT:
                self.why = f'{used:.1f} of {self.total:.1f} GiB of the card in use'
            elif shared - (self.before or 0) > SHARED_MOST:
                self.why = f'the card borrows {shared:.1f} GiB of the RAM'
            elif commit < COMMIT_LEFT:
                self.why = f'Windows can promise only {commit:.0f} GiB more'
            time.sleep(1)

    def end(self):
        self.on = False
        self.program.terminate()
        return {k: round(v, 1) for k, v in self.peak.items()}


if __name__ == '__main__':
    print('room' if not lack() else f'no room: {lack()}', '| card %.1f of %.1f GiB' % card(), '| Windows can promise %.0f GiB more' % commit_free())
