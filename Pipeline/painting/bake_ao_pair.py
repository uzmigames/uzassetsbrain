"""Bake the high's ambient occlusion onto the low in Blender background (Cycles, selected to active), with the same
cage extrusion and ray distance as the normal bake of bake_normal_pair.py, so the B/C gate can take the AO's hit
record as `same_projection_as_normal` and still gets its own hit mask.

blender -b WORK.blend --factory-startup --python-exit-code 2 --python Pipeline/painting/bake_ao_pair.py -- --high HIGH --low LOW
    --output maps/SET_AO.png --resolution 4096 --ray-distance 0.02 --cage-extrusion 0.01 [--ao-distance 0.15]
    [--samples 64] [--margin 16] [--gpu] [--report R.json]

Writes <output> (16-bit RGB PNG, the occlusion in every channel, misses filled from the nearest hits inside --margin
texels), <output>_hits.png (8-bit RGB: R = a ray hit the high, G = pixel-centre on the used surface, B = used surface),
and the report: counts of used, hit and missed centre texels, the AO distribution on hits, the settings and the
SHA-256 of every file. Requires a UV-validated, topology-frozen low (no modifiers or shape keys) in the 0-1 tile.
Never saves the working file. Why: the stage gates ask for the high's AO on the low, checked for ray misses
(AGENTS.override.md -> Definition independent of the lighting); the prepaint gate needs per-texel hit evidence.
CATALOG_JSON_BEGIN
{
  "schema": 2,
  "id": "bake-ao-pair",
  "stages": ["bake"],
  "status": "candidate",
  "runtime": "Blender 5.2 headless (Cycles); bake_normal_pair.py helpers",
  "inputs": {"blend": "working file with the high and the frozen low", "high": "high object", "low": "low object (one set)", "cage": "ray distance and cage extrusion in metres"},
  "outputs": {"ao": "<output> 16-bit PNG", "hits": "<output>_hits.png", "report": "JSON"},
  "effects": {"files": "writes the maps and the report; the working file is not saved", "shared_app": false},
  "usage": "blender -b WORK.blend --factory-startup --python Pipeline/painting/bake_ao_pair.py -- --high High --low Body__Upper --output maps/Body__Upper_AO.png --resolution 4096 --ray-distance 0.02 --cage-extrusion 0.01",
  "archetypes": [],
  "limits": ["AO is baked by Cycles with --samples per texel; 4096 x 4096 at 64 samples is minutes on a GPU, longer on CPU",
             "The AO distance is a look parameter (0.15 m default), fixed by the recipe, not tuned per piece"]
}
CATALOG_JSON_END
"""
import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'render'))
from bake_normal_pair import save_raw_png, uv_centre_coverage, uv_coverage  # noqa: E402
import gpu_turn  # noqa: E402
from blender_render_standard import use_gpu  # noqa: E402


