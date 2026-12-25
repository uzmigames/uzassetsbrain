"""Headless UV/bake gate. See prepaint.md for the evidence and spec contracts.

python Pipeline/qa/gate_prepaint.py --spec PIECE/qa/prepaint-spec.json
Requires numpy, scipy and Pillow. Blender extraction is a separate read-only step.
"""
from __future__ import annotations

import argparse
import ast
import copy
import hashlib
import json
import math
import sys
from pathlib import Path
from types import SimpleNamespace as NS

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from covered_regions import surface_areas, validate_declarations
from texture_sets import authoring_budget, partition_sets, tile_offset, validate_sets

ROOT = Path(__file__).resolve().parents[2]
UV_TOOL = ROOT / 'Pipeline/uv/validate_uv_mesh.py'
BAKE_TOOL = ROOT / 'Pipeline/painting/bake_normal_pair.py'


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def write_json(path, value):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False) + '\n', encoding='utf8')


def shared_functions(path, names):
    """Load pure helpers without importing bpy or executing legacy report writes."""
    tree = ast.parse(path.read_text(encoding='utf8'))
    nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names]
    if {n.name for n in nodes} != set(names):
        raise RuntimeError(f'Shared helper contract changed: {path}')
    namespace = {'np': np}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), 'exec'), namespace)
    return namespace


def mesh_adapter(mesh):
    indices = np.asarray(mesh['indices'], dtype=np.int32)
    uv = np.asarray(mesh['uv'], dtype=np.float64).reshape(-1, 3, 2)
    loops = np.arange(len(indices) * 3).reshape(-1, 3)
    polygons = [NS(index=i, loop_indices=ls.tolist()) for i, ls in enumerate(loops)]
    proxy = NS(polygons=polygons, loops=[NS(vertex_index=int(v)) for v in indices.ravel()],
               loop_triangles=[NS(loops=tuple(ls)) for ls in loops])
    layer = NS(data=[NS(uv=p) for p in uv.reshape(-1, 2)])
    return proxy, layer


def uv_audit(mesh, resolution):
    """Execute the original UV auditor's numerical body, never its bpy I/O/report write.

    Triangles become polygons in the adapter; corner tuples and shared vertex IDs
    preserve connectivity, winding and UV seams. Legacy numerical_gate_pass is
    retained as evidence only; decisions below use the frozen task spec.
    """
    proxy, _ = mesh_adapter(mesh)
    vertices = np.asarray(mesh['vertices'], dtype=np.float64)
    indices = np.asarray(mesh['indices'], dtype=np.int32)
    uv = np.asarray(mesh['uv'], dtype=np.float64)
    if not len(indices) or not np.isfinite(vertices).all() or not np.isfinite(uv).all():
        raise ValueError('Mesh must contain finite vertices and UV triangles')
    # Avoid unbounded broad-phase allocation for corrupt UV coordinates.
    if np.ptp(uv, axis=(0, 1)).max() > 4 or np.abs(uv).max() > 4:
        raise ValueError('Corrupt local UV bounds; partition declared UDIM sets before auditing')
    namespace = dict(np=np, hashlib=hashlib, math=math, m=proxy,
                     obj=NS(name=str(mesh.get('object', 'low'))), resolution=resolution, floor=None,
                     args=NS(material=None),  # the auditor body records its --material option
                     vertices=vertices, indices=indices, xyz=vertices[indices], uv=uv,
                     all_uv=uv.reshape(-1, 2), face_ids=np.arange(len(indices)))
    nodes, active = [], False
    for node in ast.parse(UV_TOOL.read_text(encoding='utf8')).body:
        if isinstance(node, ast.FunctionDef) and node.name == 'cross':
            active = True
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'path' for t in node.targets):
            break
        if active:
            nodes.append(node)
    if not nodes:
        raise RuntimeError('Shared UV auditor contract changed')
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(UV_TOOL), 'exec'), namespace)
    namespace['islands'] = np.array([namespace['find'](i) for i in range(len(indices))])
    return namespace


def coverage(mesh, resolution):
    helpers = shared_functions(BAKE_TOOL, ['triangle_uvs', 'uv_coverage', 'uv_centre_coverage'])
    proxy, layer = mesh_adapter(mesh)
    return (helpers['uv_centre_coverage'](proxy, layer, resolution),
            helpers['uv_coverage'](proxy, layer, resolution))


def density_summary(area3, area2, resolution, min_density, quant):
    valid = (area3 > 1e-14) & (np.abs(area2) > 1e-14)
    if not valid.any():
        return {'status': 'fail', 'reason': 'No non-degenerate triangles'}
    a, b = area3[valid], np.abs(area2[valid])
    d = np.sqrt(b / a) * resolution / 100
    return {'surface_m2': float(a.sum()), 'uv_area': float(b.sum()),
            'global_px_cm': float(np.sqrt(b.sum() / a.sum()) * resolution / 100),
            'min_px_cm': float(d.min()), 'p10_p50_p90_px_cm': quant(d, a, [.1, .5, .9]),
            'surface_fraction_below_min': float(a[d < min_density].sum() / a.sum()),
            'status': 'pass' if d.min() >= min_density else 'fail'}


def stack_padding(audit, declared_groups):
    """Padding to other charts; explicitly stacked charts share one footprint."""
    if not declared_groups:
        return audit['result']['island_gap_min_px'] / audit['result']['texture_px']
    arrays = audit['segment_arrays']
    roots = sorted(arrays)
    gap = 1.
    point_segment = audit['point_segment']
    for i, left in enumerate(roots):
        A = arrays[left]
        if not len(A):
            continue
        alo, ahi = A.reshape(-1, 2).min(0), A.reshape(-1, 2).max(0)
        for right in roots[i+1:]:
            if any({left, right}.issubset(group) for group in declared_groups):
                continue
            B = arrays[right]
            if not len(B):
                continue
            blo, bhi = B.reshape(-1, 2).min(0), B.reshape(-1, 2).max(0)
            bound = np.maximum(np.maximum(alo-bhi, blo-ahi), 0)
            if np.dot(bound, bound) >= gap * gap:
                continue
            a, b, c, d = A[:, 0, None], A[:, 1, None], B[None, :, 0], B[None, :, 1]
            gap = min(gap, float(point_segment(a, c, d).min()), float(point_segment(b, c, d).min()),
                      float(point_segment(c, a, b).min()), float(point_segment(d, a, b).min()))
    return gap


def verify_receipt(receipt, actual_paths, resolve, texture_set=None):
    """A bake-time receipt must bind high, evaluated low/UV/basis and every map."""
    if receipt.get('schema') != 'prepaint-bake-receipt-v1':
        raise ValueError('Unsupported bake receipt')
    expected = receipt['sha256']
    current, differences = {}, []
    if texture_set is not None and receipt.get('texture_set') != texture_set:
        differences.append('texture_set')
    for role, path in actual_paths.items():
        current[role] = sha(path)
        if expected.get(role) != current[role]:
            differences.append(role)
    high = receipt.get('high')
    if not high or not Path(resolve(high['path'])).is_file():
        differences.append('high_source_missing')
    else:
        current['high'] = sha(resolve(high['path']))
        if high.get('sha256') != current['high']:
            differences.append('high')
    for required in ['mesh', 'normal', 'hits', 'ao', 'ao_hits', 'raw', 'stages']:
        if required not in actual_paths:
            differences.append(required + '_missing')
    return {'matches': not differences, 'differences': differences, 'actual_sha256': current,
            'producer': receipt.get('producer', 'not declared')}


