"""MetaHuman From Template body conform, run in Unreal Editor 5.8 offscreen.

UE_MH_TEMPLATE_ARGS is JSON with template_fbx, package, name, fbx_out and log.
The target must retain the MetaHuman body topology and UVs in A-pose. The
archetype face supplies the required head template; only the exported Body is
valid for hand adoption. Joint estimation is always enabled. A DONE record
requires successful UV correspondence, native conform and a nonempty body FBX.
"""
from pathlib import Path
import json
import os
import re
import sys
import traceback

sys.dont_write_bytecode = True


def validate_args(args):
    """Reject incomplete requests before any Unreal asset mutation."""
    if not isinstance(args, dict):
        raise ValueError('UE_MH_TEMPLATE_ARGS must contain a JSON object')
    for key in ('template_fbx', 'package', 'name', 'fbx_out', 'log'):
        if not isinstance(args.get(key), str) or not args[key].strip():
            raise ValueError(f'{key} must be a nonempty string')
    if not re.fullmatch(r'/Game(?:/[A-Za-z0-9_]+)+', args['package']):
        raise ValueError('package must be a named folder under /Game')
    if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', args['name']):
        raise ValueError('name must be a valid Unreal asset name')
    target = Path(args['template_fbx'])
    if not target.is_absolute() or target.suffix.lower() != '.fbx' or not target.is_file() or target.stat().st_size == 0:
        raise ValueError('template_fbx must be an existing nonempty absolute FBX path')
    for key in ('fbx_out', 'log'):
        if not Path(args[key]).is_absolute():
            raise ValueError(f'{key} must be an absolute path')
    return args


def conform(args, ue, importer, exporter, log):
    """Native API sequence shared by the editor entry point and boundary tests."""
    validate_args(args)
    package, name = args['package'], args['name']
    character_path = f'{package}/{name}'
    sub = ue.get_editor_subsystem(ue.MetaHumanCharacterEditorSubsystem)
    tools = ue.AssetToolsHelpers.get_asset_tools()
    character, editing = None, False
    try:
        target_path = importer(args['template_fbx'], package + '/HandTemplate', 'SM_' + name + '_Template', log)
        target = ue.load_asset(target_path)
        face = ue.load_asset('/MetaHumanCharacter/Face/SKM_Face')
        archetype = ue.load_asset('/MetaHumanCharacter/Body/IdentityTemplate/SKM_Body')
        if any(asset is None for asset in (target, face, archetype)):
            raise RuntimeError('template, archetype face or archetype body failed to load')
        if ue.EditorAssetLibrary.does_asset_exist(character_path):
            if not ue.EditorAssetLibrary.delete_asset(character_path):
                raise RuntimeError('could not replace generated template character')
        character = tools.create_asset(
            asset_name=name, package_path=package, asset_class=ue.MetaHumanCharacter,
            factory=ue.new_object(type=ue.MetaHumanCharacterFactoryNew))
        if character is None:
            raise RuntimeError('MetaHuman character creation failed')
        editing = bool(sub.try_add_object_to_edit(character))
        log('ADD_EDIT', editing)
        if not editing:
            raise RuntimeError('MetaHuman character could not enter editing')
        result, vertices = sub.get_mesh_for_body_conforming_from_template(character, target, face, True)
        log('TEMPLATE_VERTS', result, len(vertices))
        # A topology fallback would silently discard the verified UV correspondence.
        if result != ue.ImportErrorCode.SUCCESS or not vertices:
            raise RuntimeError('From Template UV correspondence failed')
        joint_result, translations, rotations = sub.get_joints_for_body_conforming_from_template(archetype)
        log('ARCH_JOINTS', joint_result, len(translations), len(rotations))
        if joint_result != ue.ImportErrorCode.SUCCESS or not rotations or len(translations) != len(rotations):
            raise RuntimeError('archetype joint extraction failed')
        ok = sub.conform_body_to_target(character, vertices, rotations, True, True)
        log('CONFORM', ok)
        if not ok:
            raise RuntimeError('conform_body_to_target returned False')
        sub.commit_body_state(character)
        if not ue.EditorAssetLibrary.save_asset(character_path, only_if_is_dirty=False):
            raise RuntimeError('conformed character save failed')
        exported = exporter(character, f'{package}/{name}_Export', args['fbx_out'], log)
        bodies = [item for item in exported if str(item.get('fbx', '')).lower().endswith('_body.fbx')]
        if len(bodies) != 1:
            raise RuntimeError('expected exactly one body FBX export')
        body = bodies[0]
        body_path = Path(body['fbx']).resolve()
        if (not body.get('ok') or not body_path.is_relative_to(Path(args['fbx_out']).resolve())
                or not body_path.is_file() or body_path.stat().st_size == 0):
            raise RuntimeError('body FBX export missing, empty, failed or outside output folder')
        body = dict(body, bytes=body_path.stat().st_size, fbx=body_path.as_posix())
        log('BODY_ONLY', 'archetype-template head and full-body exports are not hand adoption inputs')
        return [body]
    finally:
        if character is not None and editing:
            sub.remove_object_to_edit(character)


def main():
    import unreal

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from ue_mh_export import export_character_meshes, import_static_mesh

    args, lines = {}, []

    def log(*values):
        line = ' '.join(str(value) for value in values)
        lines.append(line)
        unreal.log('MH_TEMPLATE ' + line)

    try:
        args = json.loads(os.environ['UE_MH_TEMPLATE_ARGS'])
        exported = conform(args, unreal, import_static_mesh, export_character_meshes, log)
        log('DONE', json.dumps(exported))
    except Exception:
        log('FAIL', traceback.format_exc())
    finally:
        try:
            if isinstance(args, dict) and args.get('log'):
                path = Path(args['log'])
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text('\n'.join(lines) + '\n', encoding='utf8')
        finally:
            unreal.SystemLibrary.quit_editor()


if __name__ == '__main__':
    main()
