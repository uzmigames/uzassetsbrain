"""Low and UV of the props:   PROPS_HOME=<biome> python prop_low.py Name ... [-j N] [--from mid|charts|uv]      (system Python; no name = all of the table P)
high.npz (props.py shape) -> mid.npz (prop_mid.py) -> low.npz (prop_charts.py) -> packed.npz, layout.png (prop_uv.py). One line per prop; the log is Props/Name/Project/low.log.
A prop that fails does not stop the others; the call ends with an error if any did."""
import ctypes, os, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
HERE = Path(__file__).resolve().parent
from prop_home import HOME, MESH_PYTHON, NUMERIC, ROOT, TABLES, table
# Triangles of LOD0 by what the piece needs at the third-person camera (eyes at 1.7 m). Stone and joinery by their outline: 6000. Turned, carved or heaped things: 9000. Many bars, cloth, bodies: 12000.
# Open ironwork, chains, racks, skeletons: 16000. The table TRIS of the biome names those that differ from the usual 9000; for what is sold and seen close, quality comes before the count.
TRIS, USUAL = table('TRIS', {}), 9000
CUT = table('CUT', {})                                                          # per prop: least = smallest island as a share of the surface, stop = cost at which joining ends
STEPS = {'mid': (MESH_PYTHON, 'prop_mid.py', 'mid.npz'), 'charts': (sys.executable, 'prop_charts.py', 'low.npz'), 'uv': (sys.executable, 'prop_uv.py', 'packed.npz')}


def one(a):
    name, first = a; D = HOME / f'Props/{name}/Project'; out = []; env = {**os.environ, 'PYTHONPATH': str(NUMERIC), 'OMP_NUM_THREADS': '2', 'PYTHONUTF8': '1'}; todo = list(STEPS)[list(STEPS).index(first):]
    for k in todo: (D / STEPS[k][2]).unlink(missing_ok=True)
    for k in todo:
        exe, script, made = STEPS[k]; r = subprocess.run([str(exe), script, name, '-j', '1'], cwd=HERE, env=env, capture_output=True, text=True, encoding='utf-8', errors='replace', creationflags=subprocess.CREATE_NO_WINDOW); text = (r.stdout + r.stderr).strip(); out.append(text)
        if r.returncode or not (D / made).exists(): (D / 'low.log').write_text('\n'.join(out), encoding='utf-8'); return f'FAILED {name} at {k}: {text[-300:]}'
    (D / 'low.log').write_text('\n'.join(out), encoding='utf-8'); return '\n'.join(o.splitlines()[-1] for o in out)


if __name__ == '__main__':
    ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1), 0x4000); a = sys.argv[1:]; opt = {'-j': '4', '--from': 'mid'}       # below normal, inherited: somebody works on this machine
    for k in list(opt):
        if k in a: i = a.index(k); opt[k] = a[i + 1]; del a[i:i + 2]
    with ThreadPoolExecutor(int(opt['-j'])) as ex: R = [(print(r, flush=True), r)[1] for r in ex.map(one, [(n, opt['--from']) for n in a or [*TABLES.P]])]
    sys.exit(any(r.startswith('FAILED') for r in R))
