"""The rig of a worn piece (saddle, plate, skins, harness) on the skeleton of the finished body, without Blender.

    python Pipeline/rig/worn_rig.py --rig BODY_RIG --low LOW --plan PLAN.json --out DIR [--fbx FILE]
    python Pipeline/rig/worn_rig.py --rig BODY_RIG --levels DIR --plan PLAN.json --out DIR [--fbx FILE]

BODY_RIG  the rig of the body, .uzsource (rig/rig.uzsource of its stage) or .blend
LOW       the baked low of the piece, one mesh <Name>_Low with its part map, already lying on the body (.uzsource or .blend)
--levels  lod0.npz, lod1.npz ... with weights that are measured already: co, tri, uv (per vertex, V down), nor, joints (n, 4), weights (n, 4), bones
PLAN.json {"name": "SaddleX",
           "bones": {"girth*": "saddle", "blanket": "skin", "buckle_*": "skin_rigid"},     part name or pattern -> bone; the first that fits; not needed with --levels
           "sockets": {"rider": {"bone": "rider", "at": [x, y, z]}, "rein_l": {"bone": "rein_l"}},     without `at`: where the bone begins
           "body": "Horse", "reach_m": 0.08}     the mesh of the body in BODY_RIG (left out: the one mesh with weights) and how far a part on the skin may lie from it

  a bone        the whole part goes with that bone, rigid
  skin          every point has the weights of the nearest place of the body's surface, at most 4 bones
  skin_rigid    each loose piece of the part (a buckle, a rivet) goes as one, with the mean of its own points

Writes DIR/rig.uzsource (the piece and the whole skeleton, no clip), DIR/sockets.json (parent and 4 x 4 of every socket relative to its
bone, axes of the world) and DIR/rig-report.json, all of it read back from the files. --fbx: the FBX for the engine by export.fbx, every
further level of detail beside it as <FILE>_LOD1.fbx, _LOD2.fbx. Refused: a part that no line of the plan names, a bone that the skeleton does not have, a point farther than reach_m
from the body, a triangle that is not one, an existing DIR/rig.uzsource."""
import argparse
import fnmatch
import json
import sys
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'scene'), str(HERE.parent / 'assembly')]
import fbx  # noqa: E402
import toolbox  # noqa: E402
import uzsource  # noqa: E402
from body_rig import Refused, the_low  # noqa: E402
from fit_rigid_clearance import closest_on_triangles  # noqa: E402

MOST = 4                   # bones per vertex of a worn piece


def corners_of(mesh):
    """The triangles of a mesh; polygons as fans."""
    sizes, corners = np.asarray(mesh['face_sizes'], int), np.asarray(mesh['corners'], int)
    start = np.r_[0, np.cumsum(sizes)[:-1]]
    return np.concatenate([np.stack([corners[start[sizes > k]], corners[start[sizes > k] + k - 1], corners[start[sizes > k] + k]], 1) for k in range(2, sizes.max() + 1)])


def dense(skin, count, bones):
    W = np.zeros((count, bones))
    np.add.at(W, (np.repeat(np.arange(count), np.diff(np.asarray(skin['offsets'], int))), np.asarray(skin['bones'], int)), np.asarray(skin['weights'], float))
    return W / np.maximum(W.sum(1, keepdims=True), 1e-12)


def the_body(rig, name=None):
    """Points, triangles and weights of the body that the piece lies on."""
    skinned = [m for m in rig['meshes'] if m.get('skin') and (name is None or name in (m['name'], m.get('node')))]
    if len(skinned) != 1:
        raise Refused(f"the rig holds {len(skinned)} meshes with weights{f' named {name}' if name else ''}; name one with `body`: {[m.get('node', m['name']) for m in rig['meshes']]}")
    m = skinned[0]
    return np.asarray(m['positions'], float), corners_of(m), dense(m['skin'], len(m['positions']), len(rig['bones']))


def on_the_skin(points, body, near=24, block=4096):
    """For every point: the weights at the nearest place of the body's surface, and its distance."""
    V, T, W = body
    tree, corner = cKDTree(V), np.argsort(T.ravel(), kind='stable')
    first = np.searchsorted(T.ravel()[corner], np.arange(len(V) + 1))
    out, far = np.zeros((len(points), W.shape[1])), np.zeros(len(points))
    for a in range(0, len(points), block):
        P = points[a:a + block]
        close = tree.query(P, k=min(near, len(V)))[1].reshape(len(P), -1)          # every triangle round the nearest vertices
        count = (first[close + 1] - first[close])
        row = np.repeat(np.arange(len(P)), count.sum(1))
        at = np.repeat(first[close].ravel(), count.ravel()) + (np.arange(count.sum()) - np.repeat(np.r_[0, np.cumsum(count.ravel())[:-1]], count.ravel()))
        tri = corner[at] // 3
        A, B, C = (V[T[tri, k]] for k in range(3))
        foot = closest_on_triangles(P[row], A, B, C)
        d = np.linalg.norm(foot - P[row], axis=1)
        best = np.lexsort((tri, d, row))
        best = best[np.r_[True, np.diff(row[best]) > 0]]
        u, v, w = B[best] - A[best], C[best] - A[best], foot[best] - A[best]
        uu, uv, vv, wu, wv = (u * u).sum(1), (u * v).sum(1), (v * v).sum(1), (w * u).sum(1), (w * v).sum(1)
        flat = np.maximum(uu * vv - uv * uv, 1e-30)
        s, t = (vv * wu - uv * wv) / flat, (uu * wv - uv * wu) / flat
        share = np.clip(np.stack([1 - s - t, s, t], 1), 0, 1)
        share /= share.sum(1, keepdims=True)
        out[a:a + len(P)] = (W[T[tri[best]]] * share[..., None]).sum(1)
        far[a:a + len(P)] = d[best]
    return out, far


