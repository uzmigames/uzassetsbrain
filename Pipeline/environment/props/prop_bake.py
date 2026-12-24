"""The bake of the props, in UzPainter on the processor, from the high onto the low:   PROPS_HOME=<biome> python prop_bake.py Name ... [-j N] [--size 12]
packed.npz + high.npz + regions/ -> maps/<Name>_{Normal,AO,WorldNormal,Curvature,ID}.png and maps/bake.json (hit fraction, seconds). --size: 11 = 2048, 12 = 4096.
Distances follow the piece: the ray is 1.5 times as long as the low lies from its high (99.9 % of the points); only when more than one texel in 500 misses is it baked again, with a second ray three times that for those texels."""
import ctypes, json, shutil, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
from prop_home import BLENDER, HERE, HOME, ROOT, UZPAINTER as UZ
FLAGS = subprocess.BELOW_NORMAL_PRIORITY_CLASS | subprocess.CREATE_NO_WINDOW; u = lambda p: Path(p).resolve().as_posix()
MAPS = {'Normal': ['normal_base', 'RGB', '16'], 'AO': ['ambient_occlusion', 'L', '16'], 'WorldSpaceNormal': ['world_space_normals', 'RGB', '16'], 'Curvature': ['curvature', 'L', '16'], 'ID': ['id', 'RGB', '8']}


def run(argv, log, need=None):
    r = subprocess.run([str(a) for a in argv], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace', creationflags=FLAGS); log.write_text(r.stdout, encoding='utf-8'); assert r.returncode == 0 and (need is None or need in r.stdout), (log.name, r.stdout[-900:]); return r.stdout


def surface(v, f, n=600000):
    """The vertices of the high and n points spread over its faces: a flat or cut place has few vertices, and measured from them alone the ray came out up to eight times too long."""
    q = v[f]; a = np.linalg.norm(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), axis=1); rng = np.random.default_rng(1); k = rng.choice(len(q), n, p=a / a.sum()); return np.concatenate([v, np.einsum('ij,ijk->ik', rng.dirichlet([1, 1, 1], n), q[k])])


def one(name, size):
    t0 = time.time(); D = HOME / f'Props/{name}/Project'; W, M = D / 'work', D / 'maps'; shutil.rmtree(W / 'uz', ignore_errors=True); W.mkdir(exist_ok=True); M.mkdir(exist_ok=True); p, h = np.load(D / 'packed.npz'), np.load(D / 'high.npz'); q = p['co'][p['tri']]; v = h['v']; S = float(np.ptp(v, 0).max()); rng = np.random.default_rng(0); a = np.linalg.norm(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), axis=1); k = rng.choice(len(q), 60000, p=a / a.sum()); b = rng.dirichlet([1, 1, 1], 60000); d = float(np.percentile(cKDTree(surface(v, h['f'])).query(np.einsum('ij,ijk->ik', b, q[k]))[0], 99.9)); near = float(np.clip(d * 1.5, .002 * S, .02 * S)); far = min(3 * near, .05 * S)
    run([BLENDER, '-b', '--factory-startup', '--python-exit-code', 2, '--python', HERE / 'prop_fbx.py', '--', D, name], W / 'fbx.log', 'PROP_FBX'); t1 = time.time()
    mats = [l['material'] for l in json.loads((D / 'regions/legend.json').read_text())['layers']]; (W / 'kin.json').write_text(json.dumps({'kin': {m: mats for m in mats}})); shutil.copy2(ROOT / 'Pipeline/creature/uz_bake.py', W / 'bake.py')          # an island of a prop runs over several materials, so a later ray may give any of them
    for i, ray in enumerate((near, far)):          # the second ray is baked alone, and its pass laid beside the first one
        passes = [near, far][:i + 1]; now = W / ('uz' if i == 0 else 'uz-far'); shutil.rmtree(now, ignore_errors=True); shutil.rmtree(W / 'maps', ignore_errors=True)
        cfg = {'low': u(W / 'low.fbx'), 'high': u(W / 'high.fbx'), 'set': name, 'name': name, 'out': u(now), 'size_log2': size, 'ao_cm': 25 * S, 'ao_rays': 64, 'curvature_radius_cm': .4 * S, 'curvature_rays': 16, 'thickness_cm': 6 * S, 'thickness_rays': 16, 'thickness_spread_deg': 30.0, 'passes': [[ray, ray, True]], 'maps': MAPS}; (W / 'uz-bake.json').write_text(json.dumps(cfg, indent=1))
        run([UZ, 'run', W / 'bake.py', u(W / 'uz-bake.json'), '--evaluator-profile', 'uzp-production-1'], W / 'uz-bake.log', '"status":"ok"'); t2 = time.time()
        if i:
            for q in now.glob('0-*'): q.rename(W / 'uz' / f'{i}{q.name[1:]}')
        run([sys.executable, ROOT / 'Pipeline/creature/uz_compose.py', W / 'uz', name, D / 'packed.npz', D / 'regions/legend.json', W / 'maps', 'Prop', W / 'kin.json'], W / 'compose.log')
        if json.loads((W / 'maps/compose.json').read_text())['hit_fraction'] >= .998: break
    for f in (W / 'maps').glob('*.png'): shutil.move(str(f), str(M / f.name.replace('_Prop_', '_')))
    c = json.loads((W / 'maps/compose.json').read_text()); rep = {'hit': round(c['hit_fraction'], 5), 'hit_first': round(c['hit_fraction_first_pass'], 5), 'rays_m': [round(k, 5) for k in passes], 'off_p999_m': round(d, 5), 'seconds': {'fbx': round(t1 - t0), 'uzpainter': round(t2 - t1), 'compose': round(time.time() - t2)}, 'profile': 'uzp-production-1'}; (M / 'bake.json').write_text(json.dumps(rep, indent=1)); shutil.rmtree(W, ignore_errors=True); return f'BAKE {name} {rep}'


if __name__ == '__main__':
    ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1), 0x4000); a = sys.argv[1:]; opt = lambda k, x: int(a.pop(a.index(k) + 1)) if k in a else x; j, size = opt('-j', 1), opt('--size', 12); a = [x for x in a if not x.startswith('-')]
    def safe(n):
        try: return one(n, size)
        except Exception as e: return f'FAILED {n} {str(e)[-900:]}'
    with ThreadPoolExecutor(j) as ex:
        for r in ex.map(safe, a): print(r, flush=True)
