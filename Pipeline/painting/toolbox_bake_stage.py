"""Bake stage of the factory route (every recipe): the mesh maps of the one low baked from the accepted high
by UzToolbox (`UzAsset3D.exe op bake.maps`), not by the painting tool. Runner auto stage tool; no ledger writes.

  python Pipeline/painting/toolbox_bake_stage.py --out {out} --low LOW.blend --high HIGH.blend --high-object Mesh_0
         --labels labels.npy --legend legend.json --spec spec.json --name NAME --set SET [--resolution 4096 --cage 0.006 --ray 0.014 --ao-samples 64 --ao-distance 0.25
         --min-coverage 0.995 --open-sheets wing_skin]

Measured beside Blender on the same pair: normal p95 0.009-0.019 degrees apart, the same AO.

1. Blender headless: the low (the low_uv stage's low/low.blend: exactly one mesh, `<Name>_Low`, one material named the
   texture set; any other mesh in the file is refused, a co-located copy once darkened a Blender AO) as
   {out}/export/<Name>_Low.fbx for UzPainter (Pipeline/creature/low_fbx.py) and both meshes as glTF
   in world metres for the toolbox ({out}/work/low.glb, {out}/work/high.glb: Y up, normals, TEXCOORD_0). The high copy
   (never the source file) gets one material per region-ID material of the regions stage (labels.npy: the material of
   every high face; legend.json + spec.json: their names, as region_low_uv_stage.py names them), so the toolbox ID map is
   the high's region ID (AGENTS.override.md -> Paint from an ID: region-based on the high).
   --open-sheets (a legend colour): the region that is made of ONE-layer open sheets on the low (a wing skin) whose rim is
   tucked inside the bones and reaches past the sculpt's free edge. There the high has no surface, so on the derived high
   the skin goes on: the low's own faces of that rim, with the region's material, only where no high lies within the bake
   distance and only within SKIRT_REACH of the sheet's border. A hole of the high further inside stays a miss and fails.
2. Toolbox: `op bake.maps` with the adopted settings (--averaged-high-normals: Blender bakes the smooth high's normals;
   --miss for the evidence; --allow-failed so a failed coverage floor still leaves the maps and the Miss mask to
   diagnose, the gate fails it anyway): Normal (tangent, MikkTSpace, OpenGL), AO, WorldNormal (glTF Y-up axes),
   Position, Curvature, Thickness, ID (the high's material domain = its region material, through the toolbox's fixed hue
   palette, bake.cpp material_id_color) and Miss, 16-bit non-colour PNG per UDIM tile, into
   {out}/maps/toolbox with its report.json (contract uzasset.bake/1); the maps are then renamed
   {out}/maps/<Name>_<Set>_<udim>_<Map>.png.
3. Checks: every Normal/AO/WorldNormal/Position/Curvature/Thickness map varies (a Normal reads as tangent space), the
   toolbox's diagnostics pass, the lowest tile coverage and the miss fraction (misses / UV texels); the ID legend (material
   name -> glTF domain -> ID colour) and every material holding at least 0.1 % of the high's faces found in the ID map.
4. Review pairs (Pipeline/painting/bake_review_blender.py --part, headless): the high in clay and the low with the
   toolbox Normal and AO in the same clay, same camera, ref_match light, eight views, composed as
   {out}/review/bake-<view>.png with the relief of each half. Producer look; no panel.
Writes {out}/maps/bake-report.json. Exit 0 on pass, 1 on fail, 2 on bad input.
The UzPainter project is not made here: the paint stage creates it from export/<Name>_Low.fbx and imports these maps.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'Pipeline/painting'))
BLENDER = Path(os.environ.get('UZ_BLENDER') or 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe')
TOOLBOX = ROOT / 'Toolbox/out/Release/UzAsset3D.exe'
LOW_FBX = ROOT / 'Pipeline/creature/low_fbx.py'
REVIEW = ROOT / 'Pipeline/painting/bake_review_blender.py'
CHECKED = ('Normal', 'AO', 'WorldNormal', 'Position', 'Curvature', 'Thickness')   # must vary
PRESENT = ('ID', 'Miss')        # ID is checked against its legend; Miss is empty on a clean bake
ID_MIN_FACE_FRACTION = 0.001    # a region material this large on the high must show in the ID map
REVIEW_VIEWS = 8
SKIRT_REACH = 0.04             # metres from the border of an open sheet where the high may go on as the low's own rim


def sha256(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def clean_name(name):
    return ''.join(c for c in name if c.isalnum()) or 'Body'


def material_id_color(domain):
    """The toolbox ID colour of a glTF material domain (Toolbox/src/bake.cpp material_id_color)."""
    h = (domain * 947) % 1530
    f = h % 255
    g = 255 - f
    return [(255, f, 0), (g, 255, 0), (0, 255, f), (0, g, 255), (f, 0, 255), (255, 0, g)][min(h // 255, 5)]


def region_names(spec, legend):
    """Material name per legend layer, as region_low_uv_stage.py names them (spec materials, else the colour)."""
    names = [spec.get('materials', {}).get(l['colour'], l['colour'].title()) for l in legend['layers']]
    if len(set(names)) != len(names):
        raise ValueError('legend material names must be unique')
    return names


def region_rgb(legend):
    """The legend colour (0-255 RGB) per layer: the material colour of the region on the derived high, so UzPainter's
    Color Map from Mesh (Material Color) and the toolbox ID read the same regions. Two regions never share a colour."""
    rgb = []
    for layer in legend['layers']:
        value = layer.get('rgb')
        if not isinstance(value, list) or len(value) != 3 or not all(type(v) is int and 0 <= v <= 255 for v in value):
            raise ValueError(f'legend layer {layer.get("colour")!r} needs an rgb list of three 0-255 integers')
        rgb.append(value)
    if len({tuple(v) for v in rgb}) != len(rgb):
        raise ValueError('two legend layers share one rgb colour')
    return rgb


def glb_materials(path):
    """The materials array of a GLB, in glTF index order (= the toolbox material domain)."""
    import struct
    data = Path(path).read_bytes()
    length, kind = struct.unpack_from('<II', data, 12)
    if data[:4] != b'glTF' or kind != 0x4E4F534A:
        raise ValueError(f'{path} is not a GLB with a JSON chunk')
    return json.loads(data[20:20 + length]).get('materials', [])


def glb_material_names(path):
    return [m.get('name') for m in glb_materials(path)]


def id_legend(names, materials, faces, rgb=None):
    """name -> {domain, rgb (toolbox ID colour), material_rgb (legend colour on the high), glb_base_color (read back
    from the exported high GLB), material_colour_ok, high_faces} for every region material on the high."""
    legend = {}
    glb_names = [m.get('name') for m in materials]
    for i, name in enumerate(names):
        if faces[i]:
            domain = glb_names.index(name) if name in glb_names else None
            entry = {'domain': domain, 'rgb': list(material_id_color(domain)) if domain is not None else None,
                     'high_faces': int(faces[i])}
            if rgb is not None:
                factor = (materials[domain].get('pbrMetallicRoughness', {}).get('baseColorFactor')
                          if domain is not None else None)
                read_back = [round(v * 255) for v in factor[:3]] if factor else None
                entry.update(material_rgb=list(rgb[i]), glb_base_color=read_back,
                             material_colour_ok=read_back is not None
                             and all(abs(a - b) <= 1 for a, b in zip(read_back, rgb[i])))
            legend[name] = entry
    return legend


def id_check(id_paths, legend):
    """Which region materials (at least ID_MIN_FACE_FRACTION of the high's faces) are missing from the ID map."""
    import numpy as np
    from PIL import Image
    found = set()
    for path in id_paths:
        with Image.open(path) as image:
            rgb = np.asarray(image.convert('RGB')).reshape(-1, 3).astype(np.int64)
        found |= set(np.unique(rgb[:, 0] << 16 | rgb[:, 1] << 8 | rgb[:, 2]).tolist())
    total = sum(e['high_faces'] for e in legend.values()) or 1
    missing, small = [], []
    for name, e in legend.items():
        present = e['rgb'] is not None and (e['rgb'][0] << 16 | e['rgb'][1] << 8 | e['rgb'][2]) in found
        e['in_id_map'] = present
        if not present:
            (missing if e['high_faces'] / total >= ID_MIN_FACE_FRACTION else small).append(name)
    return {'legend': legend, 'missing_materials': missing, 'missing_count': len(missing),
            'small_materials_absent': small, 'min_face_fraction': ID_MIN_FACE_FRACTION}

def toolbox_command(low_glb, high_glb, out_dir, a):
    return [str(TOOLBOX), 'op', 'bake.maps', '--source', f'low={low_glb}', '--source', f'high={high_glb}',
            '--output-dir', str(out_dir), '--resolution', str(a.resolution), '--cage', str(a.cage), '--ray', str(a.ray),
            '--averaged-high-normals', '--ao-samples', str(a.ao_samples), '--ao-distance', str(a.ao_distance),
            '--min-coverage', str(a.min_coverage), '--miss', '--allow-failed']


def toolbox_summary(report):
    """The toolbox report's pass evidence: diagnostics, published maps, scale check, per-tile coverage, misses."""
    tiles = report.get('tiles') or []
    tiles = tiles if isinstance(tiles, list) else [tiles]
    summary = report.get('summary') or {}
    inside = summary.get('inside') or 0
    return {'bake_contract': report.get('bake_contract'), 'diagnostics_pass': report.get('diagnostics_pass') is True,
            'maps_published': summary.get('maps_published') is True,
            'scale_check_passed': (report.get('scale_check') or {}).get('passed') is True,
            'coverage': summary.get('coverage'),
            'coverage_min': min((t.get('coverage', 0.0) for t in tiles), default=0.0),
            'tiles': len(tiles), 'misses': summary.get('misses'),
            'miss_fraction': (summary.get('misses', 0) / inside) if inside else 1.0,
            'seconds': summary.get('seconds')}


def rename_maps(files, toolbox_dir, maps_dir, prefix):
    """bake_<udim>_<Map>.png -> <prefix>_<udim>_<Map>.png beside the toolbox folder; returns {Map: [entries]}."""
    renamed = {}
    for name in files:
        stem = Path(name).stem
        parts = stem.split('_')
        if len(parts) != 3 or parts[0] != 'bake' or not parts[1].isdigit():
            raise ValueError(f'unexpected toolbox map name {name}')
        target = maps_dir / f'{prefix}_{parts[1]}_{parts[2]}.png'
        shutil.move(str(toolbox_dir / name), str(target))
        renamed.setdefault(parts[2], []).append({'path': str(target), 'toolbox_name': name, 'udim': int(parts[1]),
                                                 'sha256': sha256(target)})
    return renamed


def map_checks(renamed):
    from bake_checks import map_varies
    result, empty = {}, []
    for key in CHECKED + PRESENT:
        entries = renamed.get(key, [])
        if key in CHECKED:
            for e in entries:
                e['varies'] = bool(map_varies(e['path'], tangent=key == 'Normal'))
            if not entries or not all(e['varies'] for e in entries):
                empty.append(key)
        elif not entries:
            empty.append(key)
        result[key] = entries
    return result, {'count': sum(bool(result[k]) and k not in empty for k in CHECKED), 'empty': len(empty),
                    'empty_maps': empty}


def failures_of(summary, maps_check, pairs, a):
    failures = []
    if not summary['diagnostics_pass']:
        failures.append(f'toolbox diagnostics failed (coverage {summary["coverage"]}, floor {a.min_coverage})')
    if not summary['scale_check_passed']:
        failures.append('toolbox scale check failed: high and low are not in the same units')
    if summary['coverage_min'] < 0.95:
        failures.append(f'UV coverage {summary["coverage_min"]:.4f} under 0.95')
    if summary['miss_fraction'] > 1 - a.min_coverage:
        failures.append(f'miss fraction {summary["miss_fraction"]:.5f} over {1 - a.min_coverage:.3f}')
    if maps_check['empty']:
        failures.append(f'empty or missing maps: {maps_check["empty_maps"]}')
    if pairs < REVIEW_VIEWS:
        failures.append(f'{pairs} of {REVIEW_VIEWS} review pairs')
    return failures


def finer(points, triangles, times):
    """Midpoint subdivision: (points, triangles)."""
    import numpy as np
    for _ in range(times):
        n = len(triangles)
        edges = np.sort(np.concatenate([triangles[:, [0, 1]], triangles[:, [1, 2]], triangles[:, [2, 0]]]), 1)
        edges, index = np.unique(edges, axis=0, return_inverse=True)
        index = index.ravel() + len(points)
        points = np.concatenate([points, (points[edges[:, 0]] + points[edges[:, 1]]) / 2])
        ab, bc, ca = index[:n], index[n:2 * n], index[2 * n:]
        a, b, c = triangles.T
        triangles = np.concatenate([np.stack(x, 1) for x in ((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca))])
    return points, triangles


def sheet_skirt(points, triangles, found, reach=SKIRT_REACH, times=3):
    """The rim of open sheets where the high has no surface. points (n, 3) metres, triangles (m, 3) of the sheets of the low;
    found(centres, normals) -> bool per centre: a high surface within the bake distance. Returns (points, triangles, facts)."""
    import numpy as np
    points = np.asarray(points, float)
    points, index = np.unique(np.round(points, 6), axis=0, return_inverse=True)      # UV seams do not make a border
    triangles = index.ravel()[np.asarray(triangles)]
    edges, uses = np.unique(np.sort(np.concatenate([triangles[:, [0, 1]], triangles[:, [1, 2]], triangles[:, [2, 0]]]), 1),
                            axis=0, return_counts=True)
    border = edges[uses == 1]
    if not len(border):
        raise ValueError('an --open-sheets region has no open border on the low: it is a closed solid')
    points, triangles = finer(points, triangles, times)
    corner = points[triangles]
    centre, cross = corner.mean(1), np.cross(corner[:, 1] - corner[:, 0], corner[:, 2] - corner[:, 0])
    area = np.linalg.norm(cross, axis=1) / 2
    missing = ~np.asarray(found(centre, cross / np.maximum(2 * area, 1e-12)[:, None]), bool)
    a, b = points[border[:, 0]], points[border[:, 1]]                                # finer() keeps the first points
    gap = np.full(len(centre), np.inf)
    for i in np.flatnonzero(missing):
        t = np.clip(((centre[i] - a) * (b - a)).sum(1) / np.maximum(((b - a) ** 2).sum(1), 1e-18), 0, 1)
        gap[i] = np.linalg.norm(a + t[:, None] * (b - a) - centre[i], axis=1).min()
    rim = missing & (gap <= reach)
    touched = np.zeros(len(points), bool)
    touched[triangles[rim]] = True
    grown = (rim | (touched[triangles].any(1) & ~missing)) if rim.any() else rim    # one ring over the high's own edge: no slit
    used, index = np.unique(triangles[grown], return_inverse=True)
    return points[used], index.reshape(-1, 3), {
        'faces': int(grown.sum()), 'reach_m': reach, 'share_of_sheet_area': round(float(area[rim].sum() / area.sum()), 4),
        'missing_beyond_reach_share': round(float(area[missing & ~rim].sum() / area.sum()), 5)}


# ---- inside Blender ----------------------------------------------------------------------------------------------
def blender_glb(config_path):
    import bpy
    c = json.loads(Path(config_path).read_text(encoding='utf-8'))
    bpy.ops.wm.open_mainfile(filepath=c['low_blend'], load_ui=False)
    meshes = [o for o in bpy.data.objects if o.type == 'MESH']
    if len(meshes) != 1 or not meshes[0].name.endswith('_Low'):
        raise SystemExit(f'the low file must hold exactly one mesh <Name>_Low, not {[o.name for o in meshes]}')
    low = meshes[0]
    materials = [m.name for m in low.data.materials if m]
    if materials != [c['set']]:
        raise SystemExit(f'{low.name}: materials {materials}, expected the one texture set {c["set"]}')

    def export(obj, path, materials_mode):
        for o in bpy.context.view_layer.objects:
            o.select_set(o is obj)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', use_selection=True, export_yup=True,
                                  export_normals=True, export_texcoords=True, export_materials=materials_mode,
                                  export_animations=False, export_skins=False, export_apply=False)

    export(low, c['low_glb'], 'NONE')
    with bpy.data.libraries.load(c['high_blend'], link=False) as (src, dst):
        if c['high_object'] not in src.objects:
            raise SystemExit(f'high has no object {c["high_object"]}')
        dst.objects = [c['high_object']]
    high = dst.objects[0]
    bpy.context.scene.collection.objects.link(high)
    bpy.context.view_layer.update()     # a fit endpoint saved outside any scene: matrix_world is stale until updated
    # the region ID on the high: one material per region material, each face its label (in memory, never saved)
    import numpy as np
    labels = np.load(c['labels']).astype(np.int64)
    if len(labels) != len(high.data.polygons):
        raise SystemExit(f'labels.npy has {len(labels)} entries, the high {len(high.data.polygons)} faces')
    if labels.min() < 0 or labels.max() >= len(c['names']):
        raise SystemExit('labels outside the legend')
    high.data = high.data.copy()
    high.data.materials.clear()
    for name, rgb in zip(c['names'], c['rgb']):
        # the legend colour as the material colour (viewport diffuse AND Principled Base Color): the GLB carries it as
        # baseColorFactor and the FBX as the material diffuse, so UzPainter's Color Map from Mesh (Material Color) and
        # the toolbox ID both see one distinct colour per region
        mat = bpy.data.materials.new(name)
        colour = tuple(v / 255.0 for v in rgb) + (1.0,)
        mat.diffuse_color = colour
        mat.use_nodes = True
        bsdf = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
        bsdf.inputs['Base Color'].default_value = colour
        high.data.materials.append(mat)
    high.data.polygons.foreach_set('material_index', labels.astype(np.int32))
    high.data.update()
    skirt = None
    if c.get('open_sheets'):
        from mathutils import Vector
        from mathutils.bvhtree import BVHTree
        ids = low.data.attributes.get('id_layer')
        if ids is None or ids.domain != 'FACE':
            raise SystemExit('--open-sheets needs the face attribute id_layer on the low (low_uv stage)')
        mesh, high_mesh = low.data, high.data
        mesh.calc_loop_triangles()
        layer = np.zeros(len(mesh.polygons), np.int32)
        ids.data.foreach_get('value', layer)
        co = np.array([(low.matrix_world @ v.co)[:] for v in mesh.vertices])
        tri = np.array([t.vertices[:] for t in mesh.loop_triangles])
        tri = tri[np.isin(layer[[t.polygon_index for t in mesh.loop_triangles]], c['open_sheets'])]
        if not len(tri):
            raise SystemExit('the --open-sheets region has no face on the low')
        flat = np.empty(3 * len(high_mesh.vertices), np.float32)
        high_mesh.vertices.foreach_get('co', flat)
        world = np.array(high.matrix_world)
        flat = flat.reshape(-1, 3) @ world[:3, :3].T + world[:3, 3]
        high_mesh.calc_loop_triangles()
        faces = np.empty(3 * len(high_mesh.loop_triangles), np.int32)
        high_mesh.loop_triangles.foreach_get('vertices', faces)
        tree = BVHTree.FromPolygons(flat.tolist(), faces.reshape(-1, 3).tolist(), all_triangles=True)

        def hit(origin, way):              # the bake's own ray (Toolbox/src/bake.cpp): cage + ray long, front faces only
            left = c['cage'] + c['ray']
            while left > 0:
                place, normal, _, far = tree.ray_cast(origin, way, left)
                if place is None:
                    return False
                if normal.dot(way) < 0:
                    return True
                origin, left = place + way * 1e-6, left - far - 1e-6
            return False

        def found(centres, normals):
            return [hit(Vector(p + n * c['cage']), Vector(-n)) for p, n in zip(centres, normals)]
        points, faces, skirt = sheet_skirt(co, tri, found)
        if len(faces):
            data = bpy.data.meshes.new('Skirt')
            data.from_pydata(points.tolist(), [], faces.tolist())
            data.materials.append(high_mesh.materials[c['open_sheets'][0]])
            data.polygons.foreach_set('use_smooth', [True] * len(faces))
            piece = bpy.data.objects.new('Skirt', data)
            piece.data.transform(high.matrix_world.inverted())
            piece.matrix_world = high.matrix_world
            bpy.context.scene.collection.objects.link(piece)
            for o in bpy.context.view_layer.objects:
                o.select_set(o in (piece, high))
            bpy.context.view_layer.objects.active = high
            bpy.ops.object.join()
            if [m.name for m in high.data.materials] != [m for m in c['names']]:
                raise SystemExit('the skirt changed the material slots of the derived high')
    export(high, c['high_glb'], 'EXPORT')
    # the same region-coloured high as FBX for UzPainter's own bakers (HipolyMesh takes FBX/OBJ, never .blend)
    for o in bpy.context.view_layer.objects:
        o.select_set(o is high)
    bpy.context.view_layer.objects.active = high
    bpy.ops.export_scene.fbx(filepath=c['high_fbx'], use_selection=True, object_types={'MESH'}, global_scale=1.0,
                             apply_unit_scale=True, apply_scale_options='FBX_SCALE_UNITS', axis_forward='-Z',
                             axis_up='Y', mesh_smooth_type='OFF', use_tspace=False, path_mode='STRIP',
                             bake_anim=False, add_leaf_bones=False)
    Path(c['receipt']).write_text(json.dumps({
        'low_object': low.name, 'low_triangles': sum(len(p.vertices) - 2 for p in low.data.polygons),
        'high_object': high.name, 'high_triangles': sum(len(p.vertices) - 2 for p in high.data.polygons),
        'materials': materials, 'uv_maps': [u.name for u in low.data.uv_layers],
        'open_sheet_skirt': skirt,
        'high_region_faces': np.bincount(labels, minlength=len(c['names'])).tolist()}, indent=1), encoding='utf-8')
    print('GLB_EXPORTED', c['low_glb'], c['high_glb'], flush=True)


