"""Stage bake of the production recipes: the high baked onto the posed low, one texture set at a time, with the
evidence the prepaint gate (B/C) needs, and the paint-ready FBX of the low.

  python Pipeline/painting/bake_stage.py --out DIR --name Walker --high HIGH.blend --posed LOW-POSED.blend
         --sets Body__Upper Body__Lower Head [--resolution 4096] [--ray-distance 0.03] [--cage-extrusion 0.015]
         [--ao-distance 0.15] [--samples 64] [--gpu] [--run-bc]

Per set S (Pipeline/painting): bake_pair_blender.py pair assembles DIR/work/S.blend (the high and the posed set object,
frozen); bake_normal_pair.py bakes the tangent normal (OpenGL, MikkTSpace) with its hit coverage, raw bake and stage
masks; bake_ao_pair.py bakes the ambient occlusion with the same cage and ray and its own hit mask. Then
bake_pair_blender.py joined builds the joined low (one material slot and one `set_region` face label per set) and
exports DIR/export/<name>_Low.fbx for UzPainter; Pipeline/qa/prepaint_blender.py extracts the mesh NPZ; the B/C spec
DIR/qa/prepaint-spec.json (texture_sets, the project's fixed tolerances, bindings by hash) is written, and --run-bc
runs Pipeline/qa/gate_prepaint.py into DIR/qa/bc. The fidelity board (the skill professional-uv: the low with the
normal applied identical or very close to the high, before any painting): Pipeline/render/render_fidelity_sets.py renders
the high and the joined low with each set's baked normal, neutral grey under the comparison standard, from five
full-body views and closes of the head, both hands and the feet placed from the low itself, into
DIR/review/fidelity-board.png with the per-view difference and silhouette IoU in DIR/maps/fidelity.json (evidence for the
stage's visual review, not a gate). DIR/maps/bake-report.json
records every step's seconds, the miss counts and the verdict. Exit 0 when every set baked with zero centre misses on the used surface and, with
--run-bc, painting_allowed; 1 otherwise; 2 on bad input.
Why: the stage gates (bake: no cage misses, waviness or seam artifacts; AO checked for ray misses) and the time
analysis (one tool, fixed parameters, measured duration).
CATALOG_JSON_BEGIN
{
  "schema": 2,
  "id": "painting-bake-stage",
  "stages": ["bake"],
  "status": "candidate",
  "runtime": "System Python 3 (numpy, scipy, Pillow for the gate); Blender 5.2 headless (Cycles)",
  "inputs": {"high": "the high .blend (object High)", "posed": "the low_uv stage's posed bare copy", "sets": "set object names", "out": "attempt folder"},
  "outputs": {"maps": "DIR/maps/<set>_Normal.png, _Normal_raw/_coverage/_stages.png, <set>_AO.png, _AO_hits.png", "fbx": "DIR/export/<name>_Low.fbx", "spec": "DIR/qa/prepaint-spec.json", "verdict": "DIR/qa/bc/verdict.json", "report": "DIR/maps/bake-report.json"},
  "effects": {"files": "writes DIR/work, DIR/maps, DIR/export, DIR/qa", "shared_app": false},
  "usage": "python Pipeline/painting/bake_stage.py --out DIR --name Walker --high HIGH.blend --posed LOW-POSED.blend --sets Body__Upper Body__Lower Head --run-bc",
  "archetypes": ["humanoid"],
  "limits": ["Cycles AO at 4096 x 4096 and 64 samples is minutes per set on a GPU, longer on CPU",
             "The UzPainter project is created at the paint stage from the exported FBX and these maps"]
}
CATALOG_JSON_END
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'AGENTS.md').exists())
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
BLENDER = Path(os.environ.get('UZ_BLENDER') or 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe')
PAINTING = ROOT / 'Pipeline/painting'
QA = ROOT / 'Pipeline/qa'
DELIVERY_RESOLUTION = 2048
REGION_BANDS = ()


class Failed(Exception):
    pass


FIDELITY_PREP = r'''
import bpy, json, sys
from mathutils import Vector
high_path, high_name, out_blend, cams_path = sys.argv[sys.argv.index('--') + 1:]
with bpy.data.libraries.load(high_path) as (src, dst):
    dst.objects = [high_name]
bpy.context.scene.collection.objects.link(dst.objects[0])
low = bpy.data.objects['LowAll']
pts = [low.matrix_world @ v.co for v in low.data.vertices]
top = max(p.z for p in pts)
width = max(abs(p.x) for p in pts)


def centre(sel):
    return [sum(p[i] for p in sel) / len(sel) for i in range(3)]


cams = {}
mid = [0.0, centre(pts)[1], top / 2]
for name, d in (('front', (0, -1, 0)), ('back', (0, 1, 0)), ('left', (1, 0, 0)), ('right', (-1, 0, 0)), ('three-quarter', (0.7, -0.7, 0.12))):
    cams[name] = {'eye': [mid[0] + d[0] * 6, mid[1] + d[1] * 6, mid[2] + d[2] * 6], 'tgt': mid, 'ortho': round(top * 1.08, 3), 'res': [960, 1280]}
head = centre([p for p in pts if p.z > top * 0.9])
for name, d in (('head-front', (0, -1, 0)), ('head-three-quarter', (0.7, -0.7, 0.05))):
    cams[name] = {'eye': [head[0] + d[0] * 3, head[1] + d[1] * 3, head[2] + d[2] * 3], 'tgt': head, 'ortho': round(top * 0.17, 3), 'res': [1000, 1000]}
for side, sign in (('l', 1), ('r', -1)):
    hand = centre([p for p in pts if sign * p.x > width * 0.85])
    for name, d in ((f'hand-{side}-front', (0, -1, 0)), (f'hand-{side}-out', (sign, 0, 0))):
        cams[name] = {'eye': [hand[0] + d[0] * 3, hand[1] + d[1] * 3, hand[2] + d[2] * 3], 'tgt': hand, 'ortho': round(top * 0.13, 3), 'res': [1000, 1000]}
low_pts = [p for p in pts if p.z < top * 0.06]          # none on a visible-region low (head and hands only)
if low_pts:
    feet = centre(low_pts)
    cams['feet'] = {'eye': [feet[0], feet[1] - 2.2, feet[2] + 1.6], 'tgt': feet, 'ortho': round(top * 0.22, 3), 'res': [1200, 900]}
json.dump(cams, open(cams_path, 'w'), indent=1)
bpy.ops.wm.save_as_mainfile(filepath=out_blend)
print('FIDELITY_PREP', json.dumps({'views': list(cams), 'height': round(top, 3)}))
'''


def fidelity_board(review, tag, views, out_png, cell=420):
    """Pairs high | low with the normal for every view, labelled; one PNG."""
    from PIL import Image, ImageDraw
    rows = []
    for view in views:
        pair = []
        for mode in ('H', 'LN'):
            path = review / f'{tag}-{view}-{mode}.png'
            img = Image.open(path).convert('RGB') if path.is_file() else Image.new('RGB', (cell, cell), (60, 0, 0))
            img.thumbnail((cell, cell))
            pair.append(img)
        rows.append((view, pair))
    columns = 4
    board = Image.new('RGB', (columns * cell * 2, -(-len(rows) // columns) * (cell + 22)), (28, 28, 28))
    draw = ImageDraw.Draw(board)
    for i, (view, pair) in enumerate(rows):
        x, y = (i % columns) * cell * 2, (i // columns) * (cell + 22)
        for j, img in enumerate(pair):
            board.paste(img, (x + j * cell + (cell - img.width) // 2, y + 22 + (cell - img.height) // 2))
        draw.text((x + 6, y + 4), f'{view}: high | low + baked normal', fill=(220, 220, 220))
    board.save(out_png)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def blender(blend, script, script_args, log, timeout_min=60):
    argv = [str(BLENDER), '-b'] + ([str(blend)] if blend else []) + ['--factory-startup', '--python-exit-code', '2', '--python', str(script), '--', *map(str, script_args)]
    started = time.time()
    with open(log, 'a', encoding='utf8', errors='replace') as stream:
        stream.write('\n$ ' + ' '.join(str(a) for a in argv) + '\n')
        stream.flush()
        proc = subprocess.Popen(argv, cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT, text=True)
        try:
            proc.wait(timeout=timeout_min * 60)
        except subprocess.TimeoutExpired:
            if os.name == 'nt':
                subprocess.run(['taskkill', '/F', '/T', '/PID', str(proc.pid)], capture_output=True)
            proc.kill()
            raise Failed(f'Blender timed out after {timeout_min} min on {Path(script).name}')
    if proc.returncode != 0:
        tail = Path(log).read_text(encoding='utf8', errors='replace').splitlines()[-8:]
        raise Failed(f'{Path(script).name} failed (exit {proc.returncode}): ' + ' | '.join(tail))
    return time.time() - started


def last_json(log, prefix):
    for line in reversed(Path(log).read_text(encoding='utf8', errors='replace').splitlines()):
        if line.startswith(prefix + ' '):
            return json.loads(line[len(prefix) + 1:])
    raise Failed(f'no {prefix} line in {log}')


def set_entry(name, index, maps, resolution, ray, cage, mesh_npz):
    """One texture_sets entry of the prepaint spec, with the bindings by hash. The gate reads the 16-bit PNG maps with
    OpenCV (Pipeline/mcp/Environment.md); an NPY copy of each 4K map would add about 200 MB per map."""
    normal, hits, raw, stages, ao, ao_hits = (maps / f'{name}_Normal.png', maps / f'{name}_Normal_coverage.png', maps / f'{name}_Normal_raw.png',
                                              maps / f'{name}_Normal_stages.png', maps / f'{name}_AO.png', maps / f'{name}_AO_hits.png')
    provenance = f'bake_normal_pair.py on the posed low set {name} from the high, straight rays, cage extrusion {cage} m, ray distance {ray} m'
    return {
        'name': name, 'material_slots': [index], 'udim_tile': 1001, 'authoring_resolution': resolution, 'delivery_resolution': DELIVERY_RESOLUTION,
        'bake': {
            'normal': {'path': str(normal), 'row_origin': 'top', 'basis': 'MikkTSpace', 'green': '+Y'},
            'hits': {'path': str(hits), 'row_origin': 'top', 'channel': 0, 'min_hit_value': 0.5, 'provenance': provenance,
                     'cage': {'extrusion_m': cage, 'use_cage': False}, 'ray': {'max_distance_m': ray}},
            'raw': {'path': str(raw), 'row_origin': 'top'},
            'stages': {'path': str(stages), 'row_origin': 'top'},
            'ao': {'path': str(ao), 'row_origin': 'top',
                   'hits': {'path': str(ao_hits), 'row_origin': 'top', 'channel': 0, 'min_hit_value': 0.5,
                            'provenance': f'bake_ao_pair.py Cycles AO on the same pair with the same cage and ray; alpha of the bake as the hit',
                            'cage': {'extrusion_m': cage, 'use_cage': False}, 'ray': {'max_distance_m': ray}}},
            'binding': {'mesh_sha256': sha(mesh_npz), 'normal_sha256': sha(normal), 'hits_sha256': sha(hits)},
        },
    }


CONCEALED = {'attribute': 'concealed', 'values': [1],
             'reason': "garment-covered overlap of a visible-region base (low_uv face attribute `concealed`): its bake misses "
                       "are counted and reported, not gated; visible skin is gated as before"}


def bake_context(out):
    """Read-only authorization; never call preflight, which can write invalidations. An owner-requested preview
    folder (run.owner_preview) is not a stage output: no context, like a legacy path."""
    from Pipeline.production import run as production
    if production.owner_preview(out):
        return None
    kind, ledger = production.locate(out)
    if kind == 'legacy':
        return None
    if kind != 'production':
        raise Failed('Production ledger missing for bake output')
    p = production.Production(ledger.parent.parent)
    p.require_references()
    p.guard_recipe()
    if p.changed_artifacts():
        raise Failed('Registered artifacts are stale')
    for piece, stage, state in p.available():
        if stage == 'bake' and state['status'] == 'open' and state.get('token'):
            if Path(out).resolve() == p.attempt_dir(piece, stage, state['attempt']).resolve():
                return p, piece, state
    raise Failed('Output is not the exact currently open bake attempt')


def upstream_prerequisites(out, inputs):
    context = bake_context(out)
    if context is None:
        return {'geometry_gate':'pending', 'visual_gate':'pending'}
    p, piece, _ = context
    state = p.state(piece, 'low_uv')
    events = [e for e in p.history(piece, 'low_uv') if e['data'].get('attempt') == state['attempt']]
    result = next((e for e in reversed(events) if e['action']=='result'), None)
    review = next((e for e in reversed(events) if e['action']=='review'), None)
    if state['status'] != 'done' or not result or not review or result['data'].get('passed') is not True or review['data'].get('passed') is not True:
        raise Failed('Low geometry and visual review must both have recorded passes')
    artifacts = { (ROOT / item['path']).resolve():item['sha256']
                  for items in state['artifacts'].values() for item in items }
    if not inputs or any(Path(path).resolve() not in artifacts or sha(path)!=artifacts[Path(path).resolve()] for path in inputs if path):
        raise Failed('Bake inputs must be registered unchanged low_uv artifacts')
    return {'geometry_gate':'pass', 'visual_gate':'pass',
            'upstream_evidence':{'piece':piece,'attempt':state['attempt'],
                                 'result_hash':result['hash'],'review_hash':review['hash']}}


def ao_failures(per_set, spec_path, verdict=None):
    """Only the current bound B/C result may exclude computed concealed misses."""
    try:
        return _ao_failures(per_set, spec_path, verdict)
    except (KeyError, TypeError, ValueError, OSError) as exc:
        return [f'AO evidence missing or malformed: {exc}']


def _ao_failures(per_set, spec_path, verdict):
    spec_path = Path(spec_path)
    spec = json.loads(spec_path.read_text(encoding='utf8'))
    failures = []
    if not spec.get('concealed'):
        return [f'{name}: AO centre misses {v["ao"]["miss_centre_texels"]}' for name,v in per_set.items()
                if v['ao']['miss_centre_texels'] > 0]
    evidence = (verdict or {}).get('evidence', {})
    if (spec['concealed'] != CONCEALED or evidence.get('spec',{}).get('sha256') != sha(spec_path)
            or evidence.get('mesh',{}).get('sha256') != sha(spec['mesh'])
            or evidence.get('validator_sha256') != sha(QA/'gate_prepaint.py')
            or evidence.get('texture_sets_sha256') != sha(QA/'texture_sets.py')):
        return ['Concealed AO requires current spec/mesh/validator-bound B/C evidence']
    results = (verdict or {}).get('texture_sets', [])
    for name, values in per_set.items():
        matches = [r for r in results if r.get('name') == name]
        checks = [c for r in matches for c in r.get('checks',[]) if c.get('check')=='bake.ao_classification']
        if len(matches)!=1 or len(checks)!=1:
            failures.append(f'{name}: missing authoritative AO classification')
            continue
        check = checks[0]
        binding = matches[0].get('evidence',{}).get('ao',{})
        entry = next((s for s in spec['texture_sets'] if s['name']==name), {})
        maps = entry.get('bake',{}).get('ao',{})
        if (binding.get('sha256') != sha(maps['path']) or binding.get('hit_sha256') != sha(maps['hits']['path'])
                or any(type(check.get(k)) is not int or check[k]<0 for k in ('projection_miss','concealed_projection_miss','invalid'))
                or check.get('status')!='pass' or check['projection_miss'] or check['invalid']
                or check['projection_miss']+check['concealed_projection_miss'] != values['ao']['miss_centre_texels']):
            failures.append(f'{name}: AO evidence stale, incomplete, inconsistent or visible misses remain')
    return failures


def prepaint_spec(name, sets, maps, resolution, ray, cage, mesh_npz, output):
    """The B/C spec: the project's fixed tolerances (as the robed skeleton pilots) over the stage's sets."""
    return {
        'schema': 'prepaint-spec-v1', 'piece': f'{name} body low (bake stage)', 'mesh': str(mesh_npz), 'output': str(output),
        'authoring_resolution': resolution, 'geometry_gate': 'pending', 'visual_gate': 'pending',
        'spec_rationale': '30 px/cm floor on every set; no miss, overlap or flip; anisotropy from professional-uv; delivery at 2048 with mip padding',
        'regions': [{'name': s, 'attribute': 'set_region', 'values': [i], 'visible': True} for i, s in enumerate(sets)],
        'uv': {'min_density_px_cm': 30, 'target_occupancy': 0.75, 'max_surface_fraction_below_density': 0, 'anisotropy_p90_max': 1.3,
               'anisotropy_over_2_fraction_max': 0.04, 'min_occupancy': 0.5, 'max_overlap_pairs': 0, 'max_flips': 0, 'max_zero_area': 0,
               'delivery_mips': [{'level': 0, 'resolution': DELIVERY_RESOLUTION, 'min_padding_per_side_px': 4.0},
                                 {'level': 1, 'resolution': DELIVERY_RESOLUTION, 'min_padding_per_side_px': 2.0},
                                 {'level': 2, 'resolution': DELIVERY_RESOLUTION, 'min_padding_per_side_px': 1.0}]},
        'bake': {'normal': {'basis': 'MikkTSpace', 'green': '+Y'}, 'normal_length_tolerance': 0.03, 'max_invalid_normal_texels': 0,
                 'max_miss_texels': 0, 'ao_low_threshold': 0.02, 'source_lineage_verified': True,
                 'seams': {'smooth_edge_degrees': 1, 'max_samples_per_edge': 64, 'max_degrees': 20, 'max_bad_fraction': 0.02, 'max_missing_samples': 0}},
        'texture_sets': [set_entry(s, i, maps, resolution, ray, cage, mesh_npz) for i, s in enumerate(sets)],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('CATALOG_JSON_BEGIN')[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--out', required=True)
    parser.add_argument('--name', required=True)
    parser.add_argument('--high', required=True)
    parser.add_argument('--high-object', default='High')
    parser.add_argument('--posed', required=True)
    parser.add_argument('--sets', nargs='+')
    parser.add_argument('--sets-from', help="the low_uv stage's low/report.json: its texture sets (uv_validation_sets), instead of --sets")
    parser.add_argument('--resolution', type=int, default=4096)
    parser.add_argument('--ray-distance', type=float, default=0.03)       # measured on a clothed humanoid: 0.02/0.01 left 1-6 % of each set unhit
    parser.add_argument('--cage-extrusion', type=float, default=0.015)    # where the conformed low sits 1-1.5 cm off the high (chest, hands)
    parser.add_argument('--ao-distance', type=float, default=0.15)
    parser.add_argument('--samples', type=int, default=64)
    parser.add_argument('--gpu', action='store_true')
    parser.add_argument('--run-bc', action='store_true')
    a = parser.parse_args(argv)
    out, high, posed = Path(a.out).resolve(), Path(a.high).resolve(), Path(a.posed).resolve()
    concealed = 0
    if a.sets_from and Path(a.sets_from).is_file():
        low_report = json.loads(Path(a.sets_from).read_text(encoding='utf8'))
        a.sets = sorted(low_report.get('uv_validation_sets', {}))
        concealed = sum((low_report.get('concealed_faces') or {}).values())
    if not a.sets:
        print('INVALID: --sets or --sets-from (with texture sets) required')
        return 2
    if not high.is_file() or not posed.is_file() or not re.fullmatch(r'[A-Za-z0-9_-]+', a.name) or not all(re.fullmatch(r'[A-Za-z0-9_]+', s) for s in a.sets):
        print('INVALID: --high and --posed must exist; --name and --sets are plain names')
        return 2
    if not BLENDER.is_file():
        print(f'INVALID: Blender {BLENDER} missing')
        return 2
    try:
        upstream_prerequisites(out, [high, posed, a.sets_from])
    except Exception as exc:
        print(f'BLOCKED: {exc}')
        return 1
    for folder in ('work', 'maps', 'export', 'qa'):
        (out / folder).mkdir(parents=True, exist_ok=True)
    log = out / 'maps' / 'tool.log'
    log.write_text('', encoding='utf8')
    maps = out / 'maps'
    report = {'status': 'fail', 'name': a.name, 'high': str(high), 'posed': str(posed), 'sets': a.sets, 'resolution': a.resolution,
              'ray_distance_m': a.ray_distance, 'cage_extrusion_m': a.cage_extrusion, 'ao_distance_m': a.ao_distance, 'samples': a.samples,
              'per_set': {}, 'timings_s': {}, 'failures': []}
    try:
        for s in a.sets:
            work = out / 'work' / f'{s}.blend'
            t_pair = blender(None, PAINTING / 'bake_pair_blender.py', ['pair', '--high', high, '--high-object', a.high_object, '--low', posed,
                                                                      '--low-object', s, '--output', work], log)
            t_normal = blender(work, PAINTING / 'bake_normal_pair.py', ['--high', a.high_object, '--low', s, '--output', maps / f'{s}_Normal.png',
                                                                       '--resolution', a.resolution, '--ray-distance', a.ray_distance,
                                                                       '--cage-extrusion', a.cage_extrusion, '--margin', 16,
                                                                       '--report', maps / f'{s}_normal-report.json'], log, timeout_min=90)
            normal = last_json(log, 'NORMAL_BAKE_COMPLETE')
            ao_args = ['--high', a.high_object, '--low', s, '--output', maps / f'{s}_AO.png', '--resolution', a.resolution, '--ray-distance', a.ray_distance,
                       '--cage-extrusion', a.cage_extrusion, '--ao-distance', a.ao_distance, '--samples', a.samples, '--margin', 16,
                       '--report', maps / f'{s}_ao-report.json'] + (['--gpu'] if a.gpu else [])
            t_ao = blender(work, PAINTING / 'bake_ao_pair.py', ao_args, log, timeout_min=120)
            ao = last_json(log, 'AO_BAKE_COMPLETE')
            report['per_set'][s] = {'seconds': {'pair': round(t_pair, 1), 'normal': round(t_normal, 1), 'ao': round(t_ao, 1)},
                                    'normal': {k: normal.get(k) for k in ('ray_coverage', 'used_surface_summary', 'invalid_texel_repair', 'normal_sha256')},
                                    'ao': {k: ao[k] for k in ('centre_texels', 'hit_centre_texels', 'miss_centre_texels', 'ao_on_hits_p10_p50_p90')}}
        joined = out / 'qa' / 'joined.blend'
        fbx = out / 'export' / f'{a.name}_Low.fbx'
        report['timings_s']['joined_s'] = round(blender(None, PAINTING / 'bake_pair_blender.py',
                                                        ['joined', '--low', posed, '--objects', *a.sets, '--output', joined, '--fbx', fbx], log), 1)
        fidelity_blend, cams = out / 'work' / 'fidelity.blend', out / 'work' / 'fidelity-cams.json'
        prep = out / 'work' / 'fidelity_prep.py'
        prep.write_text(FIDELITY_PREP, encoding='utf8')
        report['timings_s']['fidelity_prep_s'] = round(blender(joined, prep, [high, a.high_object, fidelity_blend, cams], log), 1)
        prep.unlink()
        views = list(json.loads(cams.read_text(encoding='utf8')))
        normals = ','.join(f'{i}={maps / (s + "_Normal.png")}' for i, s in enumerate(a.sets))
        (out / 'review').mkdir(exist_ok=True)
        report['timings_s']['fidelity_s'] = round(blender(fidelity_blend, ROOT / 'Pipeline/render/render_fidelity_sets.py',
                                                          ['--cams', cams, '--normals', normals, '--out', out / 'review', '--tag', 'fidelity',
                                                           '--high', a.high_object, '--low', 'LowAll', '--modes', 'H,LN', '--samples', 64,
                                                           '--json', maps / 'fidelity.json'] + (['--gpu'] if a.gpu else []), log, timeout_min=60), 1)
        fidelity_board(out / 'review', 'fidelity', views, out / 'review' / 'fidelity-board.png')
        report['fidelity'] = {v: {k: m[k] for k in ('mae_255', 'silhouette_iou')} for v, m in
                              json.loads((maps / 'fidelity.json').read_text(encoding='utf8'))['per_view'].items()}
        extraction = out / 'qa' / 'bc-input'
        jobs = out / 'qa' / 'prepaint-jobs.json'
        jobs.write_text(json.dumps([{'blend': str(joined), 'low': 'LowAll', 'output': str(extraction), 'maps': []}], indent=1), encoding='utf8')
        report['timings_s']['extract_s'] = round(blender(None, QA / 'prepaint_blender.py', [jobs], log), 1)
        mesh_npz = extraction / 'mesh.npz'
        if not mesh_npz.is_file():
            raise Failed(f'the extraction wrote no {mesh_npz}')
        spec = prepaint_spec(a.name, a.sets, maps, a.resolution, a.ray_distance, a.cage_extrusion, mesh_npz, out / 'qa' / 'bc')
        spec.update(upstream_prerequisites(out, [high, posed, a.sets_from]))
        if concealed:
            spec['concealed'] = CONCEALED
        spec_path = out / 'qa' / 'prepaint-spec.json'
        spec_path.write_text(json.dumps(spec, indent=1), encoding='utf8')
        report['fbx'] = {'path': str(fbx), 'sha256': sha(fbx)}
        verdict = None
        if a.run_bc:
            shutil.rmtree(out / 'qa' / 'bc', ignore_errors=True)       # the gate refuses a run folder of another spec (a rerun)
            started = time.time()
            run = subprocess.run([sys.executable, str(QA / 'gate_prepaint.py'), '--spec', str(spec_path)], cwd=ROOT, capture_output=True, text=True, timeout=7200)
            report['timings_s']['bc_s'] = round(time.time() - started, 1)
            (out / 'qa' / 'bc-gate.log').write_text(run.stdout[-20000:] + run.stderr[-20000:], encoding='utf8')
            verdict_path = out / 'qa' / 'bc' / 'verdict.json'
            verdict = json.loads(verdict_path.read_text(encoding='utf8')) if verdict_path.exists() else {}
            report['bc'] = {'exit': run.returncode, 'status': verdict.get('status'), 'painting_allowed': verdict.get('painting_allowed'),
                            'failed': verdict.get('failed') or verdict.get('failures')}
        failures = ao_failures(report['per_set'], spec_path, verdict)
        misses = {s: v['normal'] for s, v in report['per_set'].items()}
        if a.run_bc and not report['bc'].get('painting_allowed'):
            failures.append(f'B/C gate: {report["bc"].get("status")} {report["bc"].get("failed")}')
        report['normal_summaries'] = misses
        report['failures'] = failures
        report['status'] = 'pass' if not failures else 'fail'
    except Failed as exc:
        report['failures'].append(str(exc))
    (maps / 'bake-report.json').write_text(json.dumps(report, indent=1), encoding='utf8')
    print(f'{report["status"].upper()}: {maps / "bake-report.json"}' + ('' if report['status'] == 'pass' else ': ' + '; '.join(report['failures'])))
    return 0 if report['status'] == 'pass' else 1


if __name__ == '__main__':
    sys.exit(main())
