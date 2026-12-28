"""The files of the engine export from the rig (rig.uzsource of Pipeline/rig/body_rig.py, or a rig.blend that import.blend of the toolbox reads), in numpy and by the toolbox, without Blender.

Called by engine_export_stage.py; every function does what the one of the same purpose did in Blender there:

  scene, mesh = open_rig(RIG, WORK)                          one mesh with weights, of triangles, with one material
  prepare(scene, mesh, embedded, WORK, cutoff, two_sided)    the delivered maps on the material; WORK/lod0-static.glb (the source of the levels) and WORK/prepare.json
  split = export(scene, mesh, DIR, NAME)                     DIR/SKM_<NAME>.fbx and .glb by Pipeline/hair/dress.py, DIR/split-report.json
  split = split_export(scene, mesh, DIR, OUT, NAME, PARTS.json)   the same, and OUT/SKM_<NAME>_<part>.fbx and .glb: every face in exactly one part
  level, told = bind(scene, mesh, SIMPLIFIED.glb, NAME)      a level on the same bones and material, with the weights of the nearest point of the LOD0
  distance(LOD0, LEVEL)                                      largest two-sided distance of two surfaces, each (T, 3, 3) in metres

PARTS.json (the owner asked for parts; without it the creature stays one mesh):
  {"id_attribute": "id_layer",                 INT face attribute of the low, or "material": the name of the material of each face is its label
   "legend": "id-manifest.json",               optional, relative to PARTS.json: layers[].id/name name the ID values
   "labels": {"0": "skin"},                    optional inline id -> name (wins over the legend)
   "parts": {"UpperBody": ["cloth_red", "steel"], "Head": ["skin", "eyes"]}}
A label is a name (through legend/labels) or the integer ID itself. A part keeps the bones, the weights, the UV and the normals of the whole mesh; the points of a border stand in both parts.

Measures beside the files of Blender: Docs/analysis/blender-free/02-plan.md, row 1.5; a rig.blend and the parts: 21-files.md."""
import copy
import hashlib
import json
import os
import re
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / folder) for folder in ('scene', 'hair', 'creature', 'panel')]
import dress  # noqa: E402
import fbx  # noqa: E402
import glb  # noqa: E402
import hair_mesh  # noqa: E402
import levels  # noqa: E402

SAFE = re.compile(r'^[A-Za-z][A-Za-z0-9_]{0,60}$')           # the name of a part
PARTED = 1e-4                                               # metres that a point moves into its own sheet
SAMPLES = 60_000                                            # points of a side, besides every vertex and the middle of every triangle
MAPS = {'base_color_map': 'BaseColor', 'normal_map': 'Normal', 'orm_map': 'ORM'}


def open_rig(rig, work=None):
    """`work`: a folder for the reader of a .blend."""
    scene = fbx.load(rig, work)
    found = [m for m in scene['meshes'] if 'skin' in m]
    if len(found) != 1:
        raise ValueError(f'one skinned mesh expected, found {[m["name"] for m in found]}')
    mesh = found[0]
    fbx.pick(scene, mesh.get('node', mesh['name']))        # a modifier of it that a .blend holds and nobody applied is an error
    if len(mesh.get('materials', ())) != 1:
        raise ValueError(f'{mesh["name"]}: one material (one texture set) expected, found {len(mesh.get("materials", ()))}')
    if (np.asarray(mesh['face_sizes']) != 3).any():
        raise ValueError(f'{mesh["name"]} has faces that are no triangles')
    if 'corner_normals' not in mesh:
        mesh['corner_normals'] = mesh.pop('vertex_normals')[mesh['corners']]
    mesh.pop('corner_tangents', None)                       # they are worked out where a file needs them
    scene.update(meshes=[mesh], clips=[])
    return scene, mesh


