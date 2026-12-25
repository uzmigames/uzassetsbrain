"""Preview level per character in the single Unreal project (Unreal/Brain.uproject).

Run inside Unreal (UE_PREVIEW_ARGS = {"config", "root", "character"}); launched by ue_preview_run.py.
For a character with an "import" block (static preview of a piece that has no rig yet) it first imports the
textures (T_<Char>_<Part>_{BaseColor,Normal,ORM}), builds M_<Char>_Master and MI_<Char>_<Part>, and imports the
mesh, assigning each material slot (named after the UzPainter texture set) its instance.
Then it (re)creates /Game/<Char>/Scenes/Preview from Unreal's Basic level template with the character at the origin.
No light is built or changed by script; every other level is left untouched.
"""
import json, os
import unreal

ARGS = json.loads(os.environ["UE_PREVIEW_ARGS"])
ROOT = ARGS["root"]
CFG = json.load(open(ARGS["config"], encoding="utf-8"))
CHAR = ARGS["character"]
C = CFG["characters"][CHAR]
GAME = f"/Game/{CHAR}"
EAL = unreal.EditorAssetLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
MEL = unreal.MaterialEditingLibrary
REPORT = {"character": CHAR, "steps": []}


def log(step, **kw):
    REPORT["steps"].append(dict(step=step, **kw))
    unreal.log(f"UE_PREVIEW {step} {json.dumps(kw)}")


def import_textures(src_dir):
    tasks = []
    for fn in sorted(os.listdir(src_dir)):
        if fn.endswith(".png") and fn.startswith(f"T_{CHAR}_"):
            t = unreal.AssetImportTask()
            t.filename = os.path.join(src_dir, fn); t.destination_path = f"{GAME}/Textures"; t.destination_name = fn[:-4]
            t.replace_existing = True; t.automated = True; t.save = False
            tasks.append(t)
    AT.import_asset_tasks(tasks)
    for t in tasks:
        tex = unreal.load_asset(f"{GAME}/Textures/{t.destination_name}")
        if tex is None:
            raise RuntimeError(f"texture import failed: {t.filename}")
        if t.destination_name.endswith("_Normal"):
            tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
            tex.set_editor_property("srgb", False)
            tex.set_editor_property("flip_green_channel", C["import"]["normal_convention"] == "OpenGL")
        elif t.destination_name.endswith("_ORM"):
            tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
            tex.set_editor_property("srgb", False)
        else:
            tex.set_editor_property("srgb", True)
        EAL.save_loaded_asset(tex)
    log("textures", count=len(tasks))


def tex(part, kind):
    return unreal.load_asset(f"{GAME}/Textures/T_{CHAR}_{part}_{kind}")


def build_master(default_part):
    path = f"{GAME}/Materials/M_{CHAR}_Master"
    if EAL.does_asset_exist(path):
        EAL.delete_asset(path)
    mat = AT.create_asset(f"M_{CHAR}_Master", f"{GAME}/Materials", unreal.Material, unreal.MaterialFactoryNew())
    P = unreal.MaterialProperty

    def tparam(name, sampler, default, x, y):
        e = MEL.create_material_expression(mat, unreal.MaterialExpressionTextureSampleParameter2D, x, y)
        e.set_editor_property("parameter_name", name); e.set_editor_property("texture", default); e.set_editor_property("sampler_type", sampler)
        return e

    bc = tparam("BaseColor", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, tex(default_part, "BaseColor"), -900, -300)
    nm = tparam("Normal", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, tex(default_part, "Normal"), -900, 0)
    orm = tparam("ORM", unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, tex(default_part, "ORM"), -900, 300)
    MEL.connect_material_property(bc, "RGB", P.MP_BASE_COLOR)
    MEL.connect_material_property(nm, "RGB", P.MP_NORMAL)
    MEL.connect_material_property(orm, "R", P.MP_AMBIENT_OCCLUSION)
    MEL.connect_material_property(orm, "G", P.MP_ROUGHNESS)
    MEL.connect_material_property(orm, "B", P.MP_METALLIC)
    MEL.set_material_usage(mat, unreal.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat)
    return mat


def build_instance(master, part):
    name = f"MI_{CHAR}_{part}"
    path = f"{GAME}/Materials/{name}"
    if EAL.does_asset_exist(path):
        EAL.delete_asset(path)
    mi = AT.create_asset(name, f"{GAME}/Materials", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, master)
    for kind in ("BaseColor", "Normal", "ORM"):
        MEL.set_material_instance_texture_parameter_value(mi, kind, tex(part, kind))
    EAL.save_loaded_asset(mi)
    return mi


