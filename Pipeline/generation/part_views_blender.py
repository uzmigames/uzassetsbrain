"""Inside Blender (headless, --factory-startup): clay views of a part high from known orthographic cameras.

blender -b --factory-startup --python Pipeline/generation/part_views_blender.py -- --high HIGH.blend|SPEC.json --object Mesh_0
        --out DIR --views front back left right three_quarter top bottom [--resolution 1254] [--margin 1.12]
A SPEC.json names the high as {"high": "<path relative to the repository>"}, so a registered production high is only
read, never named on a command line that could write it.

Writes DIR/<view>.png (flat studio clay on a black background, the colour-ID convention) and DIR/cameras.json with
every camera (location, look direction, up, orthographic scale, resolution) so that an image painted over a view can
be projected back onto the mesh exactly. Directions follow the part high importer: front looks from -Y, left from +X
(the character's left), three_quarter from (+X, -Y). The high file is opened read-only and never saved.
"""
import argparse
import json
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

VIEWS = {'front': (0, -1, 0), 'back': (0, 1, 0), 'left': (1, 0, 0), 'right': (-1, 0, 0),
         'three_quarter': (1, -1, 0), 'top': (0, 0, 1), 'bottom': (0, 0, -1)}


def arguments():
    p = argparse.ArgumentParser()
    p.add_argument('--high', required=True)
    p.add_argument('--object', default='Mesh_0')
    p.add_argument('--out', required=True)
    p.add_argument('--views', nargs='+', default=list(VIEWS), choices=list(VIEWS))
    p.add_argument('--resolution', type=int, default=1254)
    p.add_argument('--margin', type=float, default=1.12)
    return p.parse_args(sys.argv[sys.argv.index('--') + 1:])


def high_path(arg):
    path = Path(arg).resolve()
    if path.suffix.lower() == '.json':
        root = Path(__file__).resolve().parents[2]
        path = (root / json.loads(path.read_text(encoding='utf-8'))['high']).resolve()
    return path


def up_for(direction):
    """World up of the image: +Z for horizontal views; +Y (the back) for the top and bottom views."""
    return (0.0, 1.0, 0.0) if abs(direction[2]) > 0.9 else (0.0, 0.0, 1.0)


def main():
    a = arguments()
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    high = high_path(a.high)
    bpy.ops.wm.open_mainfile(filepath=str(high), load_ui=False)
    ob = bpy.data.objects[a.object]
    for other in bpy.data.objects:
        if other.type == 'MESH':
            other.hide_render = other is not ob
    co = np.empty(len(ob.data.vertices) * 3)
    ob.data.vertices.foreach_get('co', co)
    m = np.array(ob.matrix_world)
    w = co.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]
    lo, hi = w.min(0), w.max(0)
    centre = Vector(((lo + hi) / 2).tolist())
    radius = float(np.linalg.norm(hi - lo)) / 2
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_WORKBENCH'
    scene.display.shading.light = 'STUDIO'
    scene.display.shading.color_type = 'SINGLE'
    scene.display.shading.single_color = (0.8, 0.8, 0.8)
    scene.world = scene.world or bpy.data.worlds.new('World')
    scene.world.color = (0, 0, 0)
    scene.render.film_transparent = False
    scene.render.resolution_x = scene.render.resolution_y = a.resolution
    scene.view_settings.view_transform = 'Standard'
    cam = bpy.data.objects.new('ViewCam', bpy.data.cameras.new('ViewCam'))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.type = 'ORTHO'
    cameras = {}
    for name in a.views:
        d = Vector(VIEWS[name]).normalized()          # from the centre toward the camera
        f = -d                                         # the camera looks along f
        right = f.cross(Vector(up_for(VIEWS[name]))).normalized()
        up = right.cross(f).normalized()
        # orthographic extent: the projected bounding box of every vertex on the image axes
        rel = w - np.array(centre[:])
        u = rel @ np.array(right[:]); v = rel @ np.array(up[:])
        extent = max(u.max() - u.min(), v.max() - v.min()) * a.margin
        cam.data.ortho_scale = extent
        rot = Matrix((right, up, -f)).transposed()
        cam.matrix_world = Matrix.Translation(centre + d * (radius * 4 + 1.0)) @ rot.to_4x4()
        bpy.context.view_layer.update()
        cameras[name] = {'location': list(cam.matrix_world.translation), 'forward': list(f), 'right': list(right),
                         'up': list(up), 'ortho_scale': extent, 'resolution': [a.resolution, a.resolution],
                         'centre': list(centre)}
        scene.render.filepath = str(out / f'{name}.png')
        bpy.ops.render.render(write_still=True)
    (out / 'cameras.json').write_text(json.dumps({'schema': 'part-views-v1', 'high': str(high),
                                                 'object': a.object, 'views': cameras}, indent=1), encoding='utf-8')
    print('PART_VIEWS', out, list(cameras), flush=True)


main()