def concealed_texels(mesh, labels, spec):
    """Texels of faces the spec declares concealed under garments (spec['concealed']: a face attribute and its values,
    with the reason): their bake misses are counted and reported, not gated; every other texel is checked as before."""
    declaration = spec.get('concealed')
    if not declaration:
        return np.zeros(labels.shape, bool)
    faces = region_faces(mesh, declaration)
    return (labels >= 0) & faces[np.maximum(labels, 0)]


def region_faces(mesh, region):
    count = len(mesh['indices'])
    select = np.ones(count, bool)
    if 'attribute' in region:
        key = 'attr_' + region['attribute']
        if key not in mesh:
            raise ValueError(f'Region attribute missing: {key}')
        select &= np.isin(mesh[key], region['values'])
    if 'triangles' in region:
        select &= np.isin(np.arange(count), region['triangles'])
    centers = mesh['vertices'][mesh['indices']].mean(axis=1)
    for axis, limits in region.get('bounds_m', {}).items():
        column = centers[:, 'xyz'.index(axis)]
        select &= (column >= limits[0]) & (column < limits[1])
    return select


def load_map(path, row_origin='top', channels=None):
    path = Path(path)
    if path.suffix == '.npy':
        array = np.load(path).astype(np.float32)
    else:
        # Pillow truncates RGB16 PNGs. Reject that path unless a native reader exists.
        try:
            import cv2
        except ImportError:
            header = path.read_bytes()[:26]
            if header[:8] == b'\x89PNG\r\n\x1a\n' and header[24] == 16 and header[25] in [2, 6]:
                raise ValueError('RGB16 requires OpenCV or lossless NPY export through prepaint_blender.py')
            raw = np.asarray(Image.open(path))
        else:
            raw = cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_UNCHANGED)
            if raw is None:
                raise ValueError(f'Cannot read image: {path}')
            if raw.ndim == 3:
                raw = raw[..., [2, 1, 0, 3] if raw.shape[2] == 4 else [2, 1, 0]]
        scale = np.iinfo(raw.dtype).max if np.issubdtype(raw.dtype, np.integer) else 1
        if path.suffix.lower() == '.png':
            with path.open('rb') as stream:
                header = stream.read(26)
            scale = 2 ** header[24] - 1
        array = raw.astype(np.float32) / scale
    if row_origin == 'top':
        array = array[::-1].copy()
    elif row_origin != 'bottom':
        raise ValueError('row_origin must be top or bottom')
    if channels and (array.ndim != 3 or array.shape[2] < channels):
        raise ValueError(f'Expected {channels} channels: {path}')
    return array


def classify_ao(ao, hit, center, threshold):
    finite = np.isfinite(ao)
    low = center & finite & (ao <= threshold)
    return {'projection_miss': center & ~hit,
            'dark_miss': low & ~hit,
            'dark_hit_occlusion': low & hit,
            'invalid': center & (~finite | (ao < 0) | (ao > 1))}


def basis_audit(mesh):
    n, t, signs = mesh['normals'], mesh['tangents'], mesh['bitangent_sign']
    b = np.cross(n, t) * signs[..., None]
    basis = np.stack((t, b, n), axis=-1)
    finite = np.isfinite(basis).all(axis=(-1, -2))
    safe = np.where(finite[..., None, None], basis, 0)
    lengths = np.linalg.norm(safe, axis=-2)
    det = np.linalg.det(safe)
    bad = ~finite | (lengths.min(axis=-1) < .99) | (lengths.max(axis=-1) > 1.01)
    bad |= (np.abs(det) < .99) | (np.abs(np.sum(t * n, axis=-1)) > .01)
    bad |= ~np.isin(signs, [-1, 1])
    return {'bad_corners': int(bad.sum()), 'corners': int(bad.size),
            'negative_handed_corners': int((det < 0).sum()),
            'min_abs_determinant': float(np.abs(det).min())}, basis


def normal_sanity(normal, center, length_tolerance):
    vector = normal[..., :3] * 2 - 1
    finite = np.isfinite(vector).all(axis=-1)
    length = np.linalg.norm(vector, axis=-1)
    bad = center & (~finite | (np.abs(length - 1) > length_tolerance))
    bad |= center & ((normal[..., :3] < 0).any(axis=-1) | (normal[..., :3] > 1).any(axis=-1))
    return {'invalid_texels': int(bad.sum()), 'checked_texels': int(center.sum()),
            'inverted_z_texels': int((center & (vector[..., 2] < 0)).sum()),
            'length_p01_p50_p99': np.quantile(length[center & finite], [.01, .5, .99]).tolist()
            if (center & finite).any() else []}, bad


def raster_labels(mesh, resolution, face_values):
    """Pixel-centre triangle attribution; geometric coverage comes from shared baker."""
    out = np.full((resolution, resolution), -1, np.int32)
    for i, triangle in enumerate(mesh['uv'] * resolution):
        lo = np.maximum(np.floor(triangle.min(0)).astype(int), 0)
        hi = np.minimum(np.ceil(triangle.max(0)).astype(int), resolution)
        if (hi <= lo).any():
            continue
        matrix = np.column_stack((triangle[0] - triangle[2], triangle[1] - triangle[2]))
        if abs(np.linalg.det(matrix)) < 1e-15:
            continue
        xx, yy = np.meshgrid(np.arange(lo[0], hi[0]) + .5, np.arange(lo[1], hi[1]) + .5)
        weights = (np.stack((xx, yy), -1) - triangle[2]) @ np.linalg.inv(matrix).T
        inside = (weights.min(axis=-1) >= -1e-9) & (weights.sum(axis=-1) <= 1 + 1e-9)
        target = out[lo[1]:hi[1], lo[0]:hi[0]]
        target[inside] = face_values[i]
    return out


SEAM_INSETS_PX = (.5, 1.5, 2.5)


