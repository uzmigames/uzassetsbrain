"""Bake a geometry-only high -> low tangent OpenGL normal in Blender background.

blender -b WORK.blend --python bake_normal_pair.py -- --high HIGH --low LOW \
    --output normal.png --resolution 1024 --ray-distance 0.004 \
    --cage-extrusion 0.002 --margin 16 [--report report.json] \
    [--save-blend WORK.blend] [--repair-min-z 0.15]

Per-part bake (a fused high split to match the low's separate parts): replace --high with
    --parts PARTS.json [--part-attribute bake_part] [--hidden-mask HIDDEN.png]
Each low part (faces whose FACE INT attribute equals the part value) is baked from its own high object only,
so a ray can never reach another layer of the fused high; part results are combined in the shared UV.
A part may add "cage_fill": {"extrusion": m, "ray_distance": m}: a second bake of that part with Blender's cage (the
low pushed along its smooth vertex normals, rays toward the low point) fills ONLY the part's pixel-centre texels the
straight ray missed and that are not hidden (hard-edged lows leave walls/rims without a straight hit). Counted as
cage_filled, written to <output>_cage_fill.png. With cage_fill, a "hit" (alpha > 0) means a straight OR a cage hit:
_coverage.png R, the _raw.png values and the edge-ring extension (which may grow from cage-filled texels) all include
them; fidelity_evidence then carries the suffix _with_cage_fill. Cage rays can reach a back face of the part high:
cage-filled texels are Z-checked and counted (cage_filled_flagged_z / cage_filled_inverted).

Requires a UV-validated, topology-frozen low (no modifiers or shape keys).
Ray/cage distances use Blender world units. Run from _tmp/<agent>/.
Writes a 16-bit RGB PNG and attaches/embeds the exact PNG in independent low
materials. Existing low Normal input links are replaced, never compounded with
old normal/bump. High shader detail is disabled temporarily: source is geometry.
Visibility, selection, renderer, high materials and color settings are restored.
Every bake also writes <output>_raw.png (bake before processing),
<output>_coverage.png (R ray hit, G pixel-centre, B used surface) and
<output>_stages.png (R flat fallback, G extension/margin fill, B repair) and
reports used_surface_summary: every used texel as baked, flat fallback (miss,
hidden, ring without neighbour), edge extension or repaired.
Only --save-blend writes a .blend. A finished bake is NOT a fidelity pass.

Limits of the evidence:
- _invalid_mask.png colours are LAYERED annotations (a flagged red or repair yellow texel can cover ring cyan); they
  are not exclusive classes. Counting uses _coverage.png + _stages.png + used_surface_summary.
- --hidden-evidence is checked only for the mask hash and size: it proves identity, not that the surface is hidden
  or which faces it belongs to. Review the geometry, covered regions and views/poses before accepting hidden-flat.
- With --parts the result binds the parts JSON and the face-to-part assignment by sha256; isolating highs per part
  does not prove the high was split correctly.
- The helper sha256 is recorded at job start and end (unchanged_during_job); freeze the helper per job.
"""

import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys

