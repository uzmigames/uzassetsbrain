"""Mesh to MetaHuman in Unreal 5.8: conform a new MetaHuman Character to a target mesh, commit its A pose, save,
export for DCC and export the head/body/full-body skeletal meshes (as assets and as FBX). The body low of the
humanoid route (Pipeline/production/recipes/humanoid.json -> body/low_uv), driven by Pipeline/archive/blender/engine/mh_conform_low.py.

Run in the full editor (the commandlet cannot export skeletal meshes), with the arguments as JSON in UE_MH_CONFORM_ARGS:
  set UE_MH_CONFORM_ARGS={"target": "/Game/<Char>/Target/SM_<Char>Target" | "target_fbx": "E:/.../target.fbx",
      "package": "/Game/<Char>", "name": "MH_<Char>_v1", "dcc_out": "E:/.../mh_export", "fbx_out": "E:/.../unreal",
      "log": "E:/.../conform.log", "portrait": "E:/.../portrait.png", "camera": {"location": [0, 75, 162], "yaw": -90, "fov": 30}}
  UnrealEditor.exe Unreal/Brain.uproject -ExecutePythonScript=Pipeline/engine/ue_metahuman_conform.py
      -unattended -nop4 -nosplash -RenderOffscreen
target_fbx imports the target first (Interchange, one static mesh, centimetres) into <package>/Target; otherwise the
target static mesh must already be in the project. The portrait is an optional front render of the target's face; its
camera is the render camera in Unreal coordinates, and the tracked face curves guide the face conform. An existing
character of the same name is replaced. dcc_out is optional. The log ends with DONE and the JSON list of the FBX
files; the editor may crash on quit after that, which the driver tolerates.
Adapted from MetaHumanCharacter/Content/Python/examples/example_conform_from_custom_mesh.py.
CATALOG_JSON_BEGIN
{
  "schema": 2,
  "id": "engine-ue-metahuman-conform",
  "stages": ["low_uv", "rig"],
  "status": "candidate",
  "runtime": "Unreal Editor 5.8 full editor with the MetaHuman plugins (MetaHumanCharacter, MetaHuman, MetaHumanSDK)",
  "inputs": {"UE_MH_CONFORM_ARGS": "JSON: target static mesh path or target_fbx, package, name, fbx_out, log, optional dcc_out, portrait and camera"},
  "outputs": {"assets": "MetaHuman Character <package>/<name>, the target under <package>/Target and skeletal meshes in <package>/Export", "fbx": "Body, Head and FullBody FBX in fbx_out", "log": "the log file"},
  "effects": {"files": "writes Unreal assets under package, the FBX files and the optional dcc_out folder", "shared_app": true},
  "usage": "UE_MH_CONFORM_ARGS=<json> UnrealEditor.exe Unreal/Brain.uproject -ExecutePythonScript=Pipeline/engine/ue_metahuman_conform.py -unattended -nop4 -nosplash -RenderOffscreen",
  "archetypes": ["humanoid"],
  "limits": [
    "export_geometry always exports the A pose; a target in another pose gives an A-pose MetaHuman that does not overlap the target (a clothed humanoid needed a separate registration)",
    "Make the target in the MetaHuman rest pose (the humanoid route's rest-pose images) so the conformed base and the high share one pose"
  ]
}
CATALOG_JSON_END
"""
import json
import os
import sys
import traceback

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ue_mh_export import export_character_meshes, import_static_mesh  # noqa: E402

ARGS = json.loads(os.environ["UE_MH_CONFORM_ARGS"])
PKG, NAME = ARGS["package"], ARGS["name"]
LOG = []


def log(*a):
    s = " ".join(str(x) for x in a); LOG.append(s); unreal.log("MH_CONFORM " + s)


