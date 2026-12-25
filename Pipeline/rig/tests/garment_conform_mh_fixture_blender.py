"""Tiny synthetic fixture for garment_conform_mh_blender.py. Run: blender -b --factory-startup --python this.py -- DIR

Writes DIR/base.blend (armature MH_Base with MH arm names, skinned body: a torso tube and two arm tubes in the MH-like
A-pose at 50 deg below horizontal), DIR/garment.blend (object Garment: a torso tube and two sleeves in a 35 deg,
forward pose, 0.8 of the MH arm length), DIR/garment_low.blend (object GarmentLow: the same tubes, fewer rings),
DIR/hands.blend (object Hands: a small box at each MH wrist) and
DIR/fixture.json (shoulders, MH wrists, cuff centres, sleeve end-ring vertex indices, torso vertex range).
"""
import json
import math
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Vector

OUT = Path(sys.argv[sys.argv.index('--') + 1])
UPPER, LOWER, HAND = 0.28, 0.25, 0.08


def tube(p0, p1, radius, rings=10, segs=8):
    p0, p1 = np.array(p0, float), np.array(p1, float)
    axis = (p1 - p0) / np.linalg.norm(p1 - p0)
    u = np.cross(axis, [0, 1, 0] if abs(axis[1]) < 0.9 else [1, 0, 0])
    u /= np.linalg.norm(u)
    w = np.cross(axis, u)
    verts = [p0 + (p1 - p0) * i / (rings - 1) + radius * (math.cos(2 * math.pi * j / segs) * u
                                                           + math.sin(2 * math.pi * j / segs) * w)
             for i in range(rings) for j in range(segs)]
    faces = [(i * segs + j, i * segs + (j + 1) % segs, (i + 1) * segs + (j + 1) % segs, (i + 1) * segs + j)
             for i in range(rings - 1) for j in range(segs)]
    return [tuple(v) for v in verts], faces


def mesh(name, parts):
    verts, faces, ranges = [], [], []
    for v, f in parts:
        off = len(verts)
        ranges.append((off, off + len(v)))
        verts += v
        faces += [tuple(i + off for i in face) for face in f]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    uv = me.uv_layers.new(name='UVMap')
    for poly in me.polygons:
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            uv.data[li].uv = (co.x + 0.5, co.z / 2)
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob, ranges


def direction(side, down_deg, forward=0.0):
    sx = 1 if side == 'l' else -1
    d = np.array([sx * math.cos(math.radians(down_deg)), -forward, -math.sin(math.radians(down_deg))])
    return d / np.linalg.norm(d)


bpy.ops.wm.read_factory_settings(use_empty=True)
info = {'sides': {}}
arm_data = bpy.data.armatures.new('MH_Base')
arm = bpy.data.objects.new('MH_Base', arm_data)
bpy.context.scene.collection.objects.link(arm)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode='EDIT')
eb = arm_data.edit_bones


def bone(name, head, tail, parent=None, connect=False):
    b = eb.new(name)
    b.head, b.tail = Vector(head), Vector(tail)
    if parent:
        b.parent = eb[parent]
        b.use_connect = connect
    return b


bone('root', (0, 0, 0), (0, 0.1, 0))
bone('pelvis', (0, 0, 1.0), (0, 0, 1.1), 'root')
bone('spine_01', (0, 0, 1.1), (0, 0, 1.4), 'pelvis', True)
for s in ('l', 'r'):
    sx = 1 if s == 'l' else -1
    sh = np.array([sx * 0.2, 0, 1.4])
    d = direction(s, 50)
    el, wr = sh + UPPER * d, sh + (UPPER + LOWER) * d
    bone(f'clavicle_{s}', (sx * 0.03, 0, 1.4), tuple(sh), 'spine_01')
    bone(f'upperarm_{s}', tuple(sh), tuple(el), f'clavicle_{s}', True)
    bone(f'upperarm_twist_01_{s}', tuple(sh + 0.5 * UPPER * d), tuple(el), f'upperarm_{s}')
    bone(f'lowerarm_{s}', tuple(el), tuple(wr), f'upperarm_{s}', True)
    bone(f'hand_{s}', tuple(wr), tuple(wr + HAND * d), f'lowerarm_{s}', True)
    bone(f'middle_01_{s}', tuple(wr + HAND * d), tuple(wr + 1.5 * HAND * d), f'hand_{s}', True)
    g = direction(s, 35, 0.3)
    cuff = sh + 0.8 * (UPPER + LOWER) * g
    info['sides'][s] = {'shoulder': sh.tolist(), 'mh_wrist': wr.tolist(), 'mh_dir': d.tolist(), 'cuff': cuff.tolist()}
