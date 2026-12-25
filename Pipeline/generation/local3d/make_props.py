"""Props from their pictures to the low, with Direct3D-V3 1.1 on this computer, no credits:   PROPS_HOME=<biome> python Pipeline/generation/local3d/make_props.py NAME ... [--again] [--high] [--low]

Before: Concept/Props/NAME.png (one object alone on a plain ground, by GPT), NAME-ID.png when it has several substances, and its line in the table P of Project/props_tables.py
        (example: Pipeline/environment/props/examples/props_tables.py).
        NAME-left.png, NAME-back.png, NAME-right.png beside it, true views of the same object each named by its own side: they are used when they are there, else the generator invents those sides.
After:  high, low with UV, substances, and Project/local/look-*.jpg: high, id, low and islands from four sides. LOOK AT THEM before the bake: the generator invents what the picture does not
show and can get a form wrong (an axle came with an elbow). A form that is wrong is generated again from a clearer picture, or built by script.
What is there already is not made again; --again makes it anew from the generation on, --high from the cleaned mesh on (a changed size, turn or list of
substances), --low from the finished high on (another number of triangles). A form that Direct3D-V3 did not get right: --again --trellis makes it with TRELLIS.2, from the front picture only; the newest one counts. Two runs may work on the same biome: each piece belongs to the one that began it, the other waits and goes on. --sheet=NAME gives the
pictures another name than `look`, so that two runs for the same biome do not write over each other's."""
import atexit
import os
import subprocess
import sys
import time
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
HERE, PROPS, VENV = Path(__file__).resolve().parent, ROOT / 'Pipeline/environment/props', ROOT / 'Tools/local3d/venv/Scripts/python.exe'
sys.path += [str(ROOT / 'Pipeline/panel'), str(PROPS)]
import now   # noqa: E402
from prop_home import HOME   # noqa: E402   PROPS_HOME, or a message that says what is missing

LOCAL = HOME / 'Project/local'
names = [a for a in sys.argv[1:] if not a.startswith('-')]
again, high, low = ('--again' in sys.argv), ('--high' in sys.argv), ('--low' in sys.argv)
model = 'trellis' if '--trellis' in sys.argv else 'direct'
sheet_name = next((a.split('=', 1)[1] for a in sys.argv if a.startswith('--sheet=')), 'look')
env = {**os.environ, 'PROPS_HOME': str(HOME), 'PYTHONUTF8': '1', 'PYTHONPATH': str(ROOT / 'Tools/uv-relax-lib')}
clean_env = {k: v for k, v in env.items() if k != 'PYTHONPATH'}          # the model's Python has its own packages