def seam_continuity(mesh, normal, hit, spec, face_sets=None, offsets=None, greens=None):
    """Compare decoded object-space normals, never RGB across rotated UV charts.

    Sample at matching geometric edge parameters, inset half a pixel; when that texel has
    no baked hit (an edge-ring texel whose centre lies outside the triangle, extended by
    the baker), step inward to 1.5 and 2.5 px, never past the face centroid. A sample is
    missing only when no texel within 2.5 px of the seam carries a hit (every pre-existing
    piece failed on the half-pixel texel alone: hat 3,962 of 8,190 samples). Hard normal
    edges are counted separately. Invalid/missed samples block completeness.
    """
    edges = {}
    for face, ids in enumerate(mesh['indices']):
        for a, b in ((0, 1), (1, 2), (2, 0)):
            if ids[a] > ids[b]:
                a, b = b, a
            edges.setdefault((int(ids[a]), int(ids[b])), []).append((face, a, b))
    multi = face_sets is not None
    resolution = None if multi else len(normal)
    basis_report, basis = basis_audit(mesh)
    angles, bad_points = [], []
    counters = dict(seam_edges=0, hard_edges_excluded=0, missing_samples=0, nonmanifold_edges=0)
    green = 1 if spec.get('green', '+Y') == '+Y' else -1
    for records in edges.values():
        if len(records) > 2:
            counters['nonmanifold_edges'] += 1
        if len(records) != 2:
            continue
        (f, a, b), (g, c, d) = records
        if multi and face_sets[f] == face_sets[g]:
            continue
        if not multi and np.allclose(mesh['uv'][f, [a, b]], mesh['uv'][g, [c, d]], atol=1e-7, rtol=0):
            continue
        counters['seam_edges'] += 1
        dot = np.sum(mesh['normals'][f, [a, b]] * mesh['normals'][g, [c, d]], axis=-1)
        if np.min(dot) < np.cos(np.deg2rad(spec['smooth_edge_degrees'])):
            counters['hard_edges_excluded'] += 1
            continue
        if multi and any(face_sets[face] < 0 or normal.get(int(face_sets[face])) is None or hit.get(int(face_sets[face])) is None for face in (f, g)):
            counters['missing_samples'] += 1
            continue
        sizes = [len(normal[int(face_sets[face])]) if multi else resolution for face in (f, g)]
        length = max(np.linalg.norm(mesh['uv'][f, b] - mesh['uv'][f, a]) * sizes[0],
                     np.linalg.norm(mesh['uv'][g, d] - mesh['uv'][g, c]) * sizes[1])
        steps = min(spec['max_samples_per_edge'], max(1, int(np.ceil(length))))
        for alpha in (np.arange(steps) + .5) / steps:
            world, sample_uv = [], []
            for face, start, end in records:
                set_id = int(face_sets[face]) if multi else None
                map_normal = normal[set_id] if multi else normal
                map_hit = hit[set_id] if multi else hit
                size = len(map_normal)
                offset_uv = offsets[set_id] if multi else np.zeros(2)
                face_uv = mesh['uv'][face] - offset_uv
                uv = (1 - alpha) * mesh['uv'][face, start] + alpha * mesh['uv'][face, end]
                uv = uv - offset_uv
                inward = face_uv.mean(axis=0) - uv
                reach = max(np.linalg.norm(inward) * size, 1e-12)        # pixels from the edge point to the centroid
                for inset in SEAM_INSETS_PX:
                    x, y = np.clip(np.floor((uv + inward * min(1, inset / reach)) * size).astype(int), 0, size - 1)
                    if map_hit[y, x]:
                        break
                sample_uv.append((int(x), int(y)))
                if not map_hit[y, x]:
                    break
                tangent = map_normal[y, x, :3] * 2 - 1
                tangent[1] *= (1 if greens[set_id] == '+Y' else -1) if multi else green
                frame = (1 - alpha) * basis[face, start] + alpha * basis[face, end]
                nn = frame[:, 2] / max(np.linalg.norm(frame[:, 2]), 1e-12)
                tt = frame[:, 0] - nn * np.dot(frame[:, 0], nn)
                tt /= max(np.linalg.norm(tt), 1e-12)
                bb = np.cross(nn, tt) * mesh['bitangent_sign'][face, start]
                decoded = np.column_stack((tt, bb, nn)) @ tangent
                world.append(decoded / max(np.linalg.norm(decoded), 1e-12))
            if len(world) != 2:
                counters['missing_samples'] += 1
                continue
            angle = float(np.rad2deg(np.arccos(np.clip(np.dot(*world), -1, 1))))
            angles.append(angle)
            if angle > spec['max_degrees']:
                bad_points.extend(sample_uv)
    counters.update(samples=len(angles), bad_samples=sum(x > spec['max_degrees'] for x in angles),
                    degrees_p50_p95_p99_max=np.quantile(angles, [.5, .95, .99, 1]).tolist() if angles else [])
    return counters, bad_points


def save_mask(path, mask):
    Image.fromarray((mask[::-1] * 255).astype(np.uint8)).save(path)


def review_atlas(out, name, array, title, legend):
    if array.ndim == 2:
        array = np.repeat(array[..., None], 3, axis=-1)
    image = Image.fromarray(np.uint8(np.clip(array[::-1], 0, 1) * 255))
    image.thumbnail((1000, 1000), Image.Resampling.NEAREST)
    board = Image.new('RGB', (max(1000, image.width), image.height + 68), '#191e25')
    board.paste(image, (0, 68))
    draw = ImageDraw.Draw(board)
    draw.text((14, 12), title, fill='white')
    draw.text((14, 36), legend, fill='#d1d8e0')
    path = out / (name + '.png')
    board.save(path)
    return str(path)


def review_mesh(out, mesh, face_colors, name, title, legend, cage_distance_m=None):
    """Fixed orthographic diagnostic views; no lighting/material acceptance claim."""
    vertices = mesh['vertices']
    tris = vertices[mesh['indices']]
    board = Image.new('RGB', (1440, 690), '#191e25')
    draw = ImageDraw.Draw(board)
    draw.text((14, 12), title, fill='white')
    draw.text((14, 34), legend, fill='#d1d8e0')
    middle = (vertices.min(axis=0) + vertices.max(axis=0)) / 2
    for view, (label, horizontal, depth, sign) in enumerate([
        ('front (-Y)', 0, 1, -1), ('back (+Y)', 0, 1, 1),
        ('left (-X)', 1, 0, -1), ('right (+X)', 1, 0, 1),
    ]):
        left = view * 360
        scale = min(310 / max(float(np.ptp(vertices[:, horizontal])), 1e-12),
                    540 / max(float(np.ptp(vertices[:, 2])), 1e-12))
        center = np.array([left + 180, 370])
        projected = np.stack(((tris[..., horizontal] - middle[horizontal]) * (1 if view in [0, 3] else -1),
                              middle[2] - tris[..., 2]), axis=-1) * scale + center
        order = np.argsort(tris[..., depth].mean(axis=1) * sign)
        for face in order:
            color = tuple(np.uint8(np.clip(face_colors[face], 0, 1) * 255))
            draw.polygon([tuple(p) for p in projected[face]], fill=color)
        if cage_distance_m is not None:
            # Spokes show declared straight-ray offset, not Blender's smooth cage mesh.
            centers = tris.mean(axis=1)
            normal = mesh['normals'].mean(axis=1)
            sample = np.linspace(0, len(tris) - 1, min(100, len(tris)), dtype=int)
            for face in sample:
                a = centers[face]
                b = a + normal[face] * cage_distance_m
                xy = np.array([[a[horizontal]-middle[horizontal], middle[2]-a[2]],
                               [b[horizontal]-middle[horizontal], middle[2]-b[2]]])
                xy[:, 0] *= 1 if view in [0, 3] else -1
                xy = xy * scale + center
                draw.line([tuple(p) for p in xy], fill='#f6ce55', width=1)
        draw.text((left + 14, 650), label, fill='white')
    path = out / (name + '.png')
    board.save(path)
    return str(path)


