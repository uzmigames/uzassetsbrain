# Engine stage: Unreal 5.9

What every creature ends with in Unreal: [Docs/Production-Spec.md](../../Docs/Production-Spec.md), steps 9 and 10. Everything runs without a window, or in the open editor through its Python; nothing is changed while somebody plays.

One project, `Unreal/Brain.uproject`, and one folder per creature, so that each can be moved to its own package alone: `/Game/<Name>/{Animations,Audios,Blueprints,Materials,Meshes,Rigs,Scenes,StaticMeshes,Textures}`. Nothing of a creature lies
outside its folder. The content is not in git.

## Scripts

| Step | Script | What it does |
|---|---|---|
| Export | `engine_export_stage.py` | the rigged, painted creature as one skinned mesh with its levels of detail (`lod_collapse.py`), its maps and materials |
| Mesh of an animation stage | `export_scene.py` (no Blender), `export_skm_blender.py` for the older stages | FBX in centimetres with an identity `root` ([card](../../Docs/Lessons/export-skeletal-fbx-root-scale.md)) |
| Import | `ue_creature_import.py` | mesh, skeleton, maps, materials and clips into the folders above, one call per step |
| Ragdoll | `ragdoll_bodies.py`, then `ue_ragdoll.py` | one capsule per main bone fitted to the mesh, limited joints, no overlap between bodies that are not joined |
| Control Rig | `ue_creature_control_rig.py` | the Modular Control Rig from Epic's own modules |
| Animation Blueprint | `animbp_graph.py`, `ue_animbp.py` | state machine, blend spaces and montages from the clips that exist |
| Does it choose right? | `ue_animbp_live.py`, `ue_gait_live.py`, `ue_creature_live.py` | the game runs without a window: the clips that are chosen, starts, stops and gait changes, the ragdoll. A graph that compiles proves nothing about its choices |
| Sounds | `ue_audio.py` | the sounds of the creature on its animations, at their moments |
| Colours | `ue_variants.py` | colour variants as material instances driven by a mask |
| Preview level | `ue_preview_run.py`, `preview_scenes.json` | `/Game/<Name>/Scenes/Preview` from Unreal's Basic template with the creature at the origin; no light is built by script |
| Check | `engine_check.py` | exports the rest mesh and the range of motion, imports them into a private Unreal process and compares the bones |
| Delivery | `final_delivery_stage.py` | `<creature>/Final/`: FBX of low and high, maps, Blender and paint project, and the set of UzEngine when `UZ_ENGINE` names its folder |

**Humanoid on a MetaHuman base** (one route of two; the other is a body of your own, [Docs/Player-Character-Guide.md](../../Docs/Player-Character-Guide.md)): `ue_metahuman_base.py`, `ue_metahuman_conform.py`, `ue_mh_template_conform.py`,
and the records `mh_conform_low.py`, `mh_hand_native_blender.py` in `Pipeline/archive/blender/engine/`. Written and tried with Unreal 5.8.

## Measured facts

- Blender (x, y, z) in metres is Unreal (x, -y, z) x 100 cm: pelvis, head, hands and foot came out at 0.0 cm of error.
- Importing a skinned mesh through Interchange makes one empty material per slot beside it, and the slots may stay on them: assign the material instances last and read them back.
- An import over an existing skeleton keeps the old rest pose of that skeleton: delete the folder of the mesh first.
- Names of a `SkeletalMeshSocket` are read-only for Python: add it, `set_socket_parent(mesh, bone)`, then `SkeletalMeshEditorSubsystem.rename_socket`.
- Maps: Normal is made for OpenGL, so the green channel is flipped at the import; ORM is linear.
- `-game -MoviePipelineConfig` rendered every frame and wrote no file in 5.8: pictures go through the executor of the editor.
- An item in the hand reads right only with a pose layer for the grip: in the rest pose and in a borrowed idle the hand hangs open.

## Tests

`python -m unittest discover -s Pipeline/engine/tests`. They need no Unreal; some start Blender (`UZ_BLENDER`), and those of the levels of detail need `PYTHONPATH=Tools/uv-relax-lib` when the system's numpy is newer than numba allows.
