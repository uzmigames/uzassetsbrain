"""Card hair, feathers and cloth on the body of a creature: they become further material sections of its one skinned mesh. Without Blender; in the place of the dress_blender.py of the single creatures.

  python Pipeline/hair/dress.py BODY OUT.uzsource --piece Hair lod0.npz MAPS_DIR --piece Cloth lod0.npz MAPS_DIR one-sided specular=.15 [--engine DIR NAME] [--blend OUT.blend]

BODY             the body on its rig, .uzsource; a .blend goes through Blender once, only to be written down. Its mesh wears the material `Body`; other meshes of the file (a weapon) stay as they are
--piece NAME FILE MAPS [one-sided] [specular=.5] [cut=.333]      a section, in the order in which they are given
                 FILE: co nor uv tri joints weights bones (metres, +Z up; v downward); every triangle and every normal is taken as given
                 MAPS: the folder of *_<NAME>_BaseColor.png (its alpha cuts out), _Normal.png and _ORM.png. Seen from both sides unless `one-sided`
--drop FACES     triangles of the body that go, named by their middles (`centre` of an .npz)
--sections FILE  the body cut into sections of its own afterwards (sections.py)
--body-maps DIR  the maps of the body lie there under the names that they have
--engine DIR NAME     DIR/SKM_<NAME>.fbx and .glb as Pipeline/engine/export_scene.py made them: the body mesh alone, at most four bones on a point in the GLB.
                      With DIR/split-report.json: of the keys of that script those that say what was written (status, failures, combined)
--blend FILE     a .blend for looking and for old scripts; with --relative it names its pictures relative to itself

What stays of the body keeps every place, corner normal, UV, weight and its order; checked on the written document. The last line printed is the report as JSON. Limits and measures: Docs/analysis/blender-free/15-hair-and-dress.md."""
import argparse
import copy
import json
import os
import sys
import tempfile
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'scene')]
import fbx  # noqa: E402
import glb  # noqa: E402
import sections  # noqa: E402
import toolbox  # noqa: E402
import uzsource  # noqa: E402

CUT, SAME = .333, .0005                                     # the alpha under which nothing is drawn (MASK_CUTOFF of final_delivery_stage.py, the one of Unreal); metres between a triangle and the middle that names it
MAPS = {'base_color_map': 'BaseColor', 'normal_map': 'Normal', 'orm_map': 'ORM'}
KEPT = ('positions', 'corner_normals', 'uv', 'colors', 'weights')


class Refused(Exception):
    pass


def load(body, work):
    """The document of the body, its pictures named from the folder of the file."""
    scene, said = fbx.load(body, work), Path(work) / f'{Path(body).stem}.json'    # the second: the report of the converter, when it had to run
    off = json.loads(said.read_text(encoding='utf-8'))['placed_objects'] if said.is_file() else {}
    off = [n for n, m in off.items() if np.abs(np.array(m) - np.eye(4)).max() > 1e-6]
    if set(off) & {m.get('node', m['name']) for m in scene['meshes'] if 'skin' in m}:
        raise Refused(f'the body does not stand in the frame of the pieces: {off}')
    scene.pop('not_carried', None)
    return scene


def rename(scene, old, new, body_maps=None):
    """The pictures, named from the folder `old`, are named from `new`."""
    for m in scene['materials']:
        for key in (k for k in m if k.endswith('_map')):
            path = Path(body_maps) / Path(m[key]).name if body_maps else Path(old) / m[key]
            m[key] = Path(os.path.relpath(path, new)).as_posix()


def body_of(scene):
    found = [m for m in scene['meshes'] if 'skin' in m and 'Body' in [scene['materials'][k]['name'] for k in m.get('materials', ())]]
    if len(found) != 1:
        raise Refused(f'one mesh with weights and the material Body is expected, there are {len(found)}')
    mesh = found[0]
    if (np.asarray(mesh.get('face_sizes', 3)) != 3).any():
        raise Refused('the body has faces that are no triangles')
    if 'corner_normals' not in mesh:
        mesh['corner_normals'] = mesh.pop('vertex_normals')[mesh['corners']]
    mesh.pop('corner_tangents', None)                       # they are worked out where a file needs them
    return mesh