import bpy
import numpy as np


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--high', help='High object (required unless --parts is given)')
    parser.add_argument('--low', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--resolution', type=int, required=True)
    parser.add_argument('--ray-distance', type=float, required=True)
    parser.add_argument('--cage-extrusion', type=float, required=True)
    parser.add_argument('--margin', type=int, default=16)
    parser.add_argument('--report', help='Merge normal_bake into this piece report.json')
    parser.add_argument('--save-blend', help='Explicit output .blend; omitted means no .blend save')
    parser.add_argument('--repair-min-z', type=float,
                        help='Refill texels whose tangent Z is below this (e.g. 0.15) from valid neighbours: rays that '
                             'started inside the high (low faces hidden under an overlapping part, a lifted flap) '
                             'return back-face normals. Off by default. The untouched bake is kept as <output>_raw.png '
                             'and the affected texels as <output>_invalid_mask.png (red: used surface, blue: padding)')
    parser.add_argument('--repair-scope', choices=('padding', 'all'), default='padding',
                        help='padding (default): refill only texels outside the low UV triangles; invalid texels on '
                             'used surface stay as baked and are counted, so fidelity review sees them. all: also '
                             'average used-surface texels (old behaviour; cannot certify fidelity). Z < min_z is an inspection '
                             'heuristic, not a proof of invalidity: steep but valid normals are flagged too')
    parser.add_argument('--parts',
                        help='JSON list [{"value": INT, "high": OBJECT, "label": TEXT, "cage_extrusion": m, '
                             '"ray_distance": m}] replacing --high: low faces whose --part-attribute equals value are '
                             'baked from that high only (cage/ray default to the global values). Every low face must '
                             'belong to a listed part and parts must not share UV texels. Optional per part: '
                             '"cage_fill": {"extrusion": m, "ray_distance": m} (see module doc)')
    parser.add_argument('--part-attribute', default='bake_part', help='Low FACE INT attribute naming each face part')
    parser.add_argument('--hidden-mask',
                        help='PNG at --resolution; texels with red > 0.5 inside the used surface are buried low surface '
                             'with no high to sample (e.g. under an overlapping part of a fused high): set flat on '
                             'purpose, never baked or averaged, and counted apart from ray misses')
    parser.add_argument('--hidden-evidence',
                        help='JSON that derived --hidden-mask (required with it): which low faces/texels are buried '
                             'and under which part, from geometry; must name the mask by "mask_sha256"')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    if (args.high is None) == (args.parts is None):
        parser.error('give exactly one of --high or --parts')
    if (args.hidden_mask is None) != (args.hidden_evidence is None):
        parser.error('--hidden-mask and --hidden-evidence go together (a hidden mask needs its geometric provenance)')
    if args.repair_min_z is not None and not -1 < args.repair_min_z < 0.7:
        parser.error('--repair-min-z must be between -1 and 0.7')
    if args.resolution < 32 or args.resolution > 16384:
        parser.error('--resolution must be between 32 and 16384')
    if not np.isfinite(args.ray_distance) or args.ray_distance <= 0:
        parser.error('--ray-distance must be finite and positive (zero is unbounded)')
    if not np.isfinite(args.cage_extrusion) or args.cage_extrusion < 0:
        parser.error('--cage-extrusion must be finite and nonnegative')
    if not 0 <= args.margin < args.resolution // 2:
        parser.error('--margin must be nonnegative and smaller than half the map')
    if Path(args.output).suffix.lower() != '.png':
        parser.error('--output must be a .png path')
    if args.save_blend and Path(args.save_blend).suffix.lower() != '.blend':
        parser.error('--save-blend must be a .blend path')
    if args.parts is not None:
        args.parts_sha256 = hashlib.sha256(Path(args.parts).read_bytes()).hexdigest()
        parts = json.loads(Path(args.parts).read_text(encoding='utf8'))
        if not isinstance(parts, list) or not parts:
            parser.error('--parts must hold a non-empty JSON list')
        for part in parts:
            if not isinstance(part.get('value'), int) or not isinstance(part.get('high'), str):
                parser.error('each part needs an integer "value" and a "high" object name')
            part.setdefault('label', part['high'])
            part.setdefault('ray_distance', args.ray_distance)
            part.setdefault('cage_extrusion', args.cage_extrusion)
            if not np.isfinite(part['ray_distance']) or part['ray_distance'] <= 0:
                parser.error(f'part {part["label"]}: ray_distance must be finite and positive')
            if not np.isfinite(part['cage_extrusion']) or part['cage_extrusion'] < 0:
                parser.error(f'part {part["label"]}: cage_extrusion must be finite and nonnegative')
            fill = part.get('cage_fill')
            if fill is not None:
                if not isinstance(fill, dict) or set(fill) != {'extrusion', 'ray_distance'}:
                    parser.error(f'part {part["label"]}: cage_fill needs exactly "extrusion" and "ray_distance"')
                if not all(isinstance(v, (int, float)) and np.isfinite(v) and v > 0 for v in fill.values()):
                    parser.error(f'part {part["label"]}: cage_fill values must be finite and positive')
        if len({p['value'] for p in parts}) != len(parts) or len({p['high'] for p in parts}) != len(parts):
            parser.error('part values and high objects must be unique')
        args.parts = parts
    return args


def geometry_state(obj, include_uv=False):
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = evaluated.to_mesh()
    try:
        mesh.calc_loop_triangles()
        coords = np.asarray([obj.matrix_world @ v.co for v in mesh.vertices], dtype='<f8')
        tris = np.asarray([tuple(t.vertices) for t in mesh.loop_triangles], dtype='<i4')
        result = {
            'object': obj.name, 'vertices': len(mesh.vertices), 'triangles': len(tris),
            'matrix_world': [list(row) for row in obj.matrix_world],
            'geometry_sha256': hashlib.sha256(coords.tobytes() + tris.tobytes()).hexdigest(),
            'hash_contract': 'evaluated world vertices float64-le + loop-triangle vertices int32-le',
        }
        if include_uv:
            uv = np.asarray([loop.uv[:] for loop in mesh.uv_layers.active.data], dtype='<f4')
            result.update(uv_map=mesh.uv_layers.active.name,
                          uv_sha256=hashlib.sha256(uv.tobytes()).hexdigest(),
                          uv_hash_contract='evaluated loop UV float32-le')
        return result
    finally:
        evaluated.to_mesh_clear()


def layer_tree(root):
    yield root
    for child in root.children:
        yield from layer_tree(child)


def neutral_material(name):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    shader = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    shader.inputs['Base Color'].default_value = (0.18, 0.18, 0.18, 1)
    shader.inputs['Roughness'].default_value = 0.6
    return mat


def triangle_uvs(mesh, uv_layer, size, triangles=None):
    """UV pixel coordinates of the low loop triangles (all, or the listed loop-triangle indices)."""
    uv = np.asarray([loop.uv[:] for loop in uv_layer.data], np.float64)
    loops = [tuple(t.loops) for t in mesh.loop_triangles]
    if triangles is not None:
        loops = [loops[i] for i in triangles]
    return uv[loops].reshape(-1, 3, 2) * size


def uv_coverage(mesh, uv_layer, size, triangles=None):
    """Texels whose pixel square touches a low UV triangle (conservative: separating-axis test, not pixel centres).

    Blender pixel rows start at v = 0, like UV. A thin triangle crossing a pixel without covering its centre still
    marks it, so the padding-only repair can never change a texel that any used triangle samples."""
    tris = triangle_uvs(mesh, uv_layer, size, triangles)
    covered = np.zeros((size, size), bool)
    eps = 1e-9
    for tri in tris:
        lo, hi = tri.min(0), tri.max(0)
        x0, y0 = np.maximum(np.floor(lo - eps).astype(int), 0)
        x1, y1 = np.minimum(np.floor(hi + eps).astype(int) + 1, size)
        if x1 <= x0 or y1 <= y0:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
        touch = np.ones(gx.shape, bool)
        for i in range(3):
            e = tri[(i + 1) % 3] - tri[i]
            n = np.array((e[1], -e[0]))
            proj = tri @ n
            centre = gx * n[0] + gy * n[1]
            radius = 0.5 * (abs(n[0]) + abs(n[1]))
            touch &= (centre + radius >= proj.min() - eps) & (centre - radius <= proj.max() + eps)
        covered[y0:y1, x0:x1] |= touch
    return covered


def repair_invalid(image, min_z, covered, scope, max_passes=256):
    """Refill texels with tangent Z < min_z from valid 8-neighbours, growing inward, then renormalise.

    Only padding texels (outside `covered`) change unless scope == 'all'. Returns the invalid mask and counts."""
    w, h = image.size
    px = np.empty(w * h * 4, np.float32)
    image.pixels.foreach_get(px)
    px = px.reshape(h, w, 4)
    vals = px[..., :3].astype(np.float64)
    invalid = (vals[..., 2] * 2 - 1) < min_z
    editable = invalid if scope == 'all' else invalid & ~covered
    valid = ~editable

    def shifted(a, dy, dx):
        """a moved by (dy, dx) with zero fill: no wrap-around across the image border."""
        out = np.zeros_like(a)
        ys, yd = (slice(0, h - dy), slice(dy, h)) if dy >= 0 else (slice(-dy, h), slice(0, h + dy))
        xs, xd = (slice(0, w - dx), slice(dx, w)) if dx >= 0 else (slice(-dx, w), slice(0, w + dx))
        out[yd, xd] = a[ys, xs]
        return out

    for _ in range(max_passes):
        if valid.all():
            break
        acc, cnt = np.zeros_like(vals), np.zeros(valid.shape)
        # Sources: texels that were valid as baked, plus padding texels already refilled.
        source = (valid & ~invalid) | (valid & editable)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            sv = shifted(source, dy, dx)
            acc += shifted(vals, dy, dx) * sv[..., None]
            cnt += sv
        grow = ~valid & (cnt > 0)
        vals[grow] = acc[grow] / cnt[grow][:, None]
        valid |= grow
    changed = editable & valid
    n = vals[changed] * 2 - 1
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    vals[changed] = (n + 1) / 2
    px[..., :3] = vals
    image.pixels.foreach_set(px.ravel())
    surface_changed = int((changed & covered).sum())
    return invalid, changed, {
        'scope': scope, 'invalid_used_surface': int((invalid & covered).sum()),
        'invalid_padding': int((invalid & ~covered).sum()), 'texels_refilled': int(changed.sum()),
        'padding_texels_modified': int((changed & ~covered).sum()), 'used_surface_texels_modified': surface_changed,
        'used_surface_left_as_baked': int((invalid & covered & ~changed).sum()),
        'surface_modified': surface_changed > 0,
        'fidelity_evidence': 'diagnostic_only' if surface_changed else 'used_surface_as_baked'}


def uv_centre_coverage(mesh, uv_layer, size, triangles=None):
    """Texels whose pixel centre lies inside a low UV triangle: the texels Blender actually bakes at margin 0."""
    tris = triangle_uvs(mesh, uv_layer, size, triangles)
    centre = np.zeros((size, size), bool)
    for a, b, c in tris:
        lo, hi = np.minimum(np.minimum(a, b), c), np.maximum(np.maximum(a, b), c)
        x0, y0 = np.maximum(np.floor(lo - 0.5).astype(int), 0)
        x1, y1 = np.minimum(np.ceil(hi - 0.5).astype(int) + 1, size)
        if x1 <= x0 or y1 <= y0:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
        d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        l1 = ((b[1] - c[1]) * (gx - c[0]) + (c[0] - b[0]) * (gy - c[1])) / d
        l2 = ((c[1] - a[1]) * (gx - c[0]) + (a[0] - c[0]) * (gy - c[1])) / d
        centre[y0:y1, x0:x1] |= (l1 >= -1e-9) & (l2 >= -1e-9) & (1 - l1 - l2 >= -1e-9)
    return centre


def _grow(vals, filled, targets, passes, w, h):
    """Fill `targets` texels from filled 8-neighbours (mean), growing `passes` rings; no border wrap."""
    for _ in range(passes):
        if not (targets & ~filled).any():
            break
        acc, cnt = np.zeros_like(vals), np.zeros(filled.shape)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            out_v, out_m = np.zeros_like(vals), np.zeros_like(filled)
            ys, yd = (slice(0, h - dy), slice(dy, h)) if dy >= 0 else (slice(-dy, h), slice(0, h + dy))
            xs, xd = (slice(0, w - dx), slice(dx, w)) if dx >= 0 else (slice(-dx, w), slice(0, w + dx))
            out_v[yd, xd], out_m[yd, xd] = vals[ys, xs], filled[ys, xs]
            acc += out_v * out_m[..., None]
            cnt += out_m
        grow = targets & ~filled & (cnt > 0)
        vals[grow] = acc[grow] / cnt[grow][:, None]
        filled |= grow
    return filled


def apply_hits_and_margin(image, covered, centre, margin, hidden=None):
    """After a margin-0 bake on an alpha-0 image: alpha > 0 marks texels the ray hit.

    Blender bakes only texels whose centre lies in a triangle (`centre`). A centre texel without a hit is a real ray
    miss: it becomes a flat tangent normal (no detail, never a copied neighbour) and is counted. The conservative edge
    ring (`covered` minus `centre`) is sampled by filtering but never baked: it is extended from neighbouring hits,
    like Blender's own margin, and counted separately. Padding is then filled outward for `margin` px (extend).
    `hidden` (optional, used surface only) texels are buried surface: set flat whatever the ray returned, counted
    apart, never treated as hits or misses; the edge ring and padding may extend from them like from hits."""
    w, h = image.size
    px = np.empty(w * h * 4, np.float32)
    image.pixels.foreach_get(px)
    px = px.reshape(h, w, 4)
    ray_hit = px[..., 3] > 0
    if hidden is None:
        hidden = np.zeros_like(ray_hit)
    hidden_ray_hits = int((hidden & ray_hit).sum())
    hit = ray_hit & ~hidden
    used_miss = centre & ~hit & ~hidden
    ring = covered & ~centre & ~hit & ~hidden
    vals = px[..., :3].astype(np.float64)
    vals[~hit] = 0
    vals[hidden] = (0.5, 0.5, 1.0)
    filled = _grow(vals, hit | hidden, ring, 3, w, h)
    ring_extended = ring & filled
    vals[used_miss] = (0.5, 0.5, 1.0)
    ring_flat = ring & ~filled
    vals[ring_flat] = (0.5, 0.5, 1.0)
    filled |= covered
    before_margin = filled.copy()
    filled = _grow(vals, filled, ~covered, margin, w, h)
    padding_filled = filled & ~before_margin
    vals[~filled] = (0.5, 0.5, 1.0)
    px[..., :3] = vals
    px[..., 3] = 1
    image.pixels.foreach_set(px.ravel())
    result = {'method': 'bake margin 0 on alpha-0 image; hit = alpha > 0; own extend margin into padding only',
              'used_surface_texels': int(covered.sum()), 'baked_centre_texels': int(centre.sum()),
              'used_surface_ray_hits': int((covered & hit).sum()),
              'used_surface_ray_misses_set_flat': int(used_miss.sum()),
              'edge_ring_extended': int(ring_extended.sum()),
              'edge_ring_without_hit_neighbour_set_flat': int(ring_flat.sum()), 'margin_px': margin,
              'padding_texels': int((~covered).sum()), 'padding_ray_hits_kept': int((~covered & hit).sum()),
              'padding_margin_filled': int(padding_filled.sum()), 'padding_unreached_set_flat': int((~filled).sum()),
              '_masks': {'ray_hit': ray_hit, 'hit': hit, 'centre': centre, 'used_miss': used_miss,
                         'ring_extended': ring_extended, 'ring_flat': ring_flat, 'hidden': hidden,
                         'padding_filled': padding_filled}}
    if hidden.any():
        result.update(hidden_texels_set_flat=int(hidden.sum()), hidden_centre_texels=int((hidden & centre).sum()),
                      hidden_texels_ray_hit_discarded=hidden_ray_hits)
    return result


def used_surface_summary(covered, masks, changed=None, invalid=None):
    """One account of every used-surface texel across all stages (ray, edge ring, hidden mask, repair).

    Classes are disjoint and add up to the used surface. Edge-ring extension is reported apart: it is the same
    extension Blender's margin does at island borders, not lost detail. Any flat fallback or repair edit means the
    used surface is not purely as baked."""
    changed = np.zeros_like(covered) if changed is None else changed & covered
    classes = {'baked_intact': covered & masks['hit'] & ~changed,
               'centre_miss_flat': covered & masks['used_miss'],
               'hidden_flat': covered & masks['hidden'],
               'ring_extended': covered & masks['ring_extended'] & ~changed,
               'ring_no_hit_neighbour_flat': covered & masks['ring_flat'],
               'repair_modified': changed}
    counts = {name: int(mask.sum()) for name, mask in classes.items()}
    total = int(covered.sum())
    if sum(counts.values()) != total:
        raise RuntimeError(f'Used-surface classes {counts} do not add up to {total}')
    fallback = counts['centre_miss_flat'] + counts['hidden_flat'] + counts['ring_no_hit_neighbour_flat']
    evidence = ('diagnostic_only' if counts['repair_modified'] else
                'contains_neutral_fallback' if fallback else 'used_surface_as_baked')
    summary = {'used_surface_texels': total, **counts, 'neutral_fallback_texels': fallback,
               'edge_extension_texels': counts['ring_extended'],
               'surface_modified': bool(fallback or counts['repair_modified']), 'fidelity_evidence': evidence,
               'meaning': 'surface_modified: some used texel differs from what the ray baked (flat fallback or '
                          'repair); ring_extended is edge extension from neighbouring hits and is not counted as a '
                          'modification'}
    if invalid is not None:
        summary['flagged_left_as_baked'] = int((covered & invalid & ~changed).sum())
    return summary


def save_flags_png(output, red, green, blue):
    """Three boolean masks as a 16-bit RGB PNG (1 = set)."""
    h, w = red.shape
    rgba = np.zeros((h, w, 4), np.float32)
    rgba[..., 0], rgba[..., 1], rgba[..., 2], rgba[..., 3] = red, green, blue, 1
    image = bpy.data.images.new('Normal bake coverage flags', w, h, alpha=False, float_buffer=True)
    try:
        image.colorspace_settings.name = 'Non-Color'
        image.pixels.foreach_set(rgba.ravel())
        save_raw_png(image, output)
    finally:
        bpy.data.images.remove(image)


def save_mask_png(invalid, changed, covered, output, used_miss=None, hidden=None, ring_extended=None, ring_flat=None):
    """Diagnostic. Grey: used surface baked as is. Orange: pixel-centre texel the ray missed (set flat). Dark orange:
    edge-ring texel with no hit neighbour (set flat). Cyan: edge-ring texel extended from neighbouring hits (edge
    extension, not lost detail). Green: hidden (buried) used surface set flat by --hidden-mask. Red: flagged on used
    surface, left as baked. Yellow: used surface MODIFIED (only with --repair-scope all). Blue: padding refilled.
    Magenta: flagged padding left unfilled."""
    h, w = invalid.shape
    rgb = np.zeros((h, w, 4), np.float32)
    rgb[..., 3] = 1
    rgb[covered, :3] = 0.25
    if ring_extended is not None:
        rgb[ring_extended, :3] = (0, 1, 1)
    if ring_flat is not None:
        rgb[ring_flat, :3] = (0.6, 0.25, 0)
    if hidden is not None:
        rgb[hidden, :3] = (0, 0.75, 0)
    if used_miss is not None:
        rgb[used_miss, :3] = (1, 0.5, 0)
    rgb[invalid & covered, :3] = (1, 0, 0)
    rgb[changed & covered, :3] = (1, 1, 0)
    rgb[invalid & ~covered, :3] = (1, 0, 1)
    rgb[changed & ~covered, :3] = (0, 0, 1)
    mask = bpy.data.images.new('Normal bake invalid mask', w, h, alpha=False, float_buffer=True)
    try:
        mask.colorspace_settings.name = 'Non-Color'
        mask.pixels.foreach_set(rgb.ravel())
        save_raw_png(mask, output)
    finally:
        bpy.data.images.remove(mask)


def save_raw_png(image, output):
    """Use an isolated Raw scene so image saving cannot bake a display transform."""
    io_scene = bpy.data.scenes.new('Normal bake PNG IO')
    try:
        io_scene.view_settings.view_transform = 'Raw'
        io_scene.view_settings.look = 'None'
        io_scene.view_settings.exposure = 0
        io_scene.view_settings.gamma = 1
        io_scene.render.image_settings.file_format = 'PNG'
        io_scene.render.image_settings.color_mode = 'RGB'
        io_scene.render.image_settings.color_depth = '16'
        io_scene.render.image_settings.compression = 15
        output.parent.mkdir(parents=True, exist_ok=True)
        image.save_render(str(output), scene=io_scene)
    finally:
        bpy.data.scenes.remove(io_scene)
    header = output.read_bytes()[:29]
    if header[:8] != b'\x89PNG\r\n\x1a\n' or header[24:26] != bytes((16, 2)):
        raise RuntimeError('Normal output is not a 16-bit RGB PNG')
    if struct.unpack('>II', header[16:24]) != tuple(image.size):
        raise RuntimeError('Saved normal dimensions differ from bake')


def main():
    helper_sha_start = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    args = arguments()
    scene, view_layer = bpy.context.scene, bpy.context.view_layer
    if bpy.context.mode != 'OBJECT':
        raise ValueError('Load the working file in Object mode')
    low = scene.objects.get(args.low)
    pairs = args.parts or [{'value': None, 'high': args.high, 'label': args.high,
                            'ray_distance': args.ray_distance, 'cage_extrusion': args.cage_extrusion}]
    highs = [scene.objects.get(pair['high']) for pair in pairs]
    if low is None or low.type != 'MESH' or any(h is None or h == low or h.type != 'MESH' for h in highs):
        raise ValueError('--high (or every --parts high) and --low must name different meshes in the current scene')
    if low.modifiers or low.data.shape_keys:
        raise ValueError('Freeze low modifiers/shape keys first, then revalidate UV and triangulation')
    if low.data.users != 1:
        raise ValueError('Low mesh data is shared: use an independent working mesh first')
    uv_layer = low.data.uv_layers.active
    if uv_layer is None or not low.data.polygons:
        raise ValueError('Low needs polygons and an active validated UV map')
    uv = np.asarray([loop.uv[:] for loop in uv_layer.data])
    if not np.isfinite(uv).all() or (uv < -1e-6).any() or (uv > 1.000001).any():
        raise ValueError('Low UV must be finite and in the 0-1 tile')
    low.data.calc_loop_triangles()
    tri_uv = uv[[tuple(t.loops) for t in low.data.loop_triangles]]
    u, v = tri_uv[:, 1] - tri_uv[:, 0], tri_uv[:, 2] - tri_uv[:, 0]
    signed_area2 = u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]
    if (signed_area2 <= 2e-12).any():
        raise ValueError('Low has inverted or zero-area UV triangles; repair and validate first')
    part_triangles = None
    if args.parts:
        attribute = low.data.attributes.get(args.part_attribute)
        if attribute is None or attribute.domain != 'FACE' or attribute.data_type != 'INT':
            raise ValueError(f'--parts needs a FACE INT attribute {args.part_attribute!r} on the low')
        face_part = np.empty(len(low.data.polygons), np.int32)
        attribute.data.foreach_get('value', face_part)
        unknown = sorted(set(face_part.tolist()) - {pair['value'] for pair in pairs})
        if unknown:
            raise ValueError(f'Low faces with {args.part_attribute} {unknown} have no --parts entry')
        # Fingerprint of the face-to-part assignment (int32 little-endian, face order): geometry/UV hashes alone
        # do not identify which faces were baked from which high.
        part_assignment_sha = hashlib.sha256(face_part.astype('<i4').tobytes()).hexdigest()
        tri_part = face_part[[t.polygon_index for t in low.data.loop_triangles]]
        part_triangles = [np.nonzero(tri_part == pair['value'])[0] for pair in pairs]
        if any(len(t) == 0 for t in part_triangles):
            raise ValueError('Every --parts entry needs low faces')
    hidden = None
    if args.hidden_mask:
        hidden_path = Path(args.hidden_mask).resolve()
        mask_image = bpy.data.images.load(str(hidden_path), check_existing=False)
        try:
            mask_image.colorspace_settings.name = 'Non-Color'
            if tuple(mask_image.size) != (args.resolution, args.resolution):
                raise ValueError('--hidden-mask must match --resolution')
            mask_px = np.empty(len(mask_image.pixels), np.float32)
            mask_image.pixels.foreach_get(mask_px)
            hidden = mask_px.reshape(args.resolution, args.resolution, mask_image.channels)[..., 0] > 0.5
        finally:
            bpy.data.images.remove(mask_image)
        hidden_sha = hashlib.sha256(hidden_path.read_bytes()).hexdigest()
        evidence_path = Path(args.hidden_evidence).resolve()
        evidence = json.loads(evidence_path.read_text(encoding='utf8'))
        if evidence.get('mask_sha256') != hidden_sha:
            raise ValueError('--hidden-evidence does not name this --hidden-mask (mask_sha256 differs)')
    output = Path(args.output).resolve()
    source_blend = bpy.data.filepath
    layers = list(layer_tree(view_layer.layer_collection))
    layer_state = [(c, c.exclude, c.hide_viewport) for c in layers]
    collections = [(c, c.hide_render, c.hide_viewport) for c in bpy.data.collections]
    object_state = [(o, o.hide_render, o.hide_viewport, o.hide_get(), o.select_get(), o.hide_select)
                    for o in view_layer.objects]
    active = view_layer.objects.active
    engine = scene.render.engine
    high_materials = [(h, list(h.data.materials), [p.material_index for p in h.data.polygons]) for h in highs]
    original_low_materials = list(low.data.materials)
    low_poly_materials = [p.material_index for p in low.data.polygons]
    original_render_uv = next((layer for layer in low.data.uv_layers if layer.active_render), None)
    created_materials, bake_nodes = [], []
    image = baked_png = high_neutral = None
    success = False
    try:
        for collection, _, _ in layer_state:
            collection.exclude = False
            collection.hide_viewport = False
        for collection, _, _ in collections:
            collection.hide_render = False
            collection.hide_viewport = False
        view_layer.update()
        # Include objects that were initially excluded from the view layer.
        recorded = {o for o, *_ in object_state}
        for obj in view_layer.objects:
            if obj not in recorded:
                object_state.append((obj, obj.hide_render, obj.hide_viewport,
                                     obj.hide_get(), obj.select_get(), obj.hide_select))
            obj.hide_render = obj not in highs and obj != low
            obj.select_set(False)
        for obj in highs + [low]:
            obj.hide_viewport = False
            obj.hide_select = False
            obj.hide_set(False)
            obj.select_set(True)
        view_layer.objects.active = low
        view_layer.update()
        before = {'highs': {h.name: geometry_state(h) for h in highs}} if args.parts else \
            {'high': geometry_state(highs[0])}
        before['low'] = geometry_state(low, True)
        uv_layer.active_render = True
        # A shared high datablock must not be edited even temporarily.
        if any(h.data.users != 1 for h in highs):
            raise ValueError('High mesh data is shared: use an independent high working copy')
        high_neutral = neutral_material('High geometry normal source')
        for high in highs:
            high.data.materials.clear()
            high.data.materials.append(high_neutral)
            for polygon in high.data.polygons:
                polygon.material_index = 0
        # Alpha starts at 0 and the bake runs with margin 0 and no clear: texels the ray actually hit get alpha 1,
        # so misses inside UV islands are known instead of being hidden by Blender's margin fill.
        image = bpy.data.images.new(f'{low.name} high normal bake', args.resolution,
                                    args.resolution, alpha=True, float_buffer=True)
        image.colorspace_settings.name = 'Non-Color'
        image.pixels.foreach_set(np.zeros(args.resolution * args.resolution * 4, np.float32))
        # Copy every slot to avoid changing source/shared material node trees.
        if not low.data.materials:
            material = neutral_material(f'{low.name} neutral normal validation')
            created_materials.append(material)
            low.data.materials.append(material)
        else:
            for index, source in enumerate(original_low_materials):
                material = source.copy() if source else neutral_material(f'{low.name} material {index}')
                material.use_nodes = True
                created_materials.append(material)
                low.data.materials[index] = material
        for material in created_materials:
            shaders = [n for n in material.node_tree.nodes if n.type == 'BSDF_PRINCIPLED']
            if not shaders:
                raise ValueError(f'{material.name}: a Principled shader is required for normal hookup')
            nodes = material.node_tree.nodes
            node = nodes.new('ShaderNodeTexImage')
            node.name = 'Baked high normal'
            node.label = 'Geometry high to low | OpenGL'
            node.image = image
            for other in nodes:
                other.select = False
            node.select = True
            nodes.active = node
            bake_nodes.append((material, node, shaders))
        scene.render.engine = 'CYCLES'
        size = args.resolution
        combined = np.zeros(size * size * 4, np.float32) if args.parts else None
        cage_filled = np.zeros((size, size), bool)
        owned = np.zeros((size, size), bool)
        part_reports = []
        for index, pair in enumerate(pairs):
            if args.parts:
                # Only this part's high is selected and renderable: its rays cannot reach another layer.
                for high in highs:
                    high.hide_render = high != highs[index]
                    high.select_set(high == highs[index])
                image.pixels.foreach_set(np.zeros(size * size * 4, np.float32))
            bpy.ops.object.bake(type='NORMAL', use_selected_to_active=True, use_clear=False,
                                target='IMAGE_TEXTURES', save_mode='INTERNAL',
                                normal_space='TANGENT', normal_r='POS_X', normal_g='POS_Y', normal_b='POS_Z',
                                use_cage=False, cage_extrusion=pair['cage_extrusion'],
                                max_ray_distance=pair['ray_distance'], margin=0,
                                margin_type='EXTEND', uv_layer=uv_layer.name)
            if args.parts:
                # Keep only the texels of this part's own UV triangles (conservative square coverage).
                part_cover = uv_coverage(low.data, uv_layer, size, part_triangles[index])
                if (part_cover & owned).any():
                    raise ValueError(f'Part {pair["label"]} shares UV texels with another part')
                owned |= part_cover
                px = np.empty(size * size * 4, np.float32)
                image.pixels.foreach_get(px)
                px = px.reshape(size, size, 4)
                combined.reshape(size, size, 4)[part_cover] = px[part_cover]
                part_centre = uv_centre_coverage(low.data, uv_layer, size, part_triangles[index])
                part_hit = part_centre & (px[..., 3] > 0)
                fill = pair.get('cage_fill')
                if fill is not None:
                    # Second bake from Blender's own cage (low inflated along smooth vertex normals, rays toward the
                    # low point): it only fills centre texels of this part the straight ray missed, never hidden ones.
                    image.pixels.foreach_set(np.zeros(size * size * 4, np.float32))
                    bpy.ops.object.bake(type='NORMAL', use_selected_to_active=True, use_clear=False,
                                        target='IMAGE_TEXTURES', save_mode='INTERNAL',
                                        normal_space='TANGENT', normal_r='POS_X', normal_g='POS_Y', normal_b='POS_Z',
                                        use_cage=True, cage_object='', cage_extrusion=fill['extrusion'],
                                        max_ray_distance=fill['ray_distance'], margin=0,
                                        margin_type='EXTEND', uv_layer=uv_layer.name)
                    cage_px = np.empty(size * size * 4, np.float32)
                    image.pixels.foreach_get(cage_px)
                    cage_px = cage_px.reshape(size, size, 4)
                    cage_hit = part_centre & (cage_px[..., 3] > 0)
                    filled_here = part_centre & ~part_hit & cage_hit
                    if hidden is not None:
                        filled_here &= ~hidden
                    combined.reshape(size, size, 4)[filled_here] = cage_px[filled_here]
                    cage_filled |= filled_here
                    cage_z = cage_px[..., 2] * 2 - 1
                    flag_z = args.repair_min_z if args.repair_min_z is not None else 0.15
                    del cage_px
                report = {'label': pair['label'], 'value': pair['value'], 'high': pair['high'],
                          'cage_extrusion_world_units': pair['cage_extrusion'],
                          'ray_distance_world_units': pair['ray_distance'],
                          'low_triangles': int(len(part_triangles[index])), 'used_surface_texels': int(part_cover.sum()),
                          'baked_centre_texels': int(part_centre.sum()), 'centre_ray_hits': int(part_hit.sum()),
                          'centre_ray_misses': int((part_centre & ~part_hit).sum())}
                if hidden is not None:
                    report.update(hidden_centre_texels=int((part_centre & hidden).sum()),
                                  centre_ray_misses_outside_hidden=int((part_centre & ~part_hit & ~hidden).sum()))
                if fill is not None:
                    misses_before = int((part_centre & ~part_hit).sum())
                    report.update(centre_ray_misses_before_cage_fill=misses_before,
                                  centre_ray_misses_after_cage_fill=misses_before - int(filled_here.sum()))
                    report.update(cage_fill={'extrusion_world_units': fill['extrusion'],
                                             'ray_distance_world_units': fill['ray_distance'],
                                             'cage': 'Blender cage from the low (smooth vertex normals), no cage object',
                                             'centre_hits_cage_bake': int(cage_hit.sum()),
                                             'cage_filled': int(filled_here.sum()),
                                             'cage_filled_flagged_z': int((filled_here & (cage_z < flag_z)).sum()),
                                             'cage_filled_inverted_z_lt_0': int((filled_here & (cage_z < 0)).sum()),
                                             'flag_min_z': flag_z})
                    del cage_hit, filled_here, cage_z
                part_reports.append(report)
                del px, part_cover, part_centre, part_hit
        if args.parts:
            image.pixels.foreach_set(combined)
            del combined
        covered = uv_coverage(low.data, uv_layer, args.resolution)
        if args.parts and (owned != covered).any():
            raise RuntimeError('Part coverage does not add up to the low UV coverage')
        del owned
        centre = uv_centre_coverage(low.data, uv_layer, args.resolution)
        hidden_report = None  # set below; hidden-mask evidence proves identity only (see docstring)
        if hidden is not None:
            hidden_report = {'png': str(hidden_path), 'sha256': hidden_sha, 'evidence_json': str(evidence_path),
                             'evidence_sha256': hashlib.sha256(evidence_path.read_bytes()).hexdigest(),
                             'texels_in_used_surface': int((hidden & covered).sum()),
                             'texels_outside_used_surface_ignored': int((hidden & ~covered).sum()),
                             'meaning': 'buried low surface with no high to sample: flat on purpose, not baked'}
            hidden &= covered
        # RAW is the combined bake before any processing (RGB16 drops alpha: the hit mask goes to _coverage.png).
        raw_output = output.with_name(output.stem + '_raw.png')
        save_raw_png(image, raw_output)
        raw_record = {'png': str(raw_output), 'sha256': hashlib.sha256(raw_output.read_bytes()).hexdigest(),
                      'meaning': 'bake as returned by Blender (margin 0, alpha-0 start), before hits/hidden/margin/'
                                 'repair processing; texels without a hit are 0'}
        ray = apply_hits_and_margin(image, covered, centre, args.margin, hidden)
        masks = ray.pop('_masks')
        del centre
        # The raw PNG drops alpha: keep which texels the ray hit, which Blender bakes and the used surface.
        coverage_output = output.with_name(output.stem + '_coverage.png')
        save_flags_png(coverage_output, masks['ray_hit'], masks['centre'], covered)
        coverage_record = {'png': str(coverage_output),
                           'sha256': hashlib.sha256(coverage_output.read_bytes()).hexdigest(),
                           'channels': 'R: ray hit as baked (alpha > 0, before --hidden-mask); G: pixel-centre '
                                       'coverage (texels Blender bakes); B: conservative SAT coverage (used surface)'}
        repaired = invalid = changed = None
        if args.repair_min_z is not None:
            mask_output = output.with_name(output.stem + '_invalid_mask.png')
            invalid, changed, repaired = repair_invalid(image, args.repair_min_z, covered, args.repair_scope)
            save_mask_png(invalid, changed, covered, mask_output, masks['used_miss'], masks['hidden'],
                          masks['ring_extended'], masks['ring_flat'])
            repaired.update(min_tangent_z=args.repair_min_z, threshold_meaning='inspection heuristic, not invalidity',
                            raw_png=str(raw_output), raw_sha256=raw_record['sha256'],
                            mask_png=str(mask_output), mask_sha256=hashlib.sha256(mask_output.read_bytes()).hexdigest(),
                            used_surface_texels=int(covered.sum()), coverage='conservative pixel-square (SAT)')
        summary = used_surface_summary(covered, masks, changed, invalid)
        cage_record = None
        summary['baked_intact_cage_filled'] = int((cage_filled & covered & masks['hit']
                                                   & ~(changed if changed is not None else np.zeros_like(covered))).sum())
        summary['baked_intact_straight'] = summary['baked_intact'] - summary['baked_intact_cage_filled']
        summary['contains_cage_fill'] = bool(summary['baked_intact_cage_filled'])
        if summary['contains_cage_fill']:
            summary['fidelity_evidence'] += '_with_cage_fill'
            if invalid is not None:
                summary['cage_filled_flagged_z'] = int((cage_filled & covered & invalid).sum())
        if cage_filled.any():
            summary['baked_intact_cage_filled'] = int((cage_filled & covered & masks['hit']
                                                       & ~(changed if changed is not None else np.zeros_like(covered))).sum())
            summary['baked_intact_straight'] = summary['baked_intact'] - summary['baked_intact_cage_filled']
            cage_output = output.with_name(output.stem + '_cage_fill.png')
            save_flags_png(cage_output, cage_filled, cage_filled, cage_filled)
            cage_record = {'png': str(cage_output), 'sha256': hashlib.sha256(cage_output.read_bytes()).hexdigest(),
                           'texels': int(cage_filled.sum()),
                           'meaning': 'white: pixel-centre texels whose value comes from the cage_fill bake (straight ray '
                                      'missed, cage ray hit a front or back face of the part high)'}
        stages_output = output.with_name(output.stem + '_stages.png')
        repair_changed = changed if changed is not None else np.zeros_like(covered)
        save_flags_png(stages_output, covered & (masks['used_miss'] | masks['ring_flat'] | masks['hidden']),
                       masks['ring_extended'] | masks['padding_filled'], repair_changed)
        stages_record = {'png': str(stages_output), 'sha256': hashlib.sha256(stages_output.read_bytes()).hexdigest(),
                         'channels': 'R: used surface set flat (centre miss, edge ring without hit neighbour, '
                                     'hidden); G: extended from neighbours (edge ring inside the used surface, margin '
                                     'fill outside it); B: changed by --repair-min-z. Padding with none of R/G/B and '
                                     'no hit (_coverage.png R) was set flat (unreached by the margin)'}
        del repair_changed
        if repaired is not None:
            # The repair stage alone cannot see the flat fallbacks set before it: report the aggregate verdict.
            repaired.update(repair_stage_surface_modified=repaired['surface_modified'],
                            surface_modified=summary['surface_modified'],
                            fidelity_evidence=summary['fidelity_evidence'],
                            aggregate='see used_surface_summary')
        del invalid, changed, masks, covered
        save_raw_png(image, output)
        baked_png = bpy.data.images.load(str(output), check_existing=False)
        baked_png.name = f'{low.name} high normal OpenGL'
        baked_png.colorspace_settings.name = 'Non-Color'
        # Verify data values survived PNG serialization without a display transform.
        count = args.resolution * args.resolution * 4
        raw, loaded = np.empty(count, np.float32), np.empty(count, np.float32)
        image.pixels.foreach_get(raw)
        baked_png.pixels.foreach_get(loaded)
        max_error = float(np.max(np.abs(raw.reshape(-1, 4)[:, :3] - loaded.reshape(-1, 4)[:, :3])))
        del raw, loaded
        if max_error > 2.0 / 65535:
            raise RuntimeError(f'PNG normal value round-trip failed: max error {max_error}')
        baked_png.pack()
        for material, node, shaders in bake_nodes:
            node.image = baked_png
            normal = material.node_tree.nodes.new('ShaderNodeNormalMap')
            normal.name = 'Baked high normal tangent'
            normal.space = 'TANGENT'
            normal.uv_map = uv_layer.name
            normal.inputs['Strength'].default_value = 1
            material.node_tree.links.new(node.outputs['Color'], normal.inputs['Color'])
            for shader in shaders:
                for link in list(shader.inputs['Normal'].links):
                    material.node_tree.links.remove(link)
                material.node_tree.links.new(normal.outputs['Normal'], shader.inputs['Normal'])
        if before['low'] != geometry_state(low, True):
            raise RuntimeError('Bake changed authoritative low geometry or UV')
        success = True
    finally:
        # Restore the highs and all scene presentation state before an optional save.
        for high, materials, poly_materials in high_materials:
            high.data.materials.clear()
            for material in materials:
                high.data.materials.append(material)
            for polygon, material_index in zip(high.data.polygons, poly_materials):
                polygon.material_index = material_index
        if not success:
            low.data.materials.clear()
            for material in original_low_materials:
                low.data.materials.append(material)
            for polygon, material_index in zip(low.data.polygons, low_poly_materials):
                polygon.material_index = material_index
            if original_render_uv is not None:
                original_render_uv.active_render = True
            for material in created_materials:
                if material.users == 0:
                    bpy.data.materials.remove(material)
        if high_neutral is not None and high_neutral.users == 0:
            bpy.data.materials.remove(high_neutral)
        if image is not None and image.users == 0:
            bpy.data.images.remove(image)
        if not success and baked_png is not None and baked_png.users == 0:
            bpy.data.images.remove(baked_png)
        scene.render.engine = engine
        for obj, render, viewport, hidden, selected, hide_select in object_state:
            obj.hide_render = render
            obj.hide_viewport = viewport
            obj.hide_set(hidden)
            obj.select_set(selected)
            obj.hide_select = hide_select
        view_layer.objects.active = active
        for collection, render, viewport in collections:
            collection.hide_render, collection.hide_viewport = render, viewport
        for collection, excluded, hidden in reversed(layer_state):
            collection.exclude, collection.hide_viewport = excluded, hidden
        view_layer.update()
    after_high = {h.name: geometry_state(h) for h in highs} if args.parts else geometry_state(highs[0])
    if before['highs' if args.parts else 'high'] != after_high:
        raise RuntimeError('Bake changed authoritative high geometry')
    result = {
        'status': 'baked_pending_visual_fidelity_review', 'source_blend': source_blend,
        'source': before, 'normal_image': baked_png.name, 'normal_png': str(output),
        'normal_sha256': hashlib.sha256(output.read_bytes()).hexdigest(),
        'resolution': args.resolution, 'png_bit_depth': 16, 'colorspace': 'Non-Color',
        'normal_convention': 'OpenGL +X +Y +Z tangent', 'source_detail': 'geometry only; neutral high shader',
        'ray_distance_world_units': args.ray_distance, 'cage_extrusion_world_units': args.cage_extrusion,
        'scene_unit_scale_m': scene.unit_settings.scale_length, 'margin_px': args.margin,
        'margin_type': 'EXTEND', 'png_roundtrip_max_abs_error': max_error,
        'packed_png': True, 'low_normal_replaces_previous_chain': True,
        'ray_coverage': ray,
        'used_surface_summary': summary,
        'raw': raw_record,
        'coverage_png': coverage_record,
        'stages_png': stages_record,
        'invalid_texel_repair': repaired,
        'helper': {'path': str(Path(__file__).resolve()),
                   'sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                   'sha256_at_start': helper_sha_start},
        'binding': 'normal_png, raw, mask_png, coverage_png and stages_png belong to source.high/low geometry_sha256 and low uv_sha256 above',
        'uv_validation': 'precondition; this helper only checks active UV, bounds, sign and area',
        'fidelity_review': 'pending; successful bake does not approve fidelity or permit painting',
    }
    if args.parts:
        result.update(per_part={'part_attribute': args.part_attribute, 'parts': part_reports,
                                'parts_json_sha256': args.parts_sha256,
                                'part_assignment_sha256': part_assignment_sha,
                                'part_assignment_contract': 'FACE INT attribute values, int32 little-endian, face order',
                                'method': 'each low part baked from its own high only (others unselected and not '
                                          'renderable); part texels (conservative UV coverage) combined in one image'})
        result['ray_distance_world_units'] = result['cage_extrusion_world_units'] = 'per part (per_part.parts)'
        result['binding'] = result['binding'].replace('source.high/low', 'source.highs/low')
    if hidden_report is not None:
        result['hidden_mask'] = hidden_report
    if cage_record is not None:
        result['cage_fill_png'] = cage_record
    result['helper']['unchanged_during_job'] = result['helper']['sha256'] == helper_sha_start
    if args.save_blend:
        destination = Path(args.save_blend).resolve()
        destination.parent.mkdir(parents=True, exist_ok=True)
        bpy.context.preferences.filepaths.save_version = 0
        bpy.context.preferences.filepaths.file_preview_type = 'NONE'
        bpy.ops.wm.save_as_mainfile(filepath=str(destination))
        result['saved_blend'] = str(destination)
    if args.report:
        report_path = Path(args.report).resolve()
        report = json.loads(report_path.read_text(encoding='utf8')) if report_path.exists() else {}
        report['normal_bake'] = result
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf8')
    print('NORMAL_BAKE_COMPLETE', json.dumps(result, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()