bpy.ops.object.mode_set(mode='OBJECT')

parts = [tube((0, 0, 1.0), (0, 0, 1.4), 0.12)]
for s in ('l', 'r'):
    sh, d = np.array(info['sides'][s]['shoulder']), np.array(info['sides'][s]['mh_dir'])
    parts.append(tube(sh, sh + (UPPER + LOWER + HAND) * d, 0.05))
body, ranges = mesh('Body', parts)
for n in ('spine_01', 'upperarm_l', 'lowerarm_l', 'hand_l', 'upperarm_r', 'lowerarm_r', 'hand_r'):
    body.vertex_groups.new(name=n)
co = np.array([v.co for v in body.data.vertices])
body.vertex_groups['spine_01'].add(list(range(*ranges[0])), 1.0, 'REPLACE')
for (lo, hi), s in zip(ranges[1:], ('l', 'r')):
    sh, d = np.array(info['sides'][s]['shoulder']), np.array(info['sides'][s]['mh_dir'])
    for i in range(lo, hi):
        t = float((co[i] - sh) @ d)
        name = 'upperarm' if t < UPPER else 'lowerarm' if t < UPPER + LOWER else 'hand'
        body.vertex_groups[f'{name}_{s}'].add([i], 1.0, 'REPLACE')
body.modifiers.new('Armature', 'ARMATURE').object = arm
body.parent = arm
bpy.ops.wm.save_as_mainfile(filepath=str(OUT / 'base.blend'))

for o in (body, arm):
    bpy.data.objects.remove(o)
gparts = [tube((0, 0, 1.0), (0, 0, 1.35), 0.14)]
for s in ('l', 'r'):
    sh, cuff = np.array(info['sides'][s]['shoulder']), np.array(info['sides'][s]['cuff'])
    gparts.append(tube(sh + 0.04 * (cuff - sh), cuff, 0.065))
garment, granges = mesh('Garment', gparts)
info['torso_range'] = list(granges[0])
for (lo, hi), s in zip(granges[1:], ('l', 'r')):
    info['sides'][s]['cuff_ring'] = list(range(hi - 8, hi))
garment.data.normals_split_custom_set_from_vertices([tuple(v.normal) for v in garment.data.vertices])
bpy.ops.wm.save_as_mainfile(filepath=str(OUT / 'garment.blend'))
bpy.data.objects.remove(garment)
lparts = [tube((0, 0, 1.0), (0, 0, 1.35), 0.14, rings=4)]   # a coarser copy of the garment (its "low")
for s in ('l', 'r'):
    sh, cuff = np.array(info['sides'][s]['shoulder']), np.array(info['sides'][s]['cuff'])
    lparts.append(tube(sh + 0.04 * (cuff - sh), cuff, 0.065, rings=5))
low, lranges = mesh('GarmentLow', lparts)
for (lo, hi), s in zip(lranges[1:], ('l', 'r')):
    info['sides'][s]['low_cuff_ring'] = list(range(hi - 8, hi))
bpy.ops.wm.save_as_mainfile(filepath=str(OUT / 'garment_low.blend'))
bpy.data.objects.remove(low)
hparts = []
for s in ('l', 'r'):
    wr, d = np.array(info['sides'][s]['mh_wrist']), np.array(info['sides'][s]['mh_dir'])
    hparts.append(tube(wr - 0.02 * d, wr + 0.1 * d, 0.03, rings=3))
mesh('Hands', hparts)
bpy.ops.wm.save_as_mainfile(filepath=str(OUT / 'hands.blend'))
(OUT / 'fixture.json').write_text(json.dumps(info, indent=1))
print('FIXTURE OK', flush=True)