def validate_spec(spec):
    validate_declarations(spec.get('covered_regions', []))
    for name in ('geometry_gate', 'visual_gate'):
        if spec.get(name) not in (None, 'pass', 'fail', 'pending'):
            raise ValueError(name + ' must be pass, fail or pending')
    if spec.get('schema') != 'prepaint-spec-v1':
        raise ValueError('Unsupported spec schema')
    if spec['authoring_resolution'] < 32 or spec['authoring_resolution'] > 16384:
        raise ValueError('Invalid authoring resolution')
    uv = spec['uv']
    if uv.get('declared_stacks'):
        raise ValueError('Overlap is permitted across texture sets, not within an authoring set')
    occupancy = uv.get('target_occupancy', .75)
    if not np.isfinite(occupancy) or not 0 < occupancy <= 1:
        raise ValueError('target_occupancy must be in (0, 1]')
    if uv['min_density_px_cm'] < 30 and not spec.get('diagnostic_only'):
        raise ValueError('Production minimum density cannot be below 30 px/cm')
    for key in ['min_density_px_cm', 'max_surface_fraction_below_density', 'anisotropy_p90_max',
                'anisotropy_over_2_fraction_max', 'min_occupancy', 'max_overlap_pairs',
                'max_flips', 'max_zero_area']:
        if not np.isfinite(uv[key]) or uv[key] < 0:
            raise ValueError(f'Invalid UV tolerance: {key}')
    if not spec['regions'] or not uv['delivery_mips']:
        raise ValueError('Named regions and delivery mip levels are required')
    for level in uv['delivery_mips']:
        if level['resolution'] < 1 or level['level'] < 0 or level['level'] != int(level['level']):
            raise ValueError('Invalid delivery mip')
        if level['min_padding_per_side_px'] < 0:
            raise ValueError('Negative padding tolerance')
    if spec['bake']['normal']['basis'] != 'MikkTSpace' or spec['bake']['normal']['green'] not in ['+Y', '-Y']:
        raise ValueError('Declare MikkTSpace and +Y/OpenGL or -Y/DirectX')
    bake = spec['bake']
    for record in [bake.get('hits'), bake.get('ao', {}).get('hits')]:
        if record and (not record.get('cage') or not record.get('ray') or not record.get('provenance')):
            raise ValueError('Hit evidence requires declared cage, ray settings and provenance')
    if not spec.get('diagnostic_only') and any(uv[key] != 0 for key in ['max_overlap_pairs', 'max_flips', 'max_zero_area']):
        raise ValueError('Production cannot permit unintended overlap, undeclared flips or zero-area UV')
    for key in ['normal_length_tolerance', 'max_invalid_normal_texels', 'max_miss_texels', 'ao_low_threshold']:
        if not np.isfinite(bake[key]) or bake[key] < 0:
            raise ValueError('Invalid bake tolerance: ' + key)


