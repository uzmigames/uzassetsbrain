"""The same mesh under the same light with two sets of maps, whole and close: the look at a paint before and after. On the processor.
  blender -b --factory-startup --python prop_closeup_blender.py -- MESH.glb CAMERAS.json OUT_DIR LABEL=FOLDER[:PREFIX] ... [--size=1100x800] [--samples=48]
CAMERAS.json: {"name": [[target x, y, z], [way to the camera], distance in m, lens in mm]}; writes OUT_DIR/LABEL-name.png. FOLDER holds *_BaseColor.png, *_Normal.png, *_ORM.png; '-' keeps the maps of the GLB."""
import ctypes; ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1), 0x4000)       # below normal: somebody works on this machine
import json, sys
from pathlib import Path
import bpy
from mathutils import Vector
A = sys.argv[sys.argv.index('--') + 1:]; opt = dict(a[2:].split('=') for a in A if a.startswith('--')); mesh, cams, out, *sets = [a for a in A if not a.startswith('--')]
cams, out = json.loads(Path(cams).read_text()), Path(out).resolve(); out.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=str(Path(mesh).resolve())); sc = bpy.context.scene
for o in list(sc.objects):
    if o.type == 'MESH' and ('LOD' in o.name and 'LOD0' not in o.name or o.name.startswith('Ico')): bpy.data.objects.remove(o)
sc.render.engine = 'CYCLES'; c = sc.cycles; c.device = 'CPU'; c.samples = int(opt.get('samples', 48)); c.use_denoising = True; c.max_bounces = 4; sc.render.resolution_x, sc.render.resolution_y = map(int, opt.get('size', '1100x800').split('x'))
sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'; sc.view_settings.exposure = .55
w = sc.world = bpy.data.worlds.new('w'); w.use_nodes = True; bg = next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND'); bg.inputs[0].default_value = (.55, .62, .75, 1); bg.inputs[1].default_value = .35
def sun(way, power, colour, wide):
    l = bpy.data.lights.new('s', 'SUN'); l.energy, l.color, l.angle = power, colour, wide; o = bpy.data.objects.new('s', l); o.rotation_euler = Vector(way).to_track_quat('Z', 'Y').to_euler(); sc.collection.objects.link(o)
sun((-.7, -.6, .9), 3.2, (1, .93, .84), .12); sun((.9, .5, .5), 1.6, (.75, .85, 1), .3)
bpy.ops.mesh.primitive_plane_add(size=60); m = bpy.data.materials.new('floor'); m.use_nodes = True; b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'); b.inputs['Base Color'].default_value = (.05, .047, .045, 1); b.inputs['Roughness'].default_value = .9; bpy.context.object.data.materials.append(m)
images = {}
for mat in bpy.data.materials:
    if mat.name == 'floor' or not mat.use_nodes: continue
    for n in mat.node_tree.nodes:
        if n.type != 'TEX_IMAGE' or not n.image: continue
        to = [l.to_node.type for l in n.outputs['Color'].links] + [l.to_socket.name for l in n.outputs['Color'].links]
        images[n] = ('Normal' if 'NORMAL_MAP' in to else 'BaseColor' if n.image.colorspace_settings.name == 'sRGB' and 'Base Color' in to else 'ORM' if any('SEPARATE' in t or t == 'Roughness' for t in to) else None, n.image)
cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); cam.data.clip_start = .01; sc.collection.objects.link(cam); sc.camera = cam
for s in sets:
    label, folder = s.split('=', 1)
    for n, (kind, own) in images.items():
        if folder == '-' or kind is None: n.image = own; continue
        f = sorted(Path(folder).glob(f'*_{kind}.png'))[0]; im = bpy.data.images.load(str(f.resolve()), check_existing=True); im.colorspace_settings.name = own.colorspace_settings.name; n.image = im
    for name, (at, way, far, lens) in cams.items():
        d = Vector(way).normalized(); cam.location = Vector(at) + d * far; cam.rotation_euler = d.to_track_quat('Z', 'Y').to_euler(); cam.data.lens = lens; sc.render.filepath = str(out / f'{label}-{name}.png'); bpy.ops.render.render(write_still=True)
print('CLOSEUP', len(sets) * len(cams))
