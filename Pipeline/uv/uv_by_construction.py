"""UV by construction: each material of a low gets the proven method of its type, then one texture set. Blender background.

  blender -b LOW.blend --python Pipeline/uv/uv_by_construction.py -- --object LOW --config PARTS.json --output OUT_DIR
      [--resolution 4096] [--margin-px 20] [--target-px-cm 10.24] [--weld-max-tris 3] [--weld-max-p90 1.35] [--review]

The low is split by construction and each part gets the method already proven for its
type (.claude/skills/professional-uv/SKILL.md); no new UV method, only the existing scripts:
- "pattern" (garments, head skin, eyes): uv_garment_pattern.py with the part's PATTERN (body-axis segments, frontback);
- "panels" (rigid pieces with relief): uv_construction_panels.py, then uv_fold_repair_pack.py repair;
- "strips" (sculpted hair): lengthwise strips per lock or spike (strips_seams: sharp edges
  plus one occluded lengthwise cut per cluster), ANGLE_BASED + SLIM, islands oriented by their length, then the repair.
Each material runs alone on a work copy that holds only its faces (the same vertices, so the corners map back one to
one), so no island mixes materials; on that copy uv_weld_micro.py then welds the 1-3 triangle islands into a
neighbour island when the merge unwraps without folds (a weld never crosses a material: the copy has one), and a
pattern material is turned upright again (island_rotate_vertical, as the pattern tool left it). On the whole low:
normalize_uv_islands.py (one texel density), uv_fold_repair_pack.py pack WITHOUT rotation (ADD margin
margin-px/resolution; AGENTS.override: islands oriented, packed without rotation) and validate_uv_mesh.py. Geometry is
never edited.

PARTS.json (schema uv-parts-v1):
  {"attribute": "id_layer",                      # per-face INT index into "legend" (the material of the high's region)
   "legend": ["Skin", "Eyes", ...],               # material names in the index order; the stage checks it against its spec
   "rgb": [[255, 190, 140], ...],                 # layout colours, one per legend entry (optional)
   "weld": {"max-tris": 3, "max-p90": 1.35},     # optional defaults of uv_weld_micro.py
   "materials": {
     "RedCloth": {"method": "pattern", "pattern": {PATTERN.json of uv_garment_pattern.py: front, min_faces, parts...}},
     "Steel": {"method": "panels", "panels": {"min-panel-faces": 24, "max-panel-anisotropy": 1.6}},
     "Hair": {"method": "strips", "strips": {"sharp-deg": 30, "smooth-iterations": 0, "min-faces": 20,
                                             "slim-iterations": 60}, "weld": {"max-tris": 6}},   # per-material weld
     ...}}
Every material present on the low needs an entry. OUT_DIR receives low.blend, report.json (uv_validation),
uv-by-construction.json, the layout coloured by material (layout-material.png) and, with --review, checker renders
(checker-front.png, checker-back.png).
"""
import argparse
import json
from pathlib import Path
import runpy
import sys

ROOT = Path(__file__).resolve().parents[2]
UV = ROOT / 'Pipeline' / 'uv'
METHODS = ('pattern', 'panels', 'strips')
WELD = {'max-tris': 3, 'max-p90': 1.35}
TARGET_PX_CM = 10.24


def arguments(argv):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--object', required=True)
    p.add_argument('--config', required=True)
    p.add_argument('--output', required=True)
    p.add_argument('--resolution', type=int, default=4096)
    p.add_argument('--margin-px', type=float, default=20.0,
                   help='ADD pack margin in px; measured: 23.8 gave 54 px between islands and 27 px border at 4096')
    p.add_argument('--target-px-cm', type=float, default=TARGET_PX_CM)
    p.add_argument('--weld-max-tris', type=int, default=WELD['max-tris'])
    p.add_argument('--weld-max-p90', type=float, default=WELD['max-p90'])
    p.add_argument('--review', action='store_true')
    return p.parse_args(argv)


