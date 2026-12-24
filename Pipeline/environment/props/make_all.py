"""All pieces of a package from their pictures to the low, piece by piece in three lanes: the graphics card generates one, cleans the one before it, and the processor turns the one before that into
high, low and substances. A finished high shows in the open UzCatalog every few minutes, so that the owner sees what is being made.
    PROPS_HOME=<biome> python make_all.py [Name ...]     without names: the open package only (packs.py); what is there already is not made again
    PROPS_HOME=<biome> python make_all.py --low          beside it: one more lane for the low, which takes longer than the card (a third would leave the generator without memory)
To stop it, create the file Tools/local3d/work/stop (never kill it). After each five, look at Project/local/looks/<number>-high.jpg, -id.jpg, -low.jpg, -islands.jpg: is the form right, does it stand level?"""
import os
import shutil
import socket
import subprocess
import sys
import threading
import time

from PIL import Image

from prop_home import HOME, ROOT

LOCAL, MAKE = HOME / 'Project/local', ROOT / 'Pipeline/generation/local3d'
VENV, STOP = ROOT / 'Tools/local3d/venv/Scripts/python.exe', ROOT / 'Tools/local3d/work/stop'
sys.path.insert(0, str(ROOT / 'Pipeline/panel'))
import now   # noqa: E402
import packs   # noqa: E402

ITEM, LOOKS, MODES = now.home(HOME) or HOME.name, LOCAL / 'looks', ('high', 'id', 'low', 'islands')
names = [a for a in sys.argv[1:] if a != '--low'] or (packs.open_pack() or ('', []))[1]
env = {**os.environ, 'PYTHONUTF8': '1', 'PROPS_HOME': HOME.as_posix()}
env.pop('PYTHONPATH', None)
fives, start = [names[i:i + 5] for i in range(0, len(names), 5)], time.time()
raw, clean = lambda n: LOCAL / f'{n}-trellis.glb', lambda n: LOCAL / f'{n}-trellis-clean.npz'   # noqa: E731
generated, cleaned = {n: threading.Event() for n in names}, {n: threading.Event() for n in names}      # set when the lane before has done with a piece, made or not


def say(*what):
    print(f'{(time.time() - start) / 60:6.1f} min', *what, flush=True)


def run(log, *argv):
    with open(LOOKS / log, 'a', encoding='utf8') as f:
        return subprocess.run([str(a) for a in argv], env=env, cwd=ROOT, stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS).returncode


def busy():
    """A generator is at work: one at a time on the card."""
    with socket.socket() as s:
        s.settimeout(1)
        return s.connect_ex(('127.0.0.1', 8199)) == 0


def queue(done=False):
    """The pieces that wait for their turn, for the open UzCatalog."""
    file, rest = f'{os.getpid()}-queue.json', [n for n in names if not raw(n).is_file() and not generated[n].is_set()]
    if rest and not done:
        now.write(file, ITEM, 'high', 'in the queue', pieces=rest, waiting=True)
    else:
        now.drop(file)


def generate():
    """Five at a time in one run of the generator; between two runs another session may take it."""
    for five in fives:
        new = [n for n in five if not raw(n).is_file()]
        if new and not STOP.exists():
            if busy():
                say('waiting for the generator of another session')
                with now.at(ITEM, 'high', 'waits until another session has done with the generator', pieces=new[:1], waiting=True):
                    while busy():
                        time.sleep(5)
            if run('generate.log', VENV, MAKE / 'local3d.py', '--out', LOCAL, *[HOME / f'Concept/Props/{n}.png' for n in new]):
                say('STOPPED while generating', *new, '- see looks/generate.log')
        for n in five:
            generated[n].set()


def scrub():
    for n in names:
        while not raw(n).is_file() and not generated[n].wait(2):
            pass
        queue()
        if not raw(n).is_file():
            say('NOT MADE', n, '- see looks/generate.log')
        elif not clean(n).is_file() and run('clean.log', VENV, MAKE / 'clean.py', raw(n)):
            say('NOT CLEANED', n, '- see looks/clean.log')
        cleaned[n].set()


def lower():
    for i, five in enumerate(fives):
        made = []
        for n in five:
            cleaned[n].wait()
            if clean(n).is_file():
                if run('low.log', sys.executable, MAKE / 'make_props.py', n):
                    say('FAILED high or low of', n, '- see looks/low.log')
                else:
                    made.append(n)
                    say('low ready:', n)
                    for m in MODES:
                        shutil.copyfile(LOCAL / f'look-{m}.jpg', LOOKS / f'{n}-{m}.jpg')
        for m in MODES if made else ():
            rows = [Image.open(LOOKS / f'{n}-{m}.jpg') for n in made]
            sheet, y = Image.new('RGB', (max(r.width for r in rows), sum(r.height for r in rows))), 0
            for r in rows:
                sheet.paste(r, (0, y))
                y += r.height
            sheet.save(LOOKS / f'{names.index(five[0]) // 5 + 1:02}-{m}.jpg', quality=90)
        say('LOOK AT looks/', f'{i + 1:02} of {len(fives)}', *made)


def more():
    """One more lane for the low: any cleaned piece that nobody is making (make_props.py leaves NAME.making while it works)."""
    rest = list(names)
    while rest and not STOP.exists():
        rest = [n for n in rest if not (HOME / f'Props/{n}/Project/packed.npz').is_file() and not (LOCAL / f'{n}.making').exists()]
        n = next((n for n in rest if clean(n).is_file() and time.time() - clean(n).stat().st_mtime > 5), None)
        if n:
            rest.remove(n)
            say('low ready:' if not run('low.log', sys.executable, MAKE / 'make_props.py', n, f'--sheet=looks/{n}') else 'FAILED high or low of', n)
        else:
            time.sleep(5)


LOOKS.mkdir(parents=True, exist_ok=True)
if '--low' in sys.argv:
    more()
    say('end of the second lane')
    sys.exit()
queue()
lanes = [threading.Thread(target=t) for t in (generate, scrub, lower)]
try:
    for t in lanes:
        t.start()
    for t in lanes:
        t.join()
finally:
    queue(done=True)
say('end')
