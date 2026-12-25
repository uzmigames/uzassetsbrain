"""Inside Blender (headless, --factory-startup): the bake review renders, the high and the baked low under one light.

  blender -b --factory-startup --python Pipeline/painting/bake_review_blender.py -- --low LOW.blend --high HIGH.blend
          --maps DIR --prefix NAME --set Bone --out DIR/review/pairs

Launched by Pipeline/painting/toolbox_bake_stage.py after the bake wrote the set's Normal (OpenGL) and AO tiles as DIR/<prefix>_<set>_<udim>_{Normal,AO}.png. The low's faces of the set get one clay with the baked normal and the
baked AO multiplied into the clay colour; the high gets the same clay without maps. Both are rendered with the same
camera under the comparison standard's ref_match light (Pipeline/render/Render-Comparison-Standard.json, Cycles on
the GPU when there is one), so a relief the bake lost shows as a difference between the two renders of a pair.
Views: the high stage's closes (head, hands, feet: front, Pipeline/generation/high_import_blender.py framing), the head
in profile with closes of the muzzle and the jaw, the full side and three-quarter. Writes <out>/<view>-{high,low}.png (the stage composes the pairs) and
<out>/uv-triangles.npy, the set's UV triangles for the stage's coverage check.
"""
import argparse
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'Pipeline/render'))
import blender_render_standard as standard  # noqa: E402

SIZE = 1024
DISTANCE = 10.0
CAMERAS = {'front': ((0, -1, 0), (math.pi / 2, 0, 0)), 'side': ((1, 0, 0), (math.pi / 2, 0, math.pi / 2)),
           'three_quarter': ((math.sin(math.radians(45)), -math.cos(math.radians(45)), 0), (math.pi / 2, 0, math.radians(45))),
           'back': ((0, 1, 0), (math.pi / 2, 0, math.pi)), 'right': ((-1, 0, 0), (math.pi / 2, 0, -math.pi / 2)),
           'rear_three_quarter': ((math.sin(math.radians(45)), math.cos(math.radians(45)), 0),
                                  (math.pi / 2, 0, math.radians(135)))}


def args():
    p = argparse.ArgumentParser()
    p.add_argument('--low', required=True)
    p.add_argument('--high', required=True)
    p.add_argument('--maps', required=True)
    p.add_argument('--prefix', required=True)
    p.add_argument('--set', default='Bone')
    p.add_argument('--out', required=True)
    p.add_argument('--high-object', default='High', help='the high mesh object in --high (a fit endpoint: Mesh_0)')
    p.add_argument('--part', action='store_true',
                   help='a part (head, garment, eyes), not a standing body: eight views framed on its own bounds')
    return p.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])


def tiled(path_1001, colorspace):
    image = bpy.data.images.load(str(path_1001))
    image.source = 'TILED'                          # Blender finds the other <UDIM> tiles beside the 1001 file
    image.colorspace_settings.name = colorspace
    return image


def clay(name, normal=None, ao=None):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    bsdf.inputs['Base Color'].default_value = (0.62, 0.60, 0.58, 1)      # the high stage's clay colour
    bsdf.inputs['Roughness'].default_value = 0.6
    if ao is not None:
        tex, mix = nt.nodes.new('ShaderNodeTexImage'), nt.nodes.new('ShaderNodeMix')
        tex.image = ao
        mix.data_type, mix.blend_type = 'RGBA', 'MULTIPLY'
        mix.inputs['Factor'].default_value = 1.0
        mix.inputs['A'].default_value = (0.62, 0.60, 0.58, 1)
        nt.links.new(tex.outputs['Color'], mix.inputs['B'])
        nt.links.new(mix.outputs['Result'], bsdf.inputs['Base Color'])
    if normal is not None:
        tex, nm = nt.nodes.new('ShaderNodeTexImage'), nt.nodes.new('ShaderNodeNormalMap')
        tex.image = normal
        nt.links.new(tex.outputs['Color'], nm.inputs['Color'])
        nt.links.new(nm.outputs['Normal'], bsdf.inputs['Normal'])
    return mat


