"""Inside Blender (headless, --factory-startup): the body low's preparation and finishing steps around the UV chain.
Launched by Pipeline/engine/mh_conform_low.py on the probe's .blend (base_probe_blender.py output):
  blender -b WORK.blend --factory-startup --python Pipeline/engine/low_uv_blender.py -- prepare --keep Body Head --output OUT.blend --areas AREAS.json
      [--posed-ref POSED.blend]
      drops every other mesh (eyes, teeth, hidden MetaHuman parts: their own pieces) and writes each kept part's surface area in cm2;
      with --posed-ref, splits off the faces not visible from outside (mouth bag, eye sockets, deep nostrils and ear
      canals), classified on POSED.blend (the kept parts posed onto the high by fit_pose_to_high.py, same topology and
      face indices, with the eyes and teeth in place as occluders)
  blender -b WORK.blend --factory-startup --python Pipeline/engine/low_uv_blender.py -- finalize --output LOW.blend --bare BARE.blend
      --checker-dir DIR --resolution 4096 --sets Body__Upper Body__Lower Head
      welds each set's border duplicates (the FBX seam splits, kept until now so the chart tool followed the
      MetaHuman's seams), binds the sets and interiors to the armature, saves the low; a bare copy of the set objects
      (transforms applied, no armature, no modifiers, no parents); checker renders DIR/checker-board-{front,back,side}.png
  blender -b WORK.blend --factory-startup --python Pipeline/engine/low_uv_blender.py -- joints --output OUT.blend --report JOINTS.json
      moves the limb joints onto the conformed mesh (fit_joints): the Mesh to MetaHuman export keeps joints that do not
      describe the conformed mesh (clothed humanoid: wrist 51 mm, finger joints 66-94 mm outside their fingers, knee 36 mm)
  blender -b POSED.blend --factory-startup --python Pipeline/engine/low_uv_blender.py -- a0copy --objects Body__Upper Body__Lower Head
      --covered-z 0.74 1.04 --output A0.blend
      the A0 gate's low: the set objects joined into one mesh `LowAll` with the set borders welded (a set seam is not
      a crossing) and the faces of the covered band removed (skin under the modelled underwear has no high counterpart)
Never saves the input file.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

RESOLUTION = (1536, 2048)
FRAME_FILL = 0.92
VISIBLE_SET = 'Body__Visible'    # the one body texture set of a visible-region low (mh_conform_low.py VISIBLE_SETS)
VIEWS = {'front': ((0, -10, 0), (math.pi / 2, 0, 0)), 'back': ((0, 10, 0), (math.pi / 2, 0, math.pi)), 'side': ((10, 0, 0), (math.pi / 2, 0, math.pi / 2))}


def args():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=['prepare', 'finalize', 'a0copy', 'joints', 'areas', 'islands', 'highcut', 'joinhigh', 'wrap', 'adoptbase'])
    parser.add_argument('--probe-blend', help='adoptbase: the probe of the head-only conform (Head, Eyes, Teeth, its armature)')
    parser.add_argument('--fade-m', type=float, default=0.04, help='adoptbase: the head shape fades to the base over this distance from the neck seam (m)')
    parser.add_argument('--hand-extent', type=float, default=0.49, help='prepare: hand region extent past the wrist, in hand lengths (contract minimum 0.49)')
    parser.add_argument('--concealed', help='finalize: JSON {"cuff_m": {"l": m, "r": m}, "neck_bone": "neck_01"}: faces under the garments get the face attribute concealed = 1')
    parser.add_argument('--pose', help="wrap: the bake pose (fit_pose_to_high.py's JSON)")
    parser.add_argument('--high-blend', help='wrap: the joined regional high (object High)')
    parser.add_argument('--smooth', type=int, default=20, help='wrap: Laplacian iterations of the offset field')
    parser.add_argument('--low-blend', help='highcut: the A0 copy of the low (its objects named by --objects)')
    parser.add_argument('--near-m', type=float, default=0.015, help='highcut: keep the high faces within this distance of the low (m)')
    parser.add_argument('--cap-open', action='store_true', help='a0copy: cap the openings left by a visible-region cut, as interior geometry')
    parser.add_argument('--report', help='joints: JSON of the moved joints')
    parser.add_argument('--objects', nargs='*', default=[])
    parser.add_argument('--zones', help='a0copy: JSON of the construction zones (box_m per zone)')
    parser.add_argument('--parts-blend', help='a0copy: the probe file holding Eyes and Teeth, for the eye and mouth zones')
    parser.add_argument('--output', required=True)
    parser.add_argument('--keep', nargs='*', default=['Body', 'Head'])
    parser.add_argument('--areas')
    parser.add_argument('--posed-ref', help='prepare: the kept parts posed onto the high (fit_pose_to_high.py --out-posed), for the interior split')
    parser.add_argument('--visible-regions', nargs='*', default=[], choices=sorted(REGION_ROOTS),
                        help="prepare: keep only these regions of the Body (the asset contract's anatomy_scope.visible_regions)")
    parser.add_argument('--overlap-m', type=float, default=0.04, help='prepare: concealed overlap kept around the visible regions (m)')
    parser.add_argument('--covered-z', nargs=2, type=float, help='z band (m) of the body covered by the modelled underwear')
    parser.add_argument('--covered-xy', nargs=2, type=float, default=[0.22, 0.3], help='half extents (m) in x and y of the covered box: the torso, not the hands')
    parser.add_argument('--bare')
    parser.add_argument('--checker-dir')
    parser.add_argument('--resolution', type=int, default=4096)
    parser.add_argument('--sets', nargs='*', default=[])
    return parser.parse_args(argv)


def select_only(objects):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objects:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objects[0] if objects else None


def area_cm2(ob):
    mesh = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    total = sum(p.area for p in mesh.polygons)
    ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh_clear()
    scale = ob.matrix_world.to_scale()
    return total * scale.x * scale.y * 1e4


def occluder_tree(path):
    """BVH of every mesh of the posed copy (the skin parts with the eyes and teeth in place), world space."""
    from mathutils.bvhtree import BVHTree
    with bpy.data.libraries.load(path) as (src, dst):
        dst.objects = list(src.objects)
    verts, polys = [], []
    for ob in dst.objects:
        if ob is None or ob.type != 'MESH':
            continue
        base = len(verts)
        verts += [ob.matrix_world @ v.co for v in ob.data.vertices]
        polys += [[base + i for i in p.vertices] for p in ob.data.polygons]
    for ob in dst.objects:
        if ob is not None:
            bpy.data.objects.remove(ob)
    return BVHTree.FromPolygons(verts, polys)


def hemisphere(count=64):
    """Fixed directions over the +Z hemisphere (Fibonacci spiral, z from 1 down to grazing)."""
    golden = math.pi * (3 - math.sqrt(5))
    out = []
    for i in range(count):
        z = 1 - (i + 0.5) / count * 0.97
        r = math.sqrt(1 - z * z)
        out.append(Vector((r * math.cos(i * golden), r * math.sin(i * golden), z)))
    return out


def posed_faces(path, name, count):
    """World centre and normal of every face of `name` in the posed copy; None when it is missing or its face count
    differs from the rest part (then the split would compare different faces)."""
    with bpy.data.libraries.load(path) as (src, dst):
        dst.objects = [name] if name in src.objects else []
    if not dst.objects:
        return None
    ob = dst.objects[0]
    faces = [(ob.matrix_world @ p.center, (ob.matrix_world.to_3x3() @ p.normal).normalized()) for p in ob.data.polygons]
    mesh = ob.data
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(mesh)
    return faces if len(faces) == count else None


def hand_faces(ob, armature):
    """Faces whose every vertex is dominated by a bone of the hand_l or hand_r subtree (fingers, metacarpals, wrist
    helpers). They are never interior: the hands are visible skin and never a construction zone;
    a finger side facing its neighbour within the pose fit's residual is not a cavity (run 11: 145 such faces)."""
    if armature is None:
        return set()
    names = set()
    for root in ('hand_l', 'hand_r'):
        bone = armature.data.bones.get(root)
        if bone is not None:
            names |= {root} | {c.name for c in bone.children_recursive}
    groups = {g.index for g in ob.vertex_groups if g.name in names}
    in_hand = [bool(v.groups) and max(v.groups, key=lambda g: g.weight).group in groups for v in ob.data.vertices]
    return {p.index for p in ob.data.polygons if all(in_hand[i] for i in p.vertices)}


