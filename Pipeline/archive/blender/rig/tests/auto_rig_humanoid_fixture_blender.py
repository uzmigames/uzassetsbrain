"""Synthetic dummy fixture for auto_rig_humanoid_blender.py. Run: blender -b --factory-startup --python this.py -- DIR

Writes DIR/dummy.blend (object dummy: one closed surface, 1.0 m tall, Z up, facing -Y, left toward +X; big head of radius
0.2 m, A-pose arms at 45 degrees, hands with a thumb and four separated fingers, legs and feet; capsules and ellipsoids
voxel-remeshed into one mesh like a generated high, then decimated), DIR/skeleton.blend (armature MH_Base: the
MetaHuman main chain of tests/ue_main_skeleton_fixture.json, 1.78 m, with its own head/tail/roll frames) and
DIR/fixture.json (the true joint positions of the fixture's left side).
"""
import json
import math
from pathlib import Path
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

OUT = Path(sys.argv[sys.argv.index('--') + 1])
HERE = Path(__file__).resolve().parent
A = np.array([math.sqrt(0.5), 0.0, -math.sqrt(0.5)])      # left arm direction (A-pose, 45 degrees below horizontal)
N = np.array([-math.sqrt(0.5), 0.0, -math.sqrt(0.5)])     # palm normal (toward the thigh)
Y = np.array([0.0, 1.0, 0.0])
SHOULDER = np.array([0.13, 0.0, 0.49])
ELBOW = SHOULDER + 0.11 * A
WRIST = SHOULDER + 0.21 * A


def frame_matrix(centre, x, y, z):
    m = Matrix.Identity(4)
    for i in range(3):
        m[i][0], m[i][1], m[i][2], m[i][3] = x[i], y[i], z[i], centre[i]
    return m


def ellipsoid(bm, centre, radii, axes=(np.array([1.0, 0, 0]), Y, np.array([0, 0, 1.0]))):
    x, y, z = (np.asarray(a) * r for a, r in zip(axes, radii))
    bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=1.0, matrix=frame_matrix(centre, x, y, z))


def capsule(bm, p0, p1, r):
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    d = p1 - p0
    length = float(np.linalg.norm(d))
    z = d / length
    x = np.cross(z, [0, 1, 0] if abs(z[1]) < 0.9 else [1, 0, 0])
    x /= np.linalg.norm(x)
    y = np.cross(z, x)
    bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=r, radius2=r, depth=length,
                          matrix=frame_matrix((p0 + p1) / 2, x, y, z))
    for p in (p0, p1):
        ellipsoid(bm, p, (r, r, r))


def body(bm, s):
    """One side's limbs (s = +1 left, -1 right) mirrored in X."""
    m = np.array([s, 1.0, 1.0])
    a, n = A * m, N * m
    capsule(bm, SHOULDER * m, ELBOW * m, 0.035)
    capsule(bm, ELBOW * m, WRIST * m, 0.03)
    palm = WRIST * m + 0.04 * a
    ellipsoid(bm, palm, (0.045, 0.055, 0.018), axes=(a, Y, n))
    knuckle = WRIST * m + 0.075 * a
    for yoff, length in ((-0.042, 0.045), (-0.014, 0.05), (0.014, 0.045), (0.042, 0.035)):
        base = knuckle + yoff * Y
        direction = a + 0.6 * yoff * Y / 0.042 * 0.25
        direction /= np.linalg.norm(direction)
        capsule(bm, base, base + length * direction, 0.009)
    thumb0 = WRIST * m + 0.025 * a - 0.045 * Y
    tdir = 0.6 * a - 0.8 * Y
    capsule(bm, thumb0, thumb0 + 0.04 * tdir / np.linalg.norm(tdir), 0.01)
    capsule(bm, (0.07 * s, 0, 0.27), (0.075 * s, 0, 0.07), 0.055)
    ellipsoid(bm, (0.075 * s, -0.035, 0.035), (0.045, 0.085, 0.035))
    ellipsoid(bm, (0.11 * s, 0, 0.49), (0.05, 0.05, 0.05))


def build_mesh():
    bm = bmesh.new()
    ellipsoid(bm, (0, 0, 0.40), (0.13, 0.09, 0.14))
    ellipsoid(bm, (0, 0, 0.29), (0.125, 0.085, 0.07))
    capsule(bm, (0, 0, 0.52), (0, 0, 0.6), 0.045)
    ellipsoid(bm, (0, 0, 0.77), (0.2, 0.2, 0.2))
    for s in (1.0, -1.0):
        body(bm, s)
    me = bpy.data.meshes.new('DummyParts')
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new('DummyParts', me)
    bpy.context.scene.collection.objects.link(ob)
    remesh = ob.modifiers.new('voxel', 'REMESH')
    remesh.mode = 'VOXEL'
    remesh.voxel_size = 0.004
    dec = ob.modifiers.new('decimate', 'DECIMATE')
    dec.ratio = 0.3
    dg = bpy.context.evaluated_depsgraph_get()
    final = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    bpy.data.objects.remove(ob, do_unlink=True)
    final.name = 'Dummy'
    dummy = bpy.data.objects.new('Dummy', final)
    bpy.context.scene.collection.objects.link(dummy)
    return dummy


def build_skeleton():
    data = json.loads((HERE / 'ue_main_skeleton_fixture.json').read_text())
    arm_data = bpy.data.armatures.new('MH_Base')
    arm = bpy.data.objects.new('MH_Base', arm_data)
    bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='EDIT')
    for b in data['bones']:
        eb = arm_data.edit_bones.new(b['name'])
        eb.head, eb.tail = Vector(b['head']), Vector(b['tail'])
        eb.align_roll(Vector(b['z_axis']))
        eb.use_deform = b['deform']
    for b in data['bones']:
        if b['parent']:
            arm_data.edit_bones[b['name']].parent = arm_data.edit_bones[b['parent']]
    bpy.ops.object.mode_set(mode='OBJECT')
    return arm


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    dummy = build_mesh()
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT / 'dummy.blend'))
    bpy.data.objects.remove(dummy, do_unlink=True)
    build_skeleton()
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT / 'skeleton.blend'))
    truth = {'shoulder_l': SHOULDER.tolist(), 'elbow_l': ELBOW.tolist(), 'wrist_l': WRIST.tolist(),
             'hip_l': [0.07, 0, 0.27], 'ankle_l': [0.075, 0, 0.07], 'height': 0.97}
    (OUT / 'fixture.json').write_text(json.dumps(truth))


main()