def part_coincident(positions, triangles):
    """(positions, how many moved). Two sheets that touch at a point have two vertices there. A tool that welds by position joins them, an edge between two such places then has four
    faces, and geometry.validate refuses every level of the mesh. All but the first vertex at such a place move into their own sheet."""
    co, triangles = np.asarray(positions, np.float32) + 0, np.asarray(triangles).reshape(-1, 3).astype(np.int64)
    _, first, place = np.unique(co, axis=0, return_index=True, return_inverse=True)
    place = place.reshape(-1)
    edges = np.concatenate([triangles[:, [0, 1]], triangles[:, [1, 2]], triangles[:, [2, 0]]])
    between, faces = np.unique(np.sort(place[edges], axis=1), axis=0, return_counts=True)
    crowded = np.zeros(len(first), bool)
    crowded[between[faces > 2]] = True
    moving = crowded[place]
    moving[first] = False                                   # np.unique names the first of the equal ones
    near = np.unique(np.concatenate([edges, edges[:, ::-1]]), axis=0)
    near = near[moving[near[:, 0]]]
    out = co.astype(float)
    total, count = np.zeros_like(out), np.bincount(near[:, 0], minlength=len(co))
    np.add.at(total, near[:, 0], out[near[:, 1]])
    moving &= count > 0
    way = total[moving] / count[moving, None] - out[moving]
    out[moving] += way / np.maximum(np.linalg.norm(way, axis=1, keepdims=True), 1e-30) * PARTED
    return out.astype(np.float32), int(moving.sum())


def named(path, folder):
    return Path(os.path.relpath(Path(path).resolve(), folder)).as_posix()


def prepare(scene, mesh, embedded, work, cutoff=None, two_sided=False):
    """`embedded`: the maps by their kind. Returns the folder that the document names them from."""
    folder = Path(embedded['BaseColor']).resolve().parent
    at, name = mesh['materials'][0], scene['materials'][mesh['materials'][0]]['name']
    look = {'name': name, 'two_sided': bool(two_sided or cutoff is not None), 'base_color': [float(np.float32(.8))] * 3, 'emissive_color': [1.] * 3, 'emissive_factor': 0., 'roughness': .5,
            'metallic': 0., **{key: named(embedded[kind], folder) for key, kind in MAPS.items()}}
    if 'Emissive' in embedded:
        look.update(emissive_map=named(embedded['Emissive'], folder), emissive_factor=1.)
    if cutoff is not None:
        look['alpha_cutoff'] = cutoff
    scene['materials'] = [look if k == at else m for k, m in enumerate(scene['materials'])]

    parted, moved = part_coincident(mesh['positions'], mesh['corners'])
    bare = {k: v for k, v in mesh.items() if k not in ('skin', 'materials', 'colors')}
    glb.write({'meshes': [{**bare, 'positions': parted}], 'bones': [], 'materials': []}, Path(work) / 'lod0-static.glb')
    rest, bones, lo, hi = np.asarray(scene['rest'], float), scene['bones'], mesh['positions'].min(0), mesh['positions'].max(0)
    kept = glb.joints_of(scene)
    told = {'mesh': mesh.get('node', mesh['name']), 'armature': 'Armature', 'faces': len(mesh['face_sizes']),
            'materials': [{'material': name, **{f'{word}_image': str(embedded[kind]) for word, kind in
                                                (('base_color', 'BaseColor'), ('normal', 'Normal'), ('orm', 'ORM'), ('emissive', 'Emissive')) if kind in embedded}}],
            'tris': len(mesh['corners']) // 3, 'verts': len(mesh['positions']), 'lod_source_vertices_parted': moved,
            'bones': {bones[k]['name']: {'parent': bones[bones[k]['parent']]['name'] if bones[k]['parent'] >= 0 else None, 'head': rest[k][:3, 3].tolist(), 'matrix_local': rest[k].tolist()}
                      for k in kept},
            'bounds_m': {'min': lo.astype(float).round(5).tolist(), 'max': hi.astype(float).round(5).tolist()}, 'height_m': round(float(hi[2] - lo[2]), 5)}
    (Path(work) / 'prepare.json').write_text(json.dumps(told, indent=1), encoding='utf-8')
    return folder


def held(mesh):
    skin = mesh['skin']
    return int(len(np.unique(np.asarray(skin['bones'])[np.asarray(skin['weights']) > 0])))


