# Pipeline tools

The scripts of the pipeline, one folder per stage. How a piece moves through them: [Docs/Pipeline-Guide.md](../Docs/Pipeline-Guide.md) and [Docs/Production-Spec.md](../Docs/Production-Spec.md). Find a tool or a lesson by words:
`python Pipeline/catalog/catalog.py search TERMS`.

| Folder | Stage |
|---|---|
| [production/](production/) | the runner that takes a creature through its stages (`run.py`), its recipes, the guard hook, the register of defects, the cleaning of scratch |
| [generation/](generation/) | pictures by GPT, highs and props by the local generators ([local3d/](generation/local3d/README.md)), Meshy as the last way out, the panel of models |
| [assembly/](assembly/) | rigid fit of equipment on a body, places from reference views, pivots |
| [creature/](creature/README.md) | a closed creature from the accepted high to the painted low: labels, eyes, low, UV, bake and paint, from the data of the creature |
| [retopology/](retopology/), [uv/](uv/), [painting/](painting/) | tools of low, UV and paint for pieces that need more than the route of `creature/` |
| [hair/](hair/) | fur and hair as strands |
| [rig/](rig/README.md) | skeleton, weights, range of motion, control rig, poses and the clips of eight body plans |
| [engine/](engine/README.md) | export, import into Unreal, ragdoll, Control Rig, Animation Blueprint, sounds, `Final/` |
| [environment/](environment/README.md) | props and levels |
| [screenshots/](screenshots/) | the photo sets of a finished creature |
| [audio/](audio/) | sounds by ElevenLabs, levelled and delivered |
| [render/](render/Render-Comparison.md) | the common light, boards, the lock of the graphics card |
| [qa/](qa/) | gates and the check that nothing was lost from high to low |
| [panel/](panel/README.md) | what UzCatalog shows |
| [collab/](collab/) | the locks between sessions that share one computer; a single session never has to think of them |
| [knowledge/](knowledge/) | all lessons as one file, searched by words and by sense: `knowledge.py search "QUESTION"` |
| [catalog/](catalog/), [mcp/](mcp/Environment.md), [maintenance/](maintenance/) | search of tools and lessons, bridges, check of links |

**Rules.** A reusable script has no version in its name and takes piece and files as arguments; a script for one occasion stays in `_tmp/` or in the creature's folder. Comments, docstrings and messages are in English. A script that switches the
graphics card on waits for its turn (`render/gpu_turn.py`).

**Tests.** `python -m unittest discover -s Pipeline/<folder>/tests`. Those of `rig/` and `engine/` need the build of `Toolbox/`; those that start Blender find it by `UZ_BLENDER`.