def without(mesh, gone):
    """Leaves out triangles, and the points that nothing else holds."""
    stay = np.repeat(~gone, 3)
    before, after = (np.isin(np.arange(len(mesh['positions'])), c) for c in (mesh['corners'], mesh['corners'][stay]))
    points = after | ~before
    many = np.diff(mesh['skin']['offsets'].astype(np.int64))
    held = np.repeat(points, many)
    mesh['corners'] = (np.cumsum(points) - 1)[mesh['corners'][stay]].astype(np.int32)
    mesh['positions'], mesh['corner_normals'] = mesh['positions'][points], mesh['corner_normals'][stay]
    mesh['skin'] = {'offsets': np.r_[0, np.cumsum(many[points])].astype(np.uint32), 'bones': mesh['skin']['bones'][held], 'weights': mesh['skin']['weights'][held]}
    for layer in (*mesh.get('uv', ()), *mesh.get('colors', ())):
        layer['values'] = layer['values'][stay]
    for key in ('face_sizes', 'face_materials', 'face_smooth'):
        if key in mesh:
            mesh[key] = mesh[key][~gone]
    for a in mesh.get('attributes', ()):
        a['values'] = a['values'][points if a['domain'] == 'vertex' else ~gone]


def drop(scene, mesh, centres):
    """The triangles of the body whose middles are named go."""
    mine = np.flatnonzero(mesh['face_materials'] == [scene['materials'][k]['name'] for k in mesh['materials']].index('Body'))
    far, hit = cKDTree(mesh['positions'][mesh['corners'].reshape(-1, 3)[mine]].mean(1)).query(centres)
    if far.max(initial=0) > SAME:
        raise Refused(f'{int((far > SAME).sum())} of the triangles that should go are not in the body')
    gone = np.zeros(len(mesh['face_materials']), bool)
    gone[mine[hit]] = True
    without(mesh, gone)
    return gone


def weights(name, z, bones):
    """(points, bones of the creature, weights) of a piece, point by point."""
    joints, w = np.asarray(z['joints'], int), np.asarray(z['weights'], np.float32).astype(float)
    if joints.shape != w.shape or len(w) != len(z['co']) or not np.isfinite(w).all() or np.abs(w.sum(1) - 1).max(initial=0) > 1e-3:
        raise Refused(f'{name}: weights do not add up to one')
    row, col = np.nonzero(w > 0)
    names, at = [str(b) for b in z['bones']], {b['name']: i for i, b in enumerate(bones) if b.get('deform', True)}
    held = joints[row, col]
    if held.min(initial=0) < 0 or held.max(initial=0) >= len(names):
        raise Refused(f'{name}: a weight for a bone that the piece does not name')
    lost = sorted({names[j] for j in np.unique(held)} - set(at))
    if lost:
        raise Refused(f'{name}: bones that the rig does not have or does not deform with: {lost[:5]}')
    number = np.array([at.get(n, -1) for n in names])[held]
    pair, index = np.unique(row * len(bones) + number, return_inverse=True)       # a bone named twice on a point counts twice
    return pair // len(bones), pair % len(bones), np.bincount(index.ravel(), w[row, col])


def look(name, maps, folder, one_sided, cut):
    out = {'name': name, 'two_sided': not one_sided, 'base_color': [float(np.float32(.8))] * 3, 'emissive_color': [1.] * 3, 'emissive_factor': 0., 'roughness': .5, 'metallic': 0.}
    for key, kind in MAPS.items():
        found = sorted(Path(maps).glob(f'*_{name}_{kind}.png'))
        if len(found) != 1:
            raise Refused(f'{name}: {len(found)} pictures *_{name}_{kind}.png in {maps}, one is expected')
        out[key] = Path(os.path.relpath(found[0].resolve(), folder)).as_posix()
    return {**out, 'alpha_cutoff': float(np.float32(cut))}