def split_interior(ob, occluders, posed, keep=frozenset(), reach=5.0):
    """Faces not visible from outside: no ray from the face (posed, eyes and teeth in place) over its normal's
    hemisphere (64 fixed directions) escapes the body. The mouth bag, the eye sockets, the deep nostrils and ear canals
    of a MetaHuman head; they become <Part>_Interior, painted as their own set. Visible skin always stays in the
    texture sets: the earlier rule (normal opposed to the nearest high surface beyond 1.5 mm) also took the skin
    behind the ears, the nostril and lip rims and the back of the hands wherever the generated high's shape differs
    (clothed humanoid run 11, inspected). Faces in `keep` (the hands) are never candidates."""
    me = ob.data
    interior = []
    directions = hemisphere()
    up = Vector((0, 0, 1))
    for p in me.polygons:
        if p.index in keep:
            continue
        centre, normal = posed[p.index]
        turn = up.rotation_difference(normal)
        origin = centre + normal * 1e-4
        if all(occluders.ray_cast(origin, turn @ d, reach)[0] is not None for d in directions):
            interior.append(p.index)
    if interior:                                               # slivers left outside the interior are not paintable surfaces
        import bmesh
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.faces.ensure_lookup_table()
        inside = set(interior)
        seen = set(inside)
        for f in bm.faces:
            if f.index in seen:
                continue
            group, stack = [], [f]
            seen.add(f.index)
            while stack:
                g = stack.pop()
                group.append(g.index)
                for e in g.edges:
                    for h in e.link_faces:
                        if h.index not in seen:
                            seen.add(h.index)
                            stack.append(h)
            if len(group) <= 50 and not set(group) & keep:
                interior.extend(group)
        bm.free()
    if not interior:
        return None, 0
    material = bpy.data.materials.new(f'{ob.name}_Interior')
    me.materials.append(material)
    index = len(me.materials) - 1
    for i in interior:
        me.polygons[i].material_index = index
    part_name = ob.name
    select_only([ob])
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.separate(type='MATERIAL')
    bpy.ops.object.mode_set(mode='OBJECT')
    pieces = [o for o in bpy.context.selected_objects if o.type == 'MESH']
    interior_ob = next(o for o in pieces if any(m is material for m in o.data.materials) and len(o.data.polygons) == len(interior))
    exterior_ob = next(o for o in pieces if o is not interior_ob)
    interior_ob.name = interior_ob.data.name = f'{part_name}_Interior'      # frees the part name first
    exterior_ob.name = exterior_ob.data.name = part_name
    for o, keep in ((interior_ob, material), (exterior_ob, next(m for m in exterior_ob.data.materials if m is not material))):
        o.data.materials.clear()
        o.data.materials.append(keep)
        for p in o.data.polygons:
            p.material_index = 0
    return interior_ob.name, len(interior)


def stitch_seam(body, head, max_gap=0.001):
    """Make the body/head seam of the MetaHuman one seam: its border vertices pair one to one and coincide at rest,
    but their weights differ (up to 0.039, median 0.015 on spine_04, the clavicle and the shoulder correctives: clothed humanoid
    run 14), so the posed seam opened 0.17-0.54 mm (run 12) and would open in every animation. Each head border vertex
    and the body border vertex at its position (within max_gap; the body's UV-seam duplicates with it) get their
    midpoint and the mean of their two weight sets. Returns (pairs, largest move in mm, largest weight difference before)."""
    from mathutils.kdtree import KDTree
    import bmesh
    meshes = {}
    for ob in (body, head):
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bm.verts.ensure_lookup_table()
        meshes[ob.name] = (ob, bm, [v for v in bm.verts if any(e.is_boundary for e in v.link_edges)])
    body_ob, body_bm, body_border = meshes[body.name]
    head_ob, head_bm, head_border = meshes[head.name]
    tree = KDTree(len(body_border))
    for i, v in enumerate(body_border):
        tree.insert(body_ob.matrix_world @ v.co, i)
    tree.balance()
    matched, largest = [], 0.0
    for v in head_border:
        world = head_ob.matrix_world @ v.co
        found = tree.find(world)
        if found[0] is None or found[2] > max_gap:
            continue
        mid = (world + found[0]) / 2
        largest = max(largest, (mid - world).length)
        v.co = head_ob.matrix_world.inverted() @ mid
        twins = [body_border[i] for _, i, _ in tree.find_range(found[0], 1e-5)]    # the body's UV-seam duplicates move together
        for b in twins:
            b.co = body_ob.matrix_world.inverted() @ mid
        matched.append((v.index, [b.index for b in twins]))
    for ob, bm, _ in meshes.values():
        bm.to_mesh(ob.data)
        bm.free()
        ob.data.update()

    def weights(ob, index):
        names = {g.index: g.name for g in ob.vertex_groups}
        return {names[g.group]: g.weight for g in ob.data.vertices[index].groups}

    def assign(ob, index, values):
        for gi in [g.group for g in ob.data.vertices[index].groups]:     # indices first: removing invalidates the elements
            ob.vertex_groups[gi].remove([index])
        for name, value in values.items():
            (ob.vertex_groups.get(name) or ob.vertex_groups.new(name=name)).add([index], value, 'REPLACE')

    difference = 0.0
    for h, twins in matched:
        wh, wb = weights(head, h), weights(body, twins[0])
        names = set(wh) | set(wb)
        difference = max([difference] + [abs(wh.get(k, 0.0) - wb.get(k, 0.0)) for k in names])
        mean = {k: (wh.get(k, 0.0) + wb.get(k, 0.0)) / 2 for k in names if (wh.get(k, 0.0) + wb.get(k, 0.0)) / 2 > 1e-6}
        assign(head, h, mean)
        for b in twins:
            assign(body, b, mean)
    return len(matched), round(largest * 1000, 4), round(difference, 4)


REGION_ROOTS = {'head_neck': ('neck_01',), 'hands': ('hand_l', 'hand_r')}
# where a region's overlap may grow (by dominant bone): the neck ring onto the upper chest and shoulders, the hands up the forearm
REGION_GROWTH = {'head_neck': ('neck_01', 'spine_05', 'spine_04', 'clavicle_l', 'clavicle_r'), 'hands': ('lowerarm_l', 'lowerarm_r')}
HAND_EXTENT = 0.49      # asset contract hand_cuff_layout: the concealed cut 0.49 fingertip-to-wrist hand heights past the wrist


def region_bones(armature, regions, roots=REGION_ROOTS):
    """Every bone of the regions' subtrees."""
    names = set()
    for region in regions:
        for root in roots[region]:
            bone = armature.data.bones.get(root)
            if bone is not None:
                names |= {root} | {b.name for b in bone.children_recursive}
    return names


def hand_length(armature):
    """Fingertip-to-wrist length (m) of the skeleton's hand: hand_l head to middle_03_l tail."""
    bones = armature.data.bones
    if 'hand_l' not in bones or 'middle_03_l' not in bones:
        return 0.19
    return ((armature.matrix_world @ bones['middle_03_l'].tail_local) - (armature.matrix_world @ bones['hand_l'].head_local)).length


