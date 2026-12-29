# Old Blender scripts

Nothing living calls them, and nothing new should. They lie under the path that they had below `Pipeline/`, so those of one folder still find each other. A file that names `Pipeline/...` or a neighbour that did not move has to be put back to run: `git mv Pipeline/archive/blender/<path> Pipeline/<path>`.

| Folder | Files | What does it now |
|---|---|---|
| `assembly/` | 6 | `Pipeline/assembly/` in numpy (`fit_*.py`), `assembled_high.py` |
| `creature/` | 9 | the files of the same name without `_blender` in `Pipeline/creature/` (`check_views.py`, `eyes.py`, `high_fbx.py`) |
| `engine/tests/` | 3 | nothing; the split by region is `Pipeline/engine/export_scene.py` of the studio, the poses are sampled without a scene |
| `engine/`, `engine/tests/`, `rig/humanoid_rig_stage.py` (the old engine pictures, clip and mesh exports, the humanoid rig stage) | 8 | `Pipeline/engine/export_scene.py`, `engine_export_stage.py`, `Pipeline/rig/body_rig_stage.py` |
| `generation/` | 18 | `Pipeline/generation/part_high_import.py` and its tests; several parts in one piece (`part_high_composite.py`): every part is a high of its own, and the assembly joins them |
| `hair/` | 1 | nothing; hair is cards |
| `painting/` | 15 | UzPainter and the maps of `Pipeline/creature/` |
| `qa/` | 3 | `geometry.distance --signed` of UzToolbox |
| `render/` | 9 | UzCatalog, `Pipeline/render/render_ref_view_crops.py`, `Pipeline/creature/check_views.py` |
| `retopology/` | 21 | lows are cut by UzPainter and `Pipeline/creature/` |
| `rig/` | 8 | `Pipeline/rig/marks_render.py`, `render_pose_views.py`; the control rig has no successor |
| `engine/`, `uv/`, `rig/` (the low from a MetaHuman) | 10 | a MetaHuman conformed to the high, posed on it, cut into the low of the old humanoid route, with its hands and its two ways of UV | `Pipeline/creature/simplify.py` and `uz_uv.py`: the low is cut from the high itself |
| `qa/`, `painting/bake_normal_pair.py` (the old gate of the high kept in the low) | 9 | judged two scenes: distances, openings, layers, thin parts, crossings, with pictures; the baker of one normal | `Pipeline/qa/gate_prepaint.py` (its measures lie in `preservation_core.py`), fed by `prepaint_mesh.py`; the bake is `Pipeline/creature/bake_stage.py` |
| `uv/` | 23 | UzPainter (`uz_uv.py`, `prop_uv.py`) |
| `engine/export_rom_blender.py`, `export_skm_blender.py`, `export_split_regions_blender.py`, `engine/tests/test_required_export_bones.py` | 4 | `Pipeline/engine/export_scene.py`, `engine_samples.py` |
| `rig/auto_rig_humanoid_blender.py`, `rigid_plates.py`, `rig_stage.py`, `rom_gate.py`, `lbs_weights.py` with what they read, and their tests | 15 | `Pipeline/rig/body_rig_stage.py` |
| `engine/base_probe_blender.py`, `ue_metahuman_base*.py`, their tests and two fixtures | 6 | nothing: the old humanoid route began with them |
| `rig/quadruped_rig_blender.py`, `quadruped_rig_stage.py`, with its test | 3 | `Pipeline/rig/body_rig_stage.py` |
| `uv/normalize_uv_islands.py` (with its test), `uv_construction_panels.py`, `uv_fold_repair_pack.py`, `uv_garment_pattern.py`, `validate_uv_mesh.py` | 6 | `Pipeline/creature/uz_uv.py` (one part per panel) and `uv.audit`, run by `creature/finalize.py` |
| `qa/construction_counts_blender.py` | 1 | `Pipeline/qa/construction_counts.py` |
| `rig/` (`chain_quadruped_`, `hexapod_`, `tailed_biped_`, `winged_biped_rig_blender.py`, `quadruped_rom_blender.py`, `chain_quadruped_anim_`, `tailed_biped_anim_`, `hexapod_anim_review_`, `winged_biped_review_`, `hooked_serpent_looks_blender.py`) | 10 | `Pipeline/rig/body_rig.py`, `body_rom.py`, `body_clips.py`, `clip_frames.py`, `hooked_serpent_looks.py`; the stages run them through `body_rom_stage.py BODY` and `body_anim_stage.py BODY` |
| `mcp/` | 2 | nothing: the bridge to an open Blender is no longer installed |
| `panel/glb_preview_blender.py` | 1 | `Pipeline/panel/glb_preview.py` |
| `environment/props/` | 4 | the files of the same name in `Pipeline/environment/props/` (`prop_fbx.py`, `prop_export.py`, `check_tangents.py`); two paints side by side are photographed by UzCatalog |
| `environment/foliage/` | 1 | `Pipeline/environment/foliage/to_fbx.py` |
| `showcase/` | 2 | the files of the same name in the skill `pbr-painting/showcase/` |
| `painting/garment_blender_io.py` | 1 | `Pipeline/painting/garment_io.py`; the bake is `bake.maps` of UzToolbox or UzPainter |
| `rig/grip_anat.py` | 1 | `Pipeline/rig/grip_angles.py` |
| `smart-materials/make_ball.py` | 1 | `SmartMaterials/_ball/make_ball.py`: another form, its low, UV and bake without Blender |
| `screenshots/realtime.py` | 1 | `Pipeline/screenshots/compose.py` with `set_parts.py`, and the operation `geometry.footing` for a creature on a piece |
