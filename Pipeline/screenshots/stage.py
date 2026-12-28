"""A photo stage for a finished model: a small set built from the pieces of its biome, lit and photographed with Cycles.

Runs inside headless Blender. The file of a creature (`<creature>/Screenshots/scene.json`, read by photograph.py) says what stands
where and which pictures are taken; this module holds what every scene needs: the pieces of the environment with their materials, the model in a
pose of its own clips, the ground, the lava, the air, the light and the camera. Guide: Docs/Screenshots-Guide.md. Metres, Z up,
a creature looks towards -Y at yaw 0 and its left side is +X.
"""
import json
import math
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'Pipeline/render'))
import gpu_turn  # noqa: E402


# ---- noise on many points at once

def gradient_noise(x, y, seed):
    rng = np.random.default_rng(seed)
    turn, perm = rng.random(256) * 2 * math.pi, rng.permutation(256)
    gx, gy = np.cos(turn).astype('f4'), np.sin(turn).astype('f4')
    i, j = np.floor(x).astype('i4'), np.floor(y).astype('i4')
    u, v = x - i, y - j

    def corner(a, b):
        h = perm[(perm[(i + a) & 255] + j + b) & 255]
        return gx[h] * (u - a) + gy[h] * (v - b)
    s, t = u * u * u * (u * (u * 6 - 15) + 10), v * v * v * (v * (v * 6 - 15) + 10)
    low, high = corner(0, 0) * (1 - s) + corner(1, 0) * s, corner(0, 1) * (1 - s) + corner(1, 1) * s
    return (low * (1 - t) + high * t) * 1.5   # about -1 to 1


def fbm(x, y, seed, octaves=5, gain=.5):
    total, size = 0, 1.
    for k in range(octaves):
        total = total + gradient_noise(x * 2 ** k, y * 2 ** k, seed + k) * size
        size *= gain
    return total


def plates(x, y, seed):
    """Of every point: the number of its cell, how far the nearest border is, and where the middle of the cell lies (cell size 1)."""
    rng = np.random.default_rng(seed)
    px, py = rng.random((64, 64)).astype('f4'), rng.random((64, 64)).astype('f4')
    i, j = np.floor(x).astype('i4'), np.floor(y).astype('i4')
    near = np.full(x.shape, 9., 'f4')
    bx, by = np.zeros_like(near), np.zeros_like(near)
    ci, cj = np.zeros_like(i), np.zeros_like(j)
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            dx, dy = i + a + px[(i + a) & 63, (j + b) & 63] - x, j + b + py[(i + a) & 63, (j + b) & 63] - y
            d = dx * dx + dy * dy
            m = d < near
            near[m], bx[m], by[m], ci[m], cj[m] = d[m], dx[m], dy[m], (i + a)[m], (j + b)[m]
    border = np.full(x.shape, 9., 'f4')
    for a in range(-2, 3):
        for b in range(-2, 3):
            dx, dy = ci + a + px[(ci + a) & 63, (cj + b) & 63] - x, cj + b + py[(ci + a) & 63, (cj + b) & 63] - y
            ex, ey = dx - bx, dy - by
            length = np.sqrt(ex * ex + ey * ey)
            with np.errstate(divide='ignore', invalid='ignore'):
                d = ((bx + dx) * .5 * ex + (by + dy) * .5 * ey) / length
            border = np.where(length > 1e-4, np.minimum(border, d), border)
    return (ci & 63) * 64 + (cj & 63), border, bx, by


def smooth(lo, hi, x):
    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


# ---- short way to write node trees

class Nodes:
    """`n('ShaderNodeMix', {'A': socket, 'B': 1.}, data_type='FLOAT')` makes a node, links or sets its inputs and returns it."""
    def __init__(self, tree):
        self.tree = tree

    def __call__(self, kind, inputs=None, **props):
        node = self.tree.nodes.new(kind)
        for k, v in props.items():
            setattr(node, k, v)
        for k, v in (inputs or {}).items():
            self.put(node.inputs[k], v)
        return node

    def put(self, socket, v):
        if isinstance(v, bpy.types.Node):
            v = next(o for o in v.outputs if o.enabled)
        if isinstance(v, bpy.types.NodeSocket):
            self.tree.links.new(v, socket)
        else:
            socket.default_value = v

    def math(self, op, a, b=0., c=0., clamp=False):
        node = self('ShaderNodeMath', operation=op, use_clamp=clamp)
        for s, v in zip(node.inputs, (a, b, c)):
            self.put(s, v)
        return node.outputs[0]

    def span(self, x, lo, hi, to_lo=0., to_hi=1., kind='SMOOTHSTEP'):
        return self('ShaderNodeMapRange', {'Value': x, 'From Min': lo, 'From Max': hi, 'To Min': to_lo, 'To Max': to_hi}, interpolation_type=kind).outputs[0]

    def mix(self, k, a, b, how='MIX'):
        node = self('ShaderNodeMix', data_type='RGBA', blend_type=how)
        slots = [s for s in node.inputs if s.enabled]
        for s, v in zip(slots, (k, a, b)):
            self.put(s, tuple(v) + (1,) if isinstance(v, (tuple, list)) and len(v) == 3 else v)
        return next(o for o in node.outputs if o.enabled)

    def image(self, path, vector=None, data=False, box=False):
        im = bpy.data.images.load(str(path), check_existing=True)
        im.colorspace_settings.name = 'Non-Color' if data else 'sRGB'
        node = self('ShaderNodeTexImage', image=im)
        if box:
            node.projection, node.projection_blend = 'BOX', .25
        if vector is not None:
            self.put(node.inputs[0], vector)
        return node.outputs[0]

    def parts(self, colour):
        return self('ShaderNodeSeparateColor', {0: colour}).outputs

    def ramp(self, x, stops):
        node = self('ShaderNodeValToRGB', {0: x})
        e = node.color_ramp.elements
        while len(e) < len(stops):
            e.new(.5)
        for el, (at, c) in zip(e, stops):
            el.position, el.color = at, tuple(c) + (1,)
        return node.outputs[0]


def material(name, build):
    """The material of this name, made once."""
    m = bpy.data.materials.get(name)
    if m is None:
        m = bpy.data.materials.new(name)
        m.node_tree.nodes.clear()
        n = Nodes(m.node_tree)
        out = n('ShaderNodeOutputMaterial')
        n.put(out.inputs['Surface'], build(n))
    return m


# Heat to light: what a cooling melt looks like, from the first dull red to nearly yellow.
MELT = ((0, (0, 0, 0)), (.20, (.035, .0014, .0001)), (.46, (.34, .024, .0016)), (.74, (.86, .115, .008)), (1, (1, .34, .045)))
FIRE = tuple((x, (r, g * 1.6, b * 2.4)) for x, (r, g, b) in MELT)                      # open fire is more golden than melt
# The mood of a picture: how much of each lamp is left, and the finish. Dark fantasy: the light comes from the side and from behind,
# hardly any from the camera; colour only where something burns; black corners.
DARK = dict(lamps={'key': .34, 'rim': .62, 'edge': .55, 'fill': .12}, exposure=-.15, saturation=.86, vignette=.62, look='AgX - High Contrast')
ASH = (.125, .115, .112)
MAPS = {'BaseColor': 'color', 'Normal': 'normal', 'ORM': 'data', 'Emissive': 'color'}