def run(*argv, env=env, must=True):
    script = next(Path(str(a)).name for a in argv if str(a).endswith('.py'))
    t = time.time()
    with subprocess.Popen([str(a) for a in argv], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf8', errors='replace', creationflags=subprocess.CREATE_NO_WINDOW) as r:
        for line in r.stdout:
            line = line.split('\r')[-1].rstrip()
            if line and 'it/s]' not in line and not line.startswith('LOOK'):
                print(line, flush=True)
    print(f'-- {script} {time.time() - t:.0f} s', flush=True)
    if r.returncode and must:
        sys.exit(f'stopped at {script}')


def claim(name):
    """The piece is ours until this program ends; waits while another run is making it."""
    f = LOCAL / f'{name}.making'
    while True:
        try:
            with open(f, 'x') as h:
                h.write(str(os.getpid()))
            atexit.register(f.unlink, missing_ok=True)
            return
        except FileExistsError:
            try:
                other = int(f.read_text() or 0)
            except (OSError, ValueError):
                other = 0
            if other and not now.running(other):
                f.unlink(missing_ok=True)
            time.sleep(2)


def newest(name):
    """The raw mesh of a piece that was generated last, by either generator; None when it has none."""
    return max((f for m in ('direct', 'trellis') if (f := LOCAL / f'{name}-{m}.glb').is_file()), key=lambda f: f.stat().st_mtime, default=None)


missing = [n for n in names if not (HOME / f'Concept/Props/{n}.png').is_file()]
if missing or not names:
    sys.exit(f'no picture in {HOME / "Concept/Props"} for: {", ".join(missing)}' if names else __doc__)
LOCAL.mkdir(parents=True, exist_ok=True)
# a piece whose low is there is made, by whatever generator, also when its raw mesh was thrown away since
todo = [n for n in names if again or not (newest(n) or (HOME / f'Props/{n}/Project/packed.npz').is_file())]
sides = {n: [x for s in ('left', 'back', 'right') if (p := HOME / f'Concept/Props/{n}-{s}.png').is_file() for x in (f'--{s}', p)] for n in todo if model == 'direct'}
single = [n for n in todo if not sides.get(n)]
if single and model == 'direct':
    print('from one picture only, the generator invents the other sides:', *single, flush=True)
for some in [[n] for n in todo if n not in single] + ([single] if single else []):          # the other sides belong to one front picture
    start = time.time() - 1
    run(VENV, HERE / 'local3d.py', '--out', LOCAL, '--models', model, *sides.get(some[0], []), *[HOME / f'Concept/Props/{n}.png' for n in some], env=clean_env)
    if failed := [n for n in some if not (f := LOCAL / f'{n}-{model}.glb').is_file() or f.stat().st_mtime < start]:
        sys.exit(f'not generated: {", ".join(failed)}')          # stopped as asked, or by the guard: never go on with an older mesh
meshes = {n: LOCAL / f'{n}-{model}.glb' if n in todo else newest(n) for n in names}
raw = [n for n in names if n in todo or meshes[n] and not meshes[n].with_name(f'{meshes[n].stem}-clean.npz').is_file()]
if raw:
    run(VENV, HERE / 'clean.py', *[meshes[n] for n in raw], env=clean_env)
for n in sorted(names):
    claim(n)
new = [n for n in names if n in raw or high or low or not (HOME / f'Props/{n}/Project/packed.npz').is_file()]
if new:
    item = now.home(HOME) or ''                                         # the signs are for the open UzCatalog
    if shape := [n for n in new if not low or n in raw or not (HOME / f'Props/{n}/Project/mid.npz').is_file()]:
        with now.at(item, 'high', 'the high gets its size, stands level, loses what nobody sees', pieces=shape, about=200 * len(shape)):
            run(ROOT / 'Tools/mesh-venv/Scripts/python.exe', HERE / 'prop_high.py', *shape)
    for n in new:
        for wait in range(20):                                               # of the high before this one; the bake lane may be reading it this very moment
            try:
                (HOME / f'Props/{n}/Project/packed.npz').unlink(missing_ok=True)
                break
            except PermissionError:
                time.sleep(1)
    with now.at(item, 'low_uv', 'low, UV and substances', pieces=new, about=40 * len(new)):
        run(sys.executable, '-W', 'ignore', PROPS / 'prop_low.py', *new, '--from', 'charts', '-j', '2', must=False)
        long = [n for n in new if not (HOME / f'Props/{n}/Project/packed.npz').is_file()]
        if long:                                                             # one long strip leaves the sheet empty: made into halves
            run(sys.executable, '-W', 'ignore', HERE / 'uv_halves.py', *long)
        run(sys.executable, '-W', 'ignore', PROPS / 'prop_id.py', *new, '-j', '2')
for mode in ('high', 'id', 'low', 'islands'):
    run(sys.executable, '-W', 'ignore', PROPS / 'prop_look.py', mode, LOCAL / f'{sheet_name}-{mode}.jpg', *names, '-c', '1', '-s', '620', '-v', '0,16;90,10;180,16;270,10')
with Image.open(LOCAL / f'{sheet_name}-high.jpg') as sheet:       # one row for each piece: UzCatalog shows it with the pictures of the piece
    tall = sheet.height // len(names)
    for i, n in enumerate(names):
        sheet.crop((0, i * tall, sheet.width, (i + 1) * tall)).save(HOME / f'Props/{n}/Project/look-high.jpg', quality=90)
print('look at', *[(LOCAL / f'{sheet_name}-{m}.jpg').as_posix() for m in ('high', 'id', 'low', 'islands')])