def import_static(fbx, name):
    """Interchange import (the 5.8 FBX path), same settings as the mage build: imported normals, MikkTSpace tangents
    (the UzPainter bake's tangent space), one combined static mesh, no materials."""
    folder = f"{GAME}/StaticMeshes"
    if EAL.does_asset_exist(f"{folder}/{name}"):
        EAL.delete_asset(f"{folder}/{name}")
    pipe = unreal.InterchangeGenericAssetsPipeline()
    cm = pipe.get_editor_property("common_meshes_properties")
    cm.set_editor_property("recompute_normals", False)
    cm.set_editor_property("recompute_tangents", True)
    cm.set_editor_property("use_mikk_t_space", True)
    cm.set_editor_property("force_all_mesh_as_type", unreal.InterchangeForceMeshType.IFMT_STATIC_MESH)
    mp = pipe.get_editor_property("mesh_pipeline")
    mp.set_editor_property("import_skeletal_meshes", False)
    mp.set_editor_property("import_static_meshes", True)
    mp.set_editor_property("build_nanite", False)
    enum = unreal.InterchangeCombineStaticMeshesBehavior
    combine_all = [m for m in dir(enum) if m.isupper() and "ALL" in m and "NOT" not in m]
    mp.set_editor_property("combine_static_meshes_behavior", getattr(enum, combine_all[0]))
    pipe.get_editor_property("material_pipeline").set_editor_property("import_materials", False)
    pipe.get_editor_property("animation_pipeline").set_editor_property("import_animations", False)
    pipe.set_editor_property("asset_name", name)
    t = unreal.AssetImportTask()
    t.filename = fbx; t.destination_path = folder; t.automated = True; t.replace_existing = True; t.save = False
    t.options = pipe
    AT.import_asset_tasks([t])
    paths = [str(p) for p in t.get_editor_property("imported_object_paths")]
    mesh = next((unreal.load_asset(p) for p in paths if isinstance(unreal.load_asset(p), unreal.StaticMesh)), None)
    if mesh is None:
        raise RuntimeError(f"mesh import failed: {fbx} -> {paths}")
    if mesh.get_path_name().split(".")[0] != f"{folder}/{name}":
        EAL.rename_asset(mesh.get_path_name().split(".")[0], f"{folder}/{name}")
        mesh = unreal.load_asset(f"{folder}/{name}")
    log("mesh_import", path=mesh.get_path_name(), imported=paths)
    return mesh


def stage_import():
    source = C["import"]
    import_textures(os.path.join(ROOT, source["textures"]))
    parts = source["parts"]
    master = build_master(next(iter(parts.values())))
    mis = {slot: build_instance(master, part) for slot, part in parts.items()}
    mesh = import_static(os.path.join(ROOT, source["fbx"]), C["mesh"].rsplit("/", 1)[1])
    slots = mesh.get_editor_property("static_materials")
    assigned = []
    for i, s in enumerate(slots):
        name = str(s.get_editor_property("material_slot_name"))
        key = next((k for k in mis if name.startswith(k)), None)
        if key:
            mesh.set_material(i, mis[key]); assigned.append([name, mis[key].get_name()])
    EAL.save_loaded_asset(mesh)
    box = mesh.get_bounding_box()
    log("mesh", path=mesh.get_path_name(), slots=assigned, bounds_cm=[[round(box.min.x, 1), round(box.min.y, 1), round(box.min.z, 1)],
                                                                    [round(box.max.x, 1), round(box.max.y, 1), round(box.max.z, 1)]])
    if len(assigned) != len(slots):
        raise RuntimeError(f"unassigned material slots: {[str(s.get_editor_property('material_slot_name')) for s in slots]}")


def place_character(eas):
    if C["kind"] == "skeletal":
        a = eas.spawn_actor_from_class(unreal.SkeletalMeshActor, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
        comp = a.skeletal_mesh_component
        comp.set_skeletal_mesh_asset(unreal.load_asset(C["mesh"]))
        if C.get("anim"):
            comp.set_animation_mode(unreal.AnimationMode.ANIMATION_SINGLE_NODE)
            data = unreal.SingleAnimationPlayData()
            data.set_editor_property("anim_to_play", unreal.load_asset(C["anim"]))
            data.set_editor_property("saved_looping", True); data.set_editor_property("saved_playing", True)
            comp.set_editor_property("animation_data", data)
        for it in C.get("attach", []):
            sm = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
            sm.set_actor_label(f"{CHAR}_{it['mesh'].rsplit('/', 1)[1]}")
            sm.static_mesh_component.set_static_mesh(unreal.load_asset(it["mesh"]))
            sm.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
            sm.root_component.attach_to_component(comp, it["socket"], unreal.AttachmentRule.SNAP_TO_TARGET,
                                                  unreal.AttachmentRule.SNAP_TO_TARGET, unreal.AttachmentRule.KEEP_WORLD, False)
    elif C["kind"] == "static":
        a = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
        a.static_mesh_component.set_static_mesh(unreal.load_asset(C["mesh"]))
    else:
        raise RuntimeError(f"unsupported kind {C['kind']}")
    a.set_actor_label(CHAR)


def stage_scene():
    """Preview = a new level from Unreal's Basic template plus the character at the origin; nothing else is added."""
    path = f"{GAME}/Scenes/Preview"
    if EAL.does_asset_exist(path):
        EAL.delete_asset(path)
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    if not les.new_level_from_template(path, CFG["template_level"]):
        raise RuntimeError(f"new_level_from_template {path} <- {CFG['template_level']} failed")
    place_character(eas)
    les.save_current_level()
    log("scene", level=path, template=CFG["template_level"], actors=sorted(a.get_actor_label() for a in eas.get_all_level_actors()))


try:
    if "import" in C:
        stage_import()
    stage_scene()
    REPORT["result"] = "ok"
except Exception:
    import traceback
    REPORT["result"] = "error"; REPORT["error"] = traceback.format_exc()
    unreal.log_error(REPORT["error"])
finally:
    out = os.path.join(ROOT, CFG["staging"])
    os.makedirs(out, exist_ok=True)
    json.dump(REPORT, open(os.path.join(out, f"preview_{CHAR}_report.json"), "w"), indent=1)
