"""Retopo review views: solid low + wireframe and high, with the reference body.

Usage: blender -b <piece>.blend --factory-startup --python retopo_review_render.py -- <high_object> <low_object> <body_object>
Does not save the file. Writes low-{front,back,side,q}.png and high-{front,side}.png to <piece folder>/Review/,
overwriting the previous review (AGENTS.md).
"""
import bpy, sys
from pathlib import Path
from mathutils import Vector

args = sys.argv[sys.argv.index('--') + 1:]
high, low, body = (bpy.data.objects[n] for n in args[:3])
LOW = low.name
OUT = Path(bpy.data.filepath).parent / 'Review'
OUT.mkdir(exist_ok=True)
sc = bpy.context.scene

def mat(name, rgba):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.diffuse_color = rgba
    return m
cloth, bone, wire = mat('Rev cloth', (0.36, 0.05, 0.07, 1)), mat('Rev bone', (0.62, 0.55, 0.42, 1)), mat('Rev wire', (0.02, 0.02, 0.02, 1))
for o, m in ((high, cloth), (body, bone), (low, cloth)):
    o.data.materials.clear(); o.data.materials.append(m)

# Wireframe overlay as a separate object so the low itself stays untouched.
wo = bpy.data.objects.new(LOW + '-wire', low.data)
sc.collection.objects.link(wo)
wm = wo.modifiers.new('wire', 'WIREFRAME'); wm.thickness = 0.0025; wm.use_replace = True; wm.material_offset = 1
wo.data.materials.append(wire) if len(wo.data.materials) < 2 else None

sc.render.engine = 'BLENDER_WORKBENCH'
sc.display.shading.light = 'STUDIO'; sc.display.shading.color_type = 'MATERIAL'
sc.display.shading.show_cavity = True; sc.display.shading.cavity_type = 'BOTH'
sc.display.shading.show_specular_highlight = False
sc.render.resolution_x, sc.render.resolution_y = 1000, 1200
sc.world = sc.world or bpy.data.worlds.new('W'); sc.world.color = (0.07, 0.08, 0.09)
cam = bpy.data.objects.get('RevCam') or bpy.data.objects.new('RevCam', bpy.data.cameras.new('RevCam'))
if cam.name not in sc.collection.objects:
    sc.collection.objects.link(cam)
cam.data.type = 'ORTHO'; sc.camera = cam
T = Vector((-0.01, 0.03, 0.90))

def shoot(name, pos, visible, ortho=2.04):
    for o in sc.objects:
        if o.type == 'MESH':
            o.hide_render = o not in visible
    cam.data.ortho_scale = ortho
    cam.location = Vector(pos)
    cam.rotation_euler = (T - cam.location).to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = str(OUT / f'{name}.png')
    bpy.ops.render.render(write_still=True)

views = {'front': (-0.01, -7, 0.85), 'back': (-0.01, 7, 0.85), 'side': (7, 0.03, 0.85), 'q': (4.5, -5.5, 2.2)}
for v, p in views.items():
    shoot(f'low-{v}', p, {low, wo, body})
for v in ('front', 'side'):
    shoot(f'high-{v}', views[v], {high, body})
print('RENDER_OK', OUT)
