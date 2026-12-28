"""What is being made at this moment, for the open UzCatalog. One small file per job in cache/now/, gone when the job ends.

In a script, round the work itself:
    with now.at('Environments/Farm', 'high', 'TRELLIS.2 makes the high', pieces=['BeamA'], about=130):
        ...
In a script that does one thing for one creature or map, one line at its start; the note goes when the program ends:
    now.sign(out, 'bake', 'the maps are baked', about=600)          `out`: any path inside the folder of the creature or map
By hand, for what no script tells (an agent at work on a level, a rig, clips), until --end or the minutes are over:
    python Pipeline/panel/now.py "Environments/Farm" engine "the level is put together in Unreal" [--pieces A B] [--minutes 30] [--waiting]
    python Pipeline/panel/now.py "Environments/Farm" engine --end          python Pipeline/panel/now.py     (lists what is at work)
The alarm: what is over its time, once per job; the coordinator lets it run in the background, it ends with the first alarm:
    python Pipeline/panel/now.py --late [--wait] [--only Creatures/Mounts Races]

item: the folder of the creature or map; of a player the folder of the model (Races/Humans/Male): the catalogue has one entry per race, so the note goes to the race with the model as its piece. step: the key of the step in the catalogue (references concept parts sketch high fit regions low_uv bake paint fur rig animation audio final engine). what: a few plain words.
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
UNKNOWN, QUEUE, LEAST = 45 * 60, 20 * 60, 5 * 60      # late: a job without `about`; a job that only waits; never sooner than this
NOT_A_MODEL = {'Temp', 'Docs', 'Project', 'Concept', 'Final'}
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
            if n['pid'] or time.time() > n['until'] + 3600:                 # by hand and over its time: kept an hour for the alarm, not in the list
                f.unlink(missing_ok=True)
        else:
            found.append({**n, 'file': f.name})
    return sorted(found, key=lambda n: n['since'])


def entry(item, pieces=()):
    """The entry of the catalogue and the pieces in it: Races/Humans/Male is the piece Male of Races/Humans."""
    parts = str(item).replace('\\', '/').strip('/').split('/')
    if parts[0] == 'Races' and len(parts) > 2:
        return '/'.join(parts[:2]), [*([] if parts[2] in NOT_A_MODEL else [parts[2]]), *pieces]
    return '/'.join(parts), list(pieces)


def write(file, item, step, what, pieces=(), about=None, waiting=False, pid=None, seconds=LONGEST):
    item, pieces = entry(item, pieces)
    NOTES.mkdir(parents=True, exist_ok=True)
    t = time.time()
    note = {'format': 'uz.now/1', 'item': item, 'step': step, 'what': what, 'pieces': pieces, 'about': about, 'waiting': waiting, 'since': round(t, 1), 'until': round(t + seconds, 1),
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


def read():
    """Every note as it lies there, also one whose time is over."""
    for f in NOTES.glob('*.json') if NOTES.is_dir() else ():
        with contextlib.suppress(OSError, ValueError):
            yield {**json.loads(f.read_text(encoding='utf8')), 'file': f.name}


def late(n, t):
    """Why this job is late at the time t, or None. By hand the minutes are what its maker promised; a script says its usual seconds."""
    been = t - n['since']
    if n['waiting']:
        return f'waits in the queue for {been / 60:.0f} min' if been > QUEUE else None
    if not n['pid']:
        return f'promised {(n["until"] - n["since"]) / 60:.0f} min, they are over and nobody ended it' if t > n['until'] else None
    limit = max(2 * n['about'], LEAST) if n['about'] else UNKNOWN
    return f'runs for {been / 60:.0f} min, usual are {n["about"] / 60:.0f}' if n['about'] and been > limit else f'runs for {been / 60:.0f} min' if been > limit else None


def alarms(seen, only=(), t=None):
    """The late jobs that `seen` (file and start of a job) does not hold yet; they are added to it."""
    t, found = time.time() if t is None else t, []
    for n in sorted(read(), key=lambda n: n['since']):
        key = f'{n["file"]} {n["since"]} {n["waiting"]}'
        if key in seen or (only and not n['item'].startswith(tuple(only))) or (n['pid'] and not running(n['pid'])):
            continue
        why = late(n, t)
        if why:
            seen.add(key)
            found.append(f'LATE {n["item"]} {" ".join(n["pieces"])} [{n["step"]}] {n["what"]}: {why}')
    return found


def watch(wait, only):
    memory = NOTES.parent / 'late.json'
    while True:
        try:
            seen = set(json.loads(memory.read_text(encoding='utf8')))
        except (OSError, ValueError):
            seen = set()
        found = alarms(seen, only)
        if found:
            memory.write_text(json.dumps(sorted(seen)[-400:]), encoding='utf8')
            print(*found, sep='\n')
        if found or not wait:
            return
        time.sleep(15)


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
    """The creature, map or player a file belongs to: Environments/<Name>, Creatures/<Family>/<Name> or Races/<Race>/<Model>; None elsewhere."""
    try:
        p = Path(path).resolve().relative_to(ROOT).parts
    except ValueError:
        return None
    deep = {'Environments': 2, 'Creatures': 3, 'Races': 3}.get(p[0] if p else '', 0)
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
    p.add_argument('--late', action='store_true')
    p.add_argument('--wait', action='store_true')
    p.add_argument('--only', nargs='*', default=[])
    a = p.parse_args()
    if a.late:
        return watch(a.wait, a.only)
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
