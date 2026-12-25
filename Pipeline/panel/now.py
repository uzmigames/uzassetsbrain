"""What is being made at this moment, for the open UzCatalog. One small file per job in cache/now/, gone when the job ends.

In a script, round the work itself:
    with now.at('Environments/Farm', 'high', 'TRELLIS.2 makes the high', pieces=['BeamA'], about=130):
        ...
In a script that does one thing for one creature or map, one line at its start; the note goes when the program ends:
    now.sign(out, 'bake', 'the maps are baked', about=600)          `out`: any path inside the folder of the creature or map
By hand, for what no script tells (an agent at work on a level, a rig, clips), until --end or the minutes are over:
    python Pipeline/panel/now.py "Environments/Farm" engine "the level is put together in Unreal" [--pieces A B] [--minutes 30] [--waiting]
    python Pipeline/panel/now.py "Environments/Farm" engine --end          python Pipeline/panel/now.py     (lists what is at work)

item: the folder of the creature or map. step: the key of the step in the catalogue (concept sketch high regions low_uv bake paint fur rig animation audio final engine). what: a few plain words.
waiting: the job stands in a queue (the graphics card, a lock). about: the usual seconds of this job, None when unknown. A note counts only while its program runs, and never after `until`."""
import argparse
import atexit
import contextlib
import ctypes
import itertools
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NOTES = Path(__file__).resolve().parent / 'cache' / 'now'
LONGEST = 6 * 3600
_number = itertools.count()


def running(pid):
    if os.name != 'nt':
        return Path(f'/proc/{pid}').exists()
    kernel = ctypes.windll.kernel32
    kernel.OpenProcess.restype = ctypes.c_void_p
    handle = kernel.OpenProcess(0x1000, False, int(pid))                 # only to ask, no right to change it
    if not handle:
        return False
    code = ctypes.c_ulong()
    alive = kernel.GetExitCodeProcess(ctypes.c_void_p(handle), ctypes.byref(code)) and code.value == 259
    kernel.CloseHandle(ctypes.c_void_p(handle))
    return bool(alive)


def notes():
    """The jobs at work, oldest first; what a dead program left is taken away."""
    found = []
    for f in NOTES.glob('*.json') if NOTES.is_dir() else ():
        try:
            n = json.loads(f.read_text(encoding='utf8'))
        except (OSError, ValueError):
            continue
        if time.time() > n['until'] or (n['pid'] and not running(n['pid'])):
            f.unlink(missing_ok=True)
        else:
            found.append({**n, 'file': f.name})
    return sorted(found, key=lambda n: n['since'])


def write(file, item, step, what, pieces=(), about=None, waiting=False, pid=None, seconds=LONGEST):
    NOTES.mkdir(parents=True, exist_ok=True)
    t = time.time()
    note = {'format': 'uz.now/1', 'item': item, 'step': step, 'what': what, 'pieces': list(pieces), 'about': about, 'waiting': waiting, 'since': round(t, 1), 'until': round(t + seconds, 1),
            'pid': os.getpid() if pid is None else pid}
    draft = NOTES / f'{file}.{os.getpid()}.part'
    draft.write_text(json.dumps(note, ensure_ascii=False), encoding='utf8')
    for _ in range(5):                                                   # the catalogue may be reading the older one
        try:
            draft.replace(NOTES / file)
            return
        except PermissionError:
            time.sleep(.05)
    draft.unlink(missing_ok=True)


def drop(file):
    with contextlib.suppress(OSError):
        (NOTES / file).unlink()


@contextlib.contextmanager
def at(item, step, what, **more):
    """The sign must never stop the work it tells about: what goes wrong with it is left out."""
    file = f'{os.getpid()}-{next(_number)}.json'
    with contextlib.suppress(OSError):
        write(file, item, step, what, **more)
    try:
        yield
    finally:
        drop(file)


def home(path):
    """The creature or map a file belongs to: Environments/<Name> or Creatures/<Family>/<Name>; None elsewhere."""
    try:
        p = Path(path).resolve().relative_to(ROOT).parts
    except ValueError:
        return None
    deep = {'Environments': 2, 'Creatures': 3}.get(p[0] if p else '', 0)
    return '/'.join(p[:deep]) if deep and len(p) >= deep else None


def sign(path, step, what, **more):
    """A note from here until this program ends, for the creature or map `path` lies in; elsewhere none."""
    item, file = home(path), f'{os.getpid()}-{next(_number)}.json'
    if item:
        with contextlib.suppress(OSError):
            write(file, item, step, what, **more)
            atexit.register(drop, file)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('item', nargs='?')
    p.add_argument('step', nargs='?')
    p.add_argument('what', nargs='?', default='')
    p.add_argument('--pieces', nargs='*', default=[])
    p.add_argument('--minutes', type=float, default=30)
    p.add_argument('--waiting', action='store_true')
    p.add_argument('--end', action='store_true')
    a = p.parse_args()
    if not a.item:
        for n in notes():
            print(f'{(time.time() - n["since"]) / 60:5.1f} min', n['item'], n['step'], 'waiting:' if n['waiting'] else '', n['what'], *n['pieces'])
        return
    if not a.step or not (ROOT / a.item).is_dir():
        sys.exit(f'no such folder or no step: {a.item} {a.step}')
    file = 'hand-' + ''.join(c if c.isalnum() else '-' for c in f'{a.item}-{a.step}') + '.json'
    if a.end:
        drop(file)
    elif not a.what:
        sys.exit('say in a few words what is being done')
    else:
        write(file, a.item, a.step, a.what, a.pieces, waiting=a.waiting, pid=0, seconds=a.minutes * 60)


if __name__ == '__main__':
    main()
