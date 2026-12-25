"""Rebuild garment trim from smooth panel guides without changing mesh or UV.

Run with NumPy, SciPy and Pillow. Required arguments: --low LOW.npz --raster
RASTER.npz --rim SIGNED_DISTANCE.npy --masks MASK_DIR --output SCRATCH_DIR
--recipe-json RECIPE.json. The low contains co, lt, lv and lining; raster contains
tri_id and P, both in the unflipped UV raster convention. Input masks are 16-bit
grayscale PNGs in image convention (vertically flipped relative to raster).

Recipe schema (all distances in the same physical units as co, normally meters):
  target_vertices: list of disjoint vertex-index lists, one per panel/region.
  settings: optional scalar settings from DEFAULTS below.
  target_settings: list matching target_vertices, each with optional settings
    overrides, min_original_distance_m, max_original_distance_m, and fades.
    A fade is {"axis": 2, "range": [low, high], "direction": "in" | "out"}.
    Fade values multiply; this expresses a soft spatial box without asset rules.
  exclusion_masks: optional mask names, e.g. ["M_hemband"], to protect existing
    finishes where the selected trim intersects them.

Outputs: M_band.png, M_embro.png, M_piping.png, trim_fields.npz and trim_recipe.json.
Only support_uv_image pixels are replaced, including their nearest-valid padding;
all other source mask values are preserved exactly. Fields are ordered by
raster["tri_id"] >= 0; support_uv_image is already in PNG orientation. Curve
metadata, input hashes and settings can be consolidated into the piece's report.
Use a temporary output directory and review front/back/close renders before import.

The method uses Euclidean distance to locally sampled smooth curves. Deep folds
and overlapping surfaces still require correctly selected panel/region supports.
Minimum curve length is a filter, not a semantic proof that holes were excluded.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt, gaussian_filter1d
from scipy.spatial import cKDTree


DEFAULTS = {
    'lining_threshold': .5,
    'smoothing_sigma_m': .025,
    'sample_spacing_m': .0008,
    'minimum_curve_length_m': .25,
    'closed_endpoint_tolerance_m': .003,
    'distance_correction_clip_m': None,
    'nearest_segment_candidates': 8,
    'trim_width_m': .022,
    'trim_outer_fade_fraction': [.90, 1.0],
    'edge_exclusion_m': [.004, .007],
    'outer_material_transition_m': [-.001, .0012],
    'embroidery_pitch_m': .021,
    'embroidery_line_fade': [.035, .085],
    'embroidery_wear_frequency': 38.,
    'embroidery_wear_octaves': 3,
    'embroidery_wear_seed': 51,
    'embroidery_wear_threshold': [.30, .55],
    'piping_offset_m': .020,
    'piping_half_width_fade_m': [.0009, .0024],
    'piping_edge_fade_m': [.001, .003],
    'piping_wear_floor': .70,
    'piping_wear_frequency_x': 610.,
    'piping_wear_frequency_z': 490.,
}


def smoothstep(a, b, x):
    if a == b:
        raise ValueError('Fade endpoints must differ')
    t = np.clip((x-a)/(b-a), 0, 1)
    return t*t*(3-2*t)


def hash3(ix, iy, iz, seed):
    with np.errstate(over='ignore'):
        h = (ix.astype(np.uint64)*np.uint64(374761393)
             + iy.astype(np.uint64)*np.uint64(668265263)
             + iz.astype(np.uint64)*np.uint64(2246822519)
             + np.uint64(seed)*np.uint64(3266489917)) & np.uint64(0xffffffff)
        h = ((h ^ (h >> np.uint64(13)))*np.uint64(1274126177)) & np.uint64(0xffffffff)
        h ^= h >> np.uint64(16)
    return (h & np.uint64(0xffff)).astype(np.float64)/65535.


def value_noise(p, frequency, seed):
    q = p*frequency+1000.; cell = np.floor(q).astype(np.int64)
    f = q-cell; u = f*f*(3-2*f); acc = np.zeros(len(p))
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = ((u[:, 0] if dx else 1-u[:, 0])
                     * (u[:, 1] if dy else 1-u[:, 1])
                     * (u[:, 2] if dz else 1-u[:, 2]))
                acc += w*hash3(cell[:, 0]+dx, cell[:, 1]+dy, cell[:, 2]+dz, seed)
    return acc


def fbm(p, frequency, octaves, seed):
    acc = np.zeros(len(p)); total = 0.; amplitude = 1.
    for octave in range(octaves):
        acc += amplitude*value_noise(p, frequency*2**octave, seed+octave*17)
        total += amplitude; amplitude *= .5
    return acc/total


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''):
            digest.update(block)
    return digest.hexdigest()


def spatial_fade(p, target):
    weight = np.ones(len(p))
    for fade in target.get('fades', []):
        axis = int(fade['axis']); bounds = fade['range']
        if axis not in (0, 1, 2) or len(bounds) != 2 or bounds[0] >= bounds[1]:
            raise ValueError('Each fade requires axis 0/1/2 and an ascending two-value range')
        f = smoothstep(*bounds, p[:, axis])
        direction = fade.get('direction', 'in')
        if direction not in ('in', 'out'):
            raise ValueError('Fade direction must be in or out')
        weight *= f if direction == 'in' else 1-f
    return weight


def extract_curves(co, triangles, lining, labels, settings, target_settings):
    points = []; keys = {}; links = []; link_labels = []
    threshold = settings['lining_threshold']
    for tri in triangles:
        labs = labels[tri]; labs = labs[labs >= 0]
        if not len(labs):
            continue
        label = int(np.bincount(labs).argmax()); ids = []
        for k in range(3):
            u, v = int(tri[k]), int(tri[(k+1) % 3])
            a, b = lining[u]-threshold, lining[v]-threshold
            if (a < 0) == (b < 0):
                continue
            key = tuple(sorted((u, v)))
            if key not in keys:
                keys[key] = len(points); t = a/(a-b)
                points.append((1-t)*co[u]+t*co[v])
            ids.append(keys[key])
        if len(ids) == 2:
            links.append(ids); link_labels.append(label)
    points = np.asarray(points); curves = {}; metadata = []
    for label, target in enumerate(target_settings):
        cfg = settings | target.get('settings', {}); graph = {}; curves[label] = []
        for (a, b), owner in zip(links, link_labels):
            if owner == label:
                graph.setdefault(a, []).append(b); graph.setdefault(b, []).append(a)
        if any(len(set(v)) > 2 for v in graph.values()):
            raise ValueError(f'Branching contour in target {label}; refine its selection')
        seen = set()
        for start in sorted(graph, key=lambda i: len(graph[i]) != 1):
            if start in seen:
                continue
            sequence = []; current = start
            while current not in seen:
                seen.add(current); sequence.append(current)
                nxt = [v for v in graph[current] if v not in seen]
                if not nxt:
                    break
                current = nxt[0]
            if len(sequence) < 3:
                continue
            p = points[sequence]
            arc = np.r_[0., np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
            keep = np.r_[True, np.diff(arc) > 1e-10]; p = p[keep]; arc = arc[keep]
            if len(p) < 3:
                continue
            length = float(arc[-1]); accepted = length > cfg['minimum_curve_length_m']
            record = {'target': label, 'length_m': length, 'accepted': accepted,
                      'source_points': p.tolist(), 'source_endpoints': p[[0, -1]].tolist()}
            if not accepted:
                record['reason'] = 'Below minimum curve length; inspect excluded contours for holes'
                metadata.append(record); continue
            samples = np.linspace(0, length, max(3, int(length/cfg['sample_spacing_m'])+1))
            q = np.stack([np.interp(samples, arc, p[:, k]) for k in range(3)], axis=1)
            closed = np.linalg.norm(q[0]-q[-1]) < cfg['closed_endpoint_tolerance_m']
            sigma = cfg['smoothing_sigma_m']/(samples[1]-samples[0])
            sm = gaussian_filter1d(q, sigma, axis=0, mode='wrap' if closed else 'nearest')
            if not closed:
                t = samples/length
                sm += (1-t[:, None])*(q[0]-sm[0])+t[:, None]*(q[-1]-sm[-1])
            record.update(closed=bool(closed), smoothed_endpoints=sm[[0, -1]].tolist(),
                          smoothed_points=sm.tolist(), smoothing_sigma_m=cfg['smoothing_sigma_m'])
            metadata.append(record); curves[label].append(sm)
    return curves, metadata


def segment_distance(p, curves, candidates):
    starts = np.concatenate([q[:-1] for q in curves]); ends = np.concatenate([q[1:] for q in curves])
    tree = cKDTree((starts+ends)*.5); result = np.empty(len(p))
    for offset in range(0, len(p), 40000):
        chunk = p[offset:offset+40000]
        _, idx = tree.query(chunk, k=min(candidates, len(starts)))
        if idx.ndim == 1:
            idx = idx[:, None]
        a = starts[idx]; ab = ends[idx]-a; ap = chunk[:, None, :]-a
        t = np.clip(np.sum(ap*ab, axis=2)/(np.sum(ab*ab, axis=2)+1e-12), 0, 1)
        result[offset:offset+len(chunk)] = np.linalg.norm(ap-t[..., None]*ab, axis=2).min(axis=1)
    return result


def load_mask(path, shape):
    with Image.open(path) as image:
        if image.mode not in ('I;16', 'I;16L', 'I;16B', 'I'):
            raise ValueError(f'Expected 16-bit grayscale PNG: {path}')
        values = np.asarray(image).copy()
    if values.shape != shape or values.min() < 0 or values.max() > 65535:
        raise ValueError(f'Mask dimensions or range do not match raster: {path}')
    return values.astype(np.uint16)


def run(args):
    recipe = json.loads(Path(args.recipe_json).read_text(encoding='utf-8-sig'))
    settings = DEFAULTS | recipe.get('settings', {})
    unknown = set(settings)-set(DEFAULTS)
    if unknown:
        raise ValueError(f'Unknown settings: {sorted(unknown)}')
    for key in ('smoothing_sigma_m', 'sample_spacing_m', 'trim_width_m', 'embroidery_pitch_m'):
        if settings[key] <= 0:
            raise ValueError(f'{key} must be positive')
    targets = recipe['target_vertices']; details = recipe.get('target_settings', [{} for _ in targets])
    if not targets or len(details) != len(targets):
        raise ValueError('target_settings must match the nonempty target_vertices list')
    low = np.load(args.low); raster = np.load(args.raster)
    co = low['co']; triangles = low['lv'][low['lt']]; labels = np.full(len(co), -1, np.int32)
    for label, target in enumerate(targets):
        indices = np.asarray(target, dtype=np.int64)
        if not len(indices) or indices.min() < 0 or indices.max() >= len(co):
            raise ValueError(f'Invalid target vertex indices: {label}')
        if np.any(labels[indices] >= 0):
            raise ValueError('Target vertex sets must be disjoint')
        labels[indices] = label
    curves, curve_metadata = extract_curves(co, triangles, low['lining'], labels, settings, details)
    valid = raster['tri_id'] >= 0; ti = raster['tri_id'][valid]; p = raster['P'][valid]
    rim = np.load(args.rim)
    if rim.shape != valid.shape or not valid.any():
        raise ValueError('Rim dimensions must match a nonempty raster')
    old = rim[valid]; new = old.copy(); blend = np.zeros(len(p))
    for label, target in enumerate(details):
        if not curves[label]:
            continue
        cfg = settings | target.get('settings', {})
        weight = spatial_fade(p, target)
        selected = (np.any(labels[triangles[ti]] == label, axis=1)
                    & (old > target.get('min_original_distance_m', 0.))
                    & (old < target.get('max_original_distance_m', .060)) & (weight > 0))
        idx = np.flatnonzero(selected)
        if not len(idx):
            continue
        distance = segment_distance(p[idx], curves[label], int(cfg['nearest_segment_candidates']))
        correction = distance-old[idx]; clip = cfg['distance_correction_clip_m']
        if clip is not None:
            if clip <= 0:
                raise ValueError('distance_correction_clip_m must be null or positive')
            correction = np.clip(correction, -clip, clip)
        new[idx] = old[idx]+weight[idx]*correction
        blend[idx] = np.maximum(blend[idx], weight[idx])
    support = new != old
    if not support.any():
        raise ValueError('No trim correction produced; inspect target selection and curve filters')
    masks = Path(args.masks); originals = {
        name: load_mask(masks/(name+'.png'), valid.shape) for name in ('M_band', 'M_embro', 'M_piping')}
    input_mask_hashes = {name: sha256(masks/(name+'.png')) for name in originals}
    exclusion = np.zeros(len(p))
    for name in recipe.get('exclusion_masks', []):
        exclusion = np.maximum(exclusion, load_mask(masks/(name+'.png'), valid.shape)[::-1][valid]/65535.)
        input_mask_hashes[name] = sha256(masks/(name+'.png'))
    outer = smoothstep(*settings['outer_material_transition_m'], old)
    band = (outer*(1-smoothstep(*settings['trim_outer_fade_fraction'], new/settings['trim_width_m']))
            * smoothstep(*settings['edge_exclusion_m'], new)*(1-exclusion))
    sig = np.clip(new/settings['trim_width_m'], 0, 1)
    zig = np.abs((p[:, 2]/settings['embroidery_pitch_m'] % 1)-.5)*2
    line1 = 1-smoothstep(*settings['embroidery_line_fade'], np.abs(sig-(.22+.56*zig)))
    line2 = 1-smoothstep(*settings['embroidery_line_fade'], np.abs(sig-(.78-.56*zig)))
    wear = smoothstep(*settings['embroidery_wear_threshold'], fbm(
        p.astype(float), settings['embroidery_wear_frequency'], int(settings['embroidery_wear_octaves']),
        int(settings['embroidery_wear_seed'])))
    embro = band*np.maximum(line1, line2)*wear
    # A nearby overlapping surface can share the same rim distance. Retain
    # the authored trim footprint so the new guide cannot paint that surface.
    base_band = originals['M_band'][::-1][valid]/65535.
    band = np.minimum(band, base_band)
    embro *= np.clip(base_band/.10, 0, 1)
    # Same spatial wear and line profile as the reviewed trim implementation.
    piping = ((1-smoothstep(*settings['piping_half_width_fade_m'], np.abs(new-settings['piping_offset_m'])))
              * smoothstep(*settings['piping_edge_fade_m'], old))
    floor = settings['piping_wear_floor']
    piping *= floor+(1-floor)*(.5+.5*np.sin(p[:, 0]*settings['piping_wear_frequency_x']
                                         + np.sin(p[:, 2]*settings['piping_wear_frequency_z'])))
    piping *= base_band
    base_piping = originals['M_piping'][::-1][valid]/65535.
    blend *= support; piping = base_piping*(1-blend)+piping*blend
    padding = distance_transform_edt(~valid, return_distances=False, return_indices=True)
    support_grid = np.zeros(valid.shape, bool); support_grid[valid] = support
    support_image = support_grid[padding[0], padding[1]][::-1]
    output = Path(args.output); output.mkdir(parents=True, exist_ok=True)
    for name, values in (('M_band', band), ('M_embro', embro), ('M_piping', piping)):
        grid = np.zeros(valid.shape, np.float32); grid[valid] = np.clip(values, 0, 1)
        image = grid[padding[0], padding[1]][::-1]
        quantized = originals[name].copy(); quantized[support_image] = np.uint16(image[support_image]*65535+.5)
        if np.any(quantized[~support_image] != originals[name][~support_image]):
            raise AssertionError('Output changed pixels outside the authorized support')
        Image.fromarray(quantized).save(output/(name+'.png'))
    np.savez_compressed(output/'trim_fields.npz', new_SD=new.astype(np.float32),
                        support_valid=support, support_uv_image=support_image, blend_valid=blend.astype(np.float32))
    report = recipe | {'method': 'Distance to smoothed panel boundary curves; mesh and UV unchanged',
                       'settings': settings, 'source_curves': curve_metadata,
                       'support_texels': int(support.sum()), 'support_pixels_with_padding': int(support_image.sum()),
                       'delta_quantiles_m': np.quantile((new-old)[support], [0, .05, .5, .95, 1]).tolist(),
                       'input_sha256': {name: sha256(path) for name, path in
                                        [('low', args.low), ('raster', args.raster), ('rim', args.rim),
                                         ('recipe', args.recipe_json)]},
                       'input_mask_sha256': input_mask_hashes,
                       'artistic_validation': 'pending: inspect holes, continuity, front/back and close views'}
    (output/'trim_recipe.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps({'support_texels': report['support_texels'],
                      'curve_counts': {label: len(value) for label, value in curves.items()},
                      'output': str(output)}, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ('low', 'raster', 'rim', 'masks', 'output', 'recipe-json'):
        parser.add_argument('--'+name, required=True)
    run(parser.parse_args())
