"""3D preview of a piece for the review portal: one GLB from a saved blend, with its baked maps when it has them.

  blender -b --factory-startup --python Pipeline/panel/glb_preview_blender.py -- --blend LOW.blend|LOW.glb --out PREVIEW.glb
      [--maps '{"SET": {"normal": "N.png", "ao": "AO.png"}}'] [--max-tris 300000] [--texture-size 1024]

A flat picture is not enough to judge a piece; it is looked at in 3D. Keeps the rendered, visible meshes of the blend; decimates a heavy high to
--max-tris for viewing; gives each material of a baked low a preview material (AO as base colour, the baked tangent
normal map) matched to its texture set (one set: every material), a neutral clay material when there is no
bake; downsizes the maps to nothing (the caller passes maps already downsized); exports GLB
(Y-up, modifiers applied). Reads the blend, writes only --out and its .json (the source mesh counts and size, before
any preview decimation, shown in the viewer). The GLB is a viewing proxy, never a delivered asset.
"""
import argparse
import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector


def args():
    p = argparse.ArgumentParser()
    p.add_argument('--blend', required=True)
    p.add_argument('--out', required=True)
    p.add_argument('--maps', default='{}')
    p.add_argument('--max-tris', type=int, default=300_000)
    p.add_argument('--texture-size', type=int, default=1024)
    return p.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])


def image(path, size):
    # Maps arrive already downsized by the portal (PIL, no colour management) and are copied into the GLB unchanged.
    # Scaling them here made the exporter re-encode the pixels through the scene's view transform (AgX), which bent
    # the tangent-space normals differently on every UV island: sawtooth bright and dark patches on the boots
    # . Never re-encode a normal map through Blender's colour management.
    return bpy.data.images.load(str(path), check_existing=True)


def preview_material(name, maps, size):
    mat = bpy.data.materials.new(f'preview_{name}')
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    bsdf = next(n for n in nodes if n.type == 'BSDF_PRINCIPLED')
    bsdf.inputs['Roughness'].default_value = 0.75
    bsdf.inputs['Base Color'].default_value = (0.62, 0.62, 0.62, 1)
    if maps.get('basecolor') and Path(maps['basecolor']).is_file():   # a painted piece (UzPainter export)
        tex = nodes.new('ShaderNodeTexImage')
        tex.image = image(maps['basecolor'], size)
        links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
        if maps['basecolor'].endswith('.png'):   # base colour with its opacity map as alpha (hair cards): a cutout
            cut = nodes.new('ShaderNodeMath')
            cut.operation = 'GREATER_THAN'
            cut.inputs[1].default_value = 0.4
            links.new(tex.outputs['Alpha'], cut.inputs[0])
            links.new(cut.outputs[0], bsdf.inputs['Alpha'])
    elif maps.get('ao') and Path(maps['ao']).is_file():
        tex = nodes.new('ShaderNodeTexImage')
        tex.image = image(maps['ao'], size)
        links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    if maps.get('basecolor') and maps.get('ao') and Path(maps['ao']).is_file():
        # a painted piece keeps its baked AO as the glTF occlusion texture (the portal's AO toggle), through the
        # glTF exporter's "glTF Material Output" node group
        group = bpy.data.node_groups.get('glTF Material Output') or bpy.data.node_groups.new('glTF Material Output',
                                                                                              'ShaderNodeTree')
        if 'Occlusion' not in [i.name for i in group.interface.items_tree]:
            group.interface.new_socket('Occlusion', in_out='INPUT', socket_type='NodeSocketFloat')
        out = nodes.new('ShaderNodeGroup')
        out.node_tree = group
        tex = nodes.new('ShaderNodeTexImage')
        tex.image = image(maps['ao'], size)
        tex.image.colorspace_settings.name = 'Non-Color'
        links.new(tex.outputs['Color'], out.inputs['Occlusion'])
    if maps.get('orm') and Path(maps['orm']).is_file():   # ORM = occlusion (R), roughness (G), metallic (B)
        tex = nodes.new('ShaderNodeTexImage')
        tex.image = image(maps['orm'], size)
        tex.image.colorspace_settings.name = 'Non-Color'
        sep = nodes.new('ShaderNodeSeparateColor')
        links.new(tex.outputs['Color'], sep.inputs['Color'])
        links.new(sep.outputs['Green'], bsdf.inputs['Roughness'])
        links.new(sep.outputs['Blue'], bsdf.inputs['Metallic'])
    if maps.get('emissive') and Path(maps['emissive']).is_file():
        tex = nodes.new('ShaderNodeTexImage')
        tex.image = image(maps['emissive'], size)
        links.new(tex.outputs['Color'], bsdf.inputs['Emission Color'])
        bsdf.inputs['Emission Strength'].default_value = 1.0
    if maps.get('normal') and Path(maps['normal']).is_file():
        tex = nodes.new('ShaderNodeTexImage')
        tex.image = image(maps['normal'], size)
        tex.image.colorspace_settings.name = 'Non-Color'
        nmap = nodes.new('ShaderNodeNormalMap')
        links.new(tex.outputs['Color'], nmap.inputs['Color'])
        links.new(nmap.outputs['Normal'], bsdf.inputs['Normal'])
    return mat