def main():
    a = args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=a.low)
    low = next(o for o in bpy.data.objects if o.type == 'MESH' and o.name.endswith('_Low'))
    for o in [o for o in bpy.data.objects if o is not low]:
        bpy.data.objects.remove(o, do_unlink=True)
    with bpy.data.libraries.load(a.high) as (src, dst):
        dst.objects = [a.high_object]
    high = dst.objects[0]
    if high is None:
        raise SystemExit(f'high has no object {a.high_object}')
    bpy.context.scene.collection.objects.link(high)
    bpy.context.view_layer.update()       # a fit endpoint saved outside any scene: matrix_world is stale until updated
    # only the baked set: the hair cards have no high and no bake
    keep = [i for i, m in enumerate(low.data.materials) if m and m.name == a.set]
    if not keep:
        raise SystemExit(f'low has no material {a.set}')
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(low.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index not in keep], context='FACES')
    bm.to_mesh(low.data)
    bm.free()
    # the UV triangles of the baked set, for the stage's coverage check (baked texels against the UV layout per tile)
    uv = low.data.uv_layers.active.data
    np.save(out / 'uv-triangles.npy', np.array([[uv[p.loop_indices[0]].uv[:], uv[p.loop_indices[i]].uv[:],
                                                  uv[p.loop_indices[i + 1]].uv[:]]
                                                 for p in low.data.polygons for i in range(1, len(p.loop_indices) - 1)]))
    maps = Path(a.maps)
    normal = tiled(maps / f'{a.prefix}_{a.set}_1001_Normal.png', 'Non-Color')
    ao = tiled(maps / f'{a.prefix}_{a.set}_1001_AO.png', 'Non-Color')
    print('TILES', len(normal.tiles), len(ao.tiles))
    low.data.materials.clear()
    low.data.materials.append(clay('BakeClay', normal, ao))
    high.data.materials.clear()
    high.data.materials.append(clay('HighClay'))

    scene = bpy.context.scene
    standard.apply(str(ROOT / 'Pipeline/render/Render-Comparison-Standard.json'), scene, preset='ref_match')
    print('DEVICE', standard.use_gpu(scene))
    scene.render.resolution_x = scene.render.resolution_y = SIZE
    cam_data = bpy.data.cameras.new('PairCam')
    cam_data.type, cam_data.clip_end = 'ORTHO', 100
    cam = bpy.data.objects.new('PairCam', cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam

    v = np.array([high.matrix_world @ x.co for x in high.data.vertices])
    lo, hi = v.min(0), v.max(0)
    h = hi[2] - lo[2]
    full = h / 0.92
    # the head in profile: the front fifth of the body's length above mid height (ears to muzzle; the face is at -Y)
    front = v[:, 1] < lo[1] + 0.2 * np.ptp(v[:, 1])
    top = v[front & (v[:, 2] > lo[2] + 0.5 * h)]
    if not len(top):  # a head carried below mid height: the whole front fifth
        top = v[front]
    head = (top.min(0) + top.max(0)) / 2
    head_extent = max(np.ptp(top[:, 1]), np.ptp(top[:, 2]))
    views = {'head': ('front', (0, 0, lo[2] + 0.925 * h), full / 4),
             'hands': ('front', (0, 0, lo[2] + 0.5 * h), full / 2),
             'feet': ('front', (0, 0, lo[2] + 0.07 * h), full / 4),
             'head-side': ('side', (0, head[1], head[2]), head_extent * 1.25),
             # closes of the head in profile, where the openings and the jaw read (bake review, attempt 11)
             'muzzle': ('side', (0, head[1] - 0.21 * head_extent * 1.25, head[2] - 0.31 * head_extent * 1.25),
                        head_extent * 1.25 * 0.35),
             'jaw': ('side', (0, head[1] + 0.08 * head_extent * 1.25, head[2] - 0.05 * head_extent * 1.25),
                     head_extent * 1.25 * 0.4),
             'side': ('side', (0, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2), max(np.ptp(v[:, 1]), h) / 0.92),
             'three_quarter': ('three_quarter', (0, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2), max(np.ptp(v[:, 1]), h) / 0.92)}
    if a.part:
        # body-framed views cut a head or a garment that does not stand at the origin:
        # six turnaround views on the part's bounds and two half-size closes of its centre (the face of a head)
        c = tuple((lo + hi) / 2)
        e = float(np.ptp(v, axis=0).max()) * 1.1
        views = {kind: (kind, c, e) for kind in ('front', 'back', 'side', 'right', 'three_quarter', 'rear_three_quarter')}
        views.update({'front-close': ('front', c, e / 2), 'side-close': ('side', c, e / 2)})
    for view, (kind, centre, scale) in views.items():
        direction, rotation = CAMERAS[kind]
        c = Vector(centre)
        cam.location = c + Vector(direction) * DISTANCE
        cam.rotation_euler = rotation
        cam_data.ortho_scale = scale
        for name, shown in (('high', high), ('low', low)):
            high.hide_render, low.hide_render = shown is not high, shown is not low
            scene.render.filepath = str(out / f'{view}-{name}.png')
            bpy.ops.render.render(write_still=True)
            print('RENDER', view, name)


if __name__ == '__main__':
    main()