def export(scene, mesh, folder, out, name):
    """The split report; what goes wrong stands in it, as in that of the archived export_split_regions_blender.py."""
    out = Path(out)
    report_path = out / 'split-report.json'
    try:
        dress.engine(scene, mesh, folder, out, name)
        report = json.loads(report_path.read_text(encoding='utf8'))
        files = {}
        for kind in ('glb', 'fbx'):
            path = out / f'SKM_{name}.{kind}'
            files[kind] = {'path': path.name, 'bytes': path.stat().st_size, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}
        report['combined'].update(vertex_groups=held(mesh), files=files)
    except (dress.Refused, glb.Refused, RuntimeError, ValueError, KeyError, OSError) as problem:
        report = {'schema': 'split-regions-v1', 'status': 'fail', 'name': name, 'split': False, 'writer': 'Pipeline/hair/dress.py', 'failures': [f'{type(problem).__name__}: {problem}']}
    out.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=1), encoding='utf8')
    return report


def label_names(spec, base):
    """ID value -> name from the legend file and the inline labels (inline wins)."""
    names = {}
    if spec.get('legend'):
        legend = json.loads((base / spec['legend']).read_text(encoding='utf-8'))
        for i, layer in enumerate(legend.get('layers', [])):
            names[int(layer.get('id', i))] = str(layer.get('name') or layer.get('colour'))
    for key, value in (spec.get('labels') or {}).items():
        names[int(key)] = str(value)
    return names


def resolve_parts(parts, face_labels, names=None):
    """Map every present face label to exactly one part.

    parts: {part: [label, ...]}; a label is an int ID or a name. face_labels: the distinct labels on the mesh (ints
    for an INT attribute, names for materials). names: ID -> name. Returns (label -> part, unused declared labels).
    Raises ValueError on an unsafe part name, an unknown name, a label mapped twice, an unmapped face label or an
    empty part."""
    names = names or {}
    if not isinstance(parts, dict) or not parts:
        raise ValueError('parts must be a non-empty {part: [labels]} object')
    by_name = {}
    for value, name in names.items():
        if name in by_name:
            raise ValueError(f'legend name {name!r} names two ID values')
        by_name[name] = value
    present = set(face_labels)
    owner, unused = {}, []
    for part, labels in parts.items():
        if not SAFE.fullmatch(part):
            raise ValueError(f'part name {part!r} is not a safe identifier')
        if not isinstance(labels, list) or not labels:
            raise ValueError(f'{part}: labels must be a non-empty list')
        for label in labels:
            key = label
            if isinstance(label, str) and label not in present:
                if label not in by_name:
                    raise ValueError(f'{part}: label {label!r} is not in the legend')
                key = by_name[label]
            if key in owner:
                raise ValueError(f'label {label!r} is mapped twice ({owner[key]} and {part})')
            owner[key] = part
            if key not in present:
                unused.append(label)
    unmapped = sorted(present - set(owner), key=str)
    if unmapped:
        shown = [f'{v} ({names[v]})' if v in names else str(v) for v in unmapped]
        raise ValueError('face labels mapped to no part: ' + ', '.join(shown))
    empty = [p for p in parts if not any(owner.get(l) == p for l in present)]
    if empty:
        raise ValueError('parts with no faces: ' + ', '.join(empty))
    return owner, unused


def face_labels(scene, mesh, attribute):
    """The label of every face: a whole number of a face attribute, or the name of its material."""
    if attribute == 'material':
        names = [scene['materials'][k]['name'] for k in mesh['materials']]
        return [names[k] for k in np.asarray(mesh['face_materials']).tolist()]
    found = [a for a in mesh.get('attributes', ()) if a['name'] == attribute and a['domain'] == 'face']
    if not found:
        raise ValueError(f'{mesh["name"]} has no face attribute {attribute!r}; it has {sorted(a["name"] for a in mesh.get("attributes", ()) if a["domain"] == "face")}')
    values = np.asarray(found[0]['values']).reshape(-1)
    if len(values) != len(mesh['face_sizes']) or (values != np.round(values)).any():
        raise ValueError(f'the face attribute {attribute!r} holds no whole number for each face')
    return values.astype(int).tolist()


