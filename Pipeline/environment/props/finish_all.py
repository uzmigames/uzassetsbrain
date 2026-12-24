"""Tones, bake, paint and delivery of every piece, beside the generation:
    PROPS_HOME=<biome> python -u finish_all.py [Name ...] [--bakes=2] [--paints=1] [--match] > <biome>/Project/local/looks/finish.log 2>&1

Without names: the pieces of the open package only (packs.py), and it ends when that one is delivered.
make_all.py brings the highs and the lows. Here every low is taken in the minute it is ready, and again when it was made anew: its tones are matched to its picture (match_tones.py), it is baked in one
of the machine's places for UzPainter, painted and written to Final/. A step is due when its result is missing or older than what it is made of. Ends when all are delivered, or when
<biome>/Temp/finish.stop exists. A piece that fails twice is left alone and named at the end. A piece of several substances waits until its areas were looked at (areas.py --seen NAME): the picture shows
one side of it, and what it does not show is a guess."""
import json
import os
import subprocess
import sys
import threading
import time

import numpy as np

from prop_home import HERE, HOME, NUMERIC, ROOT, table

sys.path[:0] = [str(ROOT / 'Pipeline/panel'), str(ROOT / 'Pipeline/creature'), str(ROOT / 'Pipeline/render')]
import gpu_turn                                                                 # noqa: E402
import now                                                                      # noqa: E402
import uz_paint                                                                 # noqa: E402
import packs                                                                    # noqa: E402
from props import P                                                             # noqa: E402

STOP, MATCH = HOME / 'Temp/finish.stop', HOME / 'Project/match.json'
SEEN = HOME / 'Project/areas_seen.json'                                                 # {piece: when its low was made whose areas were looked at}
FINE = 10                                                                       # pixels per centimetre a sheet has to give; a piece that has fewer at 2K is painted at 4K: quality comes before optimisation
QUIET = subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS
PLAIN = {**os.environ, 'PROPS_HOME': HOME.as_posix(), 'UZP_THREADS': '8', 'OMP_NUM_THREADS': '2', 'PYTHONUTF8': '1'}
PLAIN.pop('PYTHONPATH', None)
NUMBA = {**PLAIN, 'PYTHONPATH': NUMERIC.as_posix()}
option = {k: int(next((a.split('=')[1] for a in sys.argv if a.startswith(f'--{k}=')), d)) for k, d in (('bakes', 2), ('paints', 1))}
mine, matching, claims, tries = threading.Lock(), threading.Lock(), set(), {}   # matching: match.json is written by one at a time
start = time.time()
ITEM = now.home(HOME) or HOME.name
TAKE = [a for a in sys.argv[1:] if not a.startswith('--')] or (packs.open_pack() or ('', []))[1]      # one package at a time


def say(*what):
    print(time.strftime('%H:%M'), f'{(time.time() - start) / 60:5.1f} min', *what, flush=True)


def age(f):
    try:                                                                        # another step may just be writing it anew
        return f.stat().st_mtime
    except OSError:
        return 0.


def times(n):
    """When the low, its tones, its bake, its paint and its delivery were made; 0: not yet."""
    d = HOME / f'Props/{n}'
    match = json.loads(MATCH.read_text(encoding='utf8')) if MATCH.is_file() else {}
    low = 0. if (HOME / f'Project/local/{n}.making').exists() else age(d / 'Project/packed.npz')
    final = max((age(f) for f in (d / 'Final').rglob('*') if f.is_file()), default=0.) if (d / 'Final').is_dir() else 0.
    return low, n in match, age(d / f'Project/maps/{n}_Normal.png'), age(d / f'Project/paint/out/{n}_BaseColor.png'), final


def seen(n):
    return len(P[n][5].split()) == 1 or (json.loads(SEEN.read_text()) if SEEN.is_file() else {}).get(n, 0) >= age(HOME / f'Props/{n}/Project/packed.npz') - 1


def soft(n):
    """Painted by hand with an older prop_paint.py: its masks were a sheet of 2048 enlarged, its photographs 512 pixels."""
    f = HOME / f'Props/{n}/Project/paint/stack.json'
    return f.is_file() and '"sharp"' not in f.read_text(encoding='utf8')