def wear(scene, mesh, folder, name, file, maps, one_sided=False, specular=.5, cut=CUT):
    """One piece becomes the last section of the mesh; its triangles."""
    if name in (m['name'] for m in scene['materials']):
        raise Refused(f'there is a material {name} already')
    with np.load(file) as z:
        z = {k: z[k] for k in ('co', 'nor', 'uv', 'tri', 'joints', 'weights', 'bones')}
    co, tri = z['co'].astype(np.float32).astype(float), z['tri'].astype(np.int64)
    if tri.min() < 0 or tri.max() >= len(co) or len(z['nor']) != len(co) or len(z['uv']) != len(co):
        raise Refused(f'{name}: a corner that names no point')
    if not all(np.isfinite(z[k]).all() for k in ('co', 'nor', 'uv')):
        raise Refused(f'{name}: a number that is not finite')
    at, points, faces = tri.ravel(), len(mesh['positions']), len(tri)
    row, bone, weight = weights(name, z, scene['bones'])
    normal = z['nor'][at].astype(float)
    uv = (z['uv'][at] * (1, -1) + (0, 1)).astype(np.float32)
    more = lambda key, new: mesh.__setitem__(key, np.concatenate([mesh[key], np.asarray(new).astype(mesh[key].dtype)]))
    more('positions', co)
    more('corners', at + points)
    more('corner_normals', normal / np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-30))
    more('face_materials', np.full(faces, len(mesh['materials'])))
    for key, value in (('face_sizes', 3), ('face_smooth', 1)):
        if key in mesh:
            more(key, np.full(faces, value))
    for k, layer in enumerate(mesh['uv']):
        layer['values'] = np.concatenate([layer['values'], (uv if k == 0 else uv * 0).astype(layer['values'].dtype)])
    for layer in mesh.get('colors', ()):
        layer['values'] = np.concatenate([layer['values'], np.zeros((3 * faces, 4), layer['values'].dtype)])
    for a in mesh.get('attributes', ()):
        a['values'] = np.concatenate([a['values'], np.zeros(len(co) if a['domain'] == 'vertex' else faces, a['values'].dtype)])
    skin = mesh['skin']
    mesh['skin'] = {'offsets': np.r_[skin['offsets'].astype(np.int64), int(skin['offsets'][-1]) + np.cumsum(np.bincount(row, minlength=len(co)))].astype(np.uint32),
                    'bones': np.r_[skin['bones'], bone].astype(np.uint32), 'weights': np.r_[skin['weights'], weight]}
    scene['materials'].append(look(name, maps, folder, one_sided, cut))
    mesh['materials'] = [*mesh['materials'], len(scene['materials']) - 1]
    if specular != .5:                                      # the document has no place for it: glb.py reads this text
        texts = mesh.setdefault('properties', {})
        texts['specular'] = json.dumps({**json.loads(texts.get('specular', '{}')), name: specular})
    return faces


def corners_of(mesh, faces):
    """What must not change, corner by corner of the first `faces` triangles."""
    n, at = 3 * faces, mesh['corners'][:3 * faces]
    start, many = mesh['skin']['offsets'][:-1].astype(np.int64)[at], np.diff(mesh['skin']['offsets'].astype(np.int64))[at]
    each = np.repeat(start - np.r_[0, np.cumsum(many)[:-1]], many) + np.arange(many.sum())
    return {'positions': mesh['positions'][at], 'corner_normals': mesh['corner_normals'][:n], 'uv': [u['values'][:n] for u in mesh['uv']], 'colors': [c['values'][:n] for c in mesh.get('colors', ())],
            'weights': [many, mesh['skin']['bones'][each], mesh['skin']['weights'][each]]}


def unchanged(before, after, but=()):
    same = lambda a, b: all(map(same, a, b)) and len(a) == len(b) if isinstance(a, list) else np.array_equal(a, b)
    wrong = [k for k in KEPT if k not in but and not same(before[k], after[k])]
    if wrong:
        raise Refused(f'the body changed: {wrong}')


def dress(scene, pieces, folder, gone=None, cuts=None):
    """Changes `scene`, whose pictures are named from `folder`. pieces: dicts of the arguments of `wear`. (its body mesh, triangles of each section, what the body was)"""
    mesh = body_of(scene)
    out = {'dropped': int(drop(scene, mesh, gone).sum())} if gone is not None else {}
    faces = len(mesh['face_materials'])
    before = copy.deepcopy(corners_of(mesh, faces))
    told = {p['name']: wear(scene, mesh, folder, **p) for p in pieces}
    names = [scene['materials'][k]['name'] for k in mesh['materials']]
    own = sections.cut(scene, mesh, cuts) if cuts else {n: int((mesh['face_materials'] == k).sum()) for k, n in enumerate(names) if n not in told}
    return mesh, {**out, 'triangles': {**own, **told}}, (faces, before)