def split_export(scene, mesh, folder, out, name, parts_file):
    """The parts and the whole, each written by dress.engine. The whole comes last: its report is the one that stays."""
    out, parts_file = Path(out), Path(parts_file)
    try:
        spec = json.loads(parts_file.read_text(encoding='utf-8'))
        attribute = spec.get('id_attribute', 'id_layer')
        labels, names = face_labels(scene, mesh, attribute), label_names(spec, parts_file.parent)
        owner, unused = resolve_parts(spec.get('parts'), labels, names)
        part_of, made, used = np.array([owner[v] for v in labels]), {}, np.zeros(len(mesh['positions']), int)
        for part in spec['parts']:
            mine = part_of == part
            piece = copy.deepcopy(mesh)
            dress.without(piece, ~mine)
            report = export(scene, piece, folder, out, f'{name}_{part}')
            if report['status'] != 'pass':
                raise ValueError(f'{part}: {report["failures"]}')
            used[np.unique(mesh['corners'].reshape(-1, 3)[mine])] += 1
            held_labels = [v for v, here in zip(labels, mine) if here]
            made[part] = {**report['combined'], 'faces': int(mine.sum()), 'vertices': len(piece['positions']), 'labels': spec['parts'][part],
                          'faces_per_label': {str(v): held_labels.count(v) for v in sorted(set(held_labels), key=str)}}
    except (ValueError, KeyError, TypeError, OSError) as problem:
        report = {'schema': 'split-regions-v1', 'status': 'fail', 'name': name, 'split': True, 'writer': 'Pipeline/hair/dress.py', 'failures': [f'{type(problem).__name__}: {problem}']}
    else:
        report = export(scene, mesh, folder, out, name)
        told = sum(p['faces'] for p in made.values())
        report.update(split=True, id_attribute=attribute, label_names={str(k): v for k, v in sorted(names.items())}, labels_present=[str(v) for v in sorted(set(labels), key=str)],
                      declared_labels_absent=[str(v) for v in unused], faces_source=len(labels), faces_parts_sum=told,
                      every_face_in_exactly_one_part=told == len(labels) and set(made) == set(part_of.tolist()), border_vertices_duplicated=int((used > 1).sum()), parts=made)
    out.mkdir(parents=True, exist_ok=True)
    (out / 'split-report.json').write_text(json.dumps(report, indent=1), encoding='utf8')
    return report


def smooth(positions, corners):
    """One normal a vertex: those of its triangles by their angle at it, as Blender shades a mesh whose file brings none."""
    at = positions[corners].astype(float).reshape(-1, 3, 3)
    ahead, back = np.roll(at, -1, 1) - at, np.roll(at, 1, 1) - at
    flat = np.cross(ahead[:, 0], back[:, 0])
    flat /= np.maximum(np.linalg.norm(flat, axis=1, keepdims=True), 1e-30)
    angle = np.arctan2(np.linalg.norm(np.cross(ahead, back), axis=2), (ahead * back).sum(2))
    out = np.zeros((len(positions), 3))
    np.add.at(out, corners, (angle[..., None] * flat[:, None]).reshape(-1, 3))
    return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-30)