def arguments():
    parser = argparse.ArgumentParser()
    parser.add_argument('--high', required=True)
    parser.add_argument('--low', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--resolution', type=int, required=True)
    parser.add_argument('--ray-distance', type=float, required=True)
    parser.add_argument('--cage-extrusion', type=float, required=True)
    parser.add_argument('--ao-distance', type=float, default=0.15)
    parser.add_argument('--samples', type=int, default=64)
    parser.add_argument('--margin', type=int, default=16)
    parser.add_argument('--gpu', action='store_true')
    parser.add_argument('--report')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    if args.resolution < 32 or args.resolution > 16384 or args.ray_distance <= 0 or args.cage_extrusion < 0:
        parser.error('resolution 32-16384, ray distance > 0, cage extrusion >= 0')
    if Path(args.output).suffix.lower() != '.png':
        parser.error('--output must be a .png path')
    return args


def fill_margin(values, hits, margin):
    """Spread the hit texels' values into the misses, up to `margin` texels (nearest-neighbour growth)."""
    filled, known = values.copy(), hits.copy()
    for _ in range(margin):
        if known.all():
            break
        acc, count = np.zeros_like(filled), np.zeros(filled.shape, np.int32)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dy == 0 and dx == 0:
                    continue
                shifted = np.roll(np.roll(filled, dy, 0), dx, 1)
                shifted_known = np.roll(np.roll(known, dy, 0), dx, 1)
                acc += np.where(shifted_known, shifted, 0)
                count += shifted_known
        grow = ~known & (count > 0)
        filled[grow] = acc[grow] / count[grow]
        known |= grow
    return filled


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    args = arguments()
    scene, view_layer = bpy.context.scene, bpy.context.view_layer
    low, high = scene.objects.get(args.low), scene.objects.get(args.high)
    if low is None or high is None or low == high or low.type != 'MESH' or high.type != 'MESH':
        raise ValueError('--high and --low must name different meshes in the current scene')
    if low.modifiers or low.data.shape_keys:
        raise ValueError('Freeze low modifiers/shape keys first')
    uv_layer = low.data.uv_layers.active
    if uv_layer is None or not low.data.polygons:
        raise ValueError('Low needs polygons and an active validated UV map')
    uv = np.asarray([loop.uv[:] for loop in uv_layer.data])
    if not np.isfinite(uv).all() or (uv < -1e-6).any() or (uv > 1.000001).any():
        raise ValueError('Low UV must be finite and in the 0-1 tile')
    size = args.resolution
    output = Path(args.output).resolve()
    started = time.time()
    image = bpy.data.images.new('AO bake', size, size, alpha=True, float_buffer=True)
    image.colorspace_settings.name = 'Non-Color'
    image.pixels.foreach_set(np.zeros(size * size * 4, np.float32))
    material = bpy.data.materials.new('AO bake target')
    material.use_nodes = True
    node = material.node_tree.nodes.new('ShaderNodeTexImage')
    node.image = image
    material.node_tree.nodes.active = node
    original_materials = list(low.data.materials)
    original_indices = [p.material_index for p in low.data.polygons]
    low.data.materials.clear()
    low.data.materials.append(material)
    for p in low.data.polygons:
        p.material_index = 0
    engine = scene.render.engine
    try:
        scene.render.engine = 'CYCLES'
        device = use_gpu(scene) if args.gpu else 'CPU'
        print('AO_DEVICE', device, flush=True)
        scene.cycles.samples = args.samples
        scene.cycles.use_denoising = False
        if scene.world is None:
            scene.world = bpy.data.worlds.new('AO world')
        scene.world.light_settings.distance = args.ao_distance
        for o in view_layer.objects:
            o.hide_render = o not in (low, high)
            o.hide_set(o not in (low, high))
            o.select_set(o in (low, high))
        view_layer.objects.active = low
        gpu_turn.bake(type='AO', use_selected_to_active=True, use_clear=True, use_cage=False,
                            cage_extrusion=args.cage_extrusion, max_ray_distance=args.ray_distance, margin=0)
        pixels = np.empty(size * size * 4, np.float32)
        image.pixels.foreach_get(pixels)
        pixels = pixels.reshape(size, size, 4)
        ao, hits = pixels[..., 0], pixels[..., 3] > 0
        covered = uv_coverage(low.data, uv_layer, size)
        centre = uv_centre_coverage(low.data, uv_layer, size)
        misses = centre & ~hits
        filled = fill_margin(ao, hits, args.margin)
        out_px = np.empty((size, size, 4), np.float32)
        out_px[..., :3] = filled[..., None]
        out_px[..., 3] = 1.0
        out_image = bpy.data.images.new('AO out', size, size, alpha=True, float_buffer=True)
        out_image.colorspace_settings.name = 'Non-Color'
        out_image.pixels.foreach_set(out_px.ravel())
        save_raw_png(out_image, output)
        hit_px = np.zeros((size, size, 4), np.float32)
        hit_px[..., 0], hit_px[..., 1], hit_px[..., 2], hit_px[..., 3] = hits, centre, covered, 1.0
        hit_image = bpy.data.images.new('AO hits', size, size, alpha=True, float_buffer=True)
        hit_image.colorspace_settings.name = 'Non-Color'
        hit_image.pixels.foreach_set(hit_px.ravel())
        hits_path = output.with_name(output.stem + '_hits.png')
        save_raw_png(hit_image, hits_path)
        on_hits = ao[hits & centre]
        report = {'high': args.high, 'low': args.low, 'resolution': size, 'samples': args.samples, 'device': device, 'ao_distance_m': args.ao_distance,
                  'ray_distance_m': args.ray_distance, 'cage_extrusion_m': args.cage_extrusion, 'margin_px': args.margin,
                  'used_surface_texels': int(covered.sum()), 'centre_texels': int(centre.sum()), 'hit_centre_texels': int((hits & centre).sum()),
                  'miss_centre_texels': int(misses.sum()),
                  'ao_on_hits_p10_p50_p90': [round(float(np.percentile(on_hits, q)), 4) for q in (10, 50, 90)] if on_hits.size else None,
                  'files': {'ao': {'path': str(output), 'sha256': sha(output), 'row_origin': 'top'},
                            'hits': {'path': str(hits_path), 'sha256': sha(hits_path), 'row_origin': 'top', 'channel': 0}},
                  'seconds': round(time.time() - started, 1), 'row_origin': 'top', 'provenance': 'bake_ao_pair.py Cycles AO, selected to active, same cage and ray as the normal bake'}
        if args.report:
            Path(args.report).write_text(json.dumps(report, indent=1), encoding='utf8')
        print('AO_BAKE_COMPLETE', json.dumps(report), flush=True)
    finally:
        scene.render.engine = engine
        low.data.materials.clear()
        for m in original_materials:
            low.data.materials.append(m)
        for p, i in zip(low.data.polygons, original_indices):
            p.material_index = i
        bpy.data.materials.remove(material)


if __name__ == '__main__':
    main()