def cut_to_visible(ob, armature, regions, overlap, seam_with=None, hand_extent=HAND_EXTENT):
    """Delete the Body faces outside the visible regions (a permanently equipped monster, asset contract
    anatomy_scope). Per region: seeds are the faces with a vertex whose largest weight is on a region bone (head_neck
    also the faces touching the seam to the Head: Body vertices on a Head vertex); kept besides is every face whose
    centre lies within the region's extent of its seeds' border and whose dominant bone may grow there (REGION_GROWTH).
    Extents: head_neck `overlap`; hands HAND_EXTENT x the skeleton's hand length, the exposed distal forearm and the
    concealed cut of the contract's cuff datum. Positions, not topology: the conformed FBX body is unwelded at its UV
    seams (3,824 open edges on the clothed humanoid). Returns (kept, removed) face counts."""
    from mathutils.kdtree import KDTree
    names = {g.index: g.name for g in ob.vertex_groups}
    world = [ob.matrix_world @ v.co for v in ob.data.vertices]
    dominant = [names.get(max(v.groups, key=lambda g: g.weight).group) if len(v.groups) else None for v in ob.data.vertices]
    polys = ob.data.polygons
    key = lambda co: (round(co.x, 5), round(co.y, 5), round(co.z, 5))
    keep = [False] * len(polys)
    for region in regions:
        bones = region_bones(armature, [region])
        growth = region_bones(armature, [region]) | region_bones(armature, [region], {region: REGION_GROWTH[region]})
        extent = overlap if region == 'head_neck' else hand_extent * hand_length(armature)
        seed_vertex = [d in bones for d in dominant]
        if region == 'head_neck' and seam_with is not None:
            head = KDTree(len(seam_with.data.vertices))
            for i, v in enumerate(seam_with.data.vertices):
                head.insert(seam_with.matrix_world @ v.co, i)
            head.balance()
            for i, co in enumerate(world):
                if head.find(co)[2] <= 1e-4:
                    seed_vertex[i] = True
        seeds = [any(seed_vertex[i] for i in p.vertices) for p in polys]
        outside = {key(world[i]) for p in polys if not seeds[p.index] for i in p.vertices}
        border = {key(world[i]): world[i] for p in polys if seeds[p.index] for i in p.vertices if key(world[i]) in outside}
        tree = None
        if border:
            tree = KDTree(len(border))
            for i, co in enumerate(border.values()):
                tree.insert(co, i)
            tree.balance()
        for p in polys:
            if seeds[p.index]:
                keep[p.index] = True
            elif tree is not None and any(dominant[i] in growth for i in p.vertices) and tree.find(ob.matrix_world @ p.center)[2] <= extent:
                keep[p.index] = True
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.faces.ensure_lookup_table()
    removed = [f for f in bm.faces if not keep[f.index]]
    bmesh.ops.delete(bm, geom=removed, context='FACES')
    kept = len(bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()
    return kept, len(removed)


def prepare(a):
    """Keep the skin parts, frozen for the UV chain (no modifiers; the vertex groups and the armature object stay, the
    finalize step binds the set objects to the armature again). With --posed-ref, the faces not visible from outside
    are split off into <Part>_Interior objects (own material, original UV), out of the UV chain and the A0."""
    kept, areas, interiors = [], {}, {}
    occluders = occluder_tree(a.posed_ref) if a.posed_ref else None
    armature = next((o for o in bpy.context.scene.objects if o.type == 'ARMATURE'), None)
    for ob in list(bpy.context.scene.objects):
        if ob.type == 'MESH' and ob.name not in a.keep:
            bpy.data.objects.remove(ob)
    for name in list(a.keep):
        ob = bpy.data.objects.get(name)
        if ob is None:
            continue
        ob.modifiers.clear()
        if occluders is not None:
            posed = posed_faces(a.posed_ref, name, len(ob.data.polygons))
            if posed is None:
                raise RuntimeError(f'{name}: no posed counterpart with the same faces in {a.posed_ref}')
            interior_name, faces = split_interior(ob, occluders, posed, hand_faces(ob, armature))
            if interior_name:
                interiors[interior_name] = faces
        ob = bpy.data.objects[name]
        kept.append(ob.name)
        areas[ob.name] = round(area_cm2(ob), 1)
    seam = stitch_seam(bpy.data.objects['Body'], bpy.data.objects['Head']) if {'Body', 'Head'} <= set(kept) else (0, 0.0, 0.0)
    visible = None
    if a.visible_regions and 'Body' in kept:
        visible = dict(zip(('kept_faces', 'removed_faces'), cut_to_visible(bpy.data.objects['Body'], armature, a.visible_regions, a.overlap_m, bpy.data.objects.get('Head'), a.hand_extent)),
                       regions=a.visible_regions, overlap_m=a.overlap_m, hand_extent=a.hand_extent)
        areas['Body'] = round(area_cm2(bpy.data.objects['Body']), 1)
        if 'Body_Interior' in bpy.data.objects:
            visible['interior_kept_faces'], _ = cut_to_visible(bpy.data.objects['Body_Interior'], armature, a.visible_regions, a.overlap_m,
                                                               bpy.data.objects.get('Head'), a.hand_extent)
    bpy.ops.wm.save_as_mainfile(filepath=a.output, compress=True)
    result = {'kept': kept, 'area_cm2': areas, 'interior': interiors, 'visible': visible,
              'neck_seam': {'pairs': seam[0], 'largest_move_mm': seam[1], 'largest_weight_difference_before': seam[2]}}
    if a.areas:
        Path(a.areas).write_text(json.dumps(result, indent=1), encoding='utf8')
    print('PREPARE', json.dumps(result))


def checker_material(resolution):
    image = bpy.data.images.new('UVChecker', resolution // 4, resolution // 4, alpha=False)
    image.generated_type = 'UV_GRID'
    material = bpy.data.materials.new('UVChecker')
    material.use_nodes = True
    nodes = material.node_tree.nodes
    tex = nodes.new('ShaderNodeTexImage')
    tex.image = image
    bsdf = next(n for n in nodes if n.type == 'BSDF_PRINCIPLED')
    material.node_tree.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    return material


def render_checker(objects, folder, resolution):
    scene = bpy.context.scene
    material = checker_material(resolution)
    for ob in objects:
        ob.data.materials.clear()
        ob.data.materials.append(material)
    scene.render.engine = 'BLENDER_WORKBENCH'
    scene.display.shading.light = 'FLAT'
    scene.display.shading.color_type = 'TEXTURE'
    scene.render.resolution_x, scene.render.resolution_y = RESOLUTION
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.view_settings.view_transform = 'Standard'
    if scene.world is None:
        scene.world = bpy.data.worlds.new('World')
    scene.world.color = (0.72, 0.72, 0.73)
    points = [ob.matrix_world @ Vector(c) for ob in objects for c in ob.bound_box]
    lo = Vector([min(p[i] for p in points) for i in range(3)])
    hi = Vector([max(p[i] for p in points) for i in range(3)])
    camera_data = bpy.data.cameras.new('CheckerCam')
    camera_data.type = 'ORTHO'
    aspect = RESOLUTION[0] / RESOLUTION[1]                  # the frame is portrait: ortho_scale is its height
    width = max(hi.x - lo.x, hi.y - lo.y)                   # a visible-region low is wider than tall (robed humanoid hands at |x| 0.53 m)
    camera_data.ortho_scale = max(hi.z - lo.z, width / aspect) / FRAME_FILL
    camera_data.clip_end = 100
    camera = bpy.data.objects.new('CheckerCam', camera_data)
    scene.collection.objects.link(camera)
    scene.camera = camera
    files = {}
    for view, (location, rotation) in VIEWS.items():
        camera.location = (location[0], location[1], (lo.z + hi.z) / 2)
        camera.rotation_euler = rotation
        path = Path(folder) / f'checker-board-{view}.png'
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        files[view] = str(path)
    if any(ob.name == VISIBLE_SET for ob in objects):          # visible regions: the hands are small at body framing
        body = bpy.data.objects[VISIBLE_SET]
        pts = [body.matrix_world @ v.co for v in body.data.vertices]
        scene.render.resolution_x = scene.render.resolution_y = RESOLUTION[1]
        for side, sign in (('left', 1), ('right', -1)):
            hand = [p for p in pts if p.x * sign > 0.3 * max(abs(lo.x), abs(hi.x))]
            hlo = Vector([min(p[i] for p in hand) for i in range(3)])
            hhi = Vector([max(p[i] for p in hand) for i in range(3)])
            centre = (hlo + hhi) / 2
            camera_data.ortho_scale = max(hhi - hlo) / FRAME_FILL
            for view, direction in (('dorsal', Vector((sign, 0, 0))), ('palmar', Vector((-sign, 0, 0))), ('front', Vector((0, -1, 0)))):
                camera.location = centre + direction * 10
                camera.rotation_euler = (-direction).to_track_quat('-Z', 'Y').to_euler()
                path = Path(folder) / f'checker-board-hand-{side}-{view}.png'
                scene.render.filepath = str(path)
                bpy.ops.render.render(write_still=True)
                files[f'hand-{side}-{view}'] = str(path)
    return files


def fans(v):
    """Groups of the vertex's faces connected through its edges: one group on a manifold vertex."""
    faces = list(v.link_faces)
    groups = []
    seen = set()
    for f in faces:
        if f in seen:
            continue
        group, stack = set(), [f]
        while stack:
            g = stack.pop()
            if g in group:
                continue
            group.add(g)
            for e in g.edges:
                if v in e.verts:
                    stack.extend(h for h in e.link_faces if h not in group)
        seen |= group
        groups.append(group)
    return groups


def weld_borders(ob, distance=1e-4):
    """Merge coincident vertices that sit on open borders (seam splits). Where a merge joins two distinct surfaces
    (eye corners, lip corners: a bow-tie vertex), the extra fans are ripped apart again, so no multi-fan vertex
    is made. Returns (merged, bow_ties_split)."""
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    before = len(bm.verts)
    border = [v for v in bm.verts if any(e.is_boundary for e in v.link_edges)]
    bmesh.ops.remove_doubles(bm, verts=border, dist=distance)
    bm.verts.ensure_lookup_table()
    split = 0
    for v in list(bm.verts):
        if len(fans(v)) > 1:
            bmesh.utils.vert_separate(v, [])        # disjoint fans only: an edge passed here is ripped open too, and its
            split += 1                              # other end, on a border, becomes a new multi-fan (24 left in run 10)
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()
    return before - len(ob.data.vertices), split


def components(ob):
    """Connected components of a mesh object as lists of face indices (world-space bbox per component)."""
    import bmesh
    from mathutils import Vector
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.faces.ensure_lookup_table()
    seen, out = set(), []
    for f in bm.faces:
        if f.index in seen:
            continue
        group, stack = [], [f]
        seen.add(f.index)
        while stack:
            g = stack.pop()
            group.append(g)
            for e in g.edges:
                for h in e.link_faces:
                    if h.index not in seen:
                        seen.add(h.index)
                        stack.append(h)
        pts = [ob.matrix_world @ v.co for g in group for v in g.verts]
        lo = Vector([min(p[i] for p in pts) for i in range(3)])
        hi = Vector([max(p[i] for p in pts) for i in range(3)])
        out.append({'faces': len(group), 'min': list(lo), 'max': list(hi)})
    bm.free()
    return out


def zone(id_, lo, hi, pad):
    return {'id': id_, 'box_m': [[round(lo[i] - pad, 4) for i in range(3)], [round(hi[i] + pad, 4) for i in range(3)]]}


def part_boxes(parts_blend, names):
    """World bounding boxes of named parts from another file (the probe's Eyes and Teeth), per x half for the eyes."""
    from mathutils import Vector
    out = {}
    if not parts_blend:
        return out
    with bpy.data.libraries.load(parts_blend) as (src, dst):
        dst.objects = [n for n in names if n in src.objects]
    for ob in dst.objects:
        if ob is None:
            continue
        pts = [ob.matrix_world @ v.co for v in ob.data.vertices]
        halves = {'': pts} if ob.name != 'Eyes' else {'_r': [q for q in pts if q.x < 0], '_l': [q for q in pts if q.x >= 0]}
        for suffix, group in halves.items():
            if group:
                out[ob.name + suffix] = ([min(q[i] for q in group) for i in range(3)], [max(q[i] for q in group) for i in range(3)])
        bpy.data.objects.remove(ob)
    return out


def box_gap(c, lo, hi):
    """Distance (m) between a component's box and another box; 0 when they touch or overlap."""
    return math.sqrt(sum(max(0.0, lo[i] - c['max'][i], c['min'][i] - hi[i]) ** 2 for i in range(3)))


def construction_zones(whole, interiors, body_top_z, parts, nail_max_faces=800, near=0.03, pad=0.006, hand_x=0.40):
    """Zones of the MetaHuman construction where crossings and opposed normals are reported, not gated, derived from the construction: every connected component of the interior parts (the faces with no
    counterpart in the high: eye sockets, mouth bag, nostrils, toe gaps), padded 6 mm so the eyelid and lip rims that
    fold into them are inside; the components within 3 cm of an eye or of the teeth are joined with that part's box
    into one named zone (eye_socket_r, eye_socket_l, mouth); the nails (small shells at the hands or feet, padded
    3 mm); the neck seam between the body and head meshes (its border vertices, padded 1 cm). Fingers and hands are
    never a zone: an interior component there (|x| > hand_x in the A pose) is a pose-fit defect, counted and gated.
    Returns (zones, interior faces at the hands)."""
    anchors = {('eye_socket' + name[4:] if name.startswith('Eyes') else 'mouth'): box for name, box in parts.items()}
    grouped = {label: [box] for label, box in anchors.items()}
    loose, hand_faces = [], 0
    for ob in interiors:
        for c in components(ob):
            if abs((c['min'][0] + c['max'][0]) / 2) > hand_x:
                hand_faces += c['faces']
                continue
            label = next((k for k, (lo, hi) in anchors.items() if box_gap(c, lo, hi) <= near), None)
            if label:
                grouped[label].append((c['min'], c['max']))
            else:
                loose.append(c)
    zones = [zone(label, [min(b[0][i] for b in boxes) for i in range(3)], [max(b[1][i] for b in boxes) for i in range(3)], pad)
             for label, boxes in grouped.items()]
    zones += [zone(f'interior:{i}', c['min'], c['max'], pad) for i, c in enumerate(loose)]
    for i, c in enumerate(components(whole)):
        centre = [(c['min'][k] + c['max'][k]) / 2 for k in range(3)]
        if c['faces'] <= nail_max_faces and (abs(centre[0]) > hand_x or centre[2] < 0.10):
            zones.append(zone(f'nail:{i}', c['min'], c['max'], 0.003))
    if body_top_z is not None:
        import bmesh
        bm = bmesh.new()
        bm.from_mesh(whole.data)
        seam = [whole.matrix_world @ v.co for v in bm.verts if any(e.is_boundary for e in v.link_edges) and abs(v.co.z - body_top_z) < 0.03]
        bm.free()
        if seam:
            lo = [min(p[i] for p in seam) for i in range(3)]
            hi = [max(p[i] for p in seam) for i in range(3)]
            zones.append(zone('neck_seam', lo, hi, 0.01))
    return zones, hand_faces


def a0copy(a):
    """The A0 gate's low from the posed copy: sets joined, set borders welded (no bow-ties), the construction
    zones written to --zones; with --covered-z the covered band is removed (off by default: it changes the silhouette)."""
    import bmesh
    objects = [bpy.data.objects[n] for n in a.objects]
    interiors = [o for o in bpy.context.scene.objects if o.type == 'MESH' and o.name.endswith('_Interior')]
    body_top_z = max((max((o.matrix_world @ v.co).z for v in o.data.vertices) for o in objects if o.name.startswith('Body')), default=None)
    for ob in list(bpy.context.scene.objects):
        if ob not in objects and ob not in interiors:
            bpy.data.objects.remove(ob)
    select_only(objects)
    bpy.ops.object.join()
    whole = bpy.context.view_layer.objects.active
    whole.name = whole.data.name = 'LowAll'
    whole.modifiers.clear()
    whole.parent = None
    welded, bow_ties = weld_borders(whole)
    zones, hand_interior = construction_zones(whole, interiors, body_top_z, part_boxes(a.parts_blend, ['Eyes', 'Teeth']))
    if a.zones:
        Path(a.zones).write_text(json.dumps(zones, indent=1), encoding='utf8')
    interior = None
    if interiors:                                              # kept beside LowAll: the orientation test's closed body (decision 07)
        select_only(interiors)
        bpy.ops.object.join()
        interior = bpy.context.view_layer.objects.active
        interior.name = interior.data.name = 'LowInterior'
        interior.modifiers.clear()
        interior.parent = None
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        interior.vertex_groups.clear()
    caps = 0
    if a.cap_open:
        caps = cap_openings([whole] + ([interior] if interior else []))
        if caps:
            cap = bpy.data.objects['LowCaps']
            if interior:
                select_only([interior, cap])
                bpy.context.view_layer.objects.active = interior
                bpy.ops.object.join()
            else:
                cap.name = cap.data.name = 'LowInterior'
                interior = cap
    removed = 0
    if a.covered_z:
        bm = bmesh.new()
        bm.from_mesh(whole.data)
        def covered(f):
            c = whole.matrix_world @ f.calc_center_median()
            return a.covered_z[0] <= c.z <= a.covered_z[1] and abs(c.x) <= a.covered_xy[0] and abs(c.y) <= a.covered_xy[1]
        doomed = [f for f in bm.faces if covered(f)]
        removed = len(doomed)
        bmesh.ops.delete(bm, geom=doomed, context='FACES')
        bm.to_mesh(whole.data)
        bm.free()
    select_only([whole])
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    whole.vertex_groups.clear()
    bpy.ops.wm.save_as_mainfile(filepath=a.output, compress=True)
    print('A0COPY', json.dumps({'object': 'LowAll', 'interior_object': interior.name if interior else None, 'welded': welded, 'bow_ties_split': bow_ties, 'zones': len(zones), 'hand_interior_faces': hand_interior,
                                'covered_faces_removed': removed, 'opening_caps': caps,
                                'triangles': sum(len(p.vertices) - 2 for p in whole.data.polygons)}))


def cap_openings(objects):
    """Visible-region mode: the openings that the low and its interiors leave open together (the cuts at the collar
    ring and the wrists) are capped in a separate object LowCaps, so the ray-parity orientation sees
    a closed surface; the caps join the interior object, never the measured low. Returns the number of caps."""
    bm = bmesh.new()
    for ob in objects:
        mesh = ob.data.copy()
        mesh.transform(ob.matrix_world)
        bm.from_mesh(mesh)
        bpy.data.meshes.remove(mesh)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    before = set(bm.faces)
    bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0)
    caps = [f for f in bm.faces if f not in before]
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f in before], context='FACES')
    if caps:
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        mesh = bpy.data.meshes.new('LowCaps')
        bm.to_mesh(mesh)
        bpy.context.scene.collection.objects.link(bpy.data.objects.new('LowCaps', mesh))
    bm.free()
    return len(caps)