def run(spec_path, *, _set_spec=None, _mesh=None):
    spec_path = Path(spec_path).resolve()
    spec_bytes = spec_path.read_bytes()
    spec = _set_spec if _set_spec is not None else json.loads(spec_bytes)
    if 'texture_sets' in spec:
        return run_texture_sets(spec_path, spec)
    validate_spec(spec)
    resolve = lambda p: (spec_path.parent / p).resolve() if not Path(p).is_absolute() else Path(p)
    out = resolve(spec['output'])
    out.mkdir(parents=True, exist_ok=True)
    spec_hash = hashlib.sha256(spec_bytes).hexdigest()
    # Written before any measurements; retained even if a later audit crashes.
    frozen = out / 'spec-at-run.json'
    if frozen.exists() and frozen.read_bytes() != spec_bytes:
        raise ValueError('Output directory belongs to a different spec; choose a new run directory')
    frozen.write_bytes(spec_bytes)
    mesh_path = resolve(spec['mesh'])
    mesh = load_mesh_npz(mesh_path) if _mesh is None else _mesh
    evidence = {'spec': {'path': str(spec_path), 'sha256': spec_hash},
                'mesh': {'path': str(mesh_path), 'sha256': sha(mesh_path)},
                'uv_tool_sha256': sha(UV_TOOL), 'bake_tool_sha256': sha(BAKE_TOOL),
                'validator_sha256': sha(__file__)}
    evidence['geometry_tool_sha256'] = {name: sha(Path(__file__).with_name(name)) for name in
                                       ('prepaint_geometry.py', 'covered_regions.py', 'gate_preservation.py', 'preservation_core.py')}
    checks = []

    def check(name, passes=None, **detail):
        checks.append(dict(check=name, status='pending' if passes is None else 'pass' if passes else 'fail', **detail))

    geometry = geometry_evidence(spec, mesh, resolve, evidence)
    if geometry:
        checks.extend(geometry['checks'])

    r = spec['authoring_resolution']
    audit = uv_audit(mesh, r)
    uv_result = audit['result']
    tol = spec['uv']
    reference = spec.get('reference')
    reference_density = None
    if reference:
        reference_path = resolve(reference['mask'])
        ref_mask = np.array(Image.open(reference_path).convert('L')) > 0
        yy, xx = np.where(ref_mask)
        extent = (xx.max() - xx.min() + 1) if reference['axis'] == 'x' else (yy.max() - yy.min() + 1)
        reference_density = float(extent / reference['physical_extent_mm'])
        evidence['reference'] = dict(path=str(reference_path), sha256=sha(reference_path),
                                     extent_pixels=int(extent), physical_extent_mm=reference['physical_extent_mm'],
                                     px_mm=reference_density, scale_source=reference['scale_source'])
    minimum = max(tol['min_density_px_cm'], (reference_density or 0) * 10)
    budget = authoring_budget(mesh, max(30, minimum), tol.get('target_occupancy', .75))
    islands = []
    for island in np.unique(audit['islands']):
        mask = audit['islands'] == island
        entry = density_summary(audit['area3'][mask], audit['area2'][mask], r, minimum, audit['quant'])
        entry.update(island=int(island), triangles=int(mask.sum()))
        islands.append(entry)
    regions, region_masks = [], []
    assigned = np.zeros(len(mesh['indices']), bool)
    for region in spec['regions']:
        mask = region_faces(mesh, region)
        region_masks.append(mask)
        assigned |= mask
        entry = density_summary(audit['area3'][mask], audit['area2'][mask], r, minimum, audit['quant'])
        entry.update(name=region['name'], visible=region.get('visible', True), triangles=int(mask.sum()))
        if mask.any():
            entry['status'] = 'pass' if entry['surface_fraction_below_min'] <= tol['max_surface_fraction_below_density'] else 'fail'
        regions.append(entry)
    check('uv.region_coverage', bool(assigned.all()), unassigned_triangles=int((~assigned).sum()))
    check('uv.density', all(x['status'] == 'pass' for x in regions),
          required_px_cm=minimum, authoring_resolution=r, reference_px_mm=reference_density,
          failing_regions=[x['name'] for x in regions if x['status'] != 'pass'])
    visible_faces = np.ones(len(mesh['indices']), bool)
    visible_islands = set(audit['islands'][visible_faces].tolist())
    check('uv.island_density', all(x['surface_fraction_below_min'] <= tol['max_surface_fraction_below_density']
          for x in islands if x['island'] in visible_islands and 'surface_fraction_below_min' in x),
          failing_islands=[x['island'] for x in islands if x['island'] in visible_islands and x['status'] != 'pass'])
    declared = [set(x['islands']) for x in tol.get('declared_stacks', []) if x.get('reason')]
    allowed_flips = set(tol.get('declared_mirrored_islands', []))
    unexpected = [p for p in audit['overlap'] if not any(
        audit['islands'][p[0]] != audit['islands'][p[1]] and
        {int(audit['islands'][p[0]]), int(audit['islands'][p[1]])}.issubset(group) for group in declared)]
    check('uv.overlap', len(unexpected) <= tol['max_overlap_pairs'],
          unintended_pairs=len(unexpected), declared_pairs=len(audit['overlap']) - len(unexpected), examples=unexpected[:32])
    flips = (audit['area2'] < -1e-12) & ~np.isin(audit['islands'], list(allowed_flips))
    check('uv.flips', int(flips.sum()) <= tol['max_flips'], undeclared_flipped_triangles=int(flips.sum()))
    check('uv.zero_area', uv_result['uv_zero_area_triangles'] <= tol['max_zero_area'] and bool(audit['valid'].all()),
          uv_zero_area_triangles=uv_result['uv_zero_area_triangles'], invalid_3d_or_uv_triangles=int((~audit['valid']).sum()))
    check('uv.bounds', uv_result['uv_outside_unit_square_triangles'] == 0,
          triangles_outside=uv_result['uv_outside_unit_square_triangles'])
    check('uv.anisotropy', uv_result['anisotropy_area_weighted_p50_p90_p95_p99'][1] <= tol['anisotropy_p90_max'] and
          uv_result['surface_fraction_anisotropy_over_2'] <= tol['anisotropy_over_2_fraction_max'],
          p50_p90_p95_p99=uv_result['anisotropy_area_weighted_p50_p90_p95_p99'],
          fraction_over_2=uv_result['surface_fraction_anisotropy_over_2'])
    diagnostic_resolution = min(r, 1024)
    center_small, _ = coverage(mesh, diagnostic_resolution)
    occupancy = float(center_small.mean())
    check('uv.occupancy', occupancy >= tol['min_occupancy'], raster_union_fraction=occupancy,
          raster_resolution=diagnostic_resolution, summed_triangle_area=uv_result['uv_occupancy'])
    gap_uv = stack_padding(audit, declared)
    for mip in tol['delivery_mips']:
        size = mip['resolution'] / 2 ** mip['level']
        gap = gap_uv * size
        border = uv_result['tile_border_min_px'] * size / r
        required = mip['min_padding_per_side_px']
        check('uv.padding', gap / 2 >= required and border >= required,
              delivery_resolution=mip['resolution'], mip_level=mip['level'], gap_px=gap,
              padding_per_side_px=gap / 2, border_px=border, required_px=required,
              method='Exact UV boundary clearance at declared mip; half gap per island. Declared stacks share a footprint.')
    density_faces = np.zeros(len(mesh['indices']))
    density_faces[audit['valid']] = audit['density']
    labels_small = raster_labels(mesh, diagnostic_resolution, np.arange(len(mesh['indices'])))
    density_image = np.zeros((*labels_small.shape, 3), np.float32)
    occupied = labels_small >= 0
    values = density_faces[np.maximum(labels_small, 0)]
    density_image[occupied & (values < minimum)] = (.95, .19, .12)
    density_image[occupied & (values >= minimum)] = (.15, .75, .42)
    reviews = [review_atlas(out, 'uv-density', density_image, f'{spec["piece"]}: UV density at {r}',
                           f'Red below {minimum:g} px/cm; green meets density. Diagnostic atlas; not artistic approval.')]
    colors = np.tile([.15, .75, .42], (len(mesh['indices']), 1))
    colors[density_faces < minimum] = [.95, .19, .12]
    reviews.append(review_mesh(out, mesh, colors, 'density-mesh', f'{spec["piece"]}: density on saved low',
                               f'Red below {minimum:g} px/cm at {r}. Orthographic diagnosis; not ref_match artistic approval.'))
    overlap_image = density_image * .22
    for face, other, area in unexpected:
        overlap_image[np.isin(labels_small, [face, other])] = (1, .1, .8)
    reviews.append(review_atlas(out, 'uv-overlap', overlap_image, 'Unintended overlaps', 'Magenta: participating triangles; exact clipping includes shared mesh vertices.'))
    try:
        basis, _ = basis_audit(mesh)
        check('bake.tangent_basis', basis['bad_corners'] == 0 and str(mesh.get('basis', '')) == 'MikkTSpace', **basis)
    except KeyError as exc:
        check('bake.tangent_basis', reason=f'Missing corner basis: {exc}')
    bake = spec['bake']
    receipt_paths = {'mesh': mesh_path}
    normal_record = bake['normal']
    normal_path = resolve(normal_record['path']) if normal_record.get('path') else None
    normal = load_map(normal_path, normal_record.get('row_origin', 'top'), 3) if normal_path else None
    if normal is None:
        check('bake.normal_sanity', reason='Normal map absent')
        check('bake.projection_hits', reason='Normal projection evidence absent')
        check('bake.seam_continuity', reason='Normal map absent')
    else:
        nr = normal.shape[0]
        if normal.shape[:2] != (nr, nr):
            raise ValueError('Each declared texture set requires a square map')
        evidence['normal'] = dict(path=str(normal_path), sha256=sha(normal_path), resolution=nr,
                                  green=normal_record['green'], basis=normal_record['basis'])
        receipt_paths['normal'] = normal_path
        check('bake.authoring_resolution', nr == r, actual=nr, declared=r)
        evidence['native_map_density'] = density_summary(audit['area3'], audit['area2'], nr, minimum, audit['quant'])
        center, covered = coverage(mesh, nr)
        sanity, invalid = normal_sanity(normal, center, bake['normal_length_tolerance'])
        check('bake.normal_sanity', sanity['invalid_texels'] <= bake['max_invalid_normal_texels'], **sanity)
        hits = None
        hit_record = bake.get('hits')
        if hit_record and hit_record.get('path'):
            hit_path = resolve(hit_record['path'])
            hit_array = load_map(hit_path, hit_record.get('row_origin', 'top'))
            if hit_array.ndim == 3:
                hit_array = hit_array[..., hit_record.get('channel', 0)]
            if hit_array.shape != center.shape:
                raise ValueError('Hit evidence resolution differs from normal map')
            # Supersampled opacity is a hit fraction: partially missed texels count.
            hits = hit_array >= hit_record['min_hit_value']
            labels_native = raster_labels(mesh, nr, np.arange(len(mesh['indices'])))
            hidden = concealed_texels(mesh, labels_native, spec)
            concealed_misses = int((center & ~hits & hidden).sum())
            misses = center & ~hits & ~hidden
            partial = center & (hit_array > 0) & ~hits & ~hidden
            regional_misses = []
            for definition, selection in zip(spec['regions'], region_masks):
                selected = (labels_native >= 0) & selection[np.maximum(labels_native, 0)]
                regional_misses.append(dict(name=definition['name'], center_texels=int(selected.sum()),
                                            miss_texels=int((selected & misses).sum())))
            check('bake.projection_hits', int(misses.sum()) <= bake['max_miss_texels'],
                  miss_texels=int(misses.sum()), partial_hit_texels=int(partial.sum()),
                  center_texels=int(center.sum()), edge_ring_texels=int((covered & ~center).sum()),
                  provenance=hit_record['provenance'], cage=hit_record.get('cage'), ray=hit_record.get('ray'),
                  regions=regional_misses, concealed_miss_texels=concealed_misses, concealed=spec.get('concealed'))
            evidence['hits'] = dict(path=str(hit_path), sha256=sha(hit_path))
            receipt_paths['hits'] = hit_path
            save_mask(out / 'projection-miss-mask.png', misses)
            diag = np.zeros((*center.shape, 3), np.float32)
            diag[covered & ~center] = (0, .45, .6)
            diag[center & hits] = (.18, .4, .24)
            diag[misses] = (1, .05, .04)
            reviews.append(review_atlas(out, 'bake-hits', diag, 'High-to-low projection', 'Red: missed/partial centre; green: hit; cyan: conservative edge ring, not a miss.'))
            miss_faces = np.bincount(labels_native[misses & (labels_native >= 0)], minlength=len(mesh['indices']))
            hit_colors = np.tile([.25, .4, .3], (len(mesh['indices']), 1))
            hit_colors[miss_faces > 0] = [1, .12, .05]
            cage = hit_record.get('cage', {})
            ray_spoke = cage.get('extrusion_m')
            if ray_spoke is None and 'front_relative' in cage:
                ray_spoke = cage['front_relative'] * float(np.ptp(mesh['vertices'], axis=0).max())
            reviews.append(review_mesh(out, mesh, hit_colors, 'projection-mesh', 'Projection misses on saved low',
                                       'Red triangles contain missed centres. Yellow: declared ray-start offset (where available).', ray_spoke))
        else:
            check('bake.projection_hits', reason='No per-texel hit evidence; darkness cannot replace it')
        binding = bake.get('binding')
        if binding:
            current_binding = {'mesh_sha256': sha(mesh_path), 'normal_sha256': sha(normal_path)}
            if hit_record and hit_record.get('path'):
                current_binding['hits_sha256'] = sha(resolve(hit_record['path']))
            check('bake.binding', all(binding.get(k) == v for k, v in current_binding.items()),
                  actual=current_binding, declared=binding,
                  note='Adapter manifest binding; historical source lineage is recorded separately.')
        elif not bake.get('receipt'):
            check('bake.binding', reason='Map-to-evaluated-mesh binding absent')
        raw_record, stage_record = bake.get('raw'), bake.get('stages')
        if raw_record and stage_record and hits is not None:
            raw_path, stage_path = resolve(raw_record['path']), resolve(stage_record['path'])
            raw = load_map(raw_path, raw_record.get('row_origin', 'top'), 3)
            stages = load_map(stage_path, stage_record.get('row_origin', 'top'), 3)
            if raw.shape[:2] != center.shape or stages.shape[:2] != center.shape:
                raise ValueError('Raw/stages resolution mismatch')
            modified = center & ((stages[..., 0] > .5) | (stages[..., 2] > .5))
            delta = np.max(np.abs(raw[..., :3] - normal[..., :3]), axis=-1)
            changed_hit = center & hits & (delta > 2 / 65535)
            check('bake.raw_stages', not modified.any() and not changed_hit.any(),
                  fallback_or_repaired_centres=int(modified.sum()), changed_hit_centres=int(changed_hit.sum()),
                  quantization_tolerance=2/65535)
            receipt_paths.update(raw=raw_path, stages=stage_path)
        else:
            check('bake.raw_stages', reason='Unprocessed normal and stage masks required to rule out repair on used surface')
        if hits is not None and all(k in mesh for k in ['normals', 'tangents', 'bitangent_sign']):
            seam_spec = dict(bake['seams'], green=normal_record['green'])
            seams, bad_points = seam_continuity(mesh, normal, hits, seam_spec)
            total = max(seams['samples'], 1)
            check('bake.seam_continuity', seams['bad_samples'] / total <= seam_spec['max_bad_fraction'] and
                  seams['missing_samples'] <= seam_spec['max_missing_samples'], **seams)
            seam_image = np.clip(normal[..., :3] * .45, 0, 1)
            for x, y in bad_points:
                seam_image[max(0, y-2):y+3, max(0, x-2):x+3] = (1, 0, .1)
            reviews.append(review_atlas(out, 'normal-seams', seam_image, 'Normal seam continuity in object space', 'Red: samples above fixed angle. Hard normal edges excluded and counted.'))
        else:
            check('bake.seam_continuity', reason='Hit mask and complete tangent basis required')
        ao_record = bake.get('ao')
        if ao_record and ao_record.get('path'):
            ao_path = resolve(ao_record['path'])
            ao = load_map(ao_path, ao_record.get('row_origin', 'top'))
            if ao.ndim == 3:
                ao = ao[..., 0]
            ao_hit_record = ao_record.get('hits', hit_record if ao_record.get('same_projection_as_normal') else None)
            if ao_hit_record:
                hp = resolve(ao_hit_record['path'])
                ah = load_map(hp, ao_hit_record.get('row_origin', 'top'))
                if ah.ndim == 3:
                    ah = ah[..., ao_hit_record.get('channel', 0)]
                acenter, _ = coverage(mesh, len(ao))
                if ah.shape != ao.shape or ao.shape != acenter.shape:
                    raise ValueError('AO and AO hit mask resolution mismatch')
                masks = classify_ao(ao, ah >= ao_hit_record['min_hit_value'], acenter, bake['ao_low_threshold'])
                ahidden = concealed_texels(mesh, raster_labels(mesh, len(ao), np.arange(len(mesh['indices']))), spec)
                concealed_ao = int((masks['projection_miss'] & ahidden).sum())
                masks = {name: (mask & ~ahidden if name in ('projection_miss', 'dark_miss') else mask) for name, mask in masks.items()}
                counts = {name: int(mask.sum()) for name, mask in masks.items()}
                counts['concealed_projection_miss'] = concealed_ao
                check('bake.ao_classification', counts['projection_miss'] <= bake['max_miss_texels'] and counts['invalid'] == 0,
                      **counts, low_threshold=bake['ao_low_threshold'],
                      rule='A dark hit is occlusion, never a miss. Hit evidence required regardless of AO value.')
                colors = np.repeat(np.clip(ao, 0, 1)[..., None] * .3, 3, axis=-1)
                colors[masks['projection_miss']] = (1, .08, .05)
                colors[masks['dark_hit_occlusion']] = (.05, .8, .95)
                reviews.append(review_atlas(out, 'ao-classification', colors, 'AO classified by projection evidence',
                                            'Red: projection miss; cyan: dark AO with successful ray (real occlusion).'))
                save_mask(out / 'ao-miss-mask.png', masks['projection_miss'])
                save_mask(out / 'ao-real-occlusion-mask.png', masks['dark_hit_occlusion'])
                evidence['ao'] = dict(path=str(ao_path), sha256=sha(ao_path), hit_sha256=sha(hp),
                                      hit_provenance=ao_hit_record['provenance'])
                receipt_paths.update(ao=ao_path, ao_hits=hp)
            else:
                check('bake.ao_classification', reason='AO-specific ray-hit data absent; normal hit data cannot be assumed equivalent')
        else:
            check('bake.ao_classification', reason='AO map absent')
    prerequisite = lambda name: {'pass': True, 'fail': False}.get(spec.get(name))
    check('geometry.prerequisite', prerequisite('geometry_gate'),
          declaration=spec.get('geometry_gate', 'not supplied'))
    check('visual.prerequisite', prerequisite('visual_gate'),
          declaration=spec.get('visual_gate', 'not supplied'), note='Technical diagnostics do not replace ref_match and checker review.')
    if bake.get('receipt'):
        receipt_path = resolve(bake['receipt'])
        receipt = json.loads(receipt_path.read_text(encoding='utf8'))
        receipt_result = verify_receipt(receipt, receipt_paths, resolve, spec.get('_texture_set_binding'))
        receipt_matches = receipt_result.pop('matches')
        check('bake.source_lineage', receipt_matches, **receipt_result)
        if not bake.get('binding'):
            check('bake.binding', receipt_matches, method='Bake-time receipt hashes cover evaluated mesh and every map')
        evidence['receipt'] = dict(path=str(receipt_path), sha256=sha(receipt_path))
    else:
        check('bake.source_lineage', reason='Bake-time receipt binding high/low/UV/basis/maps absent; historical adapters stay pending.')
    technical = [x for x in checks if not x['check'].endswith('.prerequisite')]
    status = lambda rows: 'fail' if any(x['status'] == 'fail' for x in rows) else 'pending' if any(x['status'] == 'pending' for x in rows) else 'pass'
    verdict = dict(schema='prepaint-verdict-v1', piece=spec['piece'], status=status(checks), technical_status=status(technical),
                   painting_allowed=status(checks) == 'pass' and not spec.get('diagnostic_only', False) and _set_spec is None,
                   checks=checks, uv=uv_result, islands=islands, regions=regions, evidence=evidence, review_images=reviews,
                   authoring_budget=budget, geometry=geometry,
                   density=density_summary(audit['area3'], audit['area2'], r, minimum, audit['quant']),
                   diagnostic_only=spec.get('diagnostic_only', False), limits=[
                       'One square map per declared material/UDIM set; numeric gate does not establish artistic acceptance.',
                       'Mip padding uses geometric clearance; does not certify any exporter-specific dilation/filter kernel.',
                       'Seams use nearest texels half a pixel inside matching smooth edges; subpixel islands can be undersampled.',
                       'Historical adapter bindings prove current copied inputs, not undocumented original bake provenance.'])
    if spec_path.read_bytes() != spec_bytes:
        raise RuntimeError('Spec changed during run; output is not a valid frozen-spec verdict')
    write_json(out / 'verdict.json', verdict)
    print(json.dumps({'status': verdict['status'], 'painting_allowed': verdict['painting_allowed'],
                      'failed': [x['check'] for x in checks if x['status'] == 'fail'], 'verdict': str(out / 'verdict.json')}))
    return verdict


