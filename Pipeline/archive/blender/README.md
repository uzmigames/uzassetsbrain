# Old Blender scripts

Nothing living calls them, and nothing new should. They lie under the path that they had below `Pipeline/`, so those of one folder still find each other. A file that names `Pipeline/...` or a neighbour that did not move has to be put back to run: `git mv Pipeline/archive/blender/<path> Pipeline/<path>`.

| Folder | Files | What does it now |
|---|---|---|
| `assembly/` | 6 | `Pipeline/assembly/` in numpy (`fit_*.py`), `assembled_high.py` |
| `creature/` | 9 | the files of the same name without `_blender` in `Pipeline/creature/` (`check_views.py`, `eyes.py`, `high_fbx.py`) |
| `engine/tests/` | 3 | nothing; the split by region is `Pipeline/engine/export_scene.py` of the studio, the poses are sampled without a scene |
| `generation/` | 12 | `Pipeline/generation/part_high_import.py` and its tests |
| `hair/` | 1 | nothing; hair is cards |
| `painting/` | 15 | UzPainter and the maps of `Pipeline/creature/` |
| `qa/` | 3 | `geometry.distance --signed` of UzToolbox |
| `render/` | 5 | UzCatalog, `Pipeline/creature/check_views.py` |
| `retopology/` | 21 | lows are cut by UzPainter and `Pipeline/creature/` |
| `rig/` | 8 | `Pipeline/rig/marks_render.py`, `render_pose_views.py`; the control rig has no successor |
| `uv/` | 23 | UzPainter (`uz_uv.py`, `prop_uv.py`) |