FOREARM_RADIUS = 0.10      # m: a face counts as forearm within this distance of the wrist-to-elbow axis


def mark_concealed(objects, armature, rule):
    """Face attribute `concealed` (INT, 1 under the garments) on each set, for the prepaint gate: a hand-side face whose
    centre lies inside the forearm (within FOREARM_RADIUS of the wrist-to-elbow axis, up to the elbow) and more than
    the base's measured cuff distance up it from the wrist (hand_<s> head towards lowerarm_<s> head), or any face whose centre is below the neck bone's head (under the collar and cowl). Returns the
    count per object."""
    bones = armature.data.bones
    world = armature.matrix_world
    neck = rule.get('neck_bone')
    neck_z = (world @ bones[neck].head_local).z if neck and neck in bones else None
    sides = {}
    for s, cuff in (rule.get('cuff_m') or {}).items():
        if f'hand_{s}' in bones and f'lowerarm_{s}' in bones:
            wrist = world @ bones[f'hand_{s}'].head_local
            forearm = (world @ bones[f'lowerarm_{s}'].head_local) - wrist
            sides[s] = (wrist, forearm.normalized(), float(cuff), forearm.length)
    counts = {}
    for ob in objects:
        values = []
        for p in ob.data.polygons:
            c = ob.matrix_world @ p.center
            hidden = neck_z is not None and c.z < neck_z and abs(c.x) < 0.3
            for s, (wrist, axis, cuff, length) in sides.items():
                t = (c - wrist).dot(axis)
                if cuff < t <= length and ((c - wrist) - axis * t).length < FOREARM_RADIUS:   # inside the forearm only
                    hidden = True
            values.append(int(hidden))
        attribute = ob.data.attributes.get('concealed') or ob.data.attributes.new('concealed', 'INT', 'FACE')
        attribute.data.foreach_set('value', values)
        counts[ob.name] = sum(values)
    return counts


