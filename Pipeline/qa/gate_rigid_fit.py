"""Rigid-fit gate: a placed garment or part must be its source moved by ONE similarity transform.

  python Pipeline/qa/gate_rigid_fit.py --source SRC.blend --source-object NAME --placed FIT.blend
      --placed-object NAME --output PIECE/qa/rigid-fit-verdict.json [--index-map MAP.npz] [--tolerance-mm 0.05]

Fit is placement (position, rotation, uniform scale) plus coverage cuts (AGENTS.override -> "Never deform a model
to fit another"). Surface Deform, shrinkwrap, wrap fields, cloth stretch, re-simulation on a posed body and pose
transfer by binding all leave a residual against every similarity transform, so they fail here.
A placed copy with fewer vertices (a coverage cut) needs --index-map: an NPZ whose `source_index` array gives,
for every placed vertex, its vertex in the source. Deforming modifiers, a parent and a
mirrored transform fail. Exit codes: 0 pass, 1 fail, 2 input error. SRC and FIT are a .uzsource or a .blend; a .blend with
shape keys, constraints or a mirrored object is refused by its reader (2, with the object named). Never changes a source.
A source holding a generated pair (both hands, both boots) may place each side by its own similarity: --instances
(default: instances.json beside the placed blend, when present) lists named instances, each taking the source's
whole connected components whose centroid lies in a world-axis range, e.g.
{"schema": "rigid-fit-instances-v1", "instances": [{"name": "hand_l", "axis": "x", "min": 0.0},
{"name": "hand_r", "axis": "x", "max": 0.0}]}. Every component belongs to exactly one instance; no component is split.
A composite source (one object per component, e.g. Chest__000 + Gloves__000/001) holds no object of the single
--source-object name: every source mesh object is then judged against the placed object of the same name, each by its
own similarity; both files must hold the same objects with the same vertex counts.
The one owner-authorized deformation (AGENTS.override.md, MetaHuman-derived humanoids: arm-bearing garments conformed
to the MetaHuman arms by Pipeline/archive/blender/rig/garment_conform_mh_blender.py) is checked instead when conform.json sits beside
the placed blend: {"schema": "garment-conform-fit-v1", "base": BASE.blend, "base_object": NAME, "base_verdict":
RIGID-VERDICT.json, "report": CONFORM-REPORT.json, "garment": NAME, "owner_quote": "..."}. BASE is this piece's earlier
accepted fit endpoint and BASE's verdict must be a rigid pass of this very --source; the report must pass and name BASE
as the garment's source; the placed mesh keeps BASE's topology and UVs, and no edge changes length by more than
--max-edge-change-mm (default 5). Relative paths resolve beside the placed blend.
CATALOG_JSON_BEGIN
{
  "schema": 2,
  "id": "qa-gate-rigid-fit",
  "stages": ["fit"],
  "status": "candidate",
  "runtime": "System Python 3 with numpy; UzToolbox (import.blend) for a .blend",
  "inputs": {"source": "source blend + mesh object (the generated garment or part)", "placed": "placed blend + mesh object", "index_map": "NPZ source_index for a coverage-cut copy", "instances": "optional rigid-fit-instances-v1 JSON for a generated pair placed side by side"},
  "outputs": {"verdict": "rigid-fit-verdict-v1 JSON: status, residual_mm, transform, failures, file hashes"},
  "effects": {"files": "writes only --output", "shared_app": false},
  "usage": "python Pipeline/qa/gate_rigid_fit.py --source SRC.blend --source-object O --placed FIT.blend --placed-object O --output PIECE/qa/rigid-fit-verdict.json",
  "archetypes": ["humanoid", "cloth-tunic", "leather-strap-belt"],
  "limits": [
    "Raw mesh data in world space: a modifier that is not applied fails the gate (the reader names no kind that keeps the points)",
    "A placed copy with a different vertex count needs the source-index map of its cut"
  ]
}
CATALOG_JSON_END
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scene'))
import blend  # noqa: E402
import uzsource  # noqa: E402

NON_DEFORMING = {'WEIGHTED_NORMAL', 'TRIANGULATE', 'EDGE_SPLIT'}


def file_sha256(path):
    with open(path, 'rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def similarity_fit(source, target):
    """Umeyama least-squares similarity: target ~ scale * R @ source + t. Returns scale, R, t, determinant sign."""
    mu_s, mu_t = source.mean(0), target.mean(0)
    s0, t0 = source - mu_s, target - mu_t
    u, d, vt = np.linalg.svd(t0.T @ s0 / len(source))
    sign = np.sign(np.linalg.det(u @ vt)) or 1.0
    fix = np.diag([1.0, 1.0, sign])
    rotation = u @ fix @ vt
    variance = (s0 ** 2).sum() / len(source)
    scale = float((d * np.diag(fix)).sum() / variance) if variance > 0 else 1.0
    return scale, rotation, mu_t - scale * rotation @ mu_s, float(sign)


def judge(source, placed, meta, tolerance_mm, index_map=None, instances=None):
    """Verdict fields from world-space vertices (metres) and the extraction metadata."""
    failures = []
    for side in ('source', 'placed'):
        m = meta[side]
        if m['shape_keys']:
            failures.append(f'{side}: shape keys {m["shape_keys"]}')
        if m['parent'] or m['constraints']:
            failures.append(f'{side}: parent/constraints present; apply them to an explicit copy first')
    deforming = [t for t in meta['placed']['modifiers'] if t not in NON_DEFORMING]
    if deforming:
        failures.append(f'placed: deforming modifiers {deforming}')
    if index_map is not None:
        if len(index_map) != len(placed) or index_map.min() < 0 or index_map.max() >= len(source):
            raise ValueError('index map does not cover the placed vertices with valid source indices')
        pairs = source[index_map]
    elif len(source) == len(placed) and meta['source']['faces_sha256'] == meta['placed']['faces_sha256']:
        pairs = source
    else:
        raise ValueError('topology differs from the source and no --index-map was given '
                         '(a coverage cut must save its source-index map)')
    paired_index = index_map if index_map is not None else np.arange(len(placed))
    groups = [(None, np.ones(len(placed), bool))]
    if instances is not None:
        groups = [(name, mask[paired_index]) for name, mask in instances]
    residual = np.zeros(len(placed))
    transforms = []
    for name, sel in groups:
        label = f'instance {name}: ' if name else ''
        if sel.sum() < 3:
            raise ValueError(f'{label}fewer than 3 placed vertices')
        scale, rotation, translation, sign = similarity_fit(pairs[sel], placed[sel])
        residual[sel] = np.linalg.norm(placed[sel] - (scale * pairs[sel] @ rotation.T + translation), axis=1) * 1000.0
        if sign < 0:
            failures.append(f'{label}placed copy is mirrored (negative determinant)')
        if scale <= 0:
            failures.append(f'{label}non-positive scale {scale}')
        worst = int(np.flatnonzero(sel)[residual[sel].argmax()])
        if residual[worst] > tolerance_mm:
            failures.append(f'{label}not a rigid placement: residual max {residual[worst]:.3f} mm > {tolerance_mm} mm '
                            f'(placed vertex {worst}); the garment was deformed')
        transforms.append({'uniform_scale': scale, 'rotation': rotation.tolist(), 'translation_m': translation.tolist(),
                           **({'name': name, 'vertices': int(sel.sum())} if name else {})})
    stats = {'max': float(residual.max()), 'p99': float(np.percentile(residual, 99)), 'mean': float(residual.mean())}
    out = {'status': 'fail' if failures else 'pass', 'failures': failures, 'mode': 'rigid', 'residual_mm': stats,
           'paired_vertices': int(len(placed))}
    if instances is None:
        out['transform'] = transforms[0]
    else:
        out['instances'] = transforms
    return out


def polygon_edges(loops, starts):
    """Unique vertex-index edges (n, 2) of the polygons given by loop vertex indices and polygon loop starts."""
    order = np.sort(starts)
    counts = np.diff(np.append(order, len(loops)))
    first = np.repeat(order, counts)
    index = np.arange(len(loops))
    nxt = first + (index - first + 1) % np.repeat(counts, counts)
    edges = np.sort(np.stack([loops[index], loops[nxt]], 1), 1)
    return np.unique(edges, axis=0)


def judge_conform(base, placed, meta, loops, starts, max_edge_mm):
    """Verdict for an owner-authorized garment conform: BASE topology and UVs kept, every edge within max_edge_mm."""
    failures = []
    for side in ('source', 'placed'):
        m = meta[side]
        if m['shape_keys']:
            failures.append(f'{side}: shape keys {m["shape_keys"]}')
        if m['parent'] or m['constraints']:
            failures.append(f'{side}: parent/constraints present; apply them to an explicit copy first')
    deforming = [t for t in meta['placed']['modifiers'] if t not in NON_DEFORMING]
    if deforming:
        failures.append(f'placed: deforming modifiers {deforming}')
    if len(base) != len(placed) or meta['source']['faces_sha256'] != meta['placed']['faces_sha256']:
        raise ValueError('conformed garment does not keep the base topology')
    if meta['source'].get('uv_sha256') != meta['placed'].get('uv_sha256'):
        failures.append('conformed garment changed the UVs of the base')
    edges = polygon_edges(loops, starts)
    change = np.abs(np.linalg.norm(placed[edges[:, 0]] - placed[edges[:, 1]], axis=1)
                    - np.linalg.norm(base[edges[:, 0]] - base[edges[:, 1]], axis=1)) * 1000.0
    worst = float(change.max()) if len(change) else 0.0
    if worst > max_edge_mm:
        failures.append(f'an edge changed length by {worst:.2f} mm > {max_edge_mm} mm: the garment tore or stretched')
    moved = np.linalg.norm(placed - base, axis=1) * 1000.0
    return {'status': 'fail' if failures else 'pass', 'failures': failures, 'mode': 'conform',
            'edge_change_mm': {'max': worst, 'p99': float(np.percentile(change, 99)) if len(change) else 0.0,
                               'over_5mm': int((change > 5.0).sum())},
            'moved_mm': {'max': float(moved.max()), 'p50': float(np.percentile(moved, 50)),
                         'over_10mm': int((moved > 10.0).sum())},
            'residual_mm': {'max': float(moved.max()), 'p99': float(np.percentile(moved, 99)), 'mean': float(moved.mean())},
            'paired_vertices': int(len(placed))}


def conform_inputs(spec_path, source, placed):
    """Validate a garment-conform-fit-v1 record; return (base file, base object, record with resolved hashes)."""
    spec = json.loads(Path(spec_path).read_text(encoding='utf8'))
    if spec.get('schema') != 'garment-conform-fit-v1':
        raise ValueError('conform.json is not garment-conform-fit-v1')
    if not str(spec.get('owner_quote', '')).strip():
        raise ValueError('conform.json carries no owner_quote: the conform is an owner-authorized deformation only')
    here = Path(spec_path).parent
    resolve = lambda p: (here / p).resolve() if not Path(p).is_absolute() else Path(p).resolve()
    base, verdict_path, report_path = resolve(spec['base']), resolve(spec['base_verdict']), resolve(spec['report'])
    if base == Path(placed).resolve():
        raise ValueError('conform base is the placed blend itself')
    verdict = json.loads(verdict_path.read_text(encoding='utf8'))
    if verdict.get('status') != 'pass' or verdict.get('mode', 'rigid') != 'rigid':
        raise ValueError('conform base verdict is not a rigid pass')
    if verdict['placed']['file_sha256'] != file_sha256(base) or verdict['placed']['object'] != spec['base_object']:
        raise ValueError('conform base is not the placed blend its rigid verdict judged')
    if verdict['source']['file_sha256'] != file_sha256(source):
        raise ValueError('conform base was not placed from this --source')
    report = json.loads(report_path.read_text(encoding='utf8'))
    garment = report.get('garments', {}).get(spec['garment'])
    if report.get('status') != 'pass' or garment is None:
        raise ValueError(f'conform report does not pass for garment {spec["garment"]!r}')
    if Path(garment['source']).resolve() != base or garment['object'] != spec['base_object']:
        raise ValueError('conform report garment source is not the conform base')
    record = {'file': str(Path(spec_path).resolve()), 'file_sha256': file_sha256(spec_path),
              'owner_quote': spec['owner_quote'], 'garment': spec['garment'],
              'base': {'file': str(base), 'file_sha256': file_sha256(base), 'object': spec['base_object']},
              'base_verdict': {'file': str(verdict_path), 'file_sha256': file_sha256(verdict_path)},
              'report': {'file': str(report_path), 'file_sha256': file_sha256(report_path)}}
    return base, spec['base_object'], record


def instance_masks(source, loops, starts, spec):
    """Boolean source-vertex masks, one per declared instance: whole connected components by centroid range."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    order = np.argsort(starts)
    counts = np.diff(np.append(starts[order], len(loops)))
    first = np.repeat(loops[starts[order]], counts)
    ordered = np.concatenate([loops[s:s + c] for s, c in zip(starts[order], counts)]) if len(starts) else loops
    graph = coo_matrix((np.ones(len(ordered)), (ordered, first)), shape=(len(source), len(source)))
    n, label = connected_components(graph, directed=False)
    centroid = np.zeros((n, 3))
    np.add.at(centroid, label, source)
    centroid /= np.bincount(label, minlength=n)[:, None]
    owner = np.full(n, -1)
    names = []
    for i, item in enumerate(spec['instances']):
        axis = 'xyz'.index(item['axis'])
        lo, hi = item.get('min', -np.inf), item.get('max', np.inf)
        hit = (centroid[:, axis] >= lo) & (centroid[:, axis] < hi)
        if (owner[hit] >= 0).any():
            raise ValueError(f'instance {item["name"]} overlaps another instance on a component')
        owner[hit] = i
        names.append(item['name'])
    if (owner < 0).any():
        raise ValueError(f'{int((owner < 0).sum())} source component(s) belong to no instance')
    if len(set(names)) != len(names) or len(names) < 2:
        raise ValueError('instances need at least two distinct names')
    return [(name, owner[label] == i) for i, name in enumerate(names)]