def due(step):
    """The next piece this step has to take, claimed; None when there is none now."""
    with mine:
        for n in TAKE:
            low, toned, bake, paint, final = times(n)
            want = low and seen(n) and (bake < low if step == 'bake' else toned and bake >= low and (paint < bake or final < paint or soft(n)))
            if want and n not in claims and tries.get((step, n), 0) < 2 and time.time() - low > 5:
                claims.add(n)
                return n
    return None


def sheet(n):
    """The size of its painted sheet, as a power of two: a piece of 8 m has 1.6 pixels a centimetre at 2K and looks soft beside a stool."""
    with np.load(HOME / f'Props/{n}/Project/packed.npz', allow_pickle=True) as q:
        q, t = q['co'][q['tri']], q['uv']
    space = np.linalg.norm(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), axis=1).sum()
    a, b = t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]
    return 11 if 2048 * (np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]).sum() / space) ** .5 / 100 >= FINE else 12


def run(script, n, env, step, what, about, *more):
    t = time.time()
    with now.at(ITEM, step, what, pieces=[n], about=about):
        r = subprocess.run([sys.executable, '-W', 'ignore', str(HERE / script), n, *map(str, more)], cwd=HERE, env=env, capture_output=True, text=True, encoding='utf-8',
                           errors='replace', creationflags=QUIET)
    bad = r.returncode or 'FAILED' in r.stdout
    say('BAD' if bad else 'ok', script[:-3], n, f'{time.time() - t:.0f} s', (r.stdout[-700:] + r.stderr[-900:]) if bad else '')
    return not bad


def place():
    """One of the machine's places for UzPainter, by the rule of uz_paint.py: from the second on only while the memory holds one more. A lock of Windows, so a program that ends gives it back by itself."""
    while not STOP.exists():
        for i in range(uz_paint.PLACES):
            if i and not uz_paint.fits(i):
                break
            if held := gpu_turn.grab(gpu_turn.LOCK.with_name(f'uzpainter-{i + 1}.lock')):
                return held
        time.sleep(8)
    return None


def bake(n):
    if not times(n)[1] or '--match' in sys.argv:
        with matching:
            run('match_tones.py', n, NUMBA, 'bake', 'its tones are matched to its picture', 15)
    held = place()
    if not held:
        return
    with held:
        run('prop_bake.py', n, PLAIN, 'bake', 'the relief is baked from the high', 125, '-j', 1)
    time.sleep(9)                                                               # the others ask every eight seconds


def paint(n):
    size = sheet(n)
    painter, more = ('prop_refine.py', ('--into', 'paint')) if n in table('REFINED', ()) else ('prop_paint.py', ('-j', 1))
    t = times(n)
    if (t[3] > t[2] and not soft(n)) or run(painter, n, NUMBA, 'paint', 'the substances are painted' + (' at 4K' if size > 11 else ''), 70 if size == 11 else 160, '--log2', size, *more):                # painted already, and only the delivery failed: not painted again
        if run('prop_final.py', n, NUMBA, 'final', 'the delivery is written', 25, '-j', 1):
            run('publish.py', n, PLAIN, 'final', 'its picture is taken', 15)                  # without preview.png the catalogue does not say finished


def over():
    return STOP.exists() or all((t := times(n))[0] and t[4] >= t[3] > t[2] >= t[0] and not soft(n) or max(tries.get(('bake', n), 0), tries.get(('paint', n), 0)) >= 2 for n in TAKE)


def lane(step, do):
    while not over():
        n = due(step)
        if not n:
            time.sleep(6)
            continue
        try:
            tries[step, n] = tries.get((step, n), 0) + 1
            before = times(n)
            do(n)
            after = times(n)
            if (step == 'bake' and after[2] > before[2]) or (step == 'paint' and after[4] > before[4]):
                tries[step, n] = 0
        except Exception as e:                                                  # one piece never stops the others
            say('BAD', step, n, repr(e))
        finally:
            claims.discard(n)


if __name__ == '__main__':
    STOP.unlink(missing_ok=True)
    lanes = [threading.Thread(target=lane, args=('bake', bake)) for _ in range(option['bakes'])] + [threading.Thread(target=lane, args=('paint', paint)) for _ in range(option['paints'])]
    for i, t in enumerate(lanes):
        t.start()
        time.sleep(1)
    for t in lanes:
        t.join()
    ready = [n for n in TAKE if times(n)[4]]
    say('END', len(ready), 'of', len(TAKE), 'delivered; not:', *[n for n in TAKE if n not in ready])