def load_mesh_npz(path):
    with np.load(path, allow_pickle=False) as archive:
        mesh = {key: archive[key] for key in archive.files}
    vertices = mesh['vertices']
    indices = mesh.get('indices', mesh.get('triangles'))
    if (vertices.ndim != 2 or vertices.shape[1] != 3 or not np.isfinite(vertices).all() or
            indices is None or indices.ndim != 2 or indices.shape[1] != 3 or not len(indices) or
            not np.issubdtype(indices.dtype, np.integer) or indices.min() < 0 or indices.max() >= len(vertices)):
        raise ValueError('Invalid finite triangle mesh NPZ: ' + str(path))
    mesh['indices'] = indices
    return mesh


def geometry_evidence(spec, mesh, resolve, evidence):
    from prepaint_geometry import audit_high
    def load(path):
        source = resolve(path)
        evidence.setdefault('geometry_sources', []).append(dict(path=str(source), sha256=sha(source)))
        return load_mesh_npz(source)
    return audit_high(spec, mesh, load)


def merge_records(default, override):
    result = copy.deepcopy(default)
    for key, value in override.items():
        result[key] = merge_records(result[key], value) if isinstance(value, dict) and isinstance(result.get(key), dict) else copy.deepcopy(value)
    return result


def verdict_status(checks):
    return 'fail' if any(c['status'] == 'fail' for c in checks) else 'pending' if any(c['status'] == 'pending' for c in checks) else 'pass'