sub = unreal.get_editor_subsystem(unreal.MetaHumanCharacterEditorSubsystem)
character = None
try:
    target = ARGS.get("target")
    if ARGS.get("target_fbx"):
        target = import_static_mesh(ARGS["target_fbx"], PKG + "/Target", "SM_" + NAME + "_Target", log)
    curves, image_size = None, None
    if ARGS.get("portrait"):
        image_size, pixels = unreal.PromotedFrameUtils.get_promoted_frame_as_pixel_array_from_disk(ARGS["portrait"])
        result = sub.track_face_landmarks_from_image(pixels, image_size.x, image_size.y)
        if isinstance(result, tuple) and len(result) == 1:
            result = result[0]
        curves = result if (result and hasattr(result, "items")) else None
    log("FACE_CURVES", len(curves) if curves else 0)
    mesh = unreal.load_asset(target)
    verts, idx, *_ = sub.get_mesh_data_for_conforming(mesh)
    log("TARGET", target, len(verts), "verts", len(idx) // 3, "tris")
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    if unreal.EditorAssetLibrary.does_asset_exist(f"{PKG}/{NAME}"):
        unreal.EditorAssetLibrary.delete_asset(f"{PKG}/{NAME}")
    character = tools.create_asset(asset_name=NAME, package_path=PKG, asset_class=unreal.MetaHumanCharacter,
                                   factory=unreal.new_object(type=unreal.MetaHumanCharacterFactoryNew))
    log("ADD_EDIT", sub.try_add_object_to_edit(character))
    p = unreal.ConformTargetParams()
    head_only = ARGS.get("parts") == "head"                   # a regional high: the head alone (TargetPartsType.HEAD_ONLY, UE 5.8)
    if head_only:
        p.conform_target_mesh.target_parts_type = unreal.TargetPartsType.HEAD_ONLY
        p.conform_target_mesh.head_vertices = verts
        p.conform_target_mesh.head_vertex_indices = idx
        p.estimate_body_joints_from_mesh = False
    else:
        p.conform_target_mesh.target_parts_type = unreal.TargetPartsType.COMBINED
        p.conform_target_mesh.body_vertices = verts
        p.conform_target_mesh.body_vertex_indices = idx
        p.estimate_body_joints_from_mesh = True
    p.body_conform_solve_settings.pipeline_name = "combined"       # the autorigger needs it for a head-only conform too
    p.auto_solve = True
    if curves:
        cam = ARGS.get("camera", {"location": [0.0, 75.0, 162.0], "yaw": -90.0, "fov": 30.0})
        vi = unreal.MinimalViewInfo()
        vi.location = unreal.Vector(*cam["location"]); vi.rotation = unreal.Rotator(pitch=0.0, yaw=cam["yaw"], roll=0.0)
        vi.fov = cam["fov"]; vi.aspect_ratio = float(image_size.x) / float(image_size.y)
        vi.projection_mode = unreal.CameraProjectionMode.PERSPECTIVE
        p.curve_tracking_points = curves; p.camera_view_info = vi; p.image_size = image_size
    key = unreal.MetaHumanCharacterTargetMeshKey()
    if head_only:
        key.head_mesh = mesh
    else:
        key.combined_mesh = mesh
    ok = sub.conform_to_target_meshes(character, key, p)
    log("CONFORM", ok)
    if ok:
        sub.commit_posed_state_as_a_pose(character, key)
        unreal.EditorAssetLibrary.save_asset(f"{PKG}/{NAME}", only_if_is_dirty=False)
        log("SAVED")
        if ARGS.get("dcc_out"):
            dcc = unreal.MetaHumanDCCExportParams(); dcc.external_path = ARGS["dcc_out"]; dcc.compress_in_zip_file = False; dcc.archive_name = NAME
            unreal.MetaHumanCharacterExportBlueprintLibrary.export_dcc(character, dcc)
            log("DCC_EXPORTED", ARGS["dcc_out"])
        exported = export_character_meshes(character, PKG, ARGS.get("fbx_out") or os.path.join(os.path.dirname(ARGS["log"]), "fbx"), log)
        log("DONE", json.dumps(exported))
    else:
        log("FAIL conform_to_target_meshes returned False")
except Exception as e:
    log("FAIL", repr(e), traceback.format_exc())
finally:
    if character and sub.is_object_added_for_editing(character):
        sub.remove_object_to_edit(character)
os.makedirs(os.path.dirname(ARGS["log"]), exist_ok=True)
open(ARGS["log"], "w", encoding="utf-8").write("\n".join(LOG))
unreal.SystemLibrary.quit_editor()