# ---- stage --------------------------------------------------------------------------------------------------------
def blender(argv, timeout_s):
    return subprocess.run([str(BLENDER), '-b', '--factory-startup', '--python-exit-code', '2', *argv],
                          capture_output=True, text=True, encoding='utf8', errors='replace', timeout=timeout_s)


def run(a):
    out, low, high = Path(a.out).resolve(), Path(a.low).resolve(), Path(a.high).resolve()
    sets = [s for s in a.set.split(',') if s]
    if len(sets) != 1:
        print(f'INVALID: one texture set per piece, got {sets}')
        return 2
    region = {k: Path(v).resolve() for k, v in (('labels', a.labels), ('legend', a.legend), ('spec', a.spec))}
    for path, suffix in ((low, '.blend'), (high, '.blend'), (region['labels'], '.npy'), (region['legend'], '.json'),
                         (region['spec'], '.json')):
        if not path.is_file() or path.suffix.lower() != suffix:
            print(f'INVALID: {path} is not a {suffix} file')
            return 2
    try:
        legend_data = json.loads(region['legend'].read_text(encoding='utf-8'))
        names = region_names(json.loads(region['spec'].read_text(encoding='utf-8')), legend_data)
        rgb = region_rgb(legend_data)
        colours = [l['colour'] for l in legend_data['layers']]
        open_sheets = [colours.index(s) for s in (a.open_sheets or '').split(',') if s]
        if len(open_sheets) > 1:
            raise ValueError('--open-sheets takes one legend colour')
    except (ValueError, KeyError) as exc:
        print(f'INVALID: regions legend/spec: {exc}')
        return 2
    if not TOOLBOX.is_file():
        print(f'INVALID: toolbox missing ({TOOLBOX})')
        return 2
    name, texture_set = clean_name(a.name), sets[0]
    prefix = f'{name}_{texture_set}'
    work, export_dir, maps, review = out / 'work', out / 'export', out / 'maps', out / 'review'
    for folder in (work, export_dir, maps, review):
        folder.mkdir(parents=True, exist_ok=False)
    report = {'schema': 'toolbox-bake-stage-v1', 'status': 'fail', 'name': name, 'set': texture_set,
              'inputs': {k: {'path': str(p), 'sha256': sha256(p)} for k, p in (('low', low), ('high', high), *region.items())},
              'high_object': a.high_object, 'timings_s': {}, 'failures': []}
    report_path = maps / 'bake-report.json'

    def finish(code):
        report_path.write_text(json.dumps(report, indent=1), encoding='utf-8')
        print(f'{report["status"].upper()}: {report_path}' + (': ' + '; '.join(report['failures']) if report['failures'] else ''))
        return code

    started = time.time()
    fbx = export_dir / f'{name}_Low.fbx'
    run_fbx = subprocess.run([sys.executable, str(LOW_FBX), str(low), str(fbx)], capture_output=True, text=True, timeout=900)
    config = work / 'glb-config.json'
    config.write_text(json.dumps({'low_blend': str(low), 'high_blend': str(high), 'high_object': a.high_object,
                                  'set': texture_set, 'low_glb': str(work / 'low.glb'), 'high_glb': str(work / 'high.glb'),
                                  'labels': str(region['labels']), 'names': names, 'rgb': rgb,
                                  'high_fbx': str(work / 'high-regions.fbx'),
                                  'open_sheets': open_sheets, 'cage': a.cage, 'ray': a.ray,
                                  'receipt': str(work / 'glb-receipt.json')}), encoding='utf-8')
    run_glb = blender(['--python', str(Path(__file__).resolve()), '--', '--blender-glb', str(config)], 1200)
    report['timings_s']['export_s'] = round(time.time() - started, 1)
    if run_fbx.returncode or not fbx.is_file():
        report['failures'].append(f'low FBX export exit {run_fbx.returncode}: {(run_fbx.stdout + run_fbx.stderr)[-400:]}')
    if run_glb.returncode or not (work / 'glb-receipt.json').is_file():
        report['failures'].append(f'GLB export exit {run_glb.returncode}: {(run_glb.stdout + run_glb.stderr)[-600:]}')
    if report['failures']:
        return finish(1)
    high_fbx = work / 'high-regions.fbx'
    report['exports'] = {'low_fbx': {'path': str(fbx), 'sha256': sha256(fbx)},
                         'high_regions_fbx': {'path': str(high_fbx), 'sha256': sha256(high_fbx)} if high_fbx.is_file() else None,
                         'high_regions_glb': {'path': str(work / 'high.glb'), 'sha256': sha256(work / 'high.glb')},
                         **json.loads((work / 'glb-receipt.json').read_text(encoding='utf-8'))}
    if not high_fbx.is_file():
        report['failures'].append('the region-coloured high FBX for UzPainter was not written')
        return finish(1)

    started = time.time()
    toolbox_dir = maps / 'toolbox'
    argv = toolbox_command(work / 'low.glb', work / 'high.glb', toolbox_dir, a)
    baked = subprocess.run(argv, capture_output=True, text=True, encoding='utf8', errors='replace',
                           timeout=a.toolbox_timeout_min * 60, cwd=ROOT)
    (work / 'toolbox.log').write_text(baked.stdout + baked.stderr, encoding='utf8')
    report['timings_s']['toolbox_s'] = round(time.time() - started, 1)
    report['toolbox'] = {'exe': str(TOOLBOX), 'exe_sha256': sha256(TOOLBOX), 'argv': argv, 'exit': baked.returncode,
                         'report': str(toolbox_dir / 'report.json')}
    if not (toolbox_dir / 'report.json').is_file():
        report['failures'].append(f'toolbox wrote no report (exit {baked.returncode}): {(baked.stdout + baked.stderr)[-600:]}')
        return finish(1)
    tb_report = json.loads((toolbox_dir / 'report.json').read_text(encoding='utf-8'))
    summary = toolbox_summary(tb_report)
    report['toolbox'].update(summary)
    renamed = rename_maps(tb_report.get('files', []), toolbox_dir, maps, prefix)
    report['maps'], report['maps_check'] = map_checks(renamed)
    legend = id_legend(names, glb_materials(work / 'high.glb'), report['exports']['high_region_faces'], rgb)
    report['id_map'] = id_check([e['path'] for e in renamed.get('ID', [])], legend) if renamed.get('ID') else {
        'legend': legend, 'missing_materials': list(legend), 'missing_count': len(legend)}

    started = time.time()
    pairs_dir = work / 'pairs'
    pairs = 0
    if renamed.get('Normal') and renamed.get('AO'):
        review_run = blender(['--python', str(REVIEW), '--', '--low', str(low), '--high', str(high), '--maps', str(maps),
                              '--prefix', name, '--set', texture_set, '--out', str(pairs_dir),
                              '--high-object', a.high_object, '--part'], 1800)
        if review_run.returncode:
            report['failures'].append(f'review renders exit {review_run.returncode}: {review_run.stdout[-400:]} {review_run.stderr[-300:]}')
        from bake_checks import compose_pair
        report['review_pairs'] = {}
        for high_png in sorted(pairs_dir.glob('*-high.png')):
            view = high_png.name[:-len('-high.png')]
            low_png = pairs_dir / f'{view}-low.png'
            if not low_png.is_file():
                continue
            board = review / f'bake-{view}.png'
            report['review_pairs'][view] = {'board': str(board), **compose_pair(
                high_png, low_png, board, labels=('HIGH (clay, no maps)', 'LOW + toolbox Normal and AO (bake.maps)'))}
        pairs = len(report['review_pairs'])
    report['review_pairs_count'] = pairs
    report['timings_s']['review_s'] = round(time.time() - started, 1)
    report['failures'] += failures_of(summary, report['maps_check'], pairs, a)
    if report['id_map']['missing_count']:
        report['failures'].append(f'region materials missing from the ID map: {report["id_map"]["missing_materials"]}')
    wrong_colour = [n for n, e in legend.items() if not e.get('material_colour_ok')]
    report['id_map']['material_colour_mismatch'] = wrong_colour
    report['id_map']['material_colour_mismatch_count'] = len(wrong_colour)
    if wrong_colour:
        report['failures'].append(f'high GLB material colours differ from the legend: {wrong_colour}')
    report['status'] = 'pass' if not report['failures'] else 'fail'
    return finish(0 if report['status'] == 'pass' else 1)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--out', required=True)
    p.add_argument('--low', required=True, help='the low_uv stage low (low/low.blend)')
    p.add_argument('--high', required=True, help='the accepted source high (.blend)')
    p.add_argument('--high-object', default='Mesh_0')
    p.add_argument('--labels', required=True, help='regions stage labels.npy (material per high face)')
    p.add_argument('--legend', required=True, help='regions stage legend.json')
    p.add_argument('--spec', required=True, help='regions stage spec.json (materials: colour -> name)')
    p.add_argument('--name', required=True)
    p.add_argument('--set', required=True, help="the piece's one texture set (the runner's {texture_sets})")
    p.add_argument('--resolution', type=int, default=4096)
    p.add_argument('--cage', type=float, default=0.006)
    p.add_argument('--ray', type=float, default=0.014)
    p.add_argument('--ao-samples', type=int, default=64)
    p.add_argument('--ao-distance', type=float, default=0.25)
    p.add_argument('--min-coverage', type=float, default=0.995, help='toolbox per-tile coverage floor (adopted 0.995)')
    p.add_argument('--open-sheets', default='', help='legend colour of the region that is one open sheet on the low')
    p.add_argument('--toolbox-timeout-min', type=float, default=40)
    return run(p.parse_args(argv))


if __name__ == '__main__':
    if '--blender-glb' in sys.argv and '--' in sys.argv:
        blender_glb(sys.argv[sys.argv.index('--blender-glb') + 1])
    else:
        sys.exit(main())