def bind(scene, mesh, simplified, name):
    doc, blob = hair_mesh.read(Path(simplified))
    drawn = [p for m in doc['meshes'] for p in m['primitives']]
    if len(drawn) != 1 or drawn[0].get('mode', 4) != 4 or any('matrix' in n or 'rotation' in n or 'scale' in n or 'translation' in n for n in doc['nodes']):
        raise ValueError(f'{Path(simplified).name}: one list of triangles that stands at the origin is expected')
    drawn = drawn[0]
    of = {k: hair_mesh.values(doc, blob, drawn['attributes'][k]).astype(float) for k in ('POSITION', 'NORMAL', 'TEXCOORD_0') if k in drawn['attributes']}
    corners = hair_mesh.values(doc, blob, drawn['indices'])[:, 0].astype(np.uint32)
    positions = (of['POSITION'] @ glb.UP).astype(np.float32)
    normals = of['NORMAL'] @ glb.UP if 'NORMAL' in of else smooth(positions, corners)          # lod_collapse.py writes none
    away, nearest = cKDTree(mesh['positions']).query(positions)
    skin = mesh['skin']
    offsets = np.asarray(skin['offsets']).astype(np.int64)
    many = np.diff(offsets)[nearest]
    after = np.r_[0, np.cumsum(many)]
    take = np.arange(after[-1]) + np.repeat(offsets[nearest] - after[:-1], many)
    faces = len(corners) // 3
    out = {'name': name, 'node': name, 'positions': positions, 'corners': corners, 'face_sizes': np.full(faces, 3, np.uint32), 'face_materials': np.zeros(faces, np.asarray(mesh['face_materials']).dtype),
           'face_smooth': np.ones(faces, bool), 'materials': list(mesh['materials']), 'corner_normals': normals.astype(np.float32)[corners],
           'uv': [{**mesh['uv'][0], 'values': (of['TEXCOORD_0'] * (1., -1.) + (0., 1.)).astype(np.float32)[corners]}],
           'skin': {'offsets': after.astype(np.asarray(skin['offsets']).dtype), 'bones': np.asarray(skin['bones'])[take], 'weights': np.asarray(skin['weights'])[take]}}
    return out, {'object': name, 'vertices': len(positions), 'faces': faces, 'tris': faces, 'vertex_groups': held(out), 'unweighted_vertices': int((many == 0).sum()),
                 'max_nearest_lod0_distance_m': round(float(away.max()), 6), 'method': 'weights of the nearest LOD0 vertex (rest pose)'}


def points_of(triangles, seed):
    rng = np.random.default_rng(seed)
    area = np.linalg.norm(np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]), axis=1)
    chosen, at = triangles[rng.choice(len(triangles), SAMPLES, p=area / area.sum())], rng.random((SAMPLES, 2))
    over = at.sum(1) > 1
    at[over] = 1 - at[over]
    inside = chosen[:, 0] + at[:, :1] * (chosen[:, 1] - chosen[:, 0]) + at[:, 1:] * (chosen[:, 2] - chosen[:, 0])
    return np.concatenate([inside, np.unique(triangles.reshape(-1, 3), axis=0), triangles.mean(1)])


def to_surface(points, triangles):
    """Distances of the points to the surface: to the triangles that lie near them, so never too short; the largest one is worked out against all triangles until it stands."""
    area = np.linalg.norm(np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]), axis=1).sum() / 2
    cloud, own = levels.spread(triangles, max(np.sqrt(area / 200_000), 1e-9))
    near = own[cKDTree(cloud).query(points, k=min(12, len(cloud)))[1].reshape(len(points), -1)]
    away = np.concatenate([levels.nearest_on(points[i:i + 20_000], triangles, near[i:i + 20_000]) for i in range(0, len(points), 20_000)])
    middle = triangles.mean(1)
    reach = np.linalg.norm(triangles - middle[:, None], axis=2).max(1)
    sure = np.zeros(len(points), bool)
    while not sure[i := int(away.argmax())]:
        able = np.flatnonzero(np.linalg.norm(middle - points[i], axis=1) - reach <= away[i])
        away[i], sure[i] = min(away[i], levels.nearest_on(points[i:i + 1], triangles, able[None])[0]) if len(able) else away[i], True
    return away


def distance(lod0, level):
    """SAMPLES points laid by area on each side, every vertex and the middle of every triangle, each to the nearest point of the other surface."""
    meshes = [np.asarray(lod0, float), np.asarray(level, float)]
    sides = [to_surface(points_of(meshes[k], k + 1), meshes[1 - k]) for k in (0, 1)]
    both = np.concatenate(sides)
    return {'max_m': float(both.max()), 'p95_m': float(np.percentile(both, 95)), 'samples': len(both), 'source_to_result_max_m': float(sides[0].max()),
            'result_to_source_max_m': float(sides[1].max()), 'measured_by': 'export_scene.py distance'}