def plan(config, present, panel_defaults=None, weld=None):
    """Runs in legend order: (material, method, settings, weld settings). present: the legend names found on the
    low's faces; panel_defaults: stage knobs under the config's per-material "panels"; weld: defaults under the
    config's top-level and per-material "weld"."""
    legend, materials = config['legend'], config['materials']
    unknown = sorted(set(materials) - set(legend))
    if unknown:
        raise ValueError(f'materials not in the legend: {unknown}')
    missing = [m for m in legend if m in present and m not in materials]
    if missing:
        raise ValueError(f'no method for materials on the low: {missing}')
    base_weld = {**WELD, **(weld or {}), **config.get('weld', {})}
    runs = []
    for name in legend:
        if name not in present:
            continue
        entry = materials[name]
        if entry.get('method') not in METHODS:
            raise ValueError(f'{name}: method must be one of {METHODS}')
        if entry['method'] == 'pattern' and not entry.get('pattern', {}).get('parts'):
            raise ValueError(f'{name}: a pattern needs body-axis parts')
        settings = entry.get(entry['method'], {})
        if entry['method'] == 'panels':
            settings = {**(panel_defaults or {}), **settings}
        runs.append((name, entry['method'], settings, {**base_weld, **entry.get('weld', {})}))
    return runs


def script_argv(method, settings, obj, work, name, resolution, margin_px):
    """Command line of the existing script for one material (pattern config written to work/pattern-<name>.json)."""
    if method == 'pattern':
        return [str(UV / 'uv_garment_pattern.py'), '--', '--object', obj, '--config', str(work / f'pattern-{name}.json'),
                '--output', str(work / f'pattern-{name}.blend'), '--resolution', str(resolution),
                '--margin-px', str(margin_px), '--report', str(work / f'pattern-{name}-report.json')]
    if method == 'weld':
        return [str(UV / 'uv_weld_micro.py'), '--', '--object', obj, '--output', str(work / f'weld-{name}.blend'),
                '--max-tris', str(int(settings['max-tris'])), '--max-p90', str(settings['max-p90']),
                '--report', str(work / f'weld-{name}-report.json')]
    argv = [str(UV / 'uv_construction_panels.py'), '--', '--object', obj, '--output', str(work / f'panels-{name}.blend'),
            '--report', str(work / f'panels-{name}-report.json')]
    for key, value in settings.items():
        argv += [f'--{key}', str(value)]
    return argv


def _select_only(obj):
    import bpy
    for o in bpy.context.scene.objects:
        o.select_set(o is obj)
    bpy.context.view_layer.objects.active = obj