class Stage:
    def __init__(self, environment, seed=7):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        self.env = ROOT / 'Environments' / environment
        self.textures = self.env / 'Project/textures'
        self.swatches = self.env / 'Concept/Swatches'
        self.rng = np.random.default_rng(seed)
        self.scene = bpy.context.scene
        self.meshes, self.height, self.thick = {}, None, 0.
        self.show = None                 # collection new objects go to
        self.cast, self.open_ = {}, None
        self.say('stage', environment)

    @staticmethod
    def say(*words):
        print('PHOTO', time.strftime('%H:%M:%S'), *words, flush=True)

    def add(self, name, data):
        o = bpy.data.objects.new(name, data)
        (self.show or self.scene.collection).objects.link(o)
        return o

    def group(self, name):
        """New objects go into this collection from now on; one shot can hide it."""
        c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
        if c.name not in self.scene.collection.children:
            self.scene.collection.children.link(c)
        self.show = c
        return c

    # ---- pieces of the environment

    def mesh(self, name, v, f, normals=None):
        m = bpy.data.meshes.new(name)
        m.vertices.add(len(v))
        m.vertices.foreach_set('co', np.asarray(v, 'f4').ravel())
        m.loops.add(f.size)
        m.loops.foreach_set('vertex_index', np.asarray(f, 'i4').ravel())
        m.polygons.add(len(f))
        m.polygons.foreach_set('loop_start', np.arange(0, f.size, f.shape[1], 'i4'))
        m.polygons.foreach_set('use_smooth', np.ones(len(f), bool))
        m.update()
        if normals is not None:
            m.normals_split_custom_set_from_vertices(np.asarray(normals, 'f4'))
        return m

    @staticmethod
    def paint(mesh, name, values):
        """Values of the vertices for the material, by name: one or three numbers each."""
        values = np.asarray(values, 'f4')
        if values.ndim == 1:
            mesh.attributes.new(name, 'FLOAT', 'POINT').data.foreach_set('value', values)
        else:
            mesh.attributes.new(name, 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', values.ravel())

    def made(self, what):
        """The file of a piece: its delivered model, else its stand-in in the kit. `what` may name another place: 'Dungeon/Sconce'."""
        place, _, name = what.rpartition('/')
        env = ROOT / 'Environments' / place if place else self.env
        name = name.removeprefix('SM_Prop_')
        final = env / f'Props/{name}/Final/SM_{name}.glb'
        if final.is_file():
            return final
        kits = [env / k / f'{name if name.startswith("SM_") else f"SM_Prop_{name}"}.npz' for k in ('Project/arena/kit', 'Project/kit', 'Project/level/catalog')]
        return next((k for k in kits if k.is_file()), kits[1])

    def stone(self, name):
        """A stone of the kit in its full resolution; its mask (cavity, edge, heat) goes along."""
        if name not in self.meshes:
            d = np.load(self.made(name))
            m = self.mesh(name, d['v'], d['f'], d['n'])
            self.paint(m, 'mask', d['c'])
            m.materials.append(self.rock('basalt' if any(w in name for w in ('Basalt', 'Rock', 'Gravel')) else 'stone'))
            self.meshes[name] = m
        return self.meshes[name]

    def rock(self, kind):
        tile, ash, tint = {'basalt': (1.7, .42, (.62, .64, .72)), 'stone': (.9, .5, (1, .97, .94))}[kind]

        def build(n):
            where = n('ShaderNodeTexCoord').outputs['Object']
            shift = n('ShaderNodeVectorMath', {0: n('ShaderNodeObjectInfo').outputs['Random'], 1: (13.1, 7.7, 5.3)}, operation='MULTIPLY')
            at = n('ShaderNodeVectorMath', {0: where, 1: shift.outputs[0]}, operation='ADD').outputs[0]
            scaled = lambda t: n('ShaderNodeVectorMath', {0: at, 1: (1 / t,) * 3}, operation='MULTIPLY').outputs[0]   # noqa: E731
            colour = n.image(self.swatches / 'stone_tile.png', scaled(tile), box=True)
            height = n.image(self.swatches / 'stone_height.png', scaled(tile), data=True, box=True)
            rough = n.image(self.swatches / 'stone_rough.png', scaled(tile), data=True, box=True)
            broad = n.parts(n.image(self.textures / 'T_Stone_ORMH.png', scaled(4.7), data=True, box=True))[2]
            mask = n('ShaderNodeSeparateXYZ', {0: n('ShaderNodeAttribute', attribute_name='mask').outputs['Vector']}).outputs
            c = n.mix(1., colour, tint, 'MULTIPLY')
            c = n.mix(1., c, n('ShaderNodeCombineColor', {k: n.math('MULTIPLY_ADD', broad, .9, .55) for k in range(3)}).outputs[0], 'MULTIPLY')
            c = n.mix(n.math('MULTIPLY', mask[1], .4), c, (.17, .155, .15))
            c = n.mix(n.math('MULTIPLY', n.math('SUBTRACT', mask[0], .5), 1.5, clamp=True), c, (.005, .0045, .0045))
            up = n.span(n('ShaderNodeSeparateXYZ', {0: n('ShaderNodeNewGeometry').outputs['Normal']}).outputs[2], .35, .85)
            lies = n.math('MULTIPLY', up, n.span(n.math('ADD', broad, n.math('MULTIPLY', n.math('SUBTRACT', .5, height), .5)), .75 - ash, 1.05 - ash))
            c = n.mix(lies, c, tuple(x * .8 for x in ASH))
            r = n.math('ADD', n.math('MULTIPLY', rough, .8), n.math('MULTIPLY', lies, .3), clamp=True)
            bump = n('ShaderNodeBump', {'Strength': .45, 'Distance': .010, 'Height': height})
            return n('ShaderNodeBsdfPrincipled', {'Base Color': c, 'Roughness': r, 'Normal': bump}).outputs[0]
        return material(f'Rock {kind}', build)

    def prop(self, name, tone=1., heat=1.):
        """`tone` below 1 darkens it, so that the set stays behind the model; `heat` 0 puts out what glows in it. A finished prop (its delivered mesh and 2K maps); one that is not finished yet comes with the stand-in paint on its vertices."""
        key = f'prop {name} {tone} {heat}'
        if key in self.meshes:
            return self.meshes[key]
        file = self.made(name)
        final = file.suffix == '.glb'
        if final:
            before = set(bpy.data.objects)
            bpy.ops.import_scene.gltf(filepath=str(file))
            new = [o for o in bpy.data.objects if o not in before]
            body = next(o for o in new if o.type == 'MESH')
            m = body.data.copy()
            m.transform(body.matrix_world)
            for o in new:
                bpy.data.objects.remove(o)
        else:
            self.say('stand-in paint:', name)
            d = np.load(file)
            m = self.mesh(name, d['v'], d['f'], d['n'])
            for k, v in (('colour', d['c']), ('rough', d['uv1'][:, 0]), ('metal', d['uv1'][:, 1]), ('open', d['uv2'][:, 0]), ('heat', d['uv2'][:, 1] * heat)):
                self.paint(m, k, v)
            m.materials.append(material('Stand-in', self.stand_in))
        if tone != 1:
            for i, slot in enumerate(m.materials):
                m.materials[i] = self.toned(slot, tone)
        if heat != 1 and final:
            for slot in m.materials:
                for node in [x for x in slot.node_tree.nodes if x.type == 'BSDF_PRINCIPLED']:
                    node.inputs['Emission Strength'].default_value *= heat
        self.meshes[key] = m
        return m

    @staticmethod
    def toned(slot, tone):
        c = slot.copy()
        c['tone'] = tone
        n = Nodes(c.node_tree)
        for node in [x for x in c.node_tree.nodes if x.type == 'BSDF_PRINCIPLED']:
            base = node.inputs['Base Color']
            if base.links:
                n.put(base, n.mix(1., base.links[0].from_socket, (tone,) * 3, 'MULTIPLY'))
            grain = n('ShaderNodeTexNoise', {'Vector': n('ShaderNodeTexCoord').outputs['Object'], 'Scale': 110., 'Detail': 9., 'Roughness': .68}).outputs[0]
            bump = n('ShaderNodeBump', {'Strength': .45, 'Distance': .004, 'Height': grain})             # finer than its own map, for a near camera
            if node.inputs['Normal'].links:
                n.put(bump.inputs['Normal'], node.inputs['Normal'].links[0].from_socket)
            n.put(node.inputs['Normal'], bump)
        return c

    @staticmethod
    def stand_in(n):
        read = lambda name: n('ShaderNodeAttribute', attribute_name=name).outputs   # noqa: E731
        c = n('ShaderNodeGamma', {0: read('colour')['Color'], 1: 2.2}).outputs[0]
        c = n.mix(1., c, n('ShaderNodeCombineColor', {k: n.math('MULTIPLY_ADD', read('open')['Fac'], .6, .4) for k in range(3)}).outputs[0], 'MULTIPLY')
        grain = n('ShaderNodeTexNoise', {'Vector': n('ShaderNodeTexCoord').outputs['Object'], 'Scale': 90., 'Detail': 6.}).outputs[0]
        bump = n('ShaderNodeBump', {'Strength': n.math('MULTIPLY_ADD', read('still')['Fac'], -.5, .5), 'Distance': .004, 'Height': grain})   # `still`: a liquid has no grain
        return n('ShaderNodeBsdfPrincipled', {'Base Color': c, 'Roughness': read('rough')['Fac'], 'Metallic': read('metal')['Fac'], 'Normal': bump,
                                              'Emission Color': n.ramp(read('heat')['Fac'], MELT), 'Emission Strength': .5}).outputs[0]

    def place(self, mesh, x, y, yaw=0., scale=1., z=None, sink=0., tilt=(0., 0.)):
        """Stands a piece on the ground (z None) or at a height; angles in degrees."""
        o = self.add(mesh.name, mesh)
        o.location = (x, y, (self.ground_at(x, y) if z is None else z) - sink)
        o.rotation_euler = Euler([math.radians(a) for a in (*tilt, yaw)])
        o.scale = (scale,) * 3
        return o

    def house(self, name, x=0., y=0., turn=0., z=0., without=(), tone=1.):
        """A building of the biome as its level has it, piece by piece (Project/level/catalog/houses.json). Its walls and its roof are
        seen and throw shadows, but the lamps that are counted from the camera shine through them: on a stage they are open there."""
        plan = json.loads((self.env / 'Project/level/catalog/houses.json').read_text(encoding='utf8'))
        c, s, count = math.cos(math.radians(turn)), math.sin(math.radians(turn)), 0
        base = np.array([(c, -s, 0, x), (s, c, 0, y), (0, 0, 1, z), (0, 0, 0, 1)])
        for p in plan['blocks'][name]['placements']:
            what = p['mesh'].removeprefix('SM_Prop_')
            if what in without:
                continue
            w, i, j, k = np.array(p['rot']) / np.linalg.norm(p['rot'])
            m = np.eye(4)
            m[:3, :3] = np.array([(1 - 2 * (j * j + k * k), 2 * (i * j - k * w), 2 * (i * k + j * w)), (2 * (i * j + k * w), 1 - 2 * (i * i + k * k), 2 * (j * k - i * w)),
                                  (2 * (i * k - j * w), 2 * (j * k + i * w), 1 - 2 * (i * i + j * j))]) * np.array(p['scale'])
            m[:3, 3] = p['loc']
            o = self.add(what, self.prop(what, tone))
            o.matrix_world = Matrix((base @ m).tolist())
            o['shell'] = True
            count += 1
        self.say(name, count, 'pieces')

    def through(self, o):
        """The house does not stop this lamp."""
        if self.open_ is None:
            self.open_ = bpy.data.collections.new('The house')
            for p in self.scene.objects:
                if p.get('shell'):
                    self.open_.objects.link(p)
            for p in self.open_.collection_objects:
                p.light_linking.link_state = 'EXCLUDE'
        if len(self.open_.objects):
            o.light_linking.blocker_collection = self.open_

    def scatter(self, names, count, where, scale=(.5, 1.2), keep_off=(), seed=3, sink=.25):
        """Loose stones: `where(rng)` gives a place, `keep_off` are (x, y, radius) left free."""
        rng = np.random.default_rng(seed)
        meshes = [self.stone(n) for n in names]
        done = 0
        for _ in range(count * 6):
            x, y = where(rng)
            if done == count:
                break
            if any(math.hypot(x - a, y - b) < r for a, b, r in keep_off) or self.ground_at(x, y) < -.05:
                continue
            m, k = meshes[rng.integers(len(meshes))], rng.uniform(*scale)
            o = self.add(m.name, m)
            size = float(np.ptp([v[2] for v in self.box(m)])) * k
            o.rotation_euler = Euler(rng.uniform(0, 2 * math.pi, 3))
            o.scale = (k,) * 3
            o.location = (x, y, self.ground_at(x, y) + size * (.5 - sink))
            done += 1

    @staticmethod
    def box(mesh):
        v = np.empty(len(mesh.vertices) * 3, 'f4')
        mesh.vertices.foreach_get('co', v)
        v = v.reshape(-1, 3)
        return v.min(0), v.max(0)

    # ---- a room of stone: slabs, walls, iron, fire, blood

    def painted(self, name, v, f, colour, rough=.6, metal=0., heat=0., still=0.):
        """A mesh made here, in the stand-in paint: colour (as in a picture file), roughness and the rest per vertex or for all."""
        m = self.mesh(name, v, f)
        full = lambda x, *shape: np.broadcast_to(np.asarray(x, 'f4'), (len(v), *shape))   # noqa: E731
        self.paint(m, 'colour', full(colour, 3))
        for k, x in (('rough', rough), ('metal', metal), ('open', 1.), ('heat', heat), ('still', still)):
            self.paint(m, k, full(x))
        m.materials.append(material('Stand-in', self.stand_in))
        return m

    def floor(self, half=11., gap=.03, seed=17, step=.08):
        """Worn slabs laid in rows, their tops at height 0, dark earth in the joints. Its height is read back for whatever stands on it."""
        rng = np.random.default_rng(seed)
        slabs = []
        for k in range(5):
            m = self.stone(f'SM_Paver_{k}')
            lo, hi = self.box(m)
            v = np.empty(len(m.vertices) * 3, 'f4')
            m.vertices.foreach_get('co', v)
            z = v[2::3]
            slabs.append((m, (lo + hi) / 2, hi - lo, float(np.median(z[z > hi[2] * .72]))))
        long, wide = max(x[2][0] for x in slabs) + gap, max(x[2][1] for x in slabs) + gap
        rows, across = math.ceil(half * 2 / wide), math.ceil(half * 2 / long) + 1
        for j in range(rows):
            for i in range(across):
                m, middle, _, top = slabs[rng.integers(5)]
                yaw = math.pi * rng.integers(2)
                o = self.add(m.name, m)
                turn = Euler((rng.normal(0, .005), rng.normal(0, .005), yaw + rng.normal(0, .006)))
                o.rotation_euler = turn
                at = Vector((-half + (i + .5 * (j % 2)) * long, -half + (j + .5) * wide, rng.normal(0, .007) - top))
                o.location = at - turn.to_matrix() @ Vector((middle[0], middle[1], 0))
        s = np.linspace(-half - 1, half + 1, 90)
        x, y = np.meshgrid(s, s, indexing='xy')
        i = np.arange(90 * 90, dtype='i4').reshape(90, 90)
        earth = self.mesh('Earth', np.stack([x, y, np.full_like(x, -.09) + rng.normal(0, .012, x.shape)], -1).reshape(-1, 3), np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4))
        self.paint(earth, 'mask', np.tile(np.array((.95, 0, 0), 'f4'), (90 * 90, 1)))
        earth.materials.append(self.rock('stone'))
        self.add('Earth', earth)
        bpy.context.view_layer.update()
        seen, down = bpy.context.evaluated_depsgraph_get(), Vector((0, 0, -1))
        self.exact = lambda a, b: (lambda h: h[1].z if h[0] else 0.)(self.scene.ray_cast(seen, Vector((a, b, 1.)), down))   # only until something stands on it
        self.line = np.arange(-half, half + step / 2, step)
        self.height = np.array([[self.exact(a, b) for a in self.line] for b in self.line], 'f4')
        self.say('floor', rows * across, 'slabs')

    def wall(self, start, end, height, course=.62, seed=29, low=0.):
        """Blocks in courses from one point to the other. `low`: how much of it has fallen, 0 to 1."""
        rng = np.random.default_rng(seed)
        blocks = [(m, *self.box(m)) for m in (self.stone(f'SM_Block_{k}') for k in range(6))]
        a, b = Vector((*start, 0)), Vector((*end, 0))
        along, yaw = (b - a).normalized(), math.atan2(end[1] - start[1], end[0] - start[0])
        for j in range(math.ceil(height / course)):
            at = -rng.uniform(0, .8)
            while at < (b - a).length:
                m, lo, hi = blocks[rng.integers(6)]
                k = course / (hi[2] - lo[2])
                long = (hi[0] - lo[0]) * k
                middle, at = at + long / 2, at + long + .015
                if low and j * course > height * (1 - low * (.5 + .5 * math.sin(middle * .9 + seed))):
                    continue
                o = self.add(m.name, m)
                turn = Euler((0, 0, yaw + math.pi * rng.integers(2) + rng.normal(0, .01)))
                out = Vector((-along.y, along.x, 0)) * rng.normal(0, .025)
                o.rotation_euler, o.scale = turn, (k,) * 3
                o.location = a + along * middle + out + Vector((0, 0, j * course - lo[2] * k)) - turn.to_matrix() @ Vector(((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, 0)) * k

    @staticmethod
    def tube(path, radius, sides=12, closed=False):
        """Points and faces of a round bar along a path."""
        p = np.asarray(path, 'f8')
        n = len(p)
        way = np.roll(p, -1, 0) - np.roll(p, 1, 0) if closed else np.gradient(p, axis=0)
        way /= np.linalg.norm(way, axis=1, keepdims=True)
        up = np.cross(way[0], (.3, .5, .81))
        ring = np.linspace(0, 2 * np.pi, sides, endpoint=False)
        v = []
        for k in range(n):
            up = up - way[k] * (up @ way[k])
            up /= np.linalg.norm(up)
            v.append(p[k] + (np.outer(np.cos(ring), up) + np.outer(np.sin(ring), np.cross(way[k], up))) * np.broadcast_to(radius, n)[k])
        i = np.arange(n * sides).reshape(n, sides)
        if closed:                                           # the last ring meets the first where it is nearest
            i = np.concatenate([i, np.roll(i[:1], -int(np.argmin(np.linalg.norm(v[0] - v[-1][0], axis=1))), 1)])
        f = np.stack([i[:-1], np.roll(i[:-1], -1, 1), np.roll(i[1:], -1, 1), i[1:]], -1).reshape(-1, 4)
        return np.concatenate(v), f

    def iron(self, name, v, f, seed=3):
        rust = np.clip(.5 + fbm(v[:, 0] * 9 + v[:, 2] * 4, v[:, 1] * 9 + v[:, 2] * 7, seed, 4), 0, 1)[:, None]
        return self.painted(name, v, f, np.array((.20, .185, .18)) * (1 - rust) + np.array((.33, .20, .13)) * rust, .48 + .3 * rust[:, 0], .85 - .6 * rust[:, 0])

    def chain(self, x, y, bottom, top, link=.17, bar=.013, seed=0):
        """Iron links hanging from `top` down to `bottom`."""
        t = np.linspace(0, 2 * np.pi, 28, endpoint=False)
        half = link / 2 - bar
        ring = np.stack([np.cos(t) * half * .52, np.zeros_like(t), np.sign(np.sin(t)) * half * .48 + np.sin(t) * half * .52], -1)
        v, f = self.tube(ring, bar, 9, closed=True)
        rng = np.random.default_rng(seed + int(abs(x * 100 + y * 37)))
        every, vs, fs = link - bar * 3.4, [], []
        for k in range(max(1, math.ceil((top - bottom) / every))):
            a = math.pi / 2 * (k % 2) + rng.normal(0, .12)
            c, d = math.cos(a), math.sin(a)
            vs.append(v @ np.array(((c, d, 0), (-d, c, 0), (0, 0, 1))) + (x, y, bottom + link / 2 + k * every))
            fs.append(f + k * len(v))
        return self.add('Chain', self.iron('Chain', np.concatenate(vs), np.concatenate(fs)))

    def hook(self, x, y, z, yaw=0., size=.42, top=8.5):
        """A meat hook on a chain, its lowest point at z."""
        a = np.linspace(-.15, 1.28, 22) * math.pi            # from the point, round below, up to the shank
        r = size * .27
        bow = np.stack([np.cos(a) * r, np.zeros_like(a), -np.sin(a) * r], -1)[::-1]
        shank = np.stack([np.linspace(0, bow[0, 0], 9)[:-1], np.zeros(8), np.linspace(size * .72, bow[0, 2], 9)[:-1]], -1)
        path = np.concatenate([shank, bow]) + (0, 0, r)
        thick = np.interp(np.linspace(0, 1, len(path)), (0, .7, 1), (.016, .017, .002)) * size / .42
        v, f = self.tube(path, thick, 12)
        c, d = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        self.add('Hook', self.iron('Hook', v @ np.array(((c, d, 0), (-d, c, 0), (0, 0, 1))) + (x, y, z), f))
        self.chain(x, y, z + size * .72 + r - .03, top)

    def lantern(self, x, y, z, yaw=0., wide=.17, high=.30):
        """An iron lantern with a burning candle, its foot at z; open between its bars. Its light is one of the `fires` of the set."""
        c, d, half = math.cos(math.radians(yaw)), math.sin(math.radians(yaw)), wide / 2
        turned = lambda v: np.asarray(v, 'f8') @ np.array(((c, d, 0), (-d, c, 0), (0, 0, 1))) + (x, y, z)   # noqa: E731
        v, f = [], []

        def put(part):
            f.append(part[1] + sum(map(len, v)))
            v.append(part[0])

        def frustum(low, top, a, b, sides=4):
            ring = np.linspace(0, 2 * np.pi, sides, endpoint=False) + np.pi / 4
            p = np.concatenate([np.stack([np.cos(ring) * r * 2 ** .5, np.sin(ring) * r * 2 ** .5, np.full(sides, h)], 1) for r, h in ((a, low), (b, top))] + [[(0, 0, low)], [(0, 0, top)]])
            i, k = np.arange(sides), np.roll(np.arange(sides), -1)
            return p, np.concatenate([np.stack([i, k, k + sides], 1), np.stack([i, k + sides, i + sides], 1), np.stack([k, i, np.full(sides, 2 * sides)], 1), np.stack([i + sides, k + sides, np.full(sides, 2 * sides + 1)], 1)])
        for low, top, a, b in ((0, .012, 1.12, 1.12), (.012, .024, 1, .96), (high - .022, high - .010, 1.02, 1.02), (high - .010, high + .062, 1.16, .34), (high + .062, high + .082, .30, .30), (high + .082, high + .094, .42, .20)):
            put(frustum(low, top, a * half, b * half))
        for k in range(4):                                   # the corners, and two thin bars on each side
            a, b = np.array(((-1, -1), (1, -1), (1, 1), (-1, 1)))[k] * half * .94, np.array(((1, -1), (1, 1), (-1, 1), (-1, -1)))[k] * half * .94
            put(self.quads(*self.tube(np.stack([np.r_[a, .012], np.r_[a, high - .012]]), .0052, 6)))
            for s in (1 / 3, 2 / 3):
                p = a + (b - a) * s
                put(self.quads(*self.tube(np.stack([np.r_[p, .012], np.r_[p, high - .012]]), .0021, 5)))
        ring = np.linspace(0, 2 * np.pi, 20, endpoint=False)
        put(self.quads(*self.tube(np.stack([np.cos(ring) * .026, np.zeros(20), np.sin(ring) * .026 + high + .114], 1), .0032, 6, closed=True)))
        m = self.iron('Lantern', turned(np.concatenate(v)), np.concatenate(f), seed=int(abs(x * 100)) % 97)
        m.polygons.foreach_set('use_smooth', np.zeros(len(m.polygons), bool))
        self.add('Lantern', m)
        t = np.linspace(0, 1, 9)
        wax = self.quads(*self.tube(np.stack([0 * t, 0 * t, .024 + t * .085], 1), np.interp(t, (0, .9, 1), (.021, .019, .012)), 14))
        self.add('Candle', self.painted('Candle', turned(wax[0]), wax[1], (.80, .70, .52), .45, heat=np.repeat(np.interp(t, (.4, 1), (0, .52)), 14)))
        fire = self.quads(*self.tube(np.stack([.004 * t ** 2, .003 * t ** 2, .112 + t * .058], 1), np.array((.0, .55, .85, 1, .92, .72, .46, .2, 0)) * .0095 + 1e-4, 10))
        m = self.mesh('Flames', turned(fire[0]), fire[1])
        self.paint(m, 'heat', np.repeat(np.interp(t, (0, .25, .8, 1), (.62, .93, 1, .8)), 10))
        m.materials.append(self.ember())
        self.add('Flames', m).visible_shadow = False

    @staticmethod
    def quads(v, f):
        """The same surface in triangles."""
        return v, np.concatenate([f[:, [0, 1, 2]], f[:, [0, 2, 3]]])

    def hang(self, mesh, x, y, z, yaw=0., scale=1., top=8.5, tilt=(0., 0.), turned=False):
        """A piece on a chain, its lowest point at z. `turned`: head down."""
        o = self.place(mesh, x, y, yaw, scale, z=0, tilt=(180 + tilt[0], tilt[1]) if turned else tilt)
        bpy.context.view_layer.update()
        p = self.points(o)
        o.location.z = z - p[:, 2].min()
        high = p[p[:, 2] > p[:, 2].max() - .05 * scale].mean(0)
        self.chain(high[0], high[1], high[2] + o.location.z - .10, top)
        return o

    def coals(self, x, y, radius, count=260, z=0., seed=8):
        """A heap of burning coals."""
        rng = np.random.default_rng(seed)
        ball, tris = self.bead()
        v, f, heat = [], [], []
        for k in range(count):
            d, a = radius * rng.random() ** .6, rng.uniform(0, 6.283)
            r = rng.uniform(.02, .055)
            at = np.array((x + math.cos(a) * d, y + math.sin(a) * d, z + rng.uniform(0, 1) * .16 * (1 - (d / radius) ** 2) + r * .4))
            v.append((ball * rng.uniform(.65, 1.2, ball.shape)) * r + at)
            f.append(tris + k * len(ball))
            heat.append(np.clip(rng.normal(.95 - .55 * d / radius, .16) - (v[-1][:, 2] - at[2]) / r * .22, 0, 1))
        m = self.painted('Coals', np.concatenate(v), np.concatenate(f), (.11, .10, .10), .85, heat=np.concatenate(heat))
        m.polygons.foreach_set('use_smooth', np.zeros(len(m.polygons), bool))
        return self.add('Coals', m)

    def blood(self, x, y, radius, seed=0, level=.005, drops=60, colour=(.27, .035, .025)):
        """A pool that fills the low places of the floor, and drops thrown round it. Before anything else stands there."""
        rng = np.random.default_rng(1000 + seed)
        n = 220
        s = np.linspace(-1.5, 1.5, n) * radius
        a, b = np.meshgrid(s, s, indexing='xy')
        lies = 1 - np.hypot(a, b) / radius + fbm(a / radius * 1.3 + seed * 7.7, b / radius * 1.3, seed + 60, 5, .55) * .75
        i = np.arange(n * n, dtype='i4').reshape(n, n)
        q = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)
        q = q[(lies.ravel()[q] > 0).all(1)]
        used, f = np.unique(q, return_inverse=True)
        h = level - .012 * (1 - smooth(0, .10, lies))
        rows = [(np.stack([a + x, b + y, h], -1).reshape(-1, 3)[used], f.reshape(-1, 4))]
        self.add('Blood', self.painted('Blood', *rows[0], colour, .05, still=1.))
        ball, tris = self.bead()
        ball, vs, fs = ball * (1, 1, .22), [], []
        for k in range(drops):
            t, d, r = rng.uniform(0, 6.283), radius * rng.uniform(.8, 2.6), rng.uniform(.004, .02) * rng.random() ** .5
            c, e, long = math.cos(t), math.sin(t), rng.uniform(1, 2.6)
            p = ball * r * (long, 1, 1)
            px, py = x + c * d, y + e * d
            vs.append(np.stack([p[:, 0] * c - p[:, 1] * e + px, p[:, 0] * e + p[:, 1] * c + py, p[:, 2] + self.exact(px, py)], -1))
            fs.append(tris + k * len(ball))
        if drops:
            self.add('Drops', self.painted('Drops', np.concatenate(vs), np.concatenate(fs), colour, .08, still=1.))

    @staticmethod
    def wax(m):
        """Which vertices of a delivered prop lie where its own map glows."""
        im = next(x.image for x in m.materials[0].node_tree.nodes if x.type == 'TEX_IMAGE' and x.image and 'Emissive' in x.image.name)
        px = np.empty(im.size[0] * im.size[1] * im.channels, 'f4')
        im.pixels.foreach_get(px)
        px = px.reshape(im.size[1], im.size[0], -1)
        own, uv = np.empty(len(m.loops), 'i4'), np.empty(len(m.loops) * 2, 'f4')
        m.loops.foreach_get('vertex_index', own)
        m.uv_layers.active.data.foreach_get('uv', uv)
        at = np.zeros((len(m.vertices), 2), 'f4')
        at[own] = uv.reshape(-1, 2)
        return px[(at[:, 1] % 1 * im.size[1]).astype('i4') % im.size[1], (at[:, 0] % 1 * im.size[0]).astype('i4') % im.size[0], :3].max(1) > .35

    def candles(self, o, power=5., size=.05, lamps=2, colour=(1., .48, .16)):
        """Lights the candles of a delivered prop: a flame on every top of wax that glows in its own map, and a few lamps among them."""
        bpy.context.view_layer.update()
        p = self.points(o)
        wax = self.wax(o.data)
        k, found = o.scale[0], []
        for q in p[wax][np.argsort(-p[wax][:, 2])]:
            if not any(math.hypot(q[0] - a[0], q[1] - a[1]) < .075 * k and abs(q[2] - a[2]) < .5 * k for a in found):
                over = p[(np.hypot(p[:, 0] - q[0], p[:, 1] - q[1]) < .035 * k) & (p[:, 2] > q[2] + .012 * k)]
                if not len(over):
                    found.append(q)
        t = np.linspace(0, 1, 9)
        r = np.array((.0, .55, .85, 1, .92, .72, .46, .2, 0)) * size * .2 + 1e-4
        v, f, heat = [], [], []
        for j, q in enumerate(found):
            lean = np.random.default_rng(j).normal(0, .12, 2)
            a, b = self.tube(np.stack([lean[0] * t ** 2 * size, lean[1] * t ** 2 * size, t * size * 1.25], -1), r, 10)
            v.append(a + q + (0, 0, .004)), f.append(b + j * len(a)), heat.append(np.repeat(np.interp(t, (0, .25, .8, 1), (.62, .93, 1, .8)), 10))
        self.say(o.name, len(found), 'flames')
        if not found:
            return
        fire = self.mesh('Flames', np.concatenate(v), np.concatenate(f))
        self.paint(fire, 'heat', np.concatenate(heat))
        fire.materials.append(self.ember())
        self.add('Flames', fire)
        found = np.array(found)
        order = np.argsort(found[:, 2] * 3 + found[:, 0])
        for part in np.array_split(order, lamps):
            if len(part):
                self.glow('Candles', found[part].mean(0) + (0, 0, size * 1.6), power, colour, .05)

    def flames(self, o, beds, turn=0., scale=1.):
        """Fires on a placed piece: tongues of flame over each bed (x, y, z, width, depth, height, how many), in metres of the piece as it is made."""
        c, d, v, f, heat, base = math.cos(math.radians(turn)), math.sin(math.radians(turn)), [], [], [], 0
        t = np.linspace(0, 1, 15)
        for k, (x, y, z, wide, deep, high, count) in enumerate(beds):
            rng = np.random.default_rng(40 + k)
            for _ in range(int(count)):
                a, r = rng.uniform(0, 6.283), rng.random() ** .55
                long = high * (1 - .62 * r ** 2) * rng.uniform(.4, 1)
                thick = min(.10 * high, .13) * rng.uniform(.45, 1.15) * (1 - .35 * r)
                sway = [sum(rng.normal(0, .055) * np.sin(t * w * (1 + rng.random()) + rng.uniform(0, 6.283)) for w in (2.6, 5.5)) * long * t for _ in range(2)]
                path = np.stack([x + math.cos(a) * r * wide / 2 * (1 - .35 * t) + sway[0], y + math.sin(a) * r * deep / 2 * (1 - .35 * t) + sway[1], z + t * long], -1)
                p, q = self.tube(path, thick * np.sin(np.pi * np.clip(t * .93 + .07, 0, 1) ** .62) ** 1.15 + 5e-4, 8)
                v.append(p), f.append(q + base), heat.append(np.repeat(np.interp(t, (0, .18, .5, .8, 1), (.72, 1.0, .95, .78, .50)) * rng.uniform(.70, 1.04), 8))
                base += len(p)
        v = np.concatenate(v) * scale
        v = np.stack([v[:, 0] * c - v[:, 1] * d + o.location[0], v[:, 0] * d + v[:, 1] * c + o.location[1], v[:, 2] + o.location[2]], -1)
        fire = self.mesh('Fire', v, np.concatenate(f))
        self.paint(fire, 'heat', np.clip(np.concatenate(heat), 0, 1))
        self.paint(fire, 'gold', np.ones(len(v), 'f4'))
        fire.materials.append(self.ember('Fire', 1.6, FIRE))
        self.add('Fire', fire).visible_shadow = False              # the lamp of a fire stands among them

    def glow(self, name, at, power, colour, size=.12):
        """A small light to all sides: a fire, the candles."""
        d = bpy.data.lights.new(name, 'POINT')
        d.energy, d.color, d.shadow_soft_size = power, colour, size
        o = self.add(name, d)
        o.location, o.visible_camera = at, False
        return o

    @staticmethod
    def ember(name='Sparks', strength=14., ramp=MELT):
        return material(name, lambda n: n('ShaderNodeEmission', {
            'Color': n.ramp(n('ShaderNodeAttribute', attribute_name='heat').outputs['Fac'], ramp), 'Strength': strength}).outputs[0])

    # ---- the ground: plates of cooled lava round the model, cracks that still glow, a stream of melt

    def ground(self, half=9., count=2200, plate=.62, stream=(), standing=(), steps=(), open_cracks=.35, seed=11, texture='crust', tile=.95):
        """`stream`: (x, y, half width) points of the melt; `standing`: (x, y, radius) kept flat and closed, where a model stands;
        `steps`: (x, y, radius) the claws, pressed into the ash. The grid is finest in the middle."""
        s = np.linspace(-1, 1, count)
        line = np.sinh(s * 3.2) / math.sinh(3.2) * half      # about 2.3 mm apart in the middle, 26 mm at the edge
        x, y = (a.astype('f4') for a in np.meshgrid(line, line, indexing='xy'))
        wx, wy = x + fbm(x * 1.7, y * 1.7, seed, 4) * .10, y + fbm(x * 1.7, y * 1.7, seed + 9, 4) * .10
        cell, border, to_x, to_y = plates(wx / plate + 31, wy / plate + 31, seed)
        border = border * plate
        flat = np.zeros_like(x)
        for a, b, r in standing:
            flat = np.maximum(flat, 1 - smooth(r * .8, r * 1.5, np.hypot(x - a, y - b)))
        melt = np.full(x.shape, 9., 'f4')                    # distance to the shore of the stream; negative in it
        for (ax, ay, aw), (bx, by, bw) in zip(stream, stream[1:]):
            t = np.clip(((wx - ax) * (bx - ax) + (wy - ay) * (by - ay)) / ((bx - ax) ** 2 + (by - ay) ** 2), 0, 1)
            melt = np.minimum(melt, np.hypot(wx - ax - t * (bx - ax), wy - ay - t * (by - ay)) - aw - t * (bw - aw))
        rng = np.random.default_rng(seed)
        lift, lean_x, lean_y = (rng.normal(0, k, 4096).astype('f4')[cell] for k in (.016, .035, .035))
        loose = fbm(x * .55, y * .55, seed + 20, 3)
        gap = np.clip(open_cracks * (.25 + loose) + .9 * np.exp(-np.clip(melt, 0, None) / .28), 0, 1) * (1 - flat) * .045
        h = (fbm(x * .35, y * .35, seed + 30, 4) * .10 + (lift - (to_x * lean_x + to_y * lean_y) * plate)) * (1 - flat)
        h += fbm(x * 2.6, y * 2.6, seed + 40, 5) * (.016 - .010 * flat)
        relief = self.sample(self.swatches / f'{texture}_height.png', x / tile, y / tile, 4)
        apart = np.gradient(line).astype('f4')
        carried = np.clip(.006 / np.maximum.outer(apart, apart), 0, 1)               # far out the grid is too coarse for it
        h += (relief - .5) * (.018 - .006 * flat) * carried
        h -= .022 * np.exp(-border / .016) * (1 - .55 * flat)                      # rounded edges of the plates
        for a, b, r in steps:
            d = np.hypot(x - a, y - b)
            h += -.55 * r * np.exp(-(d / r) ** 2) + .22 * r * np.exp(-((d - 1.9 * r) / (.55 * r)) ** 2)
        inside = np.minimum(border - gap, melt)              # below 0: open
        h = np.where(inside < 0, np.maximum(h + inside * 3, -.35), h - .03 * np.exp(-np.clip(melt, 0, None) / .10))
        edge = np.exp(-(inside / .02) ** 2)                  # the rim of a crack in the grid would be a saw: made even
        for _ in range(4):
            even = h.copy()
            even[1:-1] = (h[:-2] + 2 * h[1:-1] + h[2:]) / 4
            even[:, 1:-1] = (even[:, :-2] + 2 * even[:, 1:-1] + even[:, 2:]) / 4
            h += (even - h) * edge
        i = np.arange(count * count, dtype='i4').reshape(count, count)
        quads = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)
        m = self.mesh('Ground', np.stack([x, y, h], -1).reshape(-1, 3), quads)
        warm = np.maximum(np.where(gap > .004, np.exp(-np.clip(inside, 0, None) / .014), 0), np.exp(-np.clip(melt, 0, None) / .030))
        warm *= .45 + .55 * smooth(.004, .022, -inside)      # the rim is burnt and dark, the glow comes from below it
        self.paint(m, 'heat', warm.ravel())
        self.paint(m, 'dust', np.clip(.5 + .7 * fbm(x * .9, y * .9, seed + 50, 5) - relief * .5 + .25, 0, 1).ravel())
        m.materials.append(self.crust(texture, tile))
        self.line, self.height = line, h
        self.say('ground', f'{len(quads):,} faces')
        return self.add('Ground', m)

    def earth(self, half=9., count=2200, texture='ground_mud', tile=.95, uneven=1., steps=(), marks=240, seed=11, hills=(), standing=()):
        """Trodden earth with the prints of `steps`, (x, y, radius) pressed in by those who stand there, and `marks` older ones. `hills`: (x, y, radius, height).
        `standing`: (x, y, radius) level at height 0, where a model stands: it is posed on a plane."""
        line = np.sinh(np.linspace(-1, 1, count) * 2.4) / math.sinh(2.4) * half
        x, y = (a.astype('f4') for a in np.meshgrid(line, line, indexing='xy'))
        h = (fbm(x * .3, y * .3, seed, 4) * .035 + fbm(x * 1.9, y * 1.9, seed + 5, 5) * .013) * uneven
        relief, apart = self.sample(self.swatches / f'{texture}_height.png', x / tile, y / tile, 4), np.gradient(line).astype('f4')
        relief = (relief - .5) * .020 * np.clip(.008 / np.maximum.outer(apart, apart), 0, 1)
        for a, b, r, high in hills:
            h += high * np.exp(-((x - a) ** 2 + (y - b) ** 2) / r ** 2).astype('f4')
        for a, b, r in standing:
            h *= smooth(r, r + 1.1, np.hypot(x - a, y - b)).astype('f4')
        h += relief
        rng = np.random.default_rng(seed)
        old = [(*rng.normal(0, half * .3, 2), rng.uniform(.040, .058), rng.uniform(.15, .5)) for _ in range(marks)]
        for a, b, r, deep in old + [(*s, 0.) for s in steps]:                # 0: a foot stands in it now, on its floor at height 0
            i, j = (slice(*np.searchsorted(line, (k - 3.2 * r, k + 3.2 * r))) for k in (a, b))
            d = np.hypot(x[j, i] - a, y[j, i] - b)
            rim, inside = .16 * r * np.exp(-((d - 1.5 * r) / (.42 * r)) ** 2), 1 - smooth(.75 * r, 1.2 * r, d)
            h[j, i] = h[j, i] + deep * (rim - .40 * r * inside) if deep else (h[j, i] + rim) * (1 - inside) + .002 * inside
        i = np.arange(count * count, dtype='i4').reshape(count, count)
        quads = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)
        m = self.mesh('Ground', np.stack([x, y, h], -1).reshape(-1, 3), quads)
        self.paint(m, 'damp', np.clip(.5 + .8 * fbm(x * .7, y * .7, seed + 50, 4) - h * 22, 0, 1).ravel())
        m.materials.append(self.soil(texture, tile))
        self.line, self.height = line, h
        self.say('earth', f'{len(quads):,} faces')
        return self.add('Ground', m)

    def soil(self, texture, tile):
        def build(n):
            at = n('ShaderNodeSeparateXYZ', {0: n('ShaderNodeTexCoord').outputs['Object']}).outputs
            uv = n('ShaderNodeCombineXYZ', {0: n.math('DIVIDE', at[0], tile), 1: n.math('DIVIDE', at[1], tile)}).outputs[0]
            where = n('ShaderNodeTexCoord').outputs['Object']
            broad = n('ShaderNodeTexNoise', {'Vector': where, 'Scale': .9, 'Detail': 5.}).outputs[0]
            fine = n('ShaderNodeTexNoise', {'Vector': where, 'Scale': 240., 'Detail': 8., 'Roughness': .7}).outputs[0]
            damp = n.span(n('ShaderNodeAttribute', attribute_name='damp').outputs['Fac'], .45, .95)
            shade = n.math('MULTIPLY', n.math('MULTIPLY_ADD', broad, .7, .34), n.span(damp, 0., 1., 1., .55))
            c = n.mix(1., n.image(self.swatches / f'{texture}_tile.png', uv), n('ShaderNodeCombineColor', {k: shade for k in range(3)}).outputs[0], 'MULTIPLY')
            rough = n.math('MULTIPLY', n.image(self.swatches / f'{texture}_rough.png', uv, data=True), n.span(damp, 0., 1., 1., .72))
            low = n('ShaderNodeBump', {'Strength': .8, 'Distance': .014, 'Height': n.image(self.swatches / f'{texture}_height.png', uv, data=True)})
            bump = n('ShaderNodeBump', {'Strength': n.span(damp, 0., 1., .5, .15), 'Distance': .0016, 'Height': fine, 'Normal': low})
            return n('ShaderNodeBsdfPrincipled', {'Base Color': c, 'Roughness': rough, 'Normal': bump}).outputs[0]
        return material(f'Crust {texture}', build)

    def grounds_at(self, x, y):
        """The height of the ground under many points."""
        i, j = (np.clip(np.searchsorted(self.line, k), 0, len(self.line) - 1) for k in (x, y))
        return self.height[j, i]

    def straw(self, count, middle, radius, long=(.10, .42), thick=(.0011, .0023), heap=.02, seed=12):
        """Loose straw over an oval (`radius`: along x, along y), denser in patches and towards its middle; `heap`: how high its stalks lie on each other there."""
        rng, sides, steps = np.random.default_rng(seed), 3, 5
        p = np.empty((0, 2))
        while len(p) < count:
            a, d = rng.uniform(0, 6.283, count), rng.random(count) ** .62
            q = np.stack([np.cos(a) * d * radius[0], np.sin(a) * d * radius[1]], 1) + middle
            p = np.concatenate([p, q[rng.random(count) < np.clip(.42 + .9 * fbm(q[:, 0] * 1.1, q[:, 1] * 1.1, seed, 4), .04, 1) * (1.15 - d)]])
        p = p[:count]
        t, a = np.linspace(-.5, .5, steps), rng.uniform(0, 6.283, count)
        size, bend = rng.uniform(*long, count), rng.normal(0, .22, count)
        along, across = np.stack([np.cos(a), np.sin(a)], 1), np.stack([-np.sin(a), np.cos(a)], 1)
        way = p[:, None] + (t[None, :, None] * along[:, None] + (t ** 2)[None, :, None] * across[:, None] * bend[:, None, None]) * size[:, None, None]
        near = np.clip(1 - np.linalg.norm((p - middle) / radius, axis=1), 0, 1)
        r = rng.uniform(*thick, count)
        up = self.grounds_at(way[..., 0], way[..., 1]) + (r + heap * near * rng.random(count) ** 1.6)[:, None] + np.abs(rng.normal(0, .05, count))[:, None] * (t + .5)[None] ** 2 * size[:, None]
        ring = np.linspace(0, 2 * np.pi, sides, endpoint=False)
        v = np.concatenate([way, up[..., None]], 2)[:, :, None] + r[:, None, None, None] * (np.cos(ring)[None, None, :, None] * np.concatenate([across, np.zeros((count, 1))], 1)[:, None, None]
                                                                                           + np.sin(ring)[None, None, :, None] * np.array((0, 0, 1.)))
        i = np.arange(steps * sides).reshape(steps, sides)
        one = np.stack([i[:-1], np.roll(i[:-1], -1, 1), np.roll(i[1:], -1, 1), i[1:]], -1).reshape(-1, 4)
        kinds = np.array([(.60, .50, .31), (.52, .41, .25), (.40, .32, .22), (.45, .41, .33)])
        colour = kinds[rng.choice(4, count, p=(.4, .3, .18, .12))] * rng.uniform(.7, 1.08, (count, 1))
        m = self.painted('Straw', v.reshape(-1, 3), (one[None] + (np.arange(count) * steps * sides)[:, None, None]).reshape(-1, 4), np.repeat(colour, steps * sides, 0), .55)
        return self.add('Straw', m)

    @staticmethod
    def sample(path, u, v, coarser=1):
        """A tiling grey picture read at many points, first made `coarser` times smaller."""
        im = bpy.data.images.load(str(path), check_existing=True)
        im.colorspace_settings.name = 'Non-Color'
        w, h = im.size
        px = np.empty(w * h * im.channels, 'f4')
        im.pixels.foreach_get(px)
        px = px.reshape(h, w, -1)[:, :, 0]
        w, h = w // coarser, h // coarser
        px = px[:h * coarser, :w * coarser].reshape(h, coarser, w, coarser).mean((1, 3))
        a, b = (u % 1) * w, (v % 1) * h
        i, j = a.astype('i4'), b.astype('i4')
        s, t = a - i, b - j
        at = lambda dj, di: px[(j + dj) % h, (i + di) % w]   # noqa: E731
        out = (at(0, 0) * (1 - s) + at(0, 1) * s) * (1 - t) + (at(1, 0) * (1 - s) + at(1, 1) * s) * t
        lo, hi = np.percentile(px[::7, ::7], (1, 99))
        return np.clip((out - lo) / (hi - lo), 0, 1).astype('f4')

    def ground_at(self, x, y):
        if self.height is None:
            return 0.
        i, j = np.searchsorted(self.line, (x, y))
        k = len(self.line) - 1
        return float(self.height[min(j, k), min(i, k)])

    def crust(self, texture, tile):
        def build(n):
            at = n('ShaderNodeSeparateXYZ', {0: n('ShaderNodeTexCoord').outputs['Object']}).outputs
            uv = n('ShaderNodeCombineXYZ', {0: n.math('DIVIDE', at[0], tile), 1: n.math('DIVIDE', at[1], tile)}).outputs[0]
            colour = n.image(self.swatches / f'{texture}_tile.png', uv)
            height = n.image(self.swatches / f'{texture}_height.png', uv, data=True)
            rough = n.image(self.swatches / f'{texture}_rough.png', uv, data=True)
            heat, dust = (n('ShaderNodeAttribute', attribute_name=k).outputs['Fac'] for k in ('heat', 'dust'))
            where = n('ShaderNodeTexCoord').outputs['Object']
            fine = n('ShaderNodeTexNoise', {'Vector': where, 'Scale': 260., 'Detail': 8., 'Roughness': .7}).outputs[0]
            up = n.span(n('ShaderNodeSeparateXYZ', {0: n('ShaderNodeNewGeometry').outputs['Normal']}).outputs[2], .55, .95)
            lies = n.math('MULTIPLY', up, n.span(n.math('MULTIPLY_ADD', n.math('SUBTRACT', fine, .5), .8, dust), .45, .95))
            c = n.mix(1., colour, (.62, .60, .62), 'MULTIPLY')
            c = n.mix(n.math('MULTIPLY', lies, .85), c, tuple(x * .85 for x in ASH))
            c = n.mix(n.math('MULTIPLY', heat, .8), c, (.012, .008, .007))                            # burnt black beside the melt
            wall = n.span(n('ShaderNodeSeparateXYZ', {0: n('ShaderNodeNewGeometry').outputs['True Normal']}).outputs[2], .25, .7, 1., 0.)
            c = n.mix(wall, c, (.016, .012, .011))                                                    # the sides of a crack
            r = n.math('ADD', n.math('MULTIPLY', rough, .78), n.math('MULTIPLY', n.math('MAXIMUM', lies, wall), .35), clamp=True)
            low = n('ShaderNodeBump', {'Strength': .7, 'Distance': .012, 'Height': height})
            bump = n('ShaderNodeBump', {'Strength': .5, 'Distance': .0016, 'Height': fine, 'Normal': low})
            glow = n.math('MULTIPLY', n.math('POWER', heat, 2.2), n.span(n('ShaderNodeTexNoise', {'Vector': where, 'Scale': 22., 'Detail': 6.}).outputs[0], .35, .65))
            glow = n.math('MAXIMUM', glow, n.math('MULTIPLY', wall, n.math('MULTIPLY', n.span(at[2], -.002, -.05), .62)))
            return n('ShaderNodeBsdfPrincipled', {'Base Color': c, 'Roughness': r, 'Normal': bump, 'Emission Color': n.ramp(glow, MELT), 'Emission Strength': 2.6}).outputs[0]
        return material(f'Crust {texture}', build)

    def lava(self, level=-.045, half=12., strength=1.5, scale=1.):
        """The melt under the plates: one sheet, dark skin torn open over the heat."""
        def build(n):
            where = n('ShaderNodeVectorMath', {0: n('ShaderNodeTexCoord').outputs['Object'], 1: (scale,) * 3}, operation='MULTIPLY').outputs[0]
            bend = n('ShaderNodeTexNoise', {'Vector': where, 'Scale': 1.6, 'Detail': 4.}).outputs[1]
            at = n('ShaderNodeVectorMath', {0: where, 1: n('ShaderNodeVectorMath', {0: bend, 1: (.5,) * 3}, operation='MULTIPLY').outputs[0]}, operation='ADD').outputs[0]
            edge = n('ShaderNodeTexVoronoi', {'Vector': at, 'Scale': 5.5}, feature='DISTANCE_TO_EDGE').outputs[0]
            fine = n('ShaderNodeTexNoise', {'Vector': at, 'Scale': 14., 'Detail': 9., 'Roughness': .62}).outputs[0]
            broad = n('ShaderNodeTexNoise', {'Vector': where, 'Scale': 1.1, 'Detail': 3.}).outputs[0]
            open_ = n.math('ADD', n.span(edge, .0, .16, 1., .0), n.math('MULTIPLY', n.math('SUBTRACT', fine, .5), 1.5))
            heat = n.math('ADD', n.math('MULTIPLY', open_, .62), n.span(broad, .35, .7, -.12, .42), clamp=True)
            bump = n('ShaderNodeBump', {'Strength': 1., 'Distance': .02, 'Height': n.math('SUBTRACT', fine, n.math('MULTIPLY', heat, .6))})
            return n('ShaderNodeBsdfPrincipled', {'Base Color': (.02, .016, .015, 1), 'Roughness': n.span(heat, .1, .6, .62, .3), 'Normal': bump,
                                                  'Emission Color': n.ramp(heat, MELT), 'Emission Strength': strength}).outputs[0]
        s = np.array([(-half, -half, level), (half, -half, level), (half, half, level), (-half, half, level)], 'f4')
        m = self.mesh('Lava', s, np.array([(0, 1, 2, 3)]))
        m.materials.append(material('Lava', build))
        return self.add('Lava', m)

    # ---- the model

    def grass(self, count, at, radius, high=(.10, .34), wide=(.0022, .0046), clump=13, eared=.03, trod=(), keep=(), lens=None, seed=31, share=1.):
        """Grass over an oval, in tufts, blade by blade. `trod`: ways (x0, y0, x1, y1, half width) where feet keep it short and thin, down to the bare
        earth; `keep`: boxes (x0, y0, x1, y1) where none grows, such as a house; `lens`: (x, y) of a low camera, with nothing right before it. `eared`: how many of the tufts have stems with an ear.
        `share`: a part of the blades, each as much wider, for a set that has to be light."""
        rng, steps = np.random.default_rng(seed), 5
        want, tufts, short = int(count * share / clump), np.empty((0, 2)), np.empty(0)
        for _ in range(400):
            a, d = rng.uniform(0, 6.283, want * 2), rng.random(want * 2) ** .5
            p = np.stack([np.cos(a) * d * radius[0], np.sin(a) * d * radius[1]], 1) + at
            worn = np.zeros(len(p))
            for x0, y0, x1, y1, w in trod:
                way = np.array((x1 - x0, y1 - y0), 'f8')
                along = np.clip(((p - (x0, y0)) @ way) / (way @ way), 0, 1)
                off = np.linalg.norm(p - (x0, y0) - along[:, None] * way, axis=1) + .55 * w * fbm(p[:, 0] * .9, p[:, 1] * .9, seed + 3, 4)
                worn = np.maximum(worn, 1 - smooth(.55 * w, 1.45 * w, off))
            likely = np.clip(.62 + 1.1 * fbm(p[:, 0] * .7, p[:, 1] * .7, seed, 4), .12, 1) * (1 - .985 * worn ** .6) * (1 - smooth(.86, 1., d))
            for x0, y0, x1, y1 in keep:
                likely[(p[:, 0] > x0) & (p[:, 0] < x1) & (p[:, 1] > y0) & (p[:, 1] < y1)] = 0
            if lens is not None:
                likely[np.hypot(*(p - lens).T) < 1.1] = 0
            ok = rng.random(len(p)) < likely
            tufts, short = np.concatenate([tufts, p[ok]]), np.concatenate([short, worn[ok]])
            if len(tufts) >= want:
                break
        tufts, short = tufts[:want], short[:want]
        n = len(tufts)
        tall = rng.uniform(*high, n) * (1 - .72 * short) * np.clip(1 + .9 * fbm(tufts[:, 0] * .5, tufts[:, 1] * .5, seed + 9, 3), .55, 1.5)
        of = np.repeat(np.arange(n), clump)
        t = np.linspace(0, 1, steps)
        turn, out = rng.uniform(0, 6.283, len(of)), rng.random(len(of)) ** .7
        lean = np.stack([np.cos(turn), np.sin(turn)], 1)
        long = tall[of] * rng.uniform(.55, 1.12, len(of))
        root = tufts[of] + lean * (out * (.014 + .16 * tall[of]))[:, None]
        fall = out * rng.uniform(.25, 1.05, len(of)) + .06                    # how far it bends over, more where it stands outside
        angle = fall[:, None] * t[None] ** 1.25 * 1.55
        ds = long[:, None] / (steps - 1)
        flat, up = (np.concatenate([np.zeros((len(of), 1)), np.cumsum(f((angle[:, 1:] + angle[:, :-1]) / 2) * ds, 1)], 1) for f in (np.sin, np.cos))
        path = np.concatenate([root[:, None] + lean[:, None] * flat[:, :, None], (self.grounds_at(root[:, 0], root[:, 1])[:, None] - .006 + up)[:, :, None]], 2)
        twist = turn + np.pi / 2 + rng.normal(0, .5, len(of))
        side = np.stack([np.cos(twist), np.sin(twist), np.zeros(len(of))], 1)
        far = np.linalg.norm(tufts[of], axis=1)
        half = rng.uniform(*wide, len(of)) / share ** .6 * (1 + np.clip(far - 15, 0, 12) * .10)
        half = half[:, None] * np.interp(t, (0, .25, .6, 1), (.62, 1, .86, .06))[None]
        v = np.stack([path - side[:, None] * half[:, :, None], path + side[:, None] * half[:, :, None]], 2)
        i = np.arange(steps * 2).reshape(steps, 2)
        one = np.stack([i[:-1, 0], i[:-1, 1], i[1:, 1], i[1:, 0]], -1)
        f = (one[None] + (np.arange(len(of)) * steps * 2)[:, None, None]).reshape(-1, 4)
        kinds = np.array([(.27, .33, .17), (.34, .38, .19), (.43, .42, .24), (.52, .46, .29)])            # fresh, light, yellowing, dry
        dry = np.clip(.42 + 1.2 * fbm(tufts[:, 0] * .8, tufts[:, 1] * .8, seed + 20, 3), 0, 1)[of] + rng.normal(0, .22, len(of)) + .35 * short[of]
        k = np.clip(dry, 0, .999) * 3
        c = kinds[k.astype(int)] * (1 - k % 1)[:, None] + kinds[k.astype(int) + 1] * (k % 1)[:, None]
        c = c * rng.uniform(.75, 1.12, (len(of), 1))
        c = c[:, None] * np.interp(t, (0, .35, 1), (.42, .85, 1.1))[None, :, None] + np.clip(dry - .5, 0, .5)[:, None, None] * (t ** 3)[None, :, None] * np.array((.22, .10, .02))
        m = self.painted('Grass', v.reshape(-1, 3), f, np.repeat(np.clip(c, 0, 1).reshape(-1, 3), 2, 0), .5)
        m.materials[0] = material('Leaf', self.leaf)
        self.add('Grass', m)
        # the stems with an ear: a round stalk that swells near its top
        stems = tufts[(rng.random(n) < eared) & (short < .3)]
        if len(stems):
            n, t, ring = len(stems), np.array((0, .4, .72, .80, .84, .90, .96, 1.)), np.linspace(0, 2 * np.pi, 4, endpoint=False)
            thick = np.array((.0013, .0011, .0009, .0009, .0036, .0044, .0032, .0006)) * share ** -.4
            turn, long, bend = rng.uniform(0, 6.283, n), high[1] * rng.uniform(1.25, 2.1, n), rng.uniform(.05, .34, n)
            lean = np.stack([np.cos(turn), np.sin(turn)], 1)
            way = np.concatenate([stems[:, None] + lean[:, None] * (bend * long)[:, None, None] * (t ** 2.2)[None, :, None], (self.grounds_at(stems[:, 0], stems[:, 1])[:, None] + long[:, None] * t[None] * (1 - .25 * bend[:, None] * t[None]))[:, :, None]], 2)
            v = way[:, :, None] + np.stack([np.cos(ring), np.sin(ring), 0 * ring], 1)[None, None] * thick[None, :, None, None]
            i = np.arange(len(t) * 4).reshape(len(t), 4)
            one = np.stack([i[:-1], np.roll(i[:-1], -1, 1), np.roll(i[1:], -1, 1), i[1:]], -1).reshape(-1, 4)
            c = np.array([(.46, .42, .26), (.55, .47, .30)])[(t > .8).astype(int)][None, :, None] * rng.uniform(.75, 1.1, (n, 1, 1, 1))
            self.add('Ears', self.painted('Ears', v.reshape(-1, 3), (one[None] + (np.arange(n) * len(t) * 4)[:, None, None]).reshape(-1, 4), np.broadcast_to(c, v.shape).reshape(-1, 3), .7))
        self.say('grass', f'{len(of):,} blades, {len(stems):,} ears')

    @staticmethod
    def leaf(n):
        """A blade: its colour per vertex, and light from behind comes through it."""
        c = n('ShaderNodeGamma', {0: n('ShaderNodeAttribute', attribute_name='colour').outputs['Color'], 1: 2.2}).outputs[0]
        solid = n('ShaderNodeBsdfPrincipled', {'Base Color': c, 'Roughness': n('ShaderNodeAttribute', attribute_name='rough').outputs['Fac']}).outputs[0]
        return n('ShaderNodeMixShader', {0: .38, 1: solid, 2: n('ShaderNodeBsdfTranslucent', {'Color': c}).outputs[0]}).outputs[0]

    @staticmethod
    def wears(maps):
        """{kind: file} of the pictures of a model, as far as it has them. `maps`: a path with {} for the kind, or a path for each kind."""
        files = maps if isinstance(maps, dict) else {k: maps.format(k) for k in MAPS}
        return {k: ROOT / files[k] for k in MAPS if k in files and (ROOT / files[k]).is_file()}

    def creature(self, blend, maps, wet=.25, flesh=.3, glow=1.7, inside=.012, tools=None, skin_from=0., fur=None, who=''):
        """The model as it is delivered: the mesh and rig of its clip file, its own maps, nothing else. `maps`: a path with {} for
        BaseColor, Normal, ORM and Emissive. `tools`: what it holds, {object of the clip file: its maps}. `skin_from`: how bright a
        colour has to be to count as flesh, where the model also wears leather or cloth. `fur`: {strands: its file, tint: {group: factor}}.
        `who`: its name where several models stand in one set."""
        with bpy.data.libraries.load(str(ROOT / blend)) as (have, want):
            want.objects, want.actions = have.objects, have.actions
            called = list(have.objects), list(have.actions)
        objects = {k: o for k, o in zip(called[0], want.objects) if o}        # by the names of the file: a second model brings the same ones
        self.rig = next(o for o in objects.values() if o.type == 'ARMATURE')
        self.body = max((o for o in objects.values() if o.type == 'MESH'), key=lambda o: len(o.data.vertices))
        hidden = bpy.data.collections.new('Posing')
        self.scene.collection.children.link(hidden)
        self.tools = [objects[k] for k in tools or {}]
        for o in (self.rig, self.body, *self.tools):
            hidden.objects.link(o)
            o.hide_render = True
        self.maps_used, self.skin_from = {}, skin_from       # by the name of the material

        def build(n, maps):
            have = self.wears(maps)
            read = lambda kind, data=False: n.image(have[kind], data=data)   # noqa: E731
            colour, orm = read('BaseColor'), n.parts(read('ORM', True))
            _, rich, bright = n('ShaderNodeSeparateColor', {0: colour}, mode='HSV').outputs
            skin = n.span(rich, .18, .42)                     # flesh is coloured, crust and horn are grey
            if skin_from:
                skin = n.math('MULTIPLY', skin, n.span(bright, skin_from, skin_from * 1.8))
            shade = n.math('MULTIPLY_ADD', orm[0], .5, .5)
            c = n.mix(1., colour, n('ShaderNodeCombineColor', {k: shade for k in range(3)}).outputs[0], 'MULTIPLY')
            normal = n('ShaderNodeNormalMap', {'Color': read('Normal', True)}).outputs[0]
            heart = n('ShaderNodeAttribute', attribute_type='OBJECT', attribute_name='glow').outputs['Fac']
            node = n('ShaderNodeBsdfPrincipled', {
                'Base Color': c, 'Roughness': orm[1], 'Metallic': orm[2], 'Normal': normal,
                'Subsurface Weight': n.math('MULTIPLY', skin, flesh), 'Subsurface Radius': (1., .32, .2), 'Subsurface Scale': inside,
                'Coat Weight': n.math('MULTIPLY', skin, wet), 'Coat Roughness': .16, 'Coat Normal': normal,
                **({'Emission Color': read('Emissive'), 'Emission Strength': n.math('MULTIPLY', heart, glow)} if 'Emissive' in have else {})})
            return node.outputs[0]
        self.skins = []
        for name, own in (('Creature', maps), *((f'Creature {k}', v) for k, v in (tools or {}).items())):
            name = f'{name} {who}'.strip()
            self.skins.append(material(name, lambda n, own=own: build(n, own)))
            self.maps_used[name] = [(f, MAPS[k]) for k, f in self.wears(own).items()]
        self.cast[who] = SimpleNamespace(rig=self.rig, body=self.body, tools=self.tools, skins=self.skins, clips=dict(zip(called[1], want.actions)), fur=None)
        if fur:
            self.cast[who].fur = self.strands(fur, self.wears(maps)['BaseColor'])
        return self

    def strands(self, fur, colour):
        """The hair of a model: its strands at rest, each with the bones of the skin it grows from and the painted colour there."""
        s, m, rig = np.load(ROOT / fur['strands']), self.body.data, self.rig
        rest, tris = np.empty(len(m.vertices) * 3, 'f4'), np.empty(len(m.polygons) * 3, 'i4')
        m.vertices.foreach_get('co', rest)
        m.polygons.foreach_get('vertices', tris)
        rest, corner = rest.reshape(-1, 3), tris.reshape(-1, 3)[s['face']]
        off = s['co'][s['offset'][:-1]] - (rest[corner] * s['bary'][:, :, None]).sum(1)
        shift = np.median(off, 0)                                 # the rig stands beside the place where the hair was made
        if np.abs(off - shift).max() > .005:
            raise SystemExit(f'{fur["strands"]}: these strands do not belong to this mesh')
        bones = {b.name: k for k, b in enumerate(rig.data.bones)}
        group, weight = {g.index: bones[g.name] for g in self.body.vertex_groups if g.name in bones}, np.zeros((len(rest), len(bones)), 'f4')
        for v in m.vertices:
            for g in v.groups:
                if g.group in group:
                    weight[v.index, group[g.group]] = g.weight
        weight /= np.maximum(weight.sum(1, keepdims=True), 1e-9)
        im = bpy.data.images.load(str(colour), check_existing=True)
        px = np.empty(im.size[0] * im.size[1] * 4, 'f4')
        im.pixels.foreach_get(px)
        u, v = s['root_uv'].T
        c = px.reshape(im.size[1], im.size[0], 4)[(v * im.size[1]).astype('i4').clip(0, im.size[1] - 1), (u * im.size[0]).astype('i4').clip(0, im.size[0] - 1), :3]
        c = np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
        c = c * np.array([np.broadcast_to(fur.get('tint', {}).get(str(g), 1.), 3) for g in s['groups']])[s['group']]
        self.say(Path(fur['strands']).name, f'{len(c):,} strands')
        return SimpleNamespace(co=s['co'] - shift, radius=s['radius'], size=np.diff(s['offset']), weight=(weight[corner] * s['bary'][:, :, None]).sum(1), colour=np.c_[c, np.ones(len(c))].astype('f4'))

    def hair(self, name, who):
        """The strands of a model in the pose its rig has now: each goes with the skin at its root."""
        m, f = self.cast[who], self.cast[who].fur
        bones = np.array([m.rig.matrix_world @ m.rig.pose.bones[b.name].matrix @ b.matrix_local.inverted() for b in m.rig.data.bones], 'f4')
        turn = (f.weight @ bones.reshape(len(bones), 16)).reshape(-1, 4, 4)[np.repeat(np.arange(len(f.size)), f.size)]
        c = bpy.data.hair_curves.new(name)
        c.add_curves(f.size.tolist())
        c.attributes['position'].data.foreach_set('vector', ((turn[:, :3, :3] @ f.co[:, :, None])[..., 0] + turn[:, :3, 3]).astype('f4').ravel())
        c.attributes.new('radius', 'FLOAT', 'POINT').data.foreach_set('value', f.radius)
        c.attributes.new('root_colour', 'FLOAT_COLOR', 'CURVE').data.foreach_set('color', f.colour.ravel())

        def build(n):
            along = n.span(n('ShaderNodeHairInfo').outputs['Intercept'], 0., 1., .52, .95, 'LINEAR')      # darker where it lies deep
            shade = n('ShaderNodeVectorMath', {0: n('ShaderNodeAttribute', attribute_name='root_colour').outputs['Color'], 1: n('ShaderNodeCombineXYZ', {k: along for k in range(3)})}, operation='MULTIPLY').outputs[0]
            node = n('ShaderNodeBsdfHairPrincipled', {'Color': shade, 'Roughness': .5, 'Radial Roughness': .55, 'Random Roughness': .2})
            return node.outputs[0]
        c.materials.append(material('Fur', build))
        return c

    def pose(self, clip, frame, part=0, who=''):
        """The points of the model in one frame of one of its clips, at the origin, looking towards -Y. `part`: 0 the body, then its tools."""
        model = self.cast[who]
        action = model.clips[clip]
        data = model.rig.animation_data or model.rig.animation_data_create()
        data.action = action
        if hasattr(data, 'action_slot') and action.slots:
            data.action_slot = action.slots[0]
        self.scene.frame_set(int(frame), subframe=frame % 1)
        body = (model.body, *model.tools)[part]
        seen = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
        m = bpy.data.meshes.new_from_object(seen)
        m.transform(seen.matrix_world)
        m.materials.clear()
        m.materials.append(model.skins[part])
        m.name = f'{clip}@{frame}'
        return m

    def stand(self, clip, frame, x=0., y=0., yaw=0., scale=1., z=0., glow=1., who=''):
        o, model = self.add(f'{clip}@{frame}', self.pose(clip, frame, who=who)), self.cast[who]
        o.location, o.rotation_euler, o.scale = (x, y, z), Euler((0, 0, math.radians(yaw))), (scale,) * 3
        o['glow'] = float(glow)
        for k, tool in enumerate(model.tools):
            t = self.add(f'{clip}@{frame} {tool.name}', self.pose(clip, frame, k + 1, who))
            t.parent, t['glow'] = o, float(glow)
        if model.fur:
            self.add(f'{clip}@{frame} fur', self.hair(f'{clip}@{frame} fur', who)).parent = o
        bpy.context.view_layer.update()
        return o

    def perch(self, on, clip, frame, near, facing, reach=.5, up=(0, 0, 1), scale=1., glow=1., tries=500, sink=.004, seed=1, steepest=35., who='', stands=None):
        """Stands the model on whatever `on` is (objects of the set): looks round `near` for the place where its claws all find
        ground, and leans it with that ground. `facing`: the direction its head points to; `up`: away from the surface, so a wall
        is climbed with a level one. The pose itself is never changed. Says how far the worst claw is from the surface."""
        bpy.context.view_layer.update()
        trees = []
        for o in on:
            v, f = np.empty(len(o.data.vertices) * 3, 'f4'), []
            o.data.vertices.foreach_get('co', v)
            m = np.array(o.matrix_world, 'f4')
            o.data.calc_loop_triangles()
            f = np.empty(len(o.data.loop_triangles) * 3, 'i4')
            o.data.loop_triangles.foreach_get('vertices', f)
            trees.append(BVHTree.FromPolygons((v.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]).tolist(), f.reshape(-1, 3).tolist()))
        mesh = self.pose(clip, frame, who=who)
        v = np.empty(len(mesh.vertices) * 3, 'f4')
        mesh.vertices.foreach_get('co', v)
        v = v.reshape(-1, 3) * scale
        low, claws = v[v[:, 2] < .012 * scale], []
        while len(low):
            close = np.hypot(*(low - low[0])[:, :2].T) < .06 * scale
            claws.append((*low[close].mean(0)[:2], 0.))
            low = low[~close]
        claws, rng = np.array(claws), np.random.default_rng(seed)
        body = v[rng.choice(len(v), 260, replace=False)]
        body = body[body[:, 2] > .03 * scale]
        level, best = Vector(up).normalized(), (9., None, 0)

        def down(p, n, far=.8):
            hits = [h for t in trees if (h := t.ray_cast(p + n * far * .5, -n, far))[0]]
            return min(hits, key=lambda h: h[3])[0] if hits else None
        for _ in range(0 if stands else tries):
            n = level.copy()
            at = down(Vector(near) + Vector(rng.uniform(-reach, reach, 3)), n, 2.4)
            if at is None:
                continue
            head = Matrix.Rotation(rng.uniform(-.22, .22), 3, n) @ Vector(facing)
            for _ in range(5):
                forward = (head - n * head.dot(n)).normalized()
                turn = Matrix((forward.cross(n) * -1, -forward, n)).transposed()       # columns: left side, back, up
                hits = [down(at + turn @ Vector(c), n) for c in claws]
                if any(h is None for h in hits):
                    break
                p = np.array(hits)
                middle = p.mean(0)
                w = Vector(np.linalg.svd(p - middle)[2][2])
                n = w if w.dot(n) > 0 else -w
                forward = (head - n * head.dot(n)).normalized()
                turn = Matrix((forward.cross(n) * -1, -forward, n)).transposed()
                at = Vector(middle) - turn @ Vector(claws.mean(0))
            else:
                if n.angle(level) > math.radians(steepest):
                    continue
                off = float(np.abs((p - middle) @ np.array(n)).max())
                inside = sum(1 for b in body if (h := down(q := at + turn @ Vector(b), n, 1.)) is not None and (h - q).dot(n) > .015)
                worst = off + .02 * inside / 10
                if worst < best[0]:
                    best = (worst, Matrix.Translation(at - n * sink) @ turn.to_4x4() @ Matrix.Scale(scale, 4), off, inside)
        if stands:                                        # known already: the place kept in the file
            best = (0., Matrix([*stands, (0, 0, 0, 1)]) @ Matrix.Scale(scale, 4), 0., 0)
        if best[1] is None:
            raise SystemExit(f'no place for {clip} near {near}')
        self.say(f'{clip}@{frame} stands: worst claw {best[2] * 1000:.0f} mm off, {best[3]} of {len(body)} body points in the surface')
        o = self.add(f'{clip}@{frame}', mesh)
        o.matrix_world = best[1]
        o['glow'] = float(glow)
        bpy.context.view_layer.update()
        return o

    @staticmethod
    def points(o):
        v = np.empty(len(o.data.vertices) * 3, 'f4')
        o.data.vertices.foreach_get('co', v)
        m = np.array(o.matrix_world, 'f4')
        return v.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]

    def touching(self, o, height=.012, radius=.011):
        """Where the model stands: one (x, y, radius) for each claw on the ground."""
        p = self.points(o)
        p, out = p[p[:, 2] < height][:, :2], []
        while len(p):
            near = np.hypot(*(p - p[0]).T) < .06
            out.append((*p[near].mean(0), radius))
            p = p[~near]
        return out

    # ---- air, sparks, light, camera

    def air(self, density=.007, colour=(.75, .80, .9), size=(24, 24, 9), forward=.35):
        def build(n):
            return n('ShaderNodeBsdfTransparent').outputs[0]
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, size[2] / 2 - 1))
        self.thick = density
        o = bpy.context.object
        o.name, o.scale = 'Air', size
        m = material('Air', build)
        n = Nodes(m.node_tree)
        out = next(x for x in m.node_tree.nodes if x.type == 'OUTPUT_MATERIAL')
        for link in list(out.inputs['Surface'].links):
            m.node_tree.links.remove(link)
        n.put(out.inputs['Volume'], n('ShaderNodeVolumeScatter', {'Color': (*colour, 1), 'Density': density, 'Anisotropy': forward}))
        o.data.materials.append(m)
        return o

    def sparks(self, count, source, size=(.0010, .0030), rise=1.6, spread=.5, strength=14., seed=5, name='Sparks', free=None):
        """Embers in flight over `source(rng) -> (x, y, z)`; each a short streak along its way. `free`:
        (camera, target, radius), no spark between the two so near the line of sight, so that none covers the face."""
        rng = np.random.default_rng(seed)
        ball, tris = self.bead()
        v, f = [], []
        for k in range(count):
            up = rng.random() ** 1.7 * rise
            x, y, z = source(rng)
            way = np.array((rng.normal(0, .55), rng.normal(0, .55), rng.uniform(.4, 1.)))
            way /= np.linalg.norm(way)
            r, long = rng.uniform(*size), rng.uniform(1, 5) ** 1.2
            at = np.array((x + rng.normal(0, spread * (.15 + up / rise)), y + rng.normal(0, spread * (.15 + up / rise)), z + up))
            if free is not None:
                eye, to = np.array(free[0]), np.array(free[1]) - free[0]
                k_ = float((at - eye) @ to / (to @ to))
                if k_ < .35 or (k_ < 1.1 and np.linalg.norm(at - eye - k_ * to) < free[2] * k_):
                    continue
            p = ball * r
            p = p + np.outer(p @ way, way) * (long - 1)
            f.append(tris + len(v) * len(ball))
            v.append(p + at)
        m = self.mesh(name, np.concatenate(v), np.concatenate(f))
        self.paint(m, 'heat', np.repeat(rng.uniform(.55, 1, len(v)), len(ball)))
        m.materials.append(self.ember(name, strength))
        return self.add(name, m)

    def flakes(self, count, box, size=(.0015, .004), seed=6):
        """Ash in the air: small torn sheets, dark against the light and light against the dark. `box`: two corners."""
        rng = np.random.default_rng(seed)
        lo, hi = np.array(box)
        centre = rng.uniform(lo, hi, (count, 3))
        a, b = rng.normal(size=(2, count, 3))
        a /= np.linalg.norm(a, axis=1, keepdims=True)
        b = np.cross(a, b)
        b /= np.linalg.norm(b, axis=1, keepdims=True)
        r = rng.uniform(*size, (count, 1))
        v = np.stack([centre + a * r, centre + b * r * .7, centre - a * r * .8, centre - b * r], 1).reshape(-1, 3)
        m = self.mesh('Flakes', v, np.arange(count * 4).reshape(-1, 4))
        m.materials.append(material('Flakes', lambda n: n('ShaderNodeBsdfDiffuse', {'Color': (.10, .095, .09, 1)}).outputs[0]))
        return self.add('Flakes', m)

    @staticmethod
    def bead():
        t = (1 + 5 ** .5) / 2
        v = np.array([(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t), (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)], 'f4')
        f = np.array([(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)])
        return v / np.linalg.norm(v[0]), f

    def lamp(self, name, at, to, size, power, colour, spread=180.):
        d = bpy.data.lights.new(name, 'AREA')
        d.shape, d.size, d.energy, d.color, d.spread = 'DISK', size, power, colour, math.radians(spread)
        o = self.add(name, d)
        o.location = at
        o.rotation_euler = (Vector(to) - Vector(at)).to_track_quat('-Z', 'Y').to_euler()
        o.visible_camera = False
        return o

    def world(self, colour=(.35, .42, .55), strength=.012):
        w = self.scene.world or bpy.data.worlds.new('World')
        self.scene.world = w
        b = next((x for x in w.node_tree.nodes if x.type == 'BACKGROUND'), None) if w.node_tree else None
        if b is None:
            n = Nodes(w.node_tree)
            b = n('ShaderNodeBackground')
            n.put(n('ShaderNodeOutputWorld').inputs[0], b)
        b.inputs[0].default_value, b.inputs[1].default_value = (*colour, 1), strength

    def light(self, target, camera, rig, reach=1.7, spread=70., mood=DARK, haze=1.):
        """The lights of one picture. Each: name: (degrees round from the camera, degrees up, distance, size, watts, colour[, spread]);
        90 is to the right of the camera, 180 behind the model. `haze`: how much of them the air shows; 0 where a lamp stands in the picture."""
        base = math.atan2(camera[1] - target[1], camera[0] - target[0])
        for name, (turn, up, far, size, power, colour, *own) in rig.items():
            far, size, power = far * reach, size * reach, power * reach ** 2 * .22 * mood['lamps'].get(name, 1)      # the same light on the model, less of it on the set; .22: a narrow lamp is that much brighter ahead
            a, e = base + math.radians(turn), math.radians(up)
            at = Vector(target) + Vector((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e))) * far
            o = self.lamp(name, at, target, size, power, colour, *(own or [spread]))
            o.data.volume_factor, o.visible_volume_scatter = haze, haze > 0        # the first is for the catalogue, Cycles knows only the second
            self.through(o)

    def footlights(self, target, camera, rows, haze=0.):
        """The lights at the edge of a stage: low on the ground before the model, shining up at it. Each: degrees round from the camera,
        distance, size, watts, colour. They stand out of the picture: the camera does not see them."""
        base = math.atan2(camera[1] - target[1], camera[0] - target[0])
        for turn, far, size, power, colour in rows:
            a = base + math.radians(turn)
            x, y = target[0] + math.cos(a) * far, target[1] + math.sin(a) * far
            o = self.lamp('Footlight', (x, y, self.ground_at(x, y) + size * .6), target, size, power, colour, 95)
            o.data.volume_factor, o.visible_volume_scatter = haze, haze > 0
            self.through(o)

    def camera(self, at, target, lens=50., stop=8., focus=None, roll=0., shift=(0., 0.)):
        d = bpy.data.cameras.new('Camera')
        d.lens, d.sensor_width, d.clip_start, d.shift_x, d.shift_y = lens, 36, .01, *shift
        d.dof.use_dof, d.dof.aperture_fstop = True, stop
        d.dof.focus_distance = (Vector(focus or target) - Vector(at)).length
        d.dof.aperture_blades = 9
        o = self.add('Camera', d)
        o.location = at
        o.rotation_euler = ((Vector(target) - Vector(at)).to_track_quat('-Z', 'Y') @ Matrix.Rotation(math.radians(roll), 4, 'Z').to_quaternion()).to_euler()
        self.scene.camera = o
        return o

    def engine(self):
        s = self.scene
        s.render.engine = 'CYCLES'
        gpu_turn.queue()
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'OPTIX'
        prefs.get_devices()
        for d in prefs.devices:
            d.use = d.type == 'OPTIX'
        s.cycles.device = 'GPU'
        return s.cycles

    def render(self, out, width=3840, height=2160, samples=512, noise=.012, exposure=0., mood=DARK, bloom=.3):
        s, c = self.scene, self.engine()
        c.samples, c.use_adaptive_sampling, c.adaptive_threshold = samples, True, noise
        c.use_denoising, c.denoiser, c.denoising_use_gpu, c.denoising_input_passes, c.denoising_prefilter = True, 'OPENIMAGEDENOISE', True, 'RGB_ALBEDO_NORMAL', 'ACCURATE'
        c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces, c.volume_bounces = 8, 4, 4, 6, 1
        c.sample_clamp_indirect, c.use_light_tree, c.caustics_reflective, c.caustics_refractive = 6., True, False, False
        s.cycles_curves.shape = 'RIBBONS'
        s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = width, height, 100
        s.view_settings.view_transform = 'AgX'
        s.view_settings.look = mood['look']
        s.view_settings.exposure = exposure + mood['exposure']
        self.finish(bloom, mood)
        s.render.image_settings.file_format, s.render.image_settings.color_mode, s.render.image_settings.color_depth = 'PNG', 'RGB', '8'
        s.render.dither_intensity = 1.
        out = Path(out)
        out.parent.mkdir(parents=True, exist_ok=True)
        s.render.filepath = str(out.resolve())
        start = time.time()
        bpy.ops.render.render(write_still=True)
        self.say('saved', out.name, f'{width}x{height}', f'{time.time() - start:.0f} s')

    def finish(self, bloom, mood=DARK):
        """What a lens does to a very bright spot, the colour taken back a little, and darker corners."""
        old = self.scene.compositing_node_group
        if old:
            self.scene.compositing_node_group = None
            bpy.data.node_groups.remove(old)
        tree = bpy.data.node_groups.new('Finish', 'CompositorNodeTree')
        tree.interface.new_socket(name='Image', in_out='OUTPUT', socket_type='NodeSocketColor')
        n = Nodes(tree)
        seen = n('CompositorNodeRLayers').outputs['Image']
        seen = n('CompositorNodeGlare', {'Image': seen, 'Type': 'Bloom', 'Quality': 'High', 'Threshold': 1.6, 'Smoothness': .3, 'Strength': bloom, 'Size': .45, 'Maximum': 30., 'Clamp': True}).outputs['Image']
        grey = n('ShaderNodeVectorMath', {0: seen, 1: (.2126, .7152, .0722)}, operation='DOT_PRODUCT').outputs['Value']
        seen = n.mix(mood['saturation'], n('CompositorNodeCombineColor', {k: grey for k in range(3)}).outputs[0], seen)
        at = n('CompositorNodeImageCoordinates', {0: n('CompositorNodeRLayers').outputs['Image']}).outputs['Normalized']
        off = n('ShaderNodeVectorMath', {0: at, 1: (.5, .5, 0)}, operation='SUBTRACT').outputs[0]
        far = n('ShaderNodeVectorMath', {0: off, 1: off}, operation='DOT_PRODUCT').outputs['Value']       # 0 in the middle, .5 in a corner
        dim = n.span(far, .05, .5, 1., 1 - mood['vignette'])
        seen = n.mix(1., seen, n('CompositorNodeCombineColor', {k: dim for k in range(3)}).outputs[0], 'MULTIPLY')
        n.put(n('NodeGroupOutput').inputs[0], seen)
        self.scene.compositing_node_group = tree


def shots_wanted(all_shots, argv):
    """`-- [name ...] [--draft] [--out DIR]`: which pictures, small and quick or in full.
    `--view FILE NAME`: a picture from where the owner put the camera in UzCatalog, one of its views.json."""
    names, out, rest = [], None, [a for a in argv if a != '--draft']
    how = 'draft' if '--draft' in argv else 'full'
    view = None
    while rest:
        a = rest.pop(0)
        if a == '--out':
            out = Path(rest.pop(0))
        elif a == '--view':
            listing, wanted = Path(rest.pop(0)), rest.pop(0)
            view = next(v for v in json.loads(listing.read_text(encoding='utf8'))['views'] if v['name'] == wanted)
            names = [view['set']]
        elif a in all_shots:
            names.append(a)
        else:
            raise SystemExit(f'no picture called {a}; there are: {", ".join(all_shots)}')
    return names or list(all_shots), how, out, view


def set_file(model, name):
    """Where UzCatalog finds the set of a picture. Made from the scene file at any time, so it is kept with the previews."""
    return ROOT / 'Pipeline/panel/cache/sets' / model / f'{name}.uzset'