def finalize(a):
    objects = [bpy.data.objects[n] for n in a.sets]
    interiors = [o for o in bpy.context.scene.objects if o.type == 'MESH' and o.name.endswith('_Interior')]
    interior_names = [o.name for o in interiors]
    welded = {o.name: weld_borders(o) for o in objects + interiors}     # (merged, bow ties split) per object
    for ob in objects + interiors:                                     # a set's material names its UzPainter texture set
        if ob.data.materials and ob.data.materials[0] is not None:
            ob.data.materials[0].name = ob.name
    armature = next((o for o in bpy.context.scene.objects if o.type == 'ARMATURE'), None)
    for ob in objects + interiors:
        if armature is not None and not any(m.type == 'ARMATURE' for m in ob.modifiers):
            ob.modifiers.new('Armature', 'ARMATURE').object = armature
            ob.parent = armature
            ob.matrix_parent_inverse.identity()
    concealed = mark_concealed(objects, armature, json.loads(a.concealed)) if a.concealed and armature is not None else None
    if concealed is not None:
        print('CONCEALED', json.dumps(concealed))
    bpy.ops.wm.save_as_mainfile(filepath=a.output, compress=True)
    if a.bare:
        bpy.ops.object.select_all(action='DESELECT')
        for ob in list(bpy.context.scene.objects):
            if ob not in objects:
                bpy.data.objects.remove(ob)
        for ob in objects:
            ob.modifiers.clear()
            ob.parent = None
            ob.select_set(True)
            bpy.context.view_layer.objects.active = ob
            bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
            ob.vertex_groups.clear()
        bpy.ops.wm.save_as_mainfile(filepath=a.bare, compress=True)
    files = {}
    if a.checker_dir:
        Path(a.checker_dir).mkdir(parents=True, exist_ok=True)
        files = render_checker(objects, a.checker_dir, a.resolution)
    print('FINALIZE', json.dumps({'low': a.output, 'bare': a.bare, 'checker': files, 'interior': interior_names, 'welded': welded}))


LIMB_JOINTS = [f'{b}_{s}' for s in 'lr' for b in
               ['lowerarm', 'hand', 'calf', 'foot', 'ball'] +
               [f'{f}_0{i}' for f in ('index', 'middle', 'ring', 'pinky') for i in (1, 2, 3)] +
               [f'thumb_0{i}' for i in (1, 2, 3)] +
               [f'{t}_0{i}' for t in ('bigtoe', 'indextoe', 'middletoe', 'ringtoe', 'littletoe') for i in (1, 2)]]