def strips_seams(bm, matrix, sharp_deg=45.0, smooth_iterations=10, min_faces=20):
    """Lengthwise strips per lock or spike: on a smoothed copy of the
    positions (same faces, the voxel grain gone) an edge sharper than sharp_deg is a seam; each cluster of faces the
    sharp seams leave gets ONE occluded lengthwise cut, the edges where the angle around the cluster's long axis wraps
    on the side facing the surface's centre (a spike is a cone: one cut along a generator unrolls it); clusters under
    min_faces join the neighbour sharing the longest border. Returns (seam flag per edge, panel per face, log)."""
    import math
    import bmesh
    import numpy as np
    from uv_garment_pattern import merge_fragments
    work = bm.copy()
    for _ in range(int(smooth_iterations)):
        bmesh.ops.smooth_vert(work, verts=work.verts[:], factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    work.normal_update()
    work.faces.ensure_lookup_table()
    work.edges.ensure_lookup_table()
    rot = np.array(matrix)[:3, :3]
    limit = math.cos(math.radians(sharp_deg))
    seam = np.zeros(len(work.edges), bool)
    for e in work.edges:
        lf = e.link_faces
        seam[e.index] = len(lf) != 2 or lf[0].normal.dot(lf[1].normal) < limit
    cluster = _components(work, seam)
    cluster = merge_fragments(work, cluster, min_faces)
    _, cluster = np.unique(cluster, return_inverse=True)
    seam = _border_seams(work, cluster)
    centres = np.array([(rot @ np.array(f.calc_center_median()[:])) for f in work.faces])
    whole = centres.mean(0)
    cuts = 0
    for k in np.unique(cluster):
        faces = np.flatnonzero(cluster == k)
        if len(faces) < 3:
            continue
        P = centres[faces]
        c = P.mean(0)
        axis = np.linalg.svd(P - c, full_matrices=False)[2][0]
        inward = whole - c
        inward -= (inward @ axis) * axis
        if np.linalg.norm(inward) < 1e-6:                  # a spike pointing straight at the centre: any generator
            inward = np.linalg.svd(P - c, full_matrices=False)[2][1]
        inward /= np.linalg.norm(inward)
        side = np.cross(axis, inward)
        rel = P - c
        rel -= (rel @ axis)[:, None] * axis
        theta = np.arctan2(rel @ side, -(rel @ inward))    # 0 on the visible side, +-pi where the cut goes
        angle = dict(zip(faces.tolist(), theta))
        for f in faces:
            for e in work.faces[int(f)].edges:
                lf = e.link_faces
                if len(lf) == 2 and lf[0].index in angle and lf[1].index in angle:
                    a, b = angle[lf[0].index], angle[lf[1].index]
                    if a * b < 0 and abs(a) > math.pi / 2 and abs(b) > math.pi / 2 and not seam[e.index]:
                        seam[e.index] = True
                        cuts += 1
    work.free()
    return seam, cluster, {'clusters': int(cluster.max() + 1), 'sharp_or_border_seams': int(seam.sum()) - cuts,
                           'lengthwise_cut_edges': cuts}


def _components(bm, seam):
    import numpy as np
    parent = list(range(len(bm.faces)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for e in bm.edges:
        lf = e.link_faces
        if len(lf) == 2 and not seam[e.index]:
            parent[root(lf[0].index)] = root(lf[1].index)
    return np.unique([root(i) for i in range(len(bm.faces))], return_inverse=True)[1]


def _border_seams(bm, label):
    import numpy as np
    seam = np.zeros(len(bm.edges), bool)
    for e in bm.edges:
        lf = e.link_faces
        seam[e.index] = len(lf) != 2 or label[lf[0].index] != label[lf[1].index]
    return seam


def _orient_by_length(obj):
    """Each island's 3D long axis (PCA of its face centres, tip away from the surface's centre) to +V."""
    import numpy as np
    from uv_garment_pattern import face_centres, island_rotate_vertical, uv_islands
    _, centres = face_centres(obj)
    island = uv_islands(obj)
    whole = centres.mean(0)
    axes, part_of_panel = [], {}
    for k in range(int(island.max()) + 1):
        P = centres[island == k]
        c = P.mean(0)
        axis = np.linalg.svd(P - c, full_matrices=False)[2][0] if len(P) > 2 else np.array([0, 0, 1.0])
        if axis @ (c - whole) < 0:
            axis = -axis
        axes.append(axis / max(np.linalg.norm(axis), 1e-12))
        part_of_panel[k] = k
    island_rotate_vertical(obj, island, axes, part_of_panel, ups=[None] * len(axes))


def strips_unwrap(obj, settings, report_path):
    """Hair as lengthwise strips: seams from strips_seams, ANGLE_BASED then SLIM (no flips) on the real low, each
    island's length to +V; UV_panel keeps the cluster. Writes the report like the other tools."""
    import bmesh
    import bpy
    import numpy as np
    from uv_construction_panels import disk_cuts, measure, panel_p90
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.normal_update()
    # defaults probed on the stylized knight hair (1.2 mm voxel low, 11k hair faces): 30 deg without smoothing gave 82
    # clusters of 20+ faces; 45 deg or any smoothing fused the spikes into a handful of clusters
    seam, panel, log = strips_seams(bm, obj.matrix_world, settings.get('sharp-deg', 30.0),
                                    settings.get('smooth-iterations', 0), settings.get('min-faces', 20))
    cuts = disk_cuts(bm, panel)                           # a cluster with a handle still needs its disc cut
    for e in bm.edges:
        e.seam = bool(seam[e.index] or e.index in cuts)
    bm.to_mesh(me)
    bm.free()
    if not me.uv_layers:
        me.uv_layers.new(name='UVMap')
    _select_only(obj)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.unwrap(method='ANGLE_BASED', margin=0.001)
    bpy.ops.uv.unwrap(method='MINIMUM_STRETCH', margin=0.001, no_flip=True, iterations=int(settings.get('slim-iterations', 60)))
    bpy.ops.uv.average_islands_scale()
    bpy.ops.object.mode_set(mode='OBJECT')
    _orient_by_length(obj)
    attr = me.attributes.get('UV_panel') or me.attributes.new('UV_panel', 'INT', 'FACE')
    attr.data.foreach_set('value', np.asarray(panel, np.int32))
    m = measure(obj, panel)
    report = {'object': obj.name, 'panels': int(panel.max() + 1), 'disk_cut_edges': len(cuts), **log,
              'flipped_triangles': int(m['flipped'].sum()),
              'panel_p90': {int(p): round(panel_p90(m, p), 4) for p in range(int(panel.max()) + 1)},
              'method': 'lengthwise strips: sharp edges on a smoothed copy + one occluded lengthwise cut per cluster; '
                        'ANGLE_BASED + SLIM no_flip; islands oriented by their length'}
    Path(report_path).write_text(json.dumps(report, indent=1), encoding='utf-8')
    print('STRIPS', json.dumps({k: v for k, v in report.items() if k != 'panel_p90'}), flush=True)
    return report


def _upright(obj, pattern):
    """After the weld re-unwrapped merged islands: each island's part axis (or uv_up) back to +V, as the pattern tool
    left it (uv_garment_pattern.island_rotate_vertical, with the part of each panel by majority of its faces)."""
    import numpy as np
    from uv_garment_pattern import face_centres, island_rotate_vertical, nearest_part
    parts = pattern['parts']
    _, centres = face_centres(obj)
    part = nearest_part(centres, parts)
    panel = np.zeros(len(obj.data.polygons), np.int32)
    obj.data.attributes['UV_panel'].data.foreach_get('value', panel)
    part_of_panel = {int(p): int(np.bincount(part[panel == p]).argmax()) for p in np.unique(panel)}
    axes = [np.array(p['segment'][-1], float) - np.array(p['segment'][0], float) for p in parts]
    axes = [ax / np.linalg.norm(ax) for ax in axes]
    ups = [np.array(p['uv_up'], float) / np.linalg.norm(p['uv_up']) if 'uv_up' in p else None for p in parts]
    island_rotate_vertical(obj, panel, axes, part_of_panel, ups)


def unwrap_materials(low, material, legend, config, work, resolution, margin_px, panel_defaults=None, weld=None):
    """Per material on a copy of its faces: the proven method, then the micro-island weld; UVs copied back into the
    low's active layer, panels into the FACE attribute UV_panel. Returns {material: record}."""
    import bpy
    import numpy as np
    sys.path.insert(0, str(UV))
    fold = runpy.run_path(str(UV / 'uv_fold_repair_pack.py'), run_name='lib')
    me = low.data
    nf = len(me.polygons)
    present = {legend[k] for k in np.unique(material)}
    runs = plan(config, present, panel_defaults, weld)
    polys = [tuple(p.vertices) for p in me.polygons]
    co_local = [tuple(v.co) for v in me.vertices]
    loop_start = np.array([p.loop_start for p in me.polygons])
    if not me.uv_layers:
        me.uv_layers.new(name='UVMap')
    low_uv = np.zeros((len(me.loops), 2))
    panel_id = np.zeros(nf, np.int32)
    parts = {}
    for name, method, settings, weld_settings in runs:
        faces = np.flatnonzero(material == legend.index(name))
        wm = bpy.data.meshes.new(f'UV_{name}')
        wo = bpy.data.objects.new(wm.name, wm)
        bpy.context.scene.collection.objects.link(wo)
        wm.from_pydata(co_local, [], [polys[f] for f in faces])
        wo.matrix_world = low.matrix_world.copy()
        wm.uv_layers.new(name='UVMap')
        _select_only(wo)
        if method == 'strips':
            report = strips_unwrap(wo, settings, work / f'strips-{name}-report.json')
            repair = fold['repair'](wo, 10)
        else:
            if method == 'pattern':
                (work / f'pattern-{name}.json').write_text(json.dumps(settings, indent=1), encoding='utf-8')
            sys.argv = script_argv(method, settings, wo.name, work, name, resolution, margin_px)
            runpy.run_path(sys.argv[0], run_name='__main__')
            _select_only(wo)
            repair = fold['repair'](wo, 10) if method == 'panels' else None   # the pattern tool repairs folds itself
            report = json.loads(Path(sys.argv[sys.argv.index('--report') + 1]).read_text(encoding='utf-8'))
        _select_only(wo)
        bpy.context.view_layer.update()
        sys.argv = script_argv('weld', weld_settings, wo.name, work, name, resolution, margin_px)
        runpy.run_path(sys.argv[0], run_name='__main__')
        welded = json.loads(Path(sys.argv[sys.argv.index('--report') + 1]).read_text(encoding='utf-8'))
        _select_only(wo)
        if method == 'pattern' and welded['merges']:
            _upright(wo, settings)
        elif method == 'strips':
            _orient_by_length(wo)                          # the repair and the weld re-unwrap or re-pack islands
        parts[name] = {'faces': int(len(faces)), 'method': method, 'panels': report['panels'],
                       'script': {'pattern': 'uv_garment_pattern.py', 'panels': 'uv_construction_panels.py',
                                  'strips': 'uv_by_construction.py strips_unwrap'}[method],
                       'fold_repair_per_iteration': repair or report.get('fold_repair'),
                       'weld': {**welded, 'max_tris': int(weld_settings['max-tris']), 'max_p90': weld_settings['max-p90']}}
        wuv = np.empty(len(wm.loops) * 2)
        wm.uv_layers.active.data.foreach_get('uv', wuv)
        wuv = wuv.reshape(-1, 2)
        w_start = np.array([p.loop_start for p in wm.polygons])
        for i in range(max(len(p) for p in polys)):       # same corner order as the low, face by face
            has = np.array([len(polys[f]) > i for f in faces])
            low_uv[loop_start[faces[has]] + i] = wuv[w_start[has] + i]
        wp = np.zeros(len(wm.polygons), np.int32)
        wm.attributes['UV_panel'].data.foreach_get('value', wp)
        panel_id[faces] = wp + panel_id.max() + 1
        bpy.data.objects.remove(wo)
        bpy.data.meshes.remove(wm)
    me.uv_layers.active.data.foreach_set('uv', low_uv.ravel())
    attr = me.attributes.get('UV_panel') or me.attributes.new('UV_panel', 'INT', 'FACE')
    attr.data.foreach_set('value', panel_id)
    _select_only(low)
    return parts


def finish(low, resolution, target_px_cm, margin):
    """Whole low: one texel density (normalize_uv_islands.py), then the pack without rotation (margin: tile fraction)."""
    sys.path.insert(0, str(UV))
    from normalize_uv_islands import normalize_object
    fold = runpy.run_path(str(UV / 'uv_fold_repair_pack.py'), run_name='lib')
    _select_only(low)
    normalize_object(low, resolution, target_px_cm)
    fold['pack'](margin, rotate=False)
    return {'pack_rotation': 'none', 'pack_margin_fraction': margin, 'target_px_cm': target_px_cm}


def island_stats(island, material, legend, counts):
    """Islands per material, islands mixing materials, micro islands (1-3 triangles) per material and in total."""
    import numpy as np
    size = np.bincount(island)
    per = {}
    for k in np.unique(material):
        ids = np.unique(island[material == k])
        per[legend[k]] = {'islands': int(len(ids)), 'micro_islands_1_3_tris': int((size[ids] <= 3).sum()),
                          'one_triangle_islands': int((size[ids] == 1).sum())}
    mixing = int(sum(len(np.unique(material[island == k])) > 1 for k in np.unique(island)))
    return {'per_material': per, 'islands_mixing_materials': mixing, 'uv_islands': int(len(size)),
            'micro_islands_1_3_tris': int((size <= 3).sum()), 'one_triangle_islands': int((size == 1).sum()),
            'triangles': int(counts)}


def run(a):
    import bpy
    import numpy as np
    lib = runpy.run_path(str(UV / 'uv_region_unwrap.py'), run_name='lib')
    cfg = json.loads(Path(a.config).read_text(encoding='utf-8'))
    out = Path(a.output).resolve()
    work = out / 'work'
    work.mkdir(parents=True, exist_ok=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.file_preview_type = 'NONE'
    low = bpy.data.objects[a.object]
    me = low.data
    material = np.zeros(len(me.polygons), np.int32)
    me.attributes[cfg.get('attribute', 'id_layer')].data.foreach_get('value', material)
    legend = cfg['legend']
    parts = unwrap_materials(low, material, legend, cfg, work, a.resolution, a.margin_px,
                             weld={'max-tris': a.weld_max_tris, 'max-p90': a.weld_max_p90})
    packing = finish(low, a.resolution, a.target_px_cm, a.margin_px / a.resolution)
    island = lib['islands'](me)
    stats = island_stats(island, material, legend, sum(len(p.vertices) - 2 for p in me.polygons))
    for name in parts:
        parts[name].update(stats['per_material'][name])
    for ob in list(bpy.data.objects):
        if ob is not low:
            bpy.data.objects.remove(ob)
    bpy.ops.wm.save_as_mainfile(filepath=str(out / 'low.blend'), compress=True)
    sys.argv = [str(UV / 'validate_uv_mesh.py'), '--', low.name, str(a.resolution)]
    runpy.run_path(sys.argv[0], run_name='__main__')    # writes uv_validation into out/report.json
    validation = json.loads((out / 'report.json').read_text(encoding='utf-8'))['uv_validation']
    rgb = np.array(cfg.get('rgb', [[200, 200, 200]] * len(legend)), np.uint8)
    layout(me, material, island, rgb, out / 'layout-material.png', lib['save_png'])
    if a.review:
        checker(low, out)
    summary = {'object': low.name, 'triangles': stats['triangles'], 'parts': parts,
               'uv_islands': stats['uv_islands'], 'islands_mixing_materials': stats['islands_mixing_materials'],
               'micro_islands_1_3_tris': stats['micro_islands_1_3_tris'],
               'one_triangle_islands': stats['one_triangle_islands'],
               'resolution': a.resolution, 'pack_margin_px': a.margin_px, **packing,
               'chain': 'per material: pattern (uv_garment_pattern.py) or panels (uv_construction_panels.py + '
                        'uv_fold_repair_pack.py repair), then uv_weld_micro.py; whole low: normalize_uv_islands.py + '
                        'uv_fold_repair_pack.py pack without rotation + validate_uv_mesh.py',
               'uv_validation': {k: validation[k] for k in (
                   'uv_islands', 'exact_overlap_pairs', 'uv_flipped_triangles', 'uv_zero_area_triangles',
                   'uv_outside_unit_square_triangles', 'anisotropy_area_weighted_p50_p90_p95_p99',
                   'surface_fraction_anisotropy_over_2', 'texel_density_area_weighted_p10_p50_p90', 'uv_occupancy',
                   'island_gap_min_px', 'tile_border_min_px', 'numerical_gate_pass')}}
    (out / 'uv-by-construction.json').write_text(json.dumps(summary, indent=1), encoding='utf-8')
    print('UV_BY_CONSTRUCTION', json.dumps(summary), flush=True)


def layout(me, material, island, rgb, path, save_png, size=2048):
    """UV layout: each triangle in its material colour, island borders white (style of region_low_uv_stage.py)."""
    import numpy as np
    me.calc_loop_triangles()
    uv = np.empty(len(me.loops) * 2)
    me.uv_layers.active.data.foreach_get('uv', uv)
    uv = uv.reshape(-1, 2) * size
    img = np.full((size, size, 3), 24, np.uint8)
    owner = np.full((size, size), -1, np.int64)
    for t in me.loop_triangles:
        pts = uv[list(t.loops)]
        x0, y0 = np.maximum(np.floor(pts.min(0)).astype(int), 0)
        x1, y1 = np.minimum(np.ceil(pts.max(0)).astype(int), size - 1)
        if x1 < x0 or y1 < y0:
            continue
        xs, ys = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
        px, py = xs.ravel() + 0.5, ys.ravel() + 0.5
        (ax, ay), (bx, by), (cx, cy) = pts
        d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(d) < 1e-12:
            continue
        w0 = ((by - cy) * (px - cx) + (cx - bx) * (py - cy)) / d
        w1 = ((cy - ay) * (px - cx) + (ax - cx) * (py - cy)) / d
        inside = (w0 >= -1e-3) & (w1 >= -1e-3) & (1 - w0 - w1 >= -1e-3)
        rows, cols = size - 1 - ys.ravel()[inside], xs.ravel()[inside]
        img[rows, cols] = rgb[material[t.polygon_index]]
        owner[rows, cols] = island[t.polygon_index]
    edge = np.zeros((size, size), bool)
    for axis in (0, 1):
        diff = np.diff(owner, axis=axis) != 0
        edge |= np.pad(diff, ((0, 1), (0, 0)) if axis == 0 else ((0, 0), (0, 1)))
    img[edge & (owner >= 0)] = 255
    save_png(path, img)


def checker(low, out, views=(('front', (0, -1, 0)), ('back', (0, 1, 0)))):
    """Workbench render of the low with a colour-grid checker on the UV (diagnostic pass); the low's materials are
    replaced, so call it last or on a copy."""
    import bpy
    import numpy as np
    from mathutils import Vector
    image = bpy.data.images.new('Checker', 1024, 1024)
    image.generated_type = 'COLOR_GRID'
    mat = bpy.data.materials.new('Checker')
    mat.use_nodes = True
    tex = mat.node_tree.nodes.new('ShaderNodeTexImage')
    tex.image = image
    mat.node_tree.nodes.active = tex
    low.data.materials.clear()
    low.data.materials.append(mat)
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_WORKBENCH'
    scene.display.shading.light = 'STUDIO'
    scene.display.shading.color_type = 'TEXTURE'
    scene.display.shading.show_cavity = True
    scene.view_settings.view_transform = 'Standard'
    scene.render.resolution_x = scene.render.resolution_y = 1400
    cam = bpy.data.objects.new('CheckerCam', bpy.data.cameras.new('CheckerCam'))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.type = 'ORTHO'
    co = np.array([low.matrix_world @ v.co for v in low.data.vertices])
    lo, hi = co.min(0), co.max(0)
    centre, extent = (lo + hi) / 2, float((hi - lo).max())
    cam.data.ortho_scale = extent * 1.05
    cam.data.clip_end = extent * 20
    for view, direction in views:
        d = Vector(direction)
        cam.location = Vector(centre) + d * extent * 5
        cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
        scene.render.filepath = str(out / f'checker-{view}.png')
        bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam)


if __name__ == '__main__':
    run(arguments(sys.argv[sys.argv.index('--') + 1:]))