def side_of(path, name, work):
    """(world points in metres, corners, first corner of each polygon, facts) of the object `name`; without a name of every mesh object, sorted by name."""
    path, facts = Path(path), {}
    if path.suffix.lower() == '.blend':
        scene, report = blend.read(path, work, '--no-clips')
        facts = {o['name']: o for o in report['objects']}
    else:
        scene = uzsource.read(path)
    meshes = {m.get('node', m['name']): m for m in scene['meshes']}
    names = sorted(meshes) if name is None else [name]
    if not names or names[0] not in meshes:
        raise LookupError(f'no mesh object {name!r}')
    points, corners, starts, faces, uv = [], [], [], hashlib.sha256(), hashlib.sha256()
    point = corner = 0
    for mesh in (meshes[n] for n in names):
        loops = mesh['corners'].astype(np.int32)
        sizes = mesh['face_sizes'].astype(np.int64) if 'face_sizes' in mesh else np.full(len(loops) // 3, 3)
        first = (np.cumsum(sizes) - sizes).astype(np.int32)
        faces.update(loops.tobytes() + first.tobytes())
        points.append(mesh['positions'])
        corners.append(loops + point)
        starts.append(first + corner)
        point, corner = point + len(mesh['positions']), corner + len(loops)
        for layer in mesh.get('uv', ()):
            uv.update(layer['name'].encode() + layer['values'].astype(np.float32).tobytes())
    return np.concatenate(points), np.concatenate(corners), np.concatenate(starts), {
        'vertices': point, 'faces': sum(map(len, starts)), 'faces_sha256': faces.hexdigest(), 'uv_sha256': uv.hexdigest(),
        'modifiers': [line.rsplit('(', 1)[1].split(')')[0] for line in blend.modifiers(scene, names)],
        'shape_keys': [], 'parent': next((facts[n]['parent'] for n in names if 'parent' in facts.get(n, ())), None), 'constraints': [],
        **({'objects': [{'name': n, 'vertices': len(meshes[n]['positions'])} for n in names]} if name is None else {})}


def extract(args, workdir, composite=False):
    out, meta = {}, {}
    for side in ('source', 'placed'):
        name = None if composite else getattr(args, side + '_object')
        try:
            *out[side], meta[side] = side_of(getattr(args, side), name, workdir / f'{side}{"-all" if composite else ""}')
        except LookupError as exc:
            raise RuntimeError(f'{side}: {exc.args[0]}') from None
    return out['source'][0], out['placed'][0], meta, tuple(out['source'][1:])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--source', required=True)
    parser.add_argument('--source-object', required=True)
    parser.add_argument('--placed', required=True)
    parser.add_argument('--placed-object', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--index-map')
    parser.add_argument('--tolerance-mm', type=float, default=0.05)
    parser.add_argument('--instances')
    parser.add_argument('--max-edge-change-mm', type=float, default=5.0)
    args = parser.parse_args(argv)
    if args.instances is None and (Path(args.placed).parent / 'instances.json').exists():
        args.instances = str(Path(args.placed).parent / 'instances.json')
    conform_spec = Path(args.placed).parent / 'conform.json'
    started = datetime.now(timezone.utc).isoformat()
    try:
        conform = None
        if conform_spec.exists():
            if args.instances or args.index_map:
                raise ValueError('a conformed garment takes no instances or index map')
            base, base_object, conform = conform_inputs(conform_spec, args.source, args.placed)
        before = {p: file_sha256(p) for p in (args.source, args.placed) + ((args.instances,) if args.instances else ())}
        with tempfile.TemporaryDirectory() as tmp:
            if conform:
                job = argparse.Namespace(**{**vars(args), 'source': str(base), 'source_object': base_object})
                source, placed, meta, (loops, starts) = extract(job, Path(tmp))
                verdict = judge_conform(source, placed, meta, loops, starts, args.max_edge_change_mm)
                conform['base'].update(meta['source'])
                meta['source'] = {}
                verdict['conform'] = conform
            else:
                try:
                    source, placed, meta, (loops, starts) = extract(args, Path(tmp))
                except RuntimeError as exc:
                    # a composite source (part_high_composite: one object per component) holds no object of the
                    # recipe's single name: every source object is then judged against the same-named placed object
                    if f"source: no mesh object {args.source_object!r}" not in str(exc) or args.index_map or args.instances:
                        raise
                    source, placed, meta, (loops, starts) = extract(args, Path(tmp), composite=True)
        index_map = np.load(args.index_map)['source_index'].astype(np.int64) if args.index_map else None
        instances = None
        if 'objects' in meta['source']:
            names = [o['name'] for o in meta['source']['objects']]
            if meta['source']['objects'] != meta['placed'].get('objects') or len(names) < 2:
                raise ValueError(f'composite source objects {names} differ from the placed objects '
                                 f'{[o["name"] for o in meta["placed"].get("objects", [])]}')
            ends = np.cumsum([o['vertices'] for o in meta['source']['objects']])
            instances = [(name, (np.arange(len(source)) >= end - o['vertices']) & (np.arange(len(source)) < end))
                         for name, o, end in zip(names, meta['source']['objects'], ends)]
        if args.instances:
            spec = json.loads(Path(args.instances).read_text(encoding='utf8'))
            if spec.get('schema') != 'rigid-fit-instances-v1':
                raise ValueError('instances file is not rigid-fit-instances-v1')
            instances = instance_masks(source, loops, starts, spec)
        if not conform:
            verdict = judge(source, placed, meta, args.tolerance_mm, index_map, instances)
        if {p: file_sha256(p) for p in before} != before:
            raise RuntimeError('a source file changed during the gate')
    except (OSError, ValueError, RuntimeError, KeyError) as exc:
        print(json.dumps({'error': f'{type(exc).__name__}: {exc}'}))
        return 2
    verdict = {'schema': 'rigid-fit-verdict-v1', 'started_utc': started, 'tolerance_mm': args.tolerance_mm,
               'source': {'file': str(Path(args.source).resolve()), 'file_sha256': before[args.source],
                          'object': args.source_object, **meta['source']},
               'placed': {'file': str(Path(args.placed).resolve()), 'file_sha256': before[args.placed],
                          'object': args.placed_object, **meta['placed']},
               'index_map': args.index_map,
               **({'instances_file': {'file': str(Path(args.instances).resolve()), 'file_sha256': before[args.instances]}}
                  if args.instances else {}), **verdict}
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    Path(args.output).write_text(json.dumps(verdict, indent=1) + '\n', encoding='utf8')
    print(json.dumps({k: verdict[k] for k in ('status', 'failures', 'residual_mm')}))
    return 0 if verdict['status'] == 'pass' else 1


if __name__ == '__main__':
    sys.exit(main())