def fit_joints(armature, meshes, joints=LIMB_JOINTS, share=(0.3, 0.7), min_vertices=8):
    """Move each limb joint onto its mesh: the area-weighted centre of the blend zone where the joint's subtree carries
    between 30 and 70 % of the weight shared with its parent's side (the skin ring around the joint), kept only when
    it lies inside the mesh. Every other bone below a moved joint follows its segment: a bone between a moved bone R
    and the next moved bone C keeps its fraction along R -> C and its offset across it; one with no moved bone below
    keeps its offset from R. Bone orientations, the facial bones, the mesh and the weights are unchanged (the rest
    pose moves under an unmoved mesh). Returns the record of every joint."""
    import numpy as np
    from mathutils.bvhtree import BVHTree
    positions, weights, areas, verts, polys = [], [], [], [], []
    for ob in meshes:
        names = {g.index: g.name for g in ob.vertex_groups}
        area = np.zeros(len(ob.data.vertices))
        for poly in ob.data.polygons:
            for i in poly.vertices:
                area[i] += poly.area / len(poly.vertices)
        base = len(verts)
        for v in ob.data.vertices:
            world = ob.matrix_world @ v.co
            positions.append(tuple(world))
            weights.append({names[g.group]: g.weight for g in v.groups})
            verts.append(world)
        areas.extend(area)
        polys += [[base + i for i in poly.vertices] for poly in ob.data.polygons]
    positions, areas = np.array(positions), np.array(areas)
    tree = BVHTree.FromPolygons(verts, polys)

    def inside(point):
        hits, origin, direction = 0, Vector(point), Vector((0.31, 0.53, 0.79)).normalized()
        for _ in range(64):
            hit = tree.ray_cast(origin, direction)
            if hit[0] is None:
                break
            hits += 1
            origin = hit[0] + direction * 1e-5
        return hits % 2 == 1

    bones = armature.data.bones
    old = {b.name: (armature.matrix_world @ b.head_local).copy() for b in bones}
    record, moved = {}, {}
    for name in joints:
        bone = bones.get(name)
        if bone is None or bone.parent is None:
            continue
        child = {name} | {c.name for c in bone.children_recursive}
        parent = {bone.parent.name} | {c.name for c in bone.parent.children_recursive}
        parent -= child
        s_c = np.array([sum(w for k, w in d.items() if k in child) for d in weights])
        s_p = np.array([sum(w for k, w in d.items() if k in parent) for d in weights])
        total = s_c + s_p
        ratio = np.where(total > 0.5, s_c / np.maximum(total, 1e-9), -1.0)
        zone = (ratio > share[0]) & (ratio < share[1])
        entry = {'zone_vertices': int(zone.sum()), 'old': [round(c, 4) for c in old[name]]}
        if zone.sum() >= min_vertices:
            centre = (positions[zone] * areas[zone, None]).sum(0) / max(areas[zone].sum(), 1e-12)
            entry.update(estimate=[round(float(c), 4) for c in centre], offset_mm=round(float(np.linalg.norm(centre - np.array(old[name]))) * 1000, 1),
                         inside=inside(centre))
            if entry['inside']:
                moved[name] = Vector(centre)
        entry['moved'] = name in moved
        record[name] = entry
    new = dict(old)
    new.update(moved)

    def moved_ancestor(b):
        b = b.parent
        while b is not None and b.name not in moved:
            b = b.parent
        return b

    def moved_below(b):
        stack = list(b.children)
        while stack:
            c = stack.pop(0)
            if c.name in moved:
                return c
            stack.extend(c.children)
        return None

    for b in bones:
        if b.name in moved or b.name.startswith('FACIAL_'):
            continue
        r = moved_ancestor(b)
        if r is None:
            continue
        c = moved_below(b)
        if c is None:
            siblings = [x for x in r.children if x.name in moved]
            c = min(siblings, key=lambda x: (old[x.name] - old[b.name]).length) if siblings else None
        if c is None:
            new[b.name] = new[r.name] + (old[b.name] - old[r.name])
            continue
        axis = old[c.name] - old[r.name]
        t = max(0.0, min(1.0, (old[b.name] - old[r.name]).dot(axis) / max(axis.length_squared, 1e-12)))
        across = old[b.name] - (old[r.name] + axis * t)
        new[b.name] = new[r.name] + (new[c.name] - new[r.name]) * t + across
    select_only([armature])
    bpy.ops.object.mode_set(mode='EDIT')
    inverse = armature.matrix_world.inverted()
    for eb in armature.data.edit_bones:
        if eb.name in new and (new[eb.name] - old[eb.name]).length > 1e-9:
            delta = inverse.to_3x3() @ (new[eb.name] - old[eb.name])
            eb.head += delta
            eb.tail += delta
    bpy.ops.object.mode_set(mode='OBJECT')
    return record


def joints(a):
    armature = next(o for o in bpy.context.scene.objects if o.type == 'ARMATURE')
    meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH' and o.name in ('Body', 'Head')]
    record = fit_joints(armature, meshes)
    bpy.ops.wm.save_as_mainfile(filepath=a.output, compress=True)
    summary = {'moved': sum(r['moved'] for r in record.values()), 'kept': sum(not r['moved'] for r in record.values()),
               'largest_offset_mm': max((r.get('offset_mm', 0) for r in record.values() if r['moved']), default=0)}
    if a.report:
        Path(a.report).write_text(json.dumps({'summary': summary, 'joints': record}, indent=1), encoding='utf8')
    print('JOINTS', json.dumps(summary))


def areas(a):
    """Surface area in cm2 of the named objects (the texture sets after the split), for their density plan."""
    print('AREAS', json.dumps({n: round(area_cm2(bpy.data.objects[n]), 1) for n in a.objects}))


