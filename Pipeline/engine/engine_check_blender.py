"""Validate a stable rig source and export its rest mesh through export_skm_blender.

Run in private Blender: --background --factory-startup --python this.py -- --config ABS_JSON.
Only the in-memory copy is changed; the source file is checked before and after export.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import runpy
import sys

import bpy


ROOT = Path(__file__).resolve().parents[2]


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def identity(matrix):
    return all(math.isfinite(matrix[i][j]) and abs(matrix[i][j] - float(i == j)) <= 1e-6
               for i in range(4) for j in range(4))


def materials(ob):
    return [slot.material.name if slot.material else None for slot in ob.material_slots]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    config_path = Path(args.config)
    require(config_path.is_absolute(), '--config must be absolute')
    config = json.loads(config_path.read_text(encoding='utf-8'))
    character = config['character']
    require(isinstance(character, str) and re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]*', character), 'unsafe character ID')
    source, out = Path(config['source_blend']), Path(config['out'])
    require(source.is_absolute() and out.is_absolute(), 'source_blend and out must be absolute')
    source, out = source.resolve(), out.resolve()
    require(source.is_file() and source.suffix.lower() == '.blend', 'source_blend must exist and be a .blend')
    require('_tmp' not in [part.lower() for part in source.parts], 'source_blend must be stable, outside _tmp')
    sets = config['texture_sets']
    require(isinstance(sets, list) and sets and all(isinstance(s, str) and s for s in sets)
            and len(sets) == len(set(sets)), 'texture_sets must contain distinct nonempty material names')
    before = sha(source)
    bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=False)
    require(abs(bpy.context.scene.unit_settings.scale_length - 1.0) <= 1e-6, 'source scene must use metre scale')
    names = config.get('objects')
    if names is not None:
        require(isinstance(names, list) and names and all(isinstance(n, str) for n in names)
                and len(names) == len(set(names)), 'objects must contain distinct exact names')
        require(all(n in bpy.context.scene.objects for n in names), 'requested objects missing from source scene')
        meshes = [bpy.context.scene.objects[n] for n in names]
    else:
        meshes = sorted((ob for ob in bpy.context.scene.objects if ob.type == 'MESH'
                         and any(m.type == 'ARMATURE' and m.object is not None for m in ob.modifiers)
                         and materials(ob) and None not in materials(ob)
                         and set(materials(ob)) <= set(sets)), key=lambda ob: ob.name)
    require(meshes and all(ob.type == 'MESH' for ob in meshes), 'no valid mesh selection')
    require(set(s for ob in meshes for s in materials(ob)) == set(sets), 'selected material sets do not exactly match texture_sets')
    arms = set()
    for ob in meshes:
        require(identity(ob.matrix_world) and identity(ob.matrix_basis), f'{ob.name}: nonidentity transform')
        require(not ob.constraints, f'{ob.name}: object constraints unsupported')
        require(len(ob.modifiers) == 1 and ob.modifiers[0].type == 'ARMATURE', f'{ob.name}: only one Armature modifier supported')
        modifier = ob.modifiers[0]
        require(modifier.object is not None and modifier.object.type == 'ARMATURE', f'{ob.name}: missing armature')
        require(modifier.show_viewport and modifier.show_render and modifier.use_vertex_groups
                and not modifier.use_bone_envelopes and not modifier.use_deform_preserve_volume
                and not modifier.vertex_group, f'{ob.name}: unsupported armature deformation settings')
        arms.add(modifier.object)
        require(len(ob.data.vertices) and len(ob.data.polygons), f'{ob.name}: empty geometry')
        require(all(math.isfinite(c) for vertex in ob.data.vertices for c in vertex.co), f'{ob.name}: nonfinite geometry')
        uv = ob.data.uv_layers.active
        require(uv is not None and len(uv.data) == len(ob.data.loops) and len(uv.data), f'{ob.name}: missing corner UV')
        require(all(math.isfinite(c) for item in uv.data for c in item.uv), f'{ob.name}: nonfinite UV')
        require(all(slot.link == 'DATA' and slot.material is not None for slot in ob.material_slots), f'{ob.name}: unsupported material slot binding')
        require(not ob.data.shape_keys or len(ob.data.shape_keys.key_blocks) <= 1,
                f'{ob.name}: shape keys unsupported by this rest export')
    require(len(arms) == 1, 'selected meshes must share exactly one armature')
    arm = next(iter(arms))
    require(identity(arm.matrix_world) and identity(arm.matrix_basis) and not arm.constraints,
            'armature must have identity transform and no object constraints')
    roots = [bone for bone in arm.data.bones if bone.parent is None]
    require(len(roots) == 1 and roots[0].name == 'root' and roots[0].head_local.length <= 1e-6,
            'armature must have exactly one root named root at origin')
    emptied = []
    for ob in meshes:
        group = ob.vertex_groups.get('root')
        if group:
            require(not any(g.group == group.index and g.weight > 0 for v in ob.data.vertices for g in v.groups),
                    f'{ob.name}: root carries skin weights')
            ob.vertex_groups.remove(group)
            emptied.append(ob.name)
    original_arm_name = arm.name
    collision = bpy.data.objects.get('Armature')
    if collision is not None and collision != arm:
        collision.name = '__EngineCheck_UnselectedArmature'
    arm.name = 'Armature'
    parts, used = {}, set()
    for ob in meshes:
        part = re.sub(r'[^A-Za-z0-9_]', '_', ob.name).strip('_') or 'Mesh'
        stem, suffix = part, 1
        while part.casefold() in used:
            suffix += 1
            part = f'{stem}_{suffix}'
        parts[ob.name] = part
        used.add(part.casefold())
    coordinates = [ob.matrix_world @ v.co for ob in meshes for v in ob.data.vertices]
    lo = [min(v[i] for v in coordinates) for i in range(3)]
    hi = [max(v[i] for v in coordinates) for i in range(3)]
    receipt = {'schema': 'engine-check-source-v1', 'status': 'fail', 'source_blend': str(source),
               'source_sha256': before, 'source_version': source.name,
               'source_blender_version': list(bpy.data.version), 'blender_version': bpy.app.version_string,
               'armature': original_arm_name, 'selected_objects': list(parts),
               'material_slots': {ob.name: materials(ob) for ob in meshes},
               'bbox_m': {'min': lo, 'max': hi}, 'dimensions_m': [hi[i] - lo[i] for i in range(3)],
               'empty_root_groups_removed_in_copy': emptied}
    export = out / 'export'
    export.mkdir(parents=True, exist_ok=True)
    export_config = {'staging': str(export), 'skm': {'name': f'SKM_{character}', 'armature': 'Armature',
                                                  'meshes': parts, 'material_slots': {s: s for s in sets}}}
    export_path = export / 'export-config.json'
    export_path.write_text(json.dumps(export_config, indent=2) + '\n', encoding='utf-8')
    old_argv = sys.argv
    try:
        sys.argv = [str(ROOT / 'Pipeline/engine/export_skm_blender.py'), '--', str(export_path), str(ROOT)]
        runpy.run_path(sys.argv[0], run_name='__main__')
        require((export / f'SKM_{character}.fbx').is_file() and (export / 'skm_rest.json').is_file(), 'export outputs missing')
        receipt['status'] = 'pass'
    finally:
        sys.argv = old_argv
        after = sha(source)
        receipt['source_sha256_after'] = after
        receipt['source_unchanged'] = before == after
        if before != after:
            receipt['status'] = 'fail'
        (export / 'source-receipt.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')
        require(before == after, 'source file changed during export')
    print('ENGINE_CHECK_SOURCE', json.dumps(receipt))


if __name__ == '__main__':
    main()
