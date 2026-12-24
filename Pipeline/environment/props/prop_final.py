"""The delivery of the props:   PROPS_HOME=<biome> PYTHONPATH=Tools/uv-relax-lib python prop_final.py Name ... [-j N]
packed.npz + paint/out -> lods.npz (LOD1 1/2, LOD2 1/4, LOD3 1/8 of LOD0, every one on the UV of LOD0, by Pipeline/engine/lod_collapse.py) -> Props/<Name>/Final/: SM_<Name>.fbx, SM_<Name>.glb, <Name>_High.fbx, Textures/T_<Name>_*.png, <Name>.uzp,
uzengine/ (.uzmesh, .uzmat, .uztexture, cooked by UzToolbox from the GLB; --no-uzengine leaves it out for this run);
Project/preview.png is UzCatalog's picture and only a candidate: --publish copies it over Props/<Name>/preview.png once it was looked at."""
import ctypes, json, shutil, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from prop_home import BLENDER, HERE, HOME, NUMERIC, ROOT, UZCATALOG, UZPAINTER, UZTOOLBOX
sys.path[:0] = [str(NUMERIC), str(ROOT / 'Pipeline/engine')]
import numpy as np
FLAGS = subprocess.BELOW_NORMAL_PRIORITY_CLASS | subprocess.CREATE_NO_WINDOW


def lods(D):
    import lod_collapse as C
    p = np.load(D / 'packed.npz'); co, tri, uv = p['co'], p['tri'], p['uv']; out = {'co0': co, 'tri0': tri, 'uv0': uv}; n, rep = len(tri), [len(tri)]; q = uv.copy(); q[..., 1] = 1 - q[..., 1]; o = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0.]])          # the tool reads glTF: +Y up, V down
    for i, k in ((1, .5), (2, .25), (3, .125)):
        for want in (k, k * 1.25, k * 1.5):                                     # where the islands forbid the target, the nearest level they allow
            v, w, f, r = C.collapse(co[tri] @ o.T, q, co @ o.T, np.ones((len(co), 1)), int(n * want))
            if f is not None: break
        if f is None or len(f) > rep[-1] * .85: break
        w = w.copy(); w[:, 1] = 1 - w[:, 1]; v = v @ o; u, inv = np.unique(v.round(7), axis=0, return_inverse=True); f2 = inv.ravel()[f]; ok = (f2[:, 0] != f2[:, 1]) & (f2[:, 1] != f2[:, 2]) & (f2[:, 0] != f2[:, 2]); out.update({f'co{i}': u, f'tri{i}': f2[ok], f'uv{i}': w[f][ok]}); rep.append(int(ok.sum()))
    np.savez(D / 'lods.npz', **out); return rep


def upright(src, dst):
    """The normal map as every engine reads it: from X and Y alone (BC5). The few texels of a slit that lean into the surface are laid flat along it."""
    import cv2
    im = cv2.imread(str(src), cv2.IMREAD_UNCHANGED); top = np.iinfo(im.dtype).max; n = im[..., 2::-1].astype(np.float32) / top * 2 - 1; bad = n[..., 2] < .02; q = n[bad]; k = np.linalg.norm(q[:, :2], axis=1, keepdims=True); q[:, :2] *= .999 / np.maximum(k, 1e-6); q[:, 2] = .04; n[bad] = q; out = im.copy(); out[bad, 2::-1] = ((n[bad] + 1) / 2 * top + .5).clip(0, top).astype(im.dtype); cv2.imwrite(str(dst), out); return int(bad.sum())


def high(name, D, F):
    h = F / f'{name}_High.fbx'
    if h.exists() and h.stat().st_mtime > max((D / k).stat().st_mtime for k in ('high.npz', 'regions/labels.npy')): return
    r = subprocess.run([BLENDER, '-b', '--factory-startup', '--python-exit-code', '2', '--python', str(HERE / 'prop_fbx.py'), '--', str(D), name, 'high', str(F)], capture_output=True, text=True, encoding='utf-8', errors='replace', creationflags=FLAGS); assert r.returncode == 0 and 'PROP_FBX' in r.stdout, r.stdout[-900:]


def cook(name, D, F):
    c, o = D / 'cook.json', F / 'uzengine'; c.write_text(json.dumps({'schema': 'uzasset.uzengine-cook/1', 'uzpainter_exe': str(UZPAINTER), 'timeout_s': 900, 'textures': True})); shutil.rmtree(o, ignore_errors=True)
    r = subprocess.run([str(UZTOOLBOX), 'op', 'delivery.cook_uzengine', '--source', f'mesh={F / f"SM_{name}.glb"}', '--source', f'cook={c}', '--output-dir', str(o)], capture_output=True, text=True, encoding='utf-8', errors='replace', creationflags=FLAGS); c.unlink(); assert r.returncode == 0 and '"diagnostics_pass":true' in r.stdout, (r.stdout + r.stderr)[-900:]


def one(name):
    t0 = time.time(); D = HOME / f'Props/{name}/Project'; F = D.parent / 'Final'; T = F / 'Textures'; T.mkdir(parents=True, exist_ok=True); r = subprocess.run([sys.executable, __file__, '--lods', name], capture_output=True, text=True, creationflags=FLAGS); assert r.returncode == 0, r.stderr[-700:]; rep = json.loads(r.stdout.splitlines()[-1]); glow = 0.
    for f in (D / 'paint/out').glob(f'{name}_*.png'): (upright if f.stem.endswith('_Normal') else shutil.copy2)(f, T / f'T_{f.name}'); glow = max(glow, 4. if f.stem.endswith('Emissive') else 0)
    shutil.copy2(D / f'paint/{name}.uzp', F / f'{name}.uzp'); r = subprocess.run([BLENDER, '-b', '--factory-startup', '--python-exit-code', '2', '--python', str(HERE / 'prop_export.py'), '--', str(D), name, str(F), str(glow)], capture_output=True, text=True, encoding='utf-8', errors='replace', creationflags=FLAGS); assert r.returncode == 0 and 'PROP_EXPORT' in r.stdout, r.stdout[-900:]; high(name, D, F); '--no-uzengine' in sys.argv or cook(name, D, F); r = subprocess.run([str(UZCATALOG), '--screenshot', str(D / 'preview.png'), '--model', str(F / f'SM_{name}.glb'), '--size', '1200x1200'], capture_output=True, text=True, creationflags=FLAGS); assert r.returncode == 0, r.stderr[-400:]; return f'FINAL {name} LODs {rep} {time.time() - t0:.0f} s'


if __name__ == '__main__':
    ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1), 0x4000); a = sys.argv[1:]
    if a[0] == '--lods': print(json.dumps(lods(HOME / f'Props/{a[1]}/Project'))); sys.exit()
    if a[0] == '--publish': [shutil.copy2(HOME / f'Props/{n}/Project/preview.png', HOME / f'Props/{n}/preview.png') for n in a[1:]]; sys.exit()
    j = int(a.pop(a.index('-j') + 1)) if '-j' in a else 2; a = [x for x in a if not x.startswith('-')]
    def safe(n):
        try: return one(n)
        except Exception as e: return f'FAILED {n} {str(e)[-900:]}'
    with ThreadPoolExecutor(j) as ex:
        for r in ex.map(safe, a): print(r, flush=True)