def islands(a):
    """Area-weighted 3D centroid height (m) and area (cm2) of every UV island of the named object, with the island
    rule of Pipeline/uv/uv_split_texture_sets.py (faces joined across an edge whose two ends share UVs), for the
    equal-area split heights."""
    ob = bpy.data.objects[a.objects[0]]
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.faces.ensure_lookup_table()
    uv = bm.loops.layers.uv.active
    parent = list(range(len(bm.faces)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for e in bm.edges:
        loops = e.link_loops
        if len(loops) != 2:
            continue
        l1, l2 = loops
        if (l1[uv].uv - l2.link_loop_next[uv].uv).length < 1e-6 and (l1.link_loop_next[uv].uv - l2[uv].uv).length < 1e-6:
            r1, r2 = find(l1.face.index), find(l2.face.index)
            if r1 != r2:
                parent[r1] = r2
    sums = {}
    for f in bm.faces:
        area = f.calc_area()
        d = sums.setdefault(find(f.index), [0.0, 0.0])
        d[0] += (ob.matrix_world @ f.calc_center_median()).z * area
        d[1] += area
    bm.free()
    scale = ob.matrix_world.to_scale()
    print('ISLANDS', json.dumps([[round(zs / max(area, 1e-12), 5), round(area * scale.x * scale.y * 1e4, 3)] for zs, area in sums.values()]))


def highcut(a):
    """Visible-region mode: the high (the opened file's object High) reduced to the faces whose centre lies within
    --near-m of the low's surface (--objects in --low-blend, world space), so the A0 gate compares the visible skin
    with the high it came from, not with the covered body. Saves the cut High alone."""
    from mathutils.bvhtree import BVHTree
    with bpy.data.libraries.load(a.low_blend) as (src, dst):
        dst.objects = [n for n in a.objects if n in src.objects]
    verts, polys = [], []
    for ob in dst.objects:
        base = len(verts)
        verts += [ob.matrix_world @ v.co for v in ob.data.vertices]
        polys += [[base + i for i in p.vertices] for p in ob.data.polygons]
    for ob in dst.objects:
        bpy.data.objects.remove(ob)
    tree = BVHTree.FromPolygons(verts, polys)
    from mathutils.kdtree import KDTree
    edges = {}
    for poly in polys:
        for i, j in zip(poly, poly[1:] + poly[:1]):
            key = (min(i, j), max(i, j))
            edges[key] = edges.get(key, 0) + 1
    border = []
    for (i, j), count in edges.items():
        if count == 1:
            steps = max(1, int((verts[j] - verts[i]).length / 0.002))
            border += [verts[i].lerp(verts[j], k / steps) for k in range(steps + 1)]
    rim = KDTree(max(1, len(border)))
    for k, co in enumerate(border):
        rim.insert(co, k)
    rim.balance()

    def keep(centre):
        hit = tree.find_nearest(centre)
        if hit[0] is None or hit[3] > a.near_m:
            return False
        return not border or rim.find(centre)[2] > hit[3] + 0.001    # beyond the low's open rim the nearest low point is the rim
    high = bpy.data.objects['High']
    bm = bmesh.new()
    bm.from_mesh(high.data)
    far = [f for f in bm.faces if not keep(high.matrix_world @ f.calc_center_median())]
    total = len(bm.faces)
    bmesh.ops.delete(bm, geom=far, context='FACES')
    bm.to_mesh(high.data)
    bm.free()
    for ob in list(bpy.context.scene.objects):
        if ob is not high:
            bpy.data.objects.remove(ob)
    bpy.ops.wm.save_as_mainfile(filepath=a.output, compress=True)
    print('HIGHCUT', json.dumps({'faces': total, 'kept': total - len(far), 'near_m': a.near_m}))


def joinhigh(a):
    """Regional high (high_regions.py: High_head, High_hand_left, High_hand_right): copies joined into one object High,
    world transforms applied, saved alone."""
    parts = [bpy.data.objects[n] for n in a.objects]
    for ob in list(bpy.context.scene.objects):
        if ob not in parts:
            bpy.data.objects.remove(ob)
    select_only(parts)
    bpy.ops.object.make_single_user(object=True, obdata=True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.ops.object.join()
    high = bpy.context.view_layer.objects.active
    high.name = high.data.name = 'High'
    high.parent = None
    bpy.ops.wm.save_as_mainfile(filepath=a.output, compress=True)
    print('JOINHIGH', json.dumps({'objects': a.objects, 'faces': len(high.data.polygons)}))


WRAP_CAP_M, WRAP_NORMAL_DOT = 0.012, 0.3     # a target farther than 12 mm, or facing away, is not this vertex's surface
FINGERS = ('thumb', 'index', 'middle', 'ring', 'pinky')


def finger_labels(ob, names, hand_weight):
    """Per vertex: the finger of its dominant bone (thumb .. pinky), 'palm' for the hand and metacarpals, None off the
    hand; side-specific, so the two hands never share a label."""
    out = []
    for v, w in zip(ob.data.vertices, hand_weight):
        if w <= 0 or not len(v.groups):
            out.append(None)
            continue
        name = names.get(max(v.groups, key=lambda g: g.weight).group, '')
        side = name.rsplit('_', 1)[-1] if name[-2:] in ('_l', '_r') else ''
        finger = next((f for f in FINGERS if name.startswith(f)), 'palm')
        out.append(f'{finger}_{side}')
    return out


def vertex_normals(points, ob):
    """Area-weighted vertex normals of `ob`'s faces at the given vertex positions (the posed mesh)."""
    import numpy as np
    normals = np.zeros_like(points)
    for p in ob.data.polygons:
        idx = list(p.vertices)
        n = np.zeros(3)
        for k in range(1, len(idx) - 1):
            n += np.cross(points[idx[k]] - points[idx[0]], points[idx[k + 1]] - points[idx[0]])
        normals[idx] += n
    return normals / np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-12)


def labelled_high(verts, polys, posed, label, hand_weight, reach=0.05):
    """One BVH per finger label: each high face within `reach` of the posed hand takes the label of the nearest posed
    hand vertex, so a vertex only lands on its own finger's surface."""
    import numpy as np
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    from mathutils.kdtree import KDTree
    hand = [i for i, l in enumerate(label) if l is not None and hand_weight[i] > 0]
    tree = KDTree(len(hand))
    for k, i in enumerate(hand):
        tree.insert(Vector(posed[i]), k)
    tree.balance()
    faces = {}
    for poly in polys:
        centre = verts[poly].mean(0)
        _, k, d = tree.find(Vector(centre))
        if k is not None and d <= reach:
            faces.setdefault(label[hand[k]], []).append(poly)
    out = {}
    for l, fs in faces.items():
        used = sorted({i for f in fs for i in f})
        remap = {i: k for k, i in enumerate(used)}
        out[l] = BVHTree.FromPolygons([Vector(verts[i]) for i in used], [[remap[i] for i in f] for f in fs])
    return out


def wrap(a):
    """Regional mode: the Body's hand skin moved onto the regional high's hands, topology, UV and weights unchanged.
    In the bake pose (--pose) each vertex weighted to a hand bone gets the offset to the nearest point of the high's
    surface; the offsets are taken per welded position (the FBX body is unwelded at its UV seams), smoothed --smooth
    Laplacian iterations over the welded graph, scaled by the vertex's hand weight (so the forearm overlap fades out), and
    taken back to the rest pose by the inverse of the vertex's linear-blend matrix. The pose is reset before saving."""
    import numpy as np
    from mathutils import Euler
    from mathutils.bvhtree import BVHTree
    arm = next(o for o in bpy.context.scene.objects if o.type == 'ARMATURE')
    body = bpy.data.objects['Body']
    pose = json.loads(Path(a.pose).read_text(encoding='utf8'))
    for name, value in pose['bones'].items():
        bone = arm.pose.bones.get(name)
        if bone is not None:
            bone.rotation_mode = 'XYZ'
            bone.rotation_euler = Euler([math.radians(x) for x in value['euler_xyz_deg']], 'XYZ')
    bpy.context.view_layer.update()
    with bpy.data.libraries.load(a.high_blend) as (src, dst):
        dst.objects = ['High']
    high = dst.objects[0]
    high_verts = np.array([high.matrix_world @ v.co for v in high.data.vertices])
    high_polys = [list(p.vertices) for p in high.data.polygons]
    bpy.data.objects.remove(high)
    mats = {pb.name: np.array(arm.matrix_world @ pb.matrix @ pb.bone.matrix_local.inverted() @ arm.matrix_world.inverted()) for pb in arm.pose.bones}
    hand = region_bones(arm, ['hands'])
    names = {g.index: g.name for g in body.vertex_groups}
    n = len(body.data.vertices)
    rest = np.array([body.matrix_world @ v.co for v in body.data.vertices])
    blend = np.zeros((n, 4, 4))
    hand_weight = np.zeros(n)
    for v in body.data.vertices:
        total = 0.0
        for g in v.groups:
            name = names.get(g.group)
            if name in mats and g.weight > 0:
                blend[v.index] += g.weight * mats[name]
                total += g.weight
                if name in hand:
                    hand_weight[v.index] += g.weight
        blend[v.index] = blend[v.index] / total if total > 0 else np.eye(4)
        hand_weight[v.index] = hand_weight[v.index] / total if total > 0 else 0.0
    posed = np.einsum('vij,vj->vi', blend[:, :3, :3], rest) + blend[:, :3, 3]
    keys = {}
    group = np.array([keys.setdefault((round(c[0], 5), round(c[1], 5), round(c[2], 5)), len(keys)) for c in rest])
    m = len(keys)
    label = finger_labels(body, names, hand_weight)
    normals = vertex_normals(posed, body)
    trees = labelled_high(high_verts, high_polys, posed, label, hand_weight)
    offset = np.zeros((m, 3))
    count = np.zeros(m)
    rejected = {'far': 0, 'normal': 0, 'no_target': 0}
    for i in np.flatnonzero(hand_weight > 0):
        tree = trees.get(label[i])
        hit = tree.find_nearest(posed[i].tolist()) if tree is not None else (None,)
        if hit[0] is None:
            rejected['no_target'] += 1
        elif hit[3] > WRAP_CAP_M:
            rejected['far'] += 1
        elif np.dot(np.array(hit[1]), normals[i]) < WRAP_NORMAL_DOT:
            rejected['normal'] += 1
        else:
            offset[group[i]] += np.array(hit[0]) - posed[i]
            count[group[i]] += 1
    active = count > 0
    offset[active] /= count[active][:, None]
    neighbours = [set() for _ in range(m)]
    for e in body.data.edges:
        a_, b_ = group[e.vertices[0]], group[e.vertices[1]]
        if a_ != b_:
            neighbours[a_].add(b_)
            neighbours[b_].add(a_)
    for _ in range(a.smooth):
        smoothed = offset.copy()
        for k in np.flatnonzero(active):
            near = [j for j in neighbours[k] if active[j]]
            if near:
                smoothed[k] = 0.5 * offset[k] + 0.5 * offset[near].mean(axis=0)
        offset = smoothed
    moved = np.zeros(n)
    for i in np.flatnonzero(hand_weight > 0):
        delta = offset[group[i]] * hand_weight[i]
        rest_delta = np.linalg.solve(blend[i, :3, :3], delta)
        body.data.vertices[i].co = body.matrix_world.inverted() @ Vector(rest[i] + rest_delta)
        moved[i] = np.linalg.norm(delta)
    body.data.update()
    for pb in arm.pose.bones:
        pb.rotation_mode = 'XYZ'
        pb.rotation_euler = (0, 0, 0)
    bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=a.output, compress=True)
    hand_moved = moved[hand_weight > 0.5]
    print('WRAP', json.dumps({'hand_vertices': int((hand_weight > 0.5).sum()), 'rejected': rejected, 'moved_mm_p50_p95_max':
                              [round(float(np.percentile(hand_moved, q)) * 1000, 1) for q in (50, 95, 100)] if len(hand_moved) else None}))


def corner_map(base, probe):
    """Vertex of `probe` for every vertex of `base`, by face corners (the same faces in the same order, the probe
    unwelded at its UV seams); None when the faces differ or a base vertex maps to twins at different positions."""
    if len(base.data.polygons) != len(probe.data.polygons):
        return None
    out = [None] * len(base.data.vertices)
    for bp, pp in zip(base.data.polygons, probe.data.polygons):
        if len(bp.vertices) != len(pp.vertices):
            return None
        for b, q in zip(bp.vertices, pp.vertices):
            if out[b] is None:
                out[b] = q
            elif (probe.data.vertices[out[b]].co - probe.data.vertices[q].co).length > 1e-5:
                return None
    return out if all(v is not None for v in out) else None


def corner_map_uv(base, probe, tolerance=1e-5):
    """Vertex of `probe` for every vertex of `base` by the MetaHuman corner UVs (identical across MetaHumans, and
    preserved by the visible base even where its faces were cut): each base corner maps to the probe corner at the same
    UV. Returns (map, record); map is None when a corner has no match within `tolerance` or a base vertex maps to
    twins at different positions, so a correspondence is proven, never assumed."""
    from mathutils.kdtree import KDTree
    puv, buv = probe.data.uv_layers.active.data, base.data.uv_layers.active.data
    tree = KDTree(len(probe.data.loops))
    for loop in probe.data.loops:
        uv = puv[loop.index].uv
        tree.insert((uv.x, uv.y, 0.0), loop.index)
    tree.balance()
    out, unmatched, conflicts = [None] * len(base.data.vertices), 0, 0
    for loop in base.data.loops:
        uv = buv[loop.index].uv
        _, index, distance = tree.find((uv.x, uv.y, 0.0))
        if distance > tolerance:
            unmatched += 1
            continue
        q = probe.data.loops[index].vertex_index
        b = loop.vertex_index
        if out[b] is None:
            out[b] = q
        elif (probe.data.vertices[out[b]].co - probe.data.vertices[q].co).length > 1e-5:
            conflicts += 1
    record = {'corners': len(base.data.loops), 'unmatched': unmatched, 'conflicts': conflicts,
              'unmapped_vertices': sum(v is None for v in out)}
    ok = not unmatched and not conflicts and all(v is not None for v in out)
    return (out if ok else None), record


def similarity(source, target):
    """Scale, rotation and translation taking source points onto target points in least squares (Umeyama)."""
    import numpy as np
    ms, mt = source.mean(0), target.mean(0)
    a, b = source - ms, target - mt
    u, d, vt = np.linalg.svd(b.T @ a / len(a))
    sign = np.eye(3)
    if np.linalg.det(u @ vt) < 0:
        sign[2, 2] = -1
    rotation = u @ sign @ vt
    scale = np.trace(np.diag(d) @ sign) / (a ** 2).sum(1).mean()
    return scale, rotation, mt - scale * rotation @ ms


def adoptbase(a):
    """Regional mode with --base: the registered visible base (the opened file: Body, Head, Eyes, Teeth, its armature,
    weights, frames and cut extents) takes the head shape of the head-only conform (--probe-blend). Head, Eyes and Teeth
    are matched by face corners; a similarity is fitted on the Head vertices farther than --fade-m from the seam to the
    Body (Head vertices on a Body vertex); the conformed shape replaces the base's with its displacement faded to zero at
    the seam, so the Body stays put. Eyes and Teeth take the same similarity. The head-subtree joints move by the
    displacement of their heads under the same similarity, keeping their length, direction and roll."""
    import numpy as np
    from mathutils import Vector
    from mathutils.kdtree import KDTree
    with bpy.data.libraries.load(a.probe_blend) as (src, dst):
        dst.objects = list(src.objects)
    probe = {ob.name.split('.')[0]: ob for ob in dst.objects if ob is not None and ob.type == 'MESH'}
    probe_arm = next(ob for ob in dst.objects if ob is not None and ob.type == 'ARMATURE')
    arm = next(o for o in bpy.context.scene.objects if o.type == 'ARMATURE' and o is not probe_arm)
    record = {}
    head, body = bpy.data.objects['Head'], bpy.data.objects['Body']
    maps = {}
    for name in ('Head', 'Eyes', 'Teeth'):
        if name in bpy.data.objects and name in probe:
            maps[name] = corner_map(bpy.data.objects[name], probe[name])
            record[f'{name}_correspondence'] = {'by': 'face corners'} if maps[name] is not None else None
            if maps[name] is None:                     # the base cut the part: match by the MetaHuman corner UVs
                maps[name], proof = corner_map_uv(bpy.data.objects[name], probe[name])
                record[f'{name}_correspondence'] = dict(proof, by='corner UVs' if maps[name] is not None else 'none')
    if maps.get('Head') is None:
        raise RuntimeError(f"Head: no proven correspondence between the base and the conformed head: {record.get('Head_correspondence')}")
    world = lambda ob: np.array([ob.matrix_world @ v.co for v in ob.data.vertices])
    base_head, probe_head = world(head), world(probe['Head'])[maps['Head']]
    seam = KDTree(len(body.data.vertices))
    for i, co in enumerate(world(body)):
        seam.insert(Vector(co), i)
    seam.balance()
    on_seam = np.array([seam.find(Vector(co))[2] <= 1e-4 for co in base_head])
    edge = KDTree(max(1, int(on_seam.sum())))
    for i, co in enumerate(base_head[on_seam]):
        edge.insert(Vector(co), i)
    edge.balance()
    to_seam = np.array([edge.find(Vector(co))[2] for co in base_head]) if on_seam.any() else np.full(len(base_head), np.inf)
    far = to_seam > a.fade_m
    scale, rotation, shift = similarity(probe_head[far], base_head[far])
    moved = probe_head @ (scale * rotation).T + shift
    record['similarity_residual_mm_p50_p95'] = [round(float(x) * 1000, 1) for x in
                                                np.percentile(np.linalg.norm(moved[far] - base_head[far], axis=1), [50, 95])]
    weight = np.clip(to_seam / a.fade_m, 0.0, 1.0)[:, None]
    final = base_head + weight * (moved - base_head)
    inverse = head.matrix_world.inverted()
    for v, co in zip(head.data.vertices, final):
        v.co = inverse @ Vector(co)
    head.data.update()
    record['Head'] = {'seam_vertices': int(on_seam.sum()), 'scale': round(float(scale), 4),
                      'shape_change_mm_p50_p95_max': [round(float(x) * 1000, 1) for x in np.percentile(np.linalg.norm(final - base_head, axis=1), [50, 95, 100])]}
    near_head = KDTree(len(base_head))
    for i, co in enumerate(base_head):
        near_head.insert(Vector(co), i)
    near_head.balance()
    for name in ('Eyes', 'Teeth'):
        if name not in bpy.data.objects:
            continue
        ob = bpy.data.objects[name]
        if maps.get(name) is not None:                             # the same faces: the conformed part itself
            target, how = world(probe[name])[maps[name]] @ (scale * rotation).T + shift, 'corners'
        else:                                                      # else it follows the nearest head vertex's displacement
            current = world(ob)
            target = current + np.array([final[near_head.find(Vector(co))[1]] - base_head[near_head.find(Vector(co))[1]] for co in current])
            how = 'nearest head displacement'
        inverse = ob.matrix_world.inverted()
        for v, co in zip(ob.data.vertices, target):
            v.co = inverse @ Vector(co)
        ob.data.update()
        record[name] = {'vertices': len(target), 'by': how}
    bones = region_bones(arm, ['head_neck'], {'head_neck': ('head',)})
    moves = {}
    for name in bones:
        if name in probe_arm.data.bones and name in arm.data.bones:
            target = scale * rotation @ np.array(probe_arm.matrix_world @ probe_arm.data.bones[name].head_local) + shift
            moves[name] = arm.matrix_world.inverted() @ Vector(target)
    select_only([arm])
    bpy.ops.object.mode_set(mode='EDIT')
    for name, new_head in moves.items():
        bone = arm.data.edit_bones[name]
        offset = bone.tail - bone.head
        bone.head = new_head
        bone.tail = new_head + offset
    bpy.ops.object.mode_set(mode='OBJECT')
    record['joints_moved'] = len(moves)
    for ob in dst.objects:
        if ob is not None:
            bpy.data.objects.remove(ob)
    bpy.ops.wm.save_as_mainfile(filepath=a.output, compress=True)
    print('ADOPTBASE', json.dumps(record))


def main():
    a = args()
    bpy.context.preferences.filepaths.save_version = 0
    {'prepare': prepare, 'finalize': finalize, 'a0copy': a0copy, 'joints': joints, 'areas': areas, 'islands': islands, 'highcut': highcut, 'joinhigh': joinhigh, 'wrap': wrap, 'adoptbase': adoptbase}[a.command](a)


if __name__ == '__main__':
    main()
