# Creatures

Your creatures and characters: `Creatures/<Family>/<Name>/`, for instance `Creatures/Beasts/Marsh Wolf/`. Git keeps the text of this folder; models, textures and pictures stay on your disk, so keep a copy of them.

| In a creature's folder | Holds |
|---|---|
| `Concept/` | the approved pictures and their prompts |
| `Project/` | the runner's stages and registered files; written only by `Pipeline/production/run.py` |
| `Docs/` | the guide, `hair.json`, `occurrences.jsonl`, `analysis/`, at the end `<Name>-Learnings.md` |
| `Audios/` | `plan.json` and the sounds |
| `Screenshots/` | the set for store pictures, `scene.json` |
| `Temp/` | scratch, deleted when the model is finished |
| `Final/` | the delivery |
| `preview.png` | one render of the finished model |

How one is made: [Docs/Production-Spec.md](../Docs/Production-Spec.md).
