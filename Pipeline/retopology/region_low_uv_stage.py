"""Low/UV of the factory route (every recipe): one smooth low of the whole character, UV islands from
the high's region ID, one texture set. Runner auto stage tool; no ledger writes.

  python Pipeline/retopology/region_low_uv_stage.py --out {out} --creature C --piece P --spec SPEC.json
         --labels labels.npy --regions regions.npy --name NAME --material SET --target-tris 40000 --voxel 0.003

Inputs come from the regions stage (Pipeline/generation/part_id_labels_blender.py --regions-deg): SPEC.json names the
high, its object, the legend and the material names; labels.npy is the material per high face and regions.npy the
geometric region per high face (-1 on groove faces). Every input must be a registered ref or accepted artifact
(Pipeline/retopology/part_low_uv_stage.py authorize).

Why not part_low_uv_stage.py: its single-set route is fixed to a plain decimation with xatlas charts, which is
banned on every piece (AGENTS.override.md section 3).

1. Low: Pipeline/retopology/retopo_voxel_low.py on the high (voxel remesh, corrective smooth, collapse to the target,
   shrinkwrap), then triangulated; loose parts under --crumb-area (closed two-triangle shells the collapse leaves; the
   high is one part) are removed.
2. ID: each low face takes the majority material of the high faces nearest to its centre and corners; a material patch
   under --speck-area (vote noise) takes the material it shares the longest border with; each face takes the region
   of a high face with its material; faces of a groove (-1) take a neighbour's region of the same material.
3. UV by construction (Pipeline/uv/uv_by_construction.py): the creature's
   <creature>/Concept/Parts/uv-parts-v<N>.json (highest N, or --uv-parts) gives each material of the legend its
   proven method, one material at a time on a copy holding only its faces, so no island mixes materials: "pattern"
   (garments, head skin, eyes: Pipeline/uv/uv_garment_pattern.py sewing panels on body-axis segments) or "panels"
   (rigid pieces with relief, sculpted hair: Pipeline/uv/uv_construction_panels.py with --min-island-faces /
   --min-island-area cm2 / --max-p90 as defaults under the config's per-material "panels", then
   Pipeline/uv/uv_fold_repair_pack.py repair); then Pipeline/uv/uv_weld_micro.py welds the islands of
   --weld-max-tris triangles or fewer into a neighbour when the merge unwraps without folds under --weld-max-p90.
   On the whole low: Pipeline/uv/normalize_uv_islands.py (one texel density) and uv_fold_repair_pack.py pack
   WITHOUT rotation (CONCAVE, ADD margin --margin: 40 px between islands and 20 px to the border at 4096). One
   material named the texture set; FACE id_layer, CORNER ID (legend colours), FACE UV_region (the UV island) and
   FACE UV_panel kept for the paint masks.
4. Evidence: Pipeline/uv/validate_uv_mesh.py on the saved low; high/low distances; construction counts of the high
   and of the low (Pipeline/qa/construction_counts_blender.py), a slice with fewer sections on the low fails;
   low/id-map.png (the ID in UV), review/layout-id.png (ID with island outlines), review/id-lit-<view>.png (lit ID
   on the low) and review/regions-<view>.png (one flat colour per island).
Writes low/low.blend (object <Name>_Low) and low/report.json. A technical pass never accepts shape.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
import math
from pathlib import Path
import re
import runpy
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from Pipeline.retopology import part_low_uv_stage as base  # noqa: E402

require, sha256, read, write, repo = base.require, base.sha256, base.read, base.write, base.repo
VOXEL = 'Pipeline/retopology/retopo_voxel_low.py'
TOOLS = (VOXEL, 'Pipeline/retopology/region_low_uv_stage.py', 'Pipeline/retopology/part_low_uv_stage.py',
         'Pipeline/uv/uv_region_unwrap.py', 'Pipeline/uv/uv_by_construction.py', 'Pipeline/uv/uv_garment_pattern.py',
         'Pipeline/uv/uv_construction_panels.py', 'Pipeline/uv/uv_fold_repair_pack.py', 'Pipeline/uv/uv_weld_micro.py',
         'Pipeline/uv/normalize_uv_islands.py', 'Pipeline/uv/validate_uv_mesh.py',
         'Pipeline/qa/construction_counts_blender.py')
UV_PARTS = re.compile(r'uv-parts-v(\d+)\.json')
WELD_DEFAULTS = {'weld_max_tris': 3, 'weld_max_p90': 1.35}
VIEWS = {'front': (0, -1, 0), 'back': (0, 1, 0), 'three_quarter': (1, -1, 0)}
# island and unwrap knobs (areas in cm2 of world surface); the CLI exposes each one
UV_DEFAULTS = {'min_island_area': 40.0, 'speck_area': 1.0, 'speck_fraction': 0.01, 'crumb_area': 0.25, 'max_p90': 1.6,
               'slim_iterations': 60, 'material_smooth': 4}
SAFE = re.compile(r'[A-Za-z][A-Za-z0-9_-]*')


def low_name(name):
    clean = ''.join(c for c in name if c.isalnum())
    require(bool(clean) and clean[0].isalpha(), 'name needs a letter first')
    return f'{clean}_Low'


def input_snapshot(spec, labels, regions):
    """The labels-spec inputs of part_low_uv_stage plus the region map, each pinned by its hash."""
    snapshot = base.input_snapshot(spec, labels)
    path = repo(regions)
    require(path.is_relative_to(ROOT) and path.is_file() and path.stat().st_size > 0 and path.suffix.lower() == '.npy',
            'regions: nonempty project NPY required')
    require(str(path) not in {v['path'] for v in snapshot.values()}, 'source files must be distinct')
    snapshot['regions'] = {'path': str(path), 'sha256': sha256(path)}
    return snapshot


def uv_parts_path(creature, explicit=None):
    """The UV-by-construction config: --uv-parts, else <creature>/Concept/Parts/uv-parts-v<N>.json with the highest N."""
    if explicit:
        path = repo(explicit)
        require(path.is_file(), f'uv-parts config absent: {path}')
        return path
    require(bool(creature), 'uv-parts config needs --creature or --uv-parts')
    folder = repo(creature) / 'Concept' / 'Parts'
    found = sorted(((int(m.group(1)), p) for p in folder.glob('uv-parts-v*.json') if (m := UV_PARTS.fullmatch(p.name))),
                   key=lambda item: item[0]) if folder.is_dir() else []
    require(bool(found), f'uv-parts config absent: {folder / "uv-parts-v<N>.json"} (UV methods per material)')
    return found[-1][1]


def uv_parts_snapshot(path):
    path = repo(path)
    require(path.is_relative_to(ROOT) and path.is_file() and path.suffix.lower() == '.json', 'uv-parts: project JSON required')
    return {'path': str(path), 'sha256': sha256(path)}


def voxel_command(a, inputs, work):
    require(type(a.target_tris) is int and a.target_tris > 0, 'target-tris must be positive')
    require(math.isfinite(a.voxel) and 0 < a.voxel <= 0.05, 'voxel must be in (0, 0.05] m')
    obj = read(inputs['spec']['path']).get('object', 'Mesh_0')
    return [str(base.BLENDER), '-b', '--factory-startup', inputs['high']['path'], '--python-exit-code', '2',
            '--python', str(ROOT / VOXEL), '--', '--high', obj, '--low', low_name(a.name), '--voxel', str(a.voxel),
            '--target-tris', str(a.target_tris), '--output', str(work / 'voxel-low.blend')]


def uv_config(a, inputs, out):
    require(SAFE.fullmatch(a.material) is not None, 'one safe texture-set name required (one set per piece)')
    require(type(a.min_island_faces) is int and a.min_island_faces >= 1, 'min-island-faces must be positive')
    knobs = {k: getattr(a, k, v) for k, v in UV_DEFAULTS.items()}
    require(all(math.isfinite(knobs[k]) and knobs[k] >= 0 for k in ('min_island_area', 'speck_area', 'crumb_area', 'speck_fraction'))
            and knobs['speck_fraction'] < 1
            and knobs['max_p90'] > 1
            and type(knobs['slim_iterations']) is int and knobs['slim_iterations'] > 0
            and type(knobs['material_smooth']) is int and knobs['material_smooth'] >= 0, 'bad island/unwrap knobs')
    weld = {k: getattr(a, k, v) for k, v in WELD_DEFAULTS.items()}
    require(type(weld['weld_max_tris']) is int and weld['weld_max_tris'] >= 0 and math.isfinite(weld['weld_max_p90'])
            and weld['weld_max_p90'] >= 1, 'bad weld knobs')
    spec = read(inputs['spec']['path'])
    legend = read(inputs['legend']['path'])
    names = [spec.get('materials', {}).get(l['colour'], l['colour'].title()) for l in legend['layers']]
    require(len(set(names)) == len(names), 'legend material names must be unique')
    require('uv_parts' in inputs, 'uv-parts config missing from the inputs')
    parts = read(inputs['uv_parts']['path'])
    require(isinstance(parts.get('materials'), dict), 'uv-parts: "materials" {name: {method, ...}} required')
    require(set(names) <= set(parts['materials']), f'uv-parts: no method for {sorted(set(names) - set(parts["materials"]))}')
    require(parts.get('legend', names) == names, 'uv-parts: legend differs from the spec legend')
    sys.path.insert(0, str(ROOT / 'Pipeline' / 'uv'))
    from uv_by_construction import plan
    plan({'legend': names, 'materials': parts['materials']}, set(names))     # every entry checked before Blender
    return {'voxel_blend': str(out / 'work' / 'voxel-low.blend'), 'high_object': spec.get('object', 'Mesh_0'),
            'low_object': low_name(a.name), 'labels': inputs['labels']['path'], 'regions': inputs['regions']['path'],
            'names': names, 'rgb': [l['rgb'] for l in legend['layers']], 'material': a.material,
            'min_island_faces': a.min_island_faces, 'margin': a.margin, 'low': str(out / 'low'),
            'review': str(out / 'review'), 'uv_parts': inputs['uv_parts']['path'], **weld, **knobs}


def uv_command(config_path):
    return [str(base.BLENDER), '-b', '--factory-startup', '--python-exit-code', '2', '--python',
            str(Path(__file__).resolve()), '--', '--blender-uv', str(config_path)]


# ---- pure parts (tested without Blender) -------------------------------------------------------------------------
class _Union:
    def __init__(self, n):
        self.parent = list(range(n))

    def find(self, x):
        parent = self.parent
        root = x
        while parent[root] != root:
            root = parent[root]
        while parent[x] != root:
            parent[x], x = root, parent[x]
        return root

    def union(self, x, y):
        rx, ry = self.find(x), self.find(y)
        if rx == ry:
            return False
        self.parent[max(rx, ry)] = min(rx, ry)
        return True

    def labels(self):
        import numpy as np
        return np.unique([self.find(i) for i in range(len(self.parent))], return_inverse=True)[1]


def components(n_faces, pairs, joined=None):
    """Component id per face (0..K-1): faces joined across the edge pairs (only the pairs where `joined` is True)."""
    import numpy as np
    pairs = np.asarray(pairs, np.int64).reshape(-1, 2)
    if joined is not None:
        pairs = pairs[np.asarray(joined, bool)]
    u = _Union(n_faces)
    for a, b in pairs.tolist():
        u.union(a, b)
    return u.labels()


def _longest_border(src, dst, border):
    """Per source id, the destination with the longest summed border: (sources, destinations)."""
    import numpy as np
    keys, inverse = np.unique(np.stack([src, dst], 1), axis=0, return_inverse=True)
    length = np.bincount(inverse.ravel(), weights=border, minlength=len(keys))
    order = np.lexsort((-length, keys[:, 0]))
    first = np.ones(len(order), bool)
    first[1:] = keys[order[1:], 0] != keys[order[:-1], 0]
    return keys[order[first], 0], keys[order[first], 1]


def smooth_borders(n_faces, pairs, island, material, rounds=6):
    """Majority filter on the island borders inside one material: a face with two or more edge neighbours of one
    other island of its material moves there (the region map projected from a dense high leaves zigzag borders one
    face deep; every zigzag costs UV padding). Material borders never move. Returns the new island ids."""
    import numpy as np
    pairs = np.asarray(pairs, np.int64).reshape(-1, 2)
    island, material = np.array(island, np.int64), np.asarray(material)
    a, b = pairs[:, 0], pairs[:, 1]
    same = material[a] == material[b]
    src, dst = np.concatenate([a[same], b[same]]), np.concatenate([b[same], a[same]])
    for _ in range(rounds):
        other = island[dst] != island[src]
        if not other.any():
            break
        keys, votes = np.unique(np.stack([src[other], island[dst[other]]], 1), axis=0, return_counts=True)
        win = keys[votes >= 2]
        if not len(win):
            break
        nxt = island.copy()
        nxt[win[:, 0]] = win[:, 1]
        if (nxt == island).all():
            break
        island = nxt
    return island


def relabel_specks(n_faces, pairs, material, area, min_area, border=None, rounds=20, min_fraction=0.0):
    """Material ID noise on the low: an edge-connected patch of one material under min_area, or under min_fraction of
    that material's whole area, takes the material it shares the longest border with (the nearest-face vote leaves
    patches of another material on a plate's rim; they could only become scrap islands). Returns (material,
    relabelled face count)."""
    import numpy as np
    pairs = np.asarray(pairs, np.int64).reshape(-1, 2)
    material, area = np.array(material, np.int64), np.asarray(area, np.float64)
    border = np.ones(len(pairs)) if border is None else np.asarray(border, np.float64)
    a, b = pairs[:, 0], pairs[:, 1]
    original = material.copy()
    for _ in range(rounds):
        patch = components(n_faces, pairs, material[a] == material[b])
        size = np.bincount(patch, weights=area)
        pa, pb = patch[a], patch[b]
        keep = pa != pb
        src, dst = np.concatenate([pa[keep], pb[keep]]), np.concatenate([pb[keep], pa[keep]])
        w = np.concatenate([border[keep], border[keep]])
        first = np.zeros(len(size), np.int64)
        first[patch] = np.arange(n_faces)
        total = np.bincount(material, weights=area)[material[first]]   # the whole area of each patch's material
        small = size[src] < np.maximum(min_area, min_fraction * total[src])
        if not small.any():
            break
        smallest = np.argsort(size)
        rank = np.empty_like(smallest)
        rank[smallest] = np.arange(len(smallest))
        moved = np.zeros(len(size), bool)
        for k, j in sorted(zip(*_longest_border(src[small], dst[small], w[small])), key=lambda kj: rank[kj[0]]):
            if moved[j]:                                   # the neighbour moved this round: decide next round
                continue
            material[patch == k] = material[first[j]]
            moved[k] = True
        if not moved.any():
            break
    return material, int((material != original).sum())


def crumbs(n_faces, pairs, area, min_area):
    """Faces of the loose parts of the low under min_area: the collapse decimation leaves closed two-triangle shells
    of a few mm2 that unwrap into one degenerate, self-overlapping island (the high is one connected part)."""
    import numpy as np
    part = components(n_faces, pairs)
    return np.bincount(part, weights=np.asarray(area, np.float64))[part] < min_area


def count_drops(high, low):
    """Slices (height fractions) where the low has fewer separate sections than the high."""
    by_fraction = {s['fraction']: s['sections'] for s in low['slices']}
    return [s['fraction'] for s in high['slices'] if by_fraction.get(s['fraction'], 0) < s['sections']]


# ---- inside Blender ----------------------------------------------------------------------------------------------
def blender_uv(config_path):
    import bmesh
    import bpy
    import numpy as np
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    sys.path.insert(0, str(ROOT / 'Pipeline/qa'))
    from construction_counts_blender import construction_counts
    lib = runpy.run_path(str(ROOT / 'Pipeline/uv/uv_region_unwrap.py'), run_name='lib')
    c = read(config_path)
    low_dir, review = Path(c['low']), Path(c['review'])
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.open_mainfile(filepath=c['voxel_blend'], load_ui=False)
    high, low = bpy.data.objects[c['high_object']], bpy.data.objects[c['low_object']]
    labels, regions = np.load(c['labels']).astype(np.int64), np.load(c['regions']).astype(np.int64)
    require(len(labels) == len(regions) == len(high.data.polygons), 'labels/regions do not match the high faces')
    require(labels.min() >= 0 and labels.max() < len(c['names']), 'labels outside the legend')
    me = low.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method='BEAUTY', ngon_method='BEAUTY')
    bm.to_mesh(me)
    bm.free()
    me.update()

    def world(ob):
        co = np.empty(len(ob.data.vertices) * 3)
        ob.data.vertices.foreach_get('co', co)
        m = np.array(ob.matrix_world)
        return co.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]

    def topology():
        """Faces, world vertices, per-face world area (cm2), edge -> faces, manifold pairs and their lengths."""
        polys = [tuple(p.vertices) for p in me.polygons]
        co = world(low)
        tri = co[np.array(polys)]
        area = np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1) * 0.5e4
        ef = {}
        for f, verts in enumerate(polys):
            for i in range(len(verts)):
                ef.setdefault(tuple(sorted((verts[i], verts[(i + 1) % len(verts)]))), []).append(f)
        two = [(k, fs) for k, fs in ef.items() if len(fs) == 2]
        pr = np.array([fs for _, fs in two], np.int64).reshape(-1, 2)
        length = np.array([np.linalg.norm(co[k[0]] - co[k[1]]) for k, _ in two])
        return polys, co, area, ef, pr, length

    low_polys, lv, face_area, edge_faces, pairs, pair_length = topology()
    touching = np.array([(fs[0], g) for fs in edge_faces.values() for g in fs[1:]], np.int64).reshape(-1, 2)
    drop = crumbs(len(low_polys), touching, face_area, c['crumb_area'])
    if drop.any():                                        # loose decimation shells: removed before anything else
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[bm.faces[i] for i in np.flatnonzero(drop)], context='FACES')
        bm.to_mesh(me)
        bm.free()
        me.update()
        low_polys, lv, face_area, edge_faces, pairs, pair_length = topology()
    hv = world(high)
    high_tree = BVHTree.FromPolygons(hv.tolist(), [tuple(p.vertices) for p in high.data.polygons])
    low_tree = BVHTree.FromPolygons(lv.tolist(), low_polys)
    nf = len(low_polys)
    material, region = np.zeros(nf, np.int64), np.full(nf, -1, np.int64)
    face_hits = []
    for f, verts in enumerate(low_polys):
        pts = lv[list(verts)]
        centre = pts.mean(0)
        hits = [high_tree.find_nearest(Vector(p))[2] for p in [centre, *(centre + (pts - centre) * 0.5)]]
        hits = [h for h in hits if h is not None]
        votes = np.bincount(labels[hits], minlength=len(c['names']))
        material[f] = labels[hits[0]] if votes[labels[hits[0]]] == votes.max() else votes.argmax()
        face_hits.append(hits)
    voted = material.copy()                               # material teeth (two of three neighbours in another
    material = smooth_borders(nf, pairs, material, np.zeros(nf), c['material_smooth'])   # material) take it; strips stay
    material, specks = relabel_specks(nf, pairs, material, face_area, c['speck_area'], pair_length,
                                      min_fraction=c['speck_fraction'])
    specks = int((material != voted).sum())
    for f, hits in enumerate(face_hits):                  # a relabelled speck face has no hit of its material: groove
        region[f] = next((regions[h] for h in hits if labels[h] == material[f]), -1)
    for _ in range(200):                                  # groove faces take a same-material neighbour's region
        open_ = region < 0
        if not open_.any():
            break
        a, b = pairs[:, 0], pairs[:, 1]
        for x, y in ((a, b), (b, a)):
            take = open_[x] & (region[y] >= 0) & (material[x] == material[y])
            region[x[take]] = region[y[take]]
    unassigned = int((region < 0).sum())
    region[region < 0] = region.max() + 1 + np.arange(unassigned)
    # UV by construction (Pipeline/uv/uv_by_construction.py): per material, on a copy that holds only its faces, the
    # proven method of its type from the uv-parts config (pattern: uv_garment_pattern.py; panels:
    # uv_construction_panels.py + uv_fold_repair_pack.py repair), then uv_weld_micro.py; on the whole low
    # normalize_uv_islands.py (one density) and uv_fold_repair_pack.py pack without rotation
    ubc = runpy.run_path(str(ROOT / 'Pipeline/uv/uv_by_construction.py'), run_name='lib')
    while me.uv_layers:
        me.uv_layers.remove(me.uv_layers[0])
    me.uv_layers.active = me.uv_layers.new(name='UVMap')
    work = Path(c['voxel_blend']).parent
    parts_config = read(c['uv_parts'])
    chain = ubc['unwrap_materials'](
        low, material, c['names'], {'legend': c['names'], 'materials': parts_config['materials'],
                                    'weld': parts_config.get('weld', {})},
        work, 4096, c['margin'] * 4096,
        panel_defaults={'min-panel-faces': c['min_island_faces'], 'min-panel-area-cm2': c['min_island_area'],
                        'max-panel-anisotropy': c['max_p90'], 'slim-iterations': c['slim_iterations']},
        weld={'max-tris': c['weld_max_tris'], 'max-p90': c['weld_max_p90']})
    packing = ubc['finish'](low, 4096, ubc['TARGET_PX_CM'], c['margin'])
    uv_islands = lib['islands'](me)
    island = uv_islands
    stats = ubc['island_stats'](island, material, c['names'], nf)
    mixing = stats['islands_mixing_materials']
    for name, record in chain.items():
        record.update(stats['per_material'][name])
    # ID attributes and the one texture set
    for name in ('id_layer', 'UV_region', 'ID'):
        if name in me.attributes:
            me.attributes.remove(me.attributes[name])
    me.attributes.new('id_layer', 'INT', 'FACE').data.foreach_set('value', material.astype(np.int32))
    me.attributes.new('UV_region', 'INT', 'FACE').data.foreach_set('value', island.astype(np.int32))
    rgb = np.array(c['rgb'], np.float64) / 255.0
    corners = np.repeat(material, [len(v) for v in low_polys])
    ident = me.color_attributes.new('ID', 'BYTE_COLOR', 'CORNER')
    ident.data.foreach_set('color', np.c_[rgb[corners], np.ones(len(corners))].ravel())
    me.materials.clear()
    mat = bpy.data.materials.get(c['material']) or bpy.data.materials.new(c['material'])
    me.materials.append(mat)
    me.polygons.foreach_set('material_index', np.zeros(nf, np.int32))
    for p in me.polygons:
        p.use_smooth = True
    me.update()
    # distances and construction counts, high against low
    sample = np.random.default_rng(0).choice(len(hv), min(40000, len(hv)), replace=False)
    d_hl = np.array([low_tree.find_nearest(Vector(hv[i]))[3] for i in sample]) * 1000
    d_lh = np.array([high_tree.find_nearest(Vector(p))[3] for p in lv]) * 1000
    counts = {'high': construction_counts([high]), 'low': construction_counts([low])}
    counts['slices_dropped'] = count_drops(counts['high'], counts['low'])
    counts['slices_with_fewer_sections'] = len(counts['slices_dropped'])
    # UV rasters: the ID map and the layout with island outlines
    size = 2048
    me.calc_loop_triangles()
    uv = np.empty(len(me.loops) * 2)
    me.uv_layers.active.data.foreach_get('uv', uv)
    uv = uv.reshape(-1, 2) * size
    id_img = np.zeros((size, size, 3), np.uint8)
    isl_img = np.full((size, size), -1, np.int64)
    colours = (rgb * 255).round().astype(np.uint8)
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
        id_img[rows, cols] = colours[material[t.polygon_index]]
        isl_img[rows, cols] = uv_islands[t.polygon_index]
    lib['save_png'](low_dir / 'id-map.png', id_img)
    edge = np.zeros((size, size), bool)
    for axis in (0, 1):
        diff = np.diff(isl_img, axis=axis) != 0
        edge |= np.pad(diff, ((0, 1), (0, 0)) if axis == 0 else ((0, 0), (0, 1)))
    layout = id_img.copy()
    layout[edge & (isl_img >= 0)] = 255
    lib['save_png'](review / 'layout-id.png', layout)
    # renders on the low: lit ID (studio light) and one flat colour per island
    scene = bpy.context.scene
    high.hide_render = True
    scene.render.engine = 'BLENDER_WORKBENCH'
    scene.display.shading.color_type = 'VERTEX'
    scene.view_settings.view_transform = 'Standard'
    scene.render.resolution_x = scene.render.resolution_y = 1024
    scene.world = scene.world or bpy.data.worlds.new('World')
    scene.world.color = (0.18, 0.18, 0.18)
    tint = np.random.default_rng(3).uniform(0.15, 1.0, (island.max() + 1, 3))[np.repeat(island, 3)]
    flat = me.color_attributes.new('REGION', 'BYTE_COLOR', 'CORNER')
    flat.data.foreach_set('color', np.c_[tint, np.ones(len(tint))].ravel())
    cam = bpy.data.objects.new('ReviewCam', bpy.data.cameras.new('ReviewCam'))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.type = 'ORTHO'
    lo, hi = lv.min(0), lv.max(0)
    centre, extent = (lo + hi) / 2, float((hi - lo).max())
    cam.data.ortho_scale = extent * 1.1
    cam.data.clip_end = extent * 20
    for view, direction in VIEWS.items():
        d = Vector(direction).normalized()
        cam.location = Vector(centre) + d * extent * 5
        cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
        for attr, light, path in (('ID', 'STUDIO', review / f'id-lit-{view}.png'),
                                  ('REGION', 'FLAT', review / f'regions-{view}.png')):
            me.color_attributes.active_color = me.color_attributes[attr]
            scene.display.shading.light = light
            scene.render.filepath = str(path)
            bpy.ops.render.render(write_still=True)
    me.color_attributes.remove(me.color_attributes['REGION'])
    me.color_attributes.active_color = me.color_attributes['ID']
    bpy.data.objects.remove(cam)
    bpy.data.objects.remove(high)
    for ob in list(bpy.data.objects):
        if ob is not low:
            bpy.data.objects.remove(ob)
    bpy.ops.wm.save_as_mainfile(filepath=str(low_dir / 'low.blend'), compress=True)
    write(low_dir / 'report.json', {
        'schema': 'region-low-uv-v1', 'object': low.name, 'triangles': nf, 'vertices': len(me.vertices),
        'texture_set_count': len(me.materials), 'texture_sets': [m.name for m in me.materials],
        'materials': {n: int((material == i).sum()) for i, n in enumerate(c['names'])},
        'region_uv': {'islands': int(island.max() + 1), 'uv_islands': int(uv_islands.max() + 1),
                      'islands_mixing_ids': mixing, 'per_material_chain': chain,
                      'micro_islands_1_3_tris': stats['micro_islands_1_3_tris'],
                      'one_triangle_islands': stats['one_triangle_islands'],
                      'uv_parts': c['uv_parts'], 'weld_max_tris': c['weld_max_tris'], 'weld_max_p90': c['weld_max_p90'],
                      'crumb_faces_removed': int(drop.sum()), 'material_faces_relabelled': specks,
                      'regions_without_high_region': unassigned, 'min_panel_faces': c['min_island_faces'],
                      'min_panel_area_cm2': c['min_island_area'], 'speck_area_cm2': c['speck_area'],
                      'speck_fraction_of_material': c['speck_fraction'],
                      'crumb_area_cm2': c['crumb_area'], 'max_panel_anisotropy': c['max_p90'],
                      'material_smooth_rounds': c['material_smooth'],
                      'pack_margin_add_fraction': c['margin'], 'pack_rotation': packing['pack_rotation'],
                      'unwrap': 'per material by the uv-parts config: pattern (uv_garment_pattern.py) or panels '
                                '(uv_construction_panels.py + uv_fold_repair_pack.py repair), then uv_weld_micro.py; '
                                'whole low: normalize_uv_islands.py + uv_fold_repair_pack.py pack (CONCAVE, no rotation)'},
        'distance_low_to_high': {'p95_mm': round(float(np.percentile(d_lh, 95)), 3), 'max_mm': round(float(d_lh.max()), 3)},
        'distance_high_to_low': {'p95_mm': round(float(np.percentile(d_hl, 95)), 3), 'max_mm': round(float(d_hl.max()), 3)},
        'construction_counts': counts})
    sys.argv = [str(ROOT / 'Pipeline/uv/validate_uv_mesh.py'), '--', low.name, '4096']
    runpy.run_path(sys.argv[0], run_name='__main__')    # adds uv_validation to low/report.json
    print('REGION_LOW_UV', json.dumps({'triangles': nf, 'islands': int(island.max() + 1), 'mixing': mixing}), flush=True)


# ---- stage --------------------------------------------------------------------------------------------------------
def run_phases(a, inputs, deadline, out):
    """Voxel low, then region UV and evidence; returns the launch receipts. Inputs are rechecked after each phase."""
    low, work, review = out / 'low', out / 'work', out / 'review'
    for folder in (low, work, review):
        folder.mkdir(parents=True, exist_ok=False)
    launches = [base.launch(voxel_command(a, inputs, work), work, 'voxel', deadline)]
    base.unchanged(inputs)
    write(work / 'uv-config.json', uv_config(a, inputs, out))
    launches.append(base.launch(uv_command(work / 'uv-config.json'), work, 'region-uv', deadline))
    base.unchanged(inputs)
    return launches


def execute(a):
    inputs = input_snapshot(a.spec, a.labels, a.regions)
    p, deadline, authorization = base.authorize(a, inputs)
    # the UV methods per material: a parameter file of the creature (pinned by its hash, rechecked after each phase),
    # not a registered asset, so it joins the inputs after the authorization
    inputs['uv_parts'] = uv_parts_snapshot(uv_parts_path(a.creature, getattr(a, 'uv_parts', None)))
    require(math.isfinite(a.timeout_min) and 0 < a.timeout_min <= 90, 'timeout must be in (0,90] minutes')
    deadline = min(deadline, datetime.now(timezone.utc) + timedelta(minutes=a.timeout_min))
    out = repo(a.out)
    tools = {name: {'path': str(ROOT / name), 'sha256': sha256(ROOT / name)} for name in TOOLS}
    launches = run_phases(a, inputs, deadline, out)
    base.unchanged(tools)
    if p:
        p.can(Path(a.piece).name, 'low_uv')
    report = read(out / 'low' / 'report.json')
    uv = report.get('uv_validation', {})
    require(uv.get('object') == report['object'], 'UV validation of another object')
    report.update(inputs=inputs, tools=tools, processes=launches, authorization=authorization,
                  low_blend_sha256=sha256(out / 'low' / 'low.blend'), artistic_status='pending',
                  status='pass' if (uv.get('numerical_gate_pass') is True and report['texture_set_count'] == 1
                                    and report['region_uv']['islands_mixing_ids'] == 0
                                    and report['construction_counts']['slices_with_fewer_sections'] == 0) else 'fail')
    write(out / 'low' / 'report.json', report)
    print('REGION_LOW_UV_' + report['status'].upper() + ' ' + json.dumps({'low': str(out / 'low' / 'low.blend')}),
          flush=True)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--spec', required=True)
    parser.add_argument('--labels', required=True)
    parser.add_argument('--regions', required=True)
    parser.add_argument('--out', required=True)
    parser.add_argument('--name', required=True)
    parser.add_argument('--material', required=True, help='the piece\'s one texture set')
    parser.add_argument('--target-tris', type=int, required=True)
    parser.add_argument('--voxel', type=float, default=0.003, help='voxel size in metres (finger gaps must stay open)')
    parser.add_argument('--min-island-faces', type=int, default=24)
    parser.add_argument('--min-island-area', type=float, default=UV_DEFAULTS['min_island_area'],
                        help='cm2: a construction panel under this merges into a compatible neighbour (--min-panel-area-cm2)')
    parser.add_argument('--speck-area', type=float, default=UV_DEFAULTS['speck_area'],
                        help='cm2: a material patch of the low under this takes its neighbour\'s material (vote noise)')
    parser.add_argument('--speck-fraction', type=float, default=UV_DEFAULTS['speck_fraction'],
                        help='a material patch under this fraction of its material\'s whole area takes its neighbour\'s material')
    parser.add_argument('--crumb-area', type=float, default=UV_DEFAULTS['crumb_area'],
                        help='cm2: loose parts of the low under this are removed (decimation shells)')
    parser.add_argument('--max-p90', type=float, default=UV_DEFAULTS['max_p90'],
                        help='a panel past this anisotropy p90 goes back to its components (--max-panel-anisotropy)')
    parser.add_argument('--material-smooth', type=int, default=UV_DEFAULTS['material_smooth'],
                        help='rounds of the material majority filter (a face with two of three neighbours of another '
                             'material takes it: vote teeth go, one-face strips stay)')
    parser.add_argument('--slim-iterations', type=int, default=UV_DEFAULTS['slim_iterations'])
    parser.add_argument('--margin', type=float, default=0.0058, help='ADD pack margin, fraction of the tile (23.8 px at 4096: 40 px between islands, 20 px to the border)')
    parser.add_argument('--uv-parts', help='UV methods per material (schema uv-parts-v1 of Pipeline/uv/uv_by_construction.py); '
                                           'default <creature>/Concept/Parts/uv-parts-v<N>.json, highest N')
    parser.add_argument('--weld-max-tris', type=int, default=WELD_DEFAULTS['weld_max_tris'],
                        help='islands of this many triangles or fewer are welded into a neighbour (uv_weld_micro.py)')
    parser.add_argument('--weld-max-p90', type=float, default=WELD_DEFAULTS['weld_max_p90'],
                        help='anisotropy p90 a welded island may reach')
    parser.add_argument('--creature')
    parser.add_argument('--piece')
    parser.add_argument('--pilot', action='store_true')
    parser.add_argument('--deadline-utc')
    parser.add_argument('--timeout-min', type=float, default=40)
    report = execute(parser.parse_args(argv))
    return 0 if report['status'] == 'pass' else 1


if __name__ == '__main__':
    if '--blender-uv' in sys.argv and '--' in sys.argv:
        blender_uv(Path(sys.argv[sys.argv.index('--blender-uv') + 1]).resolve())
    else:
        raise SystemExit(main())