def main():
    a = args()
    maps = json.loads(a.maps)
    if a.blend.lower().endswith(('.glb', '.gltf')):   # a toolbox low (bake.maps source) is a glTF file
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=str(Path(a.blend).resolve()))
    else:
        bpy.ops.wm.open_mainfile(filepath=str(Path(a.blend).resolve()), load_ui=False)
    bpy.context.scene.view_settings.view_transform = 'Standard'   # no view transform on any image the exporter writes
    layer = bpy.context.view_layer
    keep = [o for o in bpy.data.objects if o.type == 'MESH' and not o.hide_render and o.name in layer.objects
            and o.visible_get()]
    if not keep:
        keep = [o for o in bpy.data.objects if o.type == 'MESH' and o.name in layer.objects]
    # an animated scene keeps the armature of its meshes, so the clips play in the viewer
    rigs = {m.object for o in keep for m in o.modifiers if m.type == 'ARMATURE' and m.object} if bpy.data.actions else set()
    for o in list(bpy.data.objects):
        if o not in keep and o not in rigs:
            bpy.data.objects.remove(o)
    held = [o for o in keep if o.get('hand_item')]   # a weapon shown in the hand is a piece of its own: not counted, never given the body's maps
    keep = [o for o in keep if o not in held]
    tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in keep)
    corners = [o.matrix_world @ Vector(c) for o in keep for c in o.bound_box]
    stats = {'objects': len(keep), 'vertices': sum(len(o.data.vertices) for o in keep),
             'faces': sum(len(o.data.polygons) for o in keep), 'triangles': tris,
             'materials': len({s.material.name for o in keep for s in o.material_slots if s.material}),
             'uv_maps': max((len(o.data.uv_layers) for o in keep), default=0),
             'size_m': [round(max(c[i] for c in corners) - min(c[i] for c in corners), 3) for i in range(3)],
             'bones': sum(len(r.data.bones) for r in rigs), 'clips': len(bpy.data.actions) if rigs else 0,
             'preview_decimated': tris > a.max_tris}   # the source blend's counts, before any preview decimation
    if tris > a.max_tris:
        for o in keep:
            mod = o.modifiers.new('preview_decimate', 'DECIMATE')
            mod.ratio = a.max_tris / tris
    if not maps:   # no bake: one neutral clay material, so a white or emissive authoring material never blows out
        clay = preview_material('clay', {}, a.texture_size)
        for o in keep:
            o.data.materials.clear()
            o.data.materials.append(clay)
    if maps:
        sets = {k: v for k, v in maps.items() if v.get('normal') or v.get('ao') or v.get('basecolor')}
        made = {}
        names = {s.material.name for o in keep for s in o.material_slots if s.material}
        match = {n: next((k for k in sets if k.endswith(n) or n in k), None) for n in names}
        unmatched, spare = [n for n in names if not match[n]], [k for k in sets if k not in match.values()]
        if len(unmatched) == len(spare) == 1:   # the one set left belongs to the one material left (Mane maps, Hair material)
            match[unmatched[0]] = spare[0]
        for o in keep:
            for slot in o.material_slots or []:
                key = match.get(slot.material.name) if slot.material else None
                if key is None and len(sets) == 1:
                    key = next(iter(sets))
                if key:
                    made.setdefault(key, preview_material(key, sets[key], a.texture_size))
                    slot.material = made[key]
            if not o.material_slots and len(sets) == 1:
                key = next(iter(sets))
                o.data.materials.append(made.setdefault(key, preview_material(key, sets[key], a.texture_size)))
    for o in held:
        if not o.material_slots:
            o.data.materials.append(preview_material(o.name, json.loads(o.get('maps', '{}')), a.texture_size))   # its own maps, when it is painted
    for o in keep + held:
        for attr in list(o.data.color_attributes):   # ID/label colours would tint the preview in three.js
            o.data.color_attributes.remove(attr)
        o.select_set(True)
    for r in rigs:
        r.hide_viewport = False
        r.hide_set(False)
        r.select_set(True)
    layer.objects.active = keep[0]
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(Path(a.out).resolve()), use_selection=True, export_format='GLB',
                              export_apply=True, export_yup=True, export_tangents=True, export_image_format='AUTO',
                              export_animations=bool(rigs), export_animation_mode='ACTIONS')   # MikkTSpace tangents: the normal map reads as baked
    Path(a.out).with_suffix('.json').write_text(json.dumps(stats), encoding='utf8')
    print('PREVIEW', json.dumps({'objects': [o.name for o in keep], 'tris': tris, 'decimated': tris > a.max_tris,
                                 'sets': list(maps)}))


main()
