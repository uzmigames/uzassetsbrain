"""The raw mesh of a local model -> one closed, evenly built high that the prop scripts can use.

  Tools/local3d/venv/Scripts/python.exe Pipeline/generation/local3d/clean.py [--resolution 1024] [--triangles 2000000] [--smooth 3] [--fill 200] MESH.glb ...

What comes out of TRELLIS.2 is a cloud of small sheets: open borders, neighbours turned against each other, thousands of crumbs (a wheel: 802,360 open edges, 12.9 % of the
neighbours turned, 20,152 bodies). ComfyUI's own remesh finds inside and outside in one go, closes the slits and drops what lies loose; then the triangles are reduced. Written beside it:
MESH-clean.npz (v in the axes of Blender, Z up; f) with the report as text. Last, the walls nobody sees go (shell.py). It takes the card in its turn and may use only what card_guard.py leaves."""
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(Path(__file__).resolve().parent), str(ROOT / 'Pipeline/render')]
sys.path.append(str(ROOT / 'Pipeline/panel'))
import card_guard  # noqa: E402
import gpu_turn  # noqa: E402
import now  # noqa: E402

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument('meshes', nargs='+', type=Path)
p.add_argument('--resolution', type=int, default=1024)
p.add_argument('--triangles', type=int, default=2_000_000)
p.add_argument('--smooth', type=int, default=3)
p.add_argument('--closed', action='store_true', help='keeps the walls nobody sees: for a piece that is cut and joined afterwards. Taking them away opens the body, and the lids over the gaps stand across windows')
p.add_argument('--fill', type=float, default=200., help='higher keeps openings open: at 20 the bore of a wheel hub got a lid')
a = p.parse_args()
a.meshes = [m.resolve() for m in a.meshes]
sys.argv = sys.argv[:1]                                                  # ComfyUI reads the command line for itself
sys.path.insert(0, str(ROOT / 'Tools/local3d/ComfyUI'))

import numpy as np  # noqa: E402
import torch  # noqa: E402
import shell  # noqa: E402
import trimesh  # noqa: E402
from comfy_extras.mesh3d.postprocess.qem_decimate import QEMConfig, qem_simplify  # noqa: E402
from comfy_extras.mesh3d.postprocess.remesh import remesh_narrow_band_dc  # noqa: E402

MOST = 30_000_000               # triangles that go to the card as they are


def faults(f, n):
    """Open edges, edges with more than two faces, neighbours turned against each other."""
    e = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]).astype(np.int64)
    way = e[:, 0] < e[:, 1]
    key = e.min(1) * n + e.max(1)
    o = np.argsort(key, kind='stable')
    k = key[o]
    start = np.flatnonzero(np.r_[True, k[1:] != k[:-1]])
    count = np.diff(np.r_[start, len(k)])
    two = start[count == 2]
    return {'open': int((count == 1).sum()), 'crowded': int((count > 2).sum()), 'turned': int((way[o[two]] == way[o[two + 1]]).sum())}


def fewer(v, f):
    """The points of one cell of the grid that follows become one: the new skin has no finer detail than that anyway. A hearth of 52 million triangles did not fit on the card without it."""
    low = v.min(0)
    k = ((v - low) * a.resolution / np.ptp(v, axis=0).max()).astype(np.int64)
    _, at, of = np.unique((k[:, 0] << 40) | (k[:, 1] << 20) | k[:, 2], return_index=True, return_inverse=True)
    f = of.ravel()[f]
    return v[at], f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 2] != f[:, 0])]


def clean(path):
    t = time.time()
    m = trimesh.load(path, force='mesh', process=False)
    used, total = card_guard.card()
    torch.cuda.set_per_process_memory_fraction(max(.1, (total - used - card_guard.CARD_LEFT) / total))          # over it this program gets an error, not the desktop
    v, f = np.array(m.vertices, np.float32), np.array(m.faces, np.int64)
    before = len(f)
    del m
    if before > MOST:
        v, f = fewer(v, f)
    v, f = torch.from_numpy(v).cuda(), torch.from_numpy(f).cuda()
    with torch.no_grad():
        v, f, _ = remesh_narrow_band_dc(v, f, resolution=a.resolution, band=1., project_back=0., qef=False, sign_mode='solid', manifold=False, fill=a.fill, fix_poles=False, smooth_iters=a.smooth,
                                        drop_small_components=.0005, drop_inverted_components=False, drop_enclosed_components=False, scale=(a.resolution + 3.) / a.resolution,
                                        center=torch.zeros(3, device='cuda'), colors=None)
        whole = len(f)
        if len(f) > a.triangles:
            v, f, _ = qem_simplify(v, f, a.triangles, colors=None, config=QEMConfig())
    v, f = v.cpu().numpy()[:, [0, 2, 1]] * np.float32([1, -1, 1]), f.cpu().numpy().astype(np.int32)
    volume = float(np.einsum('ij,ij->i', v[f[:, 0]].astype(float), np.cross(v[f[:, 1]], v[f[:, 2]]).astype(float)).sum() / 6)
    if volume < 0:
        f = f[:, ::-1]
    report = {'triangles': [before, whole, len(f)], **faults(f, len(v)), 'volume': abs(round(volume, 5)), 'card_gib': round(torch.cuda.max_memory_reserved() / 2 ** 30, 1)}
    torch.cuda.empty_cache()
    gpu_turn.give()                                                                  # what follows needs only the processor
    if not a.closed:
        v, f, _ = shell.outside(v.astype(float), f.astype(np.int64))
    report.update(outside=len(f), seconds=round(time.time() - t))
    np.savez(path.with_name(path.stem + '-clean.npz'), v=v.astype(np.float32), f=f.astype(np.int32), report=json.dumps(report))
    print(path.stem, report, flush=True)


for path in a.meshes:
    item, name = now.home(path) or '', path.stem.removesuffix('-trellis').removesuffix('-direct')
    name = [name] if item.startswith('Environments') else []                              # a map names its pieces, a creature is one
    with now.at(item, 'high', 'waits for the graphics card', pieces=name, waiting=True):
        card_guard.turn(commit=card_guard.COMMIT_CLEAN)
    with now.at(item, 'high', 'the raw high is closed and cleaned', pieces=name, about=230):                       # shown in the open UzCatalog
        clean(path)