def engine(scene, mesh, folder, out, name):
    """The two files of the engine export: the body mesh alone, at rest."""
    alone = {**scene, 'name': f'SKM_{name}', 'meshes': [{**mesh, 'node': f'SKM_{name}'}], 'clips': []}
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    made = fbx.write(alone, out / f'SKM_{name}.fbx')
    told = {'fbx_read_back': made['verification']['ok'], 'glb': glb.write(alone, out / f'SKM_{name}.glb', pictures=folder, most=4, least=1e-4)}
    faces = {scene['materials'][k]['name']: int((mesh['face_materials'] == n).sum()) for n, k in enumerate(mesh['materials'])}
    faults = [] if told['fbx_read_back'] and told['glb']['triangles'] == sum(faces.values()) else [f'the files are not the mesh: {told}']
    whole = {'object': f'SKM_{name}', 'faces': sum(faces.values()), 'vertices': len(mesh['positions']), 'tris': sum(faces.values()), 'faces_per_label': faces,
             'material_sections': [{'material': n, 'faces': k} for n, k in faces.items()], 'glb': told['glb']}
    report = {'schema': 'split-regions-v1', 'status': 'fail' if faults else 'pass', 'name': name, 'split': False, 'writer': 'Pipeline/hair/dress.py', 'mesh': mesh['name'],
              'labels_present': sorted(faces), 'faces_source': sum(faces.values()), 'parts': {}, 'combined': whole, 'failures': faults}
    (out / 'split-report.json').write_text(json.dumps(report, indent=1), encoding='utf8')
    if faults:
        raise Refused(faults[0])
    return told


def blend(scene, folder, out, relative=False):
    out = Path(out).resolve()
    with toolbox.working(out) as work:
        named = copy.copy(scene)
        named['materials'], named['name'] = [dict(m) for m in scene['materials']], out.stem
        rename(named, folder, out.parent if relative else work)
        made, _ = toolbox.call('export.blend', work, f'{out.stem}.blend', '--armature', *(['--relative-pictures'] if relative else []), input=named)
        os.replace(made, out)


def piece(words):
    if len(words) < 3:
        raise SystemExit('--piece NAME FILE.npz MAPS_DIR [one-sided] [specular=.5] [cut=.333]')
    out = dict(zip(('name', 'file', 'maps'), words))
    for word in words[3:]:
        key, _, value = word.partition('=')
        if word == 'one-sided':
            out['one_sided'] = True
        elif key in ('specular', 'cut') and value:
            out[key] = float(value)
        else:
            raise SystemExit(f'--piece {words[0]}: what is {word}?')
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('body')
    p.add_argument('out')
    p.add_argument('--piece', nargs='+', action='append', required=True, metavar='WORD')
    p.add_argument('--drop')
    p.add_argument('--sections')
    p.add_argument('--body-maps')
    p.add_argument('--engine', nargs=2, metavar=('DIR', 'NAME'))
    p.add_argument('--blend')
    p.add_argument('--relative', action='store_true')
    a = p.parse_args()
    out, body = Path(a.out).resolve(), Path(a.body).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        with tempfile.TemporaryDirectory(dir=out.parent, prefix='.dress-') as work:
            scene = load(body, work)
        rename(scene, body.parent, out.parent, a.body_maps and Path(a.body_maps).resolve())
        lost = [m[k] for m in scene['materials'] for k in m if k.endswith('_map') and not (out.parent / m[k]).is_file()]
        if lost:
            raise Refused(f'maps of the body that are missing: {lost}')
        gone = np.load(a.drop)['centre'] if a.drop else None
        mesh, told, (faces, before) = dress(scene, [piece(w) for w in a.piece], out.parent, gone, a.sections)
        uzsource.write(out, scene)
        unchanged(before, corners_of(body_of(uzsource.read(out)), faces), ('uv', 'corner_normals') if a.sections else ())
        if a.engine:
            told['engine'] = engine(scene, mesh, out.parent, *a.engine)
        if a.blend:
            blend(scene, out.parent, a.blend, a.relative)
    except (Refused, glb.Refused, ValueError) as fault:
        out.unlink(missing_ok=True)
        raise SystemExit(f'REFUSED {fault}')
    print('DRESSED ' + json.dumps(told))


if __name__ == '__main__':
    main()