def pruned(W):
    """The four strongest bones of every point, together 1."""
    if W.shape[1] > MOST:
        least = np.argsort(-W, axis=1, kind='stable')[:, MOST:]
        W = W.copy()
        np.put_along_axis(W, least, 0, 1)
    W = np.where(W < 1e-4, 0, W)
    return W / np.maximum(W.sum(1, keepdims=True), 1e-12)


def bone_for(part, plan, bones):
    for pattern, bone in plan.items():
        if fnmatch.fnmatchcase(part, pattern):
            if bone not in bones and bone not in ('skin', 'skin_rigid'):
                raise Refused(f'{part}: the skeleton has no bone {bone}')
            return bone
    raise Refused(f'{part}: no line of `bones` in the plan names this part')


def weigh(V, T, part, names, plan, bones, body, reach):
    """Weights (points, bones) by the plan, and what was done with every part."""
    own = np.full(len(V), -1)
    own[T.ravel()] = np.repeat(part, 3)
    mixed = np.flatnonzero(own[T[:, 0]] != part) if len(T) else []
    if len(mixed) or (own[T] != part[:, None]).any():
        raise Refused('two parts of the low share a vertex; parts are pieces of their own')
    if (own < 0).any():
        raise Refused(f'{int((own < 0).sum())} points belong to no triangle')
    at, W, said = {b: i for i, b in enumerate(bones)}, np.zeros((len(V), len(bones))), {}
    loose = connected_components(coo_matrix((np.ones(2 * len(T)), (np.r_[T[:, 0], T[:, 1]], np.r_[T[:, 1], T[:, 2]])), shape=(len(V),) * 2), directed=False)[1]
    for k in np.unique(part):
        m, bone = np.flatnonzero(own == k), bone_for(names[k], plan, at)
        said[names[k]] = {'bone': bone, 'vertices': len(m)}
        if bone in at:
            W[m, at[bone]] = 1
            continue
        W[m], far = on_the_skin(V[m], body)
        said[names[k]]['farthest_from_the_body_mm'] = round(float(far.max()) * 1000, 1)
        if far.max() > reach:
            raise Refused(f'{names[k]}: lies up to {far.max() * 1000:.0f} mm from the body, allowed {reach * 1000:.0f}; give it a bone or raise reach_m')
        if bone == 'skin_rigid':
            for piece in np.unique(loose[m]):
                own_points = m[loose[m] == piece]
                W[own_points] = W[own_points].mean(0)
    return pruned(W), said


def skin(W):
    rows, cols = np.nonzero(W)
    return {'offsets': np.r_[0, np.cumsum(np.bincount(rows, minlength=len(W)))].astype(np.uint32), 'bones': cols.astype(np.uint32), 'weights': W[rows, cols].astype(np.float64)}


def measured_levels(folder, name, at):
    """The levels of detail whose weights are measured already, finest first."""
    files = sorted(Path(folder).glob('lod[0-9].npz'))
    if not files:
        raise Refused(f'{folder}: no lod0.npz')
    out = []
    for f in files:
        with np.load(f) as z:
            bones, T = [str(b) for b in z['bones']], z['tri'].astype(np.uint32)
            J, K = z['joints'].astype(int), z['weights'].astype(float)
            missing = sorted({bones[j] for j in np.unique(J[K > 0])} - set(at))
            if missing:
                raise Refused(f'{f.name}: weights for bones that are not in the skeleton: {missing}')
            W = np.zeros((len(J), len(at)))
            np.add.at(W, (np.repeat(np.arange(len(J)), J.shape[1]), np.array([at.get(b, 0) for b in bones])[J.ravel()]), K.ravel())
            uv = z['uv'].astype(float)
            out.append({'name': f'{name}_{f.stem.upper()}', 'positions': z['co'].astype(np.float32), 'face_sizes': np.full(len(T), 3, np.uint32), 'corners': T.ravel(), 'corner_normals': z['nor'][T.ravel()].astype(np.float32),
                        'uv': [{'name': 'UVMap', 'values': np.stack([uv[:, 0], 1 - uv[:, 1]], 1)[T.ravel()].astype(np.float32)}], 'face_smooth': np.ones(len(T), np.uint8), 'skin': skin(W)})
    return out


