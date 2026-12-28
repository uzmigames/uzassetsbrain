"""Inside Unreal 5.8 (full editor): create the default MetaHuman Character, export its skeletal meshes and write them
as FBX. Launched by Pipeline/engine/ue_metahuman_base.py; the arguments come as JSON in UE_MH_BASE_ARGS:
  {"package": "/Game/Characters/Base", "name": "MH_Base", "fbx_out": "E:/.../unreal", "log": "E:/.../unreal/base.log"}
The default character is the MetaHuman preset in its bind (A) pose: no conform, no edits. export_geometry writes the
Head, Body and FullBody skeletal meshes under <package>/Export; each is exported to <fbx_out>/<asset>.fbx without
morph targets (the head carries hundreds). An existing character of the same name is replaced. The log ends with
DONE and a JSON list of the FBX files; the editor may crash on quit after that, which the driver tolerates.
"""
import json
import os
import sys
import traceback

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ue_mh_export import export_character_meshes  # noqa: E402

ARGS = json.loads(os.environ['UE_MH_BASE_ARGS'])
PKG, NAME, FBX_OUT, LOG_PATH = ARGS['package'], ARGS['name'], ARGS['fbx_out'], ARGS['log']
LOG = []


def log(*parts):
    text = ' '.join(str(p) for p in parts)
    LOG.append(text)
    unreal.log('MH_BASE ' + text)


sub = unreal.get_editor_subsystem(unreal.MetaHumanCharacterEditorSubsystem)
character = None
try:
    os.makedirs(FBX_OUT, exist_ok=True)
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    path = f'{PKG}/{NAME}'
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        unreal.EditorAssetLibrary.delete_asset(path)
    character = tools.create_asset(asset_name=NAME, package_path=PKG, asset_class=unreal.MetaHumanCharacter,
                                   factory=unreal.new_object(type=unreal.MetaHumanCharacterFactoryNew))
    log('ADD_EDIT', sub.try_add_object_to_edit(character))
    unreal.EditorAssetLibrary.save_asset(path, only_if_is_dirty=False)
    log('SAVED', path)
    exported = export_character_meshes(character, PKG, FBX_OUT, log)
    log('DONE', json.dumps(exported))
except Exception as exc:
    log('FAIL', repr(exc), traceback.format_exc())
finally:
    if character is not None and sub.is_object_added_for_editing(character):
        sub.remove_object_to_edit(character)
os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
with open(LOG_PATH, 'w', encoding='utf-8') as stream:
    stream.write('\n'.join(LOG))
unreal.SystemLibrary.quit_editor()
