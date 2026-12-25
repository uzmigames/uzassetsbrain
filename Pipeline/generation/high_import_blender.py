"""Inside Blender (headless, --factory-startup): import a generated GLB as the high of a piece at the contract height,
measure it, save it and render the clay board next to the input images. Launched by Pipeline/generation/meshy_run.py:
  blender -b --factory-startup --python Pipeline/generation/high_import_blender.py -- --glb model.glb --out DIR --name body
          --height-m 1.76 --images F.png B.png S.png --views front back side
Normalisation (the clothed humanoid's e1_body.py, promoted): meshes joined into one object `High`, transforms applied, uniform
scale so the height equals --height-m, soles at z = 0, hip-level centre (the band at 50-56 % of the height) at the
origin, the face turned to -Y (the nose is the most forward point of the top 10 %).
Renders: Workbench clay, orthographic, portrait 1536 x 2048, the body at 92 % of the frame height (the base stage's
framing, so a rest-pose image and its clay render overlay), or at 92 % of the frame width in a view where the body is
wider than that (a quadruped in profile). The boards and the silhouette IoU are made by meshy_run.py
in system Python (Blender has no Pillow). Views: front (-Y side), back (+Y side), side (+X side), three_quarter
(45 degrees between front and the side). Closes: head, hands and feet at 4x framing. Writes DIR/high/<name>.blend,
DIR/high/import-report.json, DIR/review/clay-<view>.png and DIR/review/close-{head,hands,feet}.png. Never saves anything else.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector

FRAME_FILL = 0.92
RESOLUTION = (1536, 2048)
DISTANCE = 10.0
VIEW_CAMERAS = {'front': ((0, -1, 0), (math.pi / 2, 0, 0)), 'back': ((0, 1, 0), (math.pi / 2, 0, math.pi)),
                'side': ((1, 0, 0), (math.pi / 2, 0, math.pi / 2)),
                'three_quarter': ((math.sin(math.radians(45)), -math.cos(math.radians(45)), 0), (math.pi / 2, 0, math.radians(45)))}


def args():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument('--glb', required=True)
    parser.add_argument('--out', required=True)
    parser.add_argument('--name', required=True)
    parser.add_argument('--height-m', type=float, required=True)
    parser.add_argument('--images', nargs='+', required=True)
    parser.add_argument('--views', nargs='+', required=True)
    return parser.parse_args(argv)


def import_high(glb, height):
    bpy.ops.import_scene.gltf(filepath=glb)
    meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    bpy.ops.object.select_all(action='DESELECT')
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    bpy.ops.object.parent_clear(type='CLEAR_KEEP_TRANSFORM')
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for o in list(bpy.context.scene.objects):
        if o != ob:
            bpy.data.objects.remove(o)
    ob.name = ob.data.name = 'High'
    me = ob.data
    v = np.array([x.co for x in me.vertices], dtype=np.float64)
    raw_dims = (v.max(0) - v.min(0)).tolist()
    scale = height / (v[:, 2].max() - v[:, 2].min())
    v *= scale
    v[:, 2] -= v[:, 2].min()
    band = v[(v[:, 2] > 0.50 * height) & (v[:, 2] < 0.56 * height)]
    band = band[np.abs(band[:, 0] - np.median(band[:, 0])) < 0.2]
    centre = (band.min(0) + band.max(0)) / 2
    v[:, 0] -= centre[0]
    v[:, 1] -= centre[1]
    head = v[v[:, 2] > 0.90 * height]
    facing = '-Y' if abs(head[:, 1].min()) > abs(head[:, 1].max()) else '+Y'
    if facing == '+Y':
        v[:, 0] *= -1
        v[:, 1] *= -1
    me.vertices.foreach_set('co', v.ravel())
    me.update()
    return ob, {'raw_dims': raw_dims, 'scale_applied': scale, 'turned_to_minus_y': facing == '+Y'}


def measure(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    seen, islands = set(), []
    for vert in bm.verts:
        if vert.index in seen:
            continue
        stack, n = [vert], 0
        seen.add(vert.index)
        while stack:
            x = stack.pop()
            n += 1
            for e in x.link_edges:
                y = e.other_vert(x)
                if y.index not in seen:
                    seen.add(y.index)
                    stack.append(y)
        islands.append(n)
    out = {'vertices': len(bm.verts), 'triangles': sum(len(f.verts) - 2 for f in bm.faces), 'islands': len(islands),
           'largest_island_vertices': max(islands) if islands else 0,
           'non_manifold_edges': sum(1 for e in bm.edges if not e.is_manifold), 'boundary_edges': sum(1 for e in bm.edges if e.is_boundary)}
    bm.free()
    v = np.array([x.co for x in ob.data.vertices])
    out['bbox_m'] = {'min': v.min(0).round(4).tolist(), 'max': v.max(0).round(4).tolist()}
    out['height_m'] = round(float(v[:, 2].max() - v[:, 2].min()), 4)
    return out


def clay_scene(ob):
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_WORKBENCH'
    scene.display.shading.light = 'STUDIO'
    scene.display.shading.color_type = 'SINGLE'
    scene.display.shading.single_color = (0.62, 0.60, 0.58)
    scene.display.shading.show_cavity = True
    scene.render.resolution_x, scene.render.resolution_y = RESOLUTION
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.film_transparent = False
    scene.view_settings.view_transform = 'Standard'
    if scene.world is None:
        scene.world = bpy.data.worlds.new('World')
    scene.world.color = (0.72, 0.72, 0.73)
    camera_data = bpy.data.cameras.new('ClayCam')
    camera_data.type = 'ORTHO'
    camera_data.clip_end = 100
    camera = bpy.data.objects.new('ClayCam', camera_data)
    scene.collection.objects.link(camera)
    scene.camera = camera
    return camera


def render(camera, direction, rotation, centre, ortho_scale, path):
    camera.location = (centre.x + direction[0] * DISTANCE, centre.y + direction[1] * DISTANCE, centre.z + direction[2] * DISTANCE)
    camera.rotation_euler = rotation
    camera.data.ortho_scale = ortho_scale
    bpy.context.scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def main():
    a = args()
    out = Path(a.out)
    (out / 'high').mkdir(parents=True, exist_ok=True)
    (out / 'review').mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    ob, normalisation = import_high(a.glb, a.height_m)
    measures = measure(ob)
    v = np.array([x.co for x in ob.data.vertices])
    lo, hi = Vector(v.min(0)), Vector(v.max(0))
    centre = (lo + hi) / 2
    full_scale = (hi.z - lo.z) / FRAME_FILL
    camera = clay_scene(ob)
    renders = {}
    for image, view in zip(a.images, a.views):
        direction, rotation = VIEW_CAMERAS.get(view, VIEW_CAMERAS['front'])
        # a long subject (a quadruped in profile) is fitted by its width, so it is never cut; a standing humanoid
        # stays fitted by its height, as before
        width = 2 * np.abs(v[:, 0] * -direction[1] + v[:, 1] * direction[0]).max()
        view_scale = max(full_scale, width / FRAME_FILL * RESOLUTION[1] / RESOLUTION[0])
        render_path = out / 'review' / f'clay-{view}.png'
        render(camera, direction, rotation, Vector((0, 0, centre.z)), view_scale, render_path)
        renders[view] = {'image': image, 'render': str(render_path)}
    closes = {}
    for part, (z_lo, z_hi) in (('head', (0.85, 1.0)), ('hands', (0.38, 0.62)), ('feet', (0.0, 0.14))):
        direction, rotation = VIEW_CAMERAS['front']
        z = lo.z + (z_lo + z_hi) / 2 * (hi.z - lo.z)
        path = out / 'review' / f'close-{part}.png'
        render(camera, direction, rotation, Vector((0, 0, z)), full_scale / 4 if part != 'hands' else full_scale / 2, path)
        closes[part] = str(path)
    bpy.ops.wm.save_as_mainfile(filepath=str(out / 'high' / f'{a.name}.blend'), compress=True)
    report = {'glb': a.glb, 'blend': str(out / 'high' / f'{a.name}.blend'), 'normalisation': normalisation, 'measures': measures,
              'renders': renders, 'closes': closes, 'framing': {'resolution': RESOLUTION, 'fill': FRAME_FILL}}
    (out / 'high' / 'import-report.json').write_text(json.dumps(report, indent=1), encoding='utf8')
    print('IMPORT', json.dumps({'triangles': measures['triangles'], 'islands': measures['islands'], 'height_m': measures['height_m']}))


if __name__ == '__main__':
    main()