def sockets(plan, bones, rest):
    out = {}
    for name, s in plan.items():
        if s['bone'] not in bones:
            raise Refused(f"socket {name}: the skeleton has no bone {s['bone']}")
        frame, here = rest[bones[s['bone']]], np.eye(4)
        here[:3, 3] = s.get('at', frame[:3, 3])
        out[name] = {'parent': s['bone'], 'matrix_local': (np.linalg.inv(frame) @ here).tolist()}
    return out


def look(path, wanted):
    """What the written document holds, measured from the file: per mesh the counts and the weights; and what is wrong."""
    scene, rows, bad = uzsource.read(path), [], []
    for m, (count, triangles) in zip(scene['meshes'], wanted, strict=True):
        s = m['skin']
        per = np.diff(np.asarray(s['offsets'], int))
        total = np.bincount(np.repeat(np.arange(len(per)), per), np.asarray(s['weights'], float), len(per))
        V = np.asarray(m['positions'], float)[np.asarray(m['corners'], int).reshape(-1, 3)]
        r = {'mesh': m.get('node', m['name']), 'triangles': len(V), 'vertices': len(per), 'bones': len(np.unique(s['bones'])), 'unweighted': int((per == 0).sum()), 'max_influences': int(per.max()),
             'sum_off': round(float(np.abs(total - 1).max()), 6), 'triangles_without_area': int((np.linalg.norm(np.cross(V[:, 1] - V[:, 0], V[:, 2] - V[:, 0]), axis=1) < 1e-12).sum())}
        rows.append(r)
        if (r['vertices'], r['triangles']) != (count, triangles) or r['unweighted'] or r['max_influences'] > MOST or r['sum_off'] > 1e-3 or not np.isfinite(V).all():
            bad.append(r['mesh'])
    return rows, bad, len(scene['bones'])


def build(rig, plan, out, low=None, levels=None, fbx_out=None):
    out, plan = Path(out).resolve(), json.loads(Path(plan).read_text(encoding='utf8'))
    out.mkdir(parents=True, exist_ok=True)
    made = out / 'rig.uzsource'
    if made.exists():
        raise Refused(f'{made} exists; nothing is overwritten')
    with toolbox.working(made) as scratch:
        scene = fbx.load(rig, scratch)
        bones, rest = {b['name']: i for i, b in enumerate(scene['bones'])}, np.asarray(scene['rest'], float).reshape(-1, 4, 4)
        said = None
        if levels:
            meshes, materials = measured_levels(levels, plan['name'], bones), [{'name': f"MI_{plan['name']}"}]
            for m in meshes:
                m.update(materials=[0], face_materials=np.zeros(len(m['face_sizes']), np.uint32))
        else:
            piece = fbx.load(low, scratch)
            mesh, T, part, names = the_low(piece)
            body = the_body(scene, plan.get('body'))
            W, said = weigh(np.asarray(mesh['positions'], float), T, np.asarray(part, int), names, plan['bones'], list(bones), body, plan.get('reach_m', .08))
            mesh['skin'] = skin(W)
            meshes, materials = [mesh], piece['materials']
        note = {'sockets': sockets(plan.get('sockets', {}), bones, rest)}
        worn = {k: v for k, v in scene.items() if k != 'not_carried'} | {'name': plan['name'], 'materials': materials, 'meshes': meshes, 'clips': []}
        uzsource.write(made, worn)
    (out / 'sockets.json').write_text(json.dumps(note, indent=1), encoding='utf8')
    rows, bad, count = look(made, [(len(m['positions']), len(m['corners']) // 3) for m in meshes])
    report = {'schema': 'worn-rig-v1', 'status': 'fail' if bad else 'pass', 'failed': bad, 'name': plan['name'], 'rig': str(rig), 'bones': count,
              'weights': {'unweighted_vertices': sum(r['unweighted'] for r in rows), 'influence_limit': MOST, 'max_influences': max(r['max_influences'] for r in rows)}, 'meshes': rows, 'sockets': sorted(note['sockets'])}
    if said:
        report['parts'] = said
    if fbx_out:
        report['fbx'] = []
        for k, mesh in enumerate(meshes):                                      # export.fbx holds one level of a mesh with weights per file
            path = Path(fbx_out) if not k else Path(fbx_out).with_name(f'{Path(fbx_out).stem}_LOD{k}.fbx')
            fbx.write(worn | {'meshes': [mesh]}, path)
            report['fbx'].append(str(path))
    (out / 'rig-report.json').write_text(json.dumps(report, indent=1), encoding='utf8')
    return report


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--rig', required=True)
    p.add_argument('--plan', required=True)
    p.add_argument('--out', required=True)
    p.add_argument('--fbx')
    one = p.add_mutually_exclusive_group(required=True)
    one.add_argument('--low')
    one.add_argument('--levels')
    a = p.parse_args(argv)
    try:
        report = build(a.rig, a.plan, a.out, a.low, a.levels, a.fbx)
    except Refused as error:
        print(f'REFUSED: {error}')
        return 2
    print(report['status'], report['name'], [(r['mesh'], r['triangles'], r['bones']) for r in report['meshes']], 'sockets', report['sockets'])
    return 0 if report['status'] == 'pass' else 1


if __name__ == '__main__':
    raise SystemExit(main())