def run_texture_sets(spec_path, spec):
    validate_sets(spec['texture_sets'])
    validate_declarations(spec.get('covered_regions', []))
    raw = spec_path.read_bytes()
    resolve = lambda p: (spec_path.parent / p).resolve()
    out = resolve(spec['output'])
    out.mkdir(parents=True, exist_ok=True)
    frozen = out / 'spec-at-run.json'
    if frozen.exists() and frozen.read_bytes() != raw:
        raise ValueError('Output directory belongs to a different spec; choose a new run directory')
    frozen.write_bytes(raw)
    mesh = load_mesh_npz(resolve(spec['mesh']))
    partitions, face_sets, partition = partition_sets(mesh, spec['texture_sets'])
    evidence = dict(spec=dict(path=str(spec_path), sha256=sha(spec_path)),
                    mesh=dict(path=str(resolve(spec['mesh'])), sha256=sha(resolve(spec['mesh']))),
                    validator_sha256=sha(__file__), texture_sets_sha256=sha(Path(__file__).with_name('texture_sets.py')))
    checks = [dict(check='uv.texture_set_partition', **partition)]
    empty_regions = [region['name'] for region in spec['regions'] if not region_faces(mesh, region).any()]
    checks.append(dict(check='uv.region_definitions', status='fail' if empty_regions else 'pass', empty_regions=empty_regions))
    geometry = geometry_evidence(spec, mesh, resolve, evidence)
    if geometry:
        checks.extend(geometry['checks'])
    results, normals, hits, offsets, greens = [], {}, {}, {}, {}
    minimum = max(30, spec['uv']['min_density_px_cm'])
    areas = surface_areas(mesh)
    uv = mesh['uv']
    uv_area = abs((uv[:, 1, 0]-uv[:, 0, 0])*(uv[:, 2, 1]-uv[:, 0, 1]) -
                  (uv[:, 1, 1]-uv[:, 0, 1])*(uv[:, 2, 0]-uv[:, 0, 0])) / 2
    authoring_sizes = np.zeros(len(areas))
    for index, (item, part) in enumerate(partitions):
        child = copy.deepcopy(spec)
        for key in ('texture_sets', 'high_mesh', 'covered_regions', 'preservation'):
            child.pop(key, None)
        child.update(authoring_resolution=item['authoring_resolution'], output=str(out / f'set-{index:03d}'))
        child['uv']['delivery_mips'] = [dict(m, resolution=item['delivery_resolution']) for m in item.get('delivery_mips', spec['uv']['delivery_mips'])]
        child['bake'] = merge_records(spec['bake'], item.get('bake', {}))
        child['_texture_set_binding'] = {k: item[k] for k in ('name', 'material_slots', 'udim_tile') if k in item}
        validate_spec(child)
        if not len(part['indices']):
            continue
        source_ids = part['source_face_ids']
        child['regions'] = []
        for region in spec['regions']:
            selected = region_faces(mesh, region)[source_ids]
            if selected.any():
                child['regions'].append(dict(name=region['name'], visible=region.get('visible', True), triangles=np.flatnonzero(selected).tolist()))
        if not child['regions']:
            child['regions'] = [dict(name='undeclared region', triangles=[])]
        result = run(spec_path, _set_spec=child, _mesh=part)
        result.update(name=item['name'], material_slots=item.get('material_slots'), udim_tile=item.get('udim_tile', 1001),
                      authoring_resolution=item['authoring_resolution'], delivery_resolution=item['delivery_resolution'],
                      source_face_ids=source_ids.tolist())
        write_json(Path(child['output']) / 'verdict.json', result)
        results.append(result)
        checks.extend(dict(c, texture_set=item['name']) for c in result['checks'])
        minimum = max(minimum, next(c['required_px_cm'] for c in result['checks'] if c['check'] == 'uv.density'))
        authoring_sizes[source_ids] = item['authoring_resolution']
        normal_record = child['bake']['normal']
        hit_record = child['bake'].get('hits', {})
        if normal_record.get('path') and hit_record.get('path'):
            normals[index] = load_map(resolve(normal_record['path']), normal_record.get('row_origin', 'top'), 3)
            h = load_map(resolve(hit_record['path']), hit_record.get('row_origin', 'top'))
            hits[index] = (h[..., hit_record.get('channel', 0)] if h.ndim == 3 else h) >= hit_record['min_hit_value']
        offsets[index] = tile_offset(item.get('udim_tile', 1001))
        greens[index] = normal_record['green']
    if all(k in mesh for k in ('normals', 'tangents', 'bitangent_sign')):
        seam_spec = spec['bake']['seams']
        seams, _ = seam_continuity(mesh, normals, hits, seam_spec, face_sets, offsets, greens)
        passed = seams['bad_samples'] / max(seams['samples'], 1) <= seam_spec['max_bad_fraction'] and seams['missing_samples'] <= seam_spec['max_missing_samples']
        checks.append(dict(check='bake.cross_set_seam_continuity', status='pass' if passed else 'fail', **seams))
    else:
        checks.append(dict(check='bake.cross_set_seam_continuity', status='pending', reason='Complete tangent basis required'))
    def quant(values, weights, qs):
        order = np.argsort(values)
        return np.interp(np.asarray(qs)*weights.sum(), np.cumsum(weights[order]), values[order]).tolist()
    valid_area = areas > 1e-14
    weights = areas[valid_area]
    pixel_areas = uv_area[valid_area]*authoring_sizes[valid_area]**2
    densities = np.sqrt(pixel_areas/weights) / 100
    density = dict(surface_m2=float(weights.sum()), global_px_cm=float(np.sqrt(pixel_areas.sum()/weights.sum()) / 100),
                   min_px_cm=float(densities.min()), p10_p50_p90_px_cm=quant(densities, weights, [.1, .5, .9]),
                   surface_fraction_below_min=float(weights[densities < minimum].sum()/weights.sum()),
                   status='pass' if densities.min() >= minimum else 'fail')
    budget = authoring_budget(mesh, minimum, spec['uv'].get('target_occupancy', .75))
    evidence['geometry_tool_sha256'] = {name: sha(Path(__file__).with_name(name)) for name in
                                       ('prepaint_geometry.py', 'covered_regions.py', 'gate_preservation.py', 'preservation_core.py')}
    verdict = dict(schema='prepaint-verdict-v1', piece=spec['piece'], status=verdict_status(checks),
                   technical_status=verdict_status([c for c in checks if not c['check'].endswith('.prerequisite')]),
                   painting_allowed=verdict_status(checks) == 'pass' and not spec.get('diagnostic_only', False),
                   diagnostic_only=spec.get('diagnostic_only', False), checks=checks, texture_sets=results,
                   piece_summary=dict(declared_sets=len(partitions), audited_sets=len(results), triangles=len(areas),
                                      surface_m2=float(areas.sum()), density=density,
                                      occupancy_by_set={r['name']: next(c['raster_union_fraction'] for c in r['checks'] if c['check'] == 'uv.occupancy') for r in results}),
                   authoring_budget=budget, geometry=geometry, evidence=evidence,
                   review_images=[p for r in results for p in r['review_images']],
                   limits=['Density, overlap, occupancy and padding are scoped to one declared square material/UDIM set.',
                           'Cross-set seams compare decoded world normals; numeric evidence is not artistic approval.',
                           'Covered regions select complete high triangles conservatively; omitted high is never permission to ignore surviving low bake misses.',
                           '4K set count is an area lower bound at target occupancy, not a guaranteed packing solution.'])
    if spec_path.read_bytes() != raw:
        raise RuntimeError('Spec changed during run')
    write_json(out / 'verdict.json', verdict)
    print(json.dumps(dict(status=verdict['status'], painting_allowed=verdict['painting_allowed'], verdict=str(out / 'verdict.json'))))
    return verdict


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument('--spec')
    inputs.add_argument('--budget-mesh', help='Geometry NPZ; no UV needed for pre-unwrap 4K set budget')
    parser.add_argument('--target-occupancy', type=float, default=.75)
    parser.add_argument('--density-px-cm', type=float, default=30)
    args = parser.parse_args()
    try:
        if args.budget_mesh:
            print(json.dumps(authoring_budget(load_mesh_npz(args.budget_mesh), args.density_px_cm, args.target_occupancy), indent=2))
            return 0
        verdict = run(args.spec)
    except Exception as exc:
        print(f'PREPAINT_ERROR {type(exc).__name__}: {exc}', file=sys.stderr)
        try:
            path = Path(args.spec).resolve()
            spec = json.loads(path.read_text(encoding='utf8'))
            output = (path.parent / spec['output']).resolve()
            output.mkdir(parents=True, exist_ok=True)
            write_json(output / 'input-error.json', dict(schema='prepaint-verdict-v1', status='fail', painting_allowed=False,
                       error_type=type(exc).__name__, error=str(exc), spec_sha256=sha(path)))
        except Exception:
            pass
        return 2
    return 0 if verdict['painting_allowed'] else 1


if __name__ == '__main__':
    sys.exit(main())
