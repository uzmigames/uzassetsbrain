---
name: environment-production
description: Process for making a place of the game - a level of connected rooms, an arena, an open map, a new biome - and the props and scenery pieces that fill it, from the concept to the engine and UzCatalog. Use when the owner asks for a level, dungeon, arena, map, biome, environment, scenery, props or an addition to the props of a biome, or when such a piece, its paint, its light or its layout has to be changed. Not for creatures or characters, and for the photo set of one creature use creature-screenshots.
---

# Levels, open maps and their props

The method, its numbers and the mistakes already paid for are in **`Docs/Environment-Guide.md`**. Read it first; this file is the order of the work.

No runner, recipe or panel: a place has no `production.json`. One look per step, by the session that makes it; the owner chooses the concept and plays or looks at the result.

## 1. Which work is it

| The order | Route | Read also |
|---|---|---|
| Dungeon, interior, arena | blocks that connect | the guide, "A level of blocks" |
| Open map, country, biome to roam | the country first, then stretches | the guide, "Open map" |
| Props, or the pieces of a biome | pieces | `Docs/Props-Guide.md`, `Pipeline/environment/README.md` |
| A place for the photographs of one creature | skill `creature-screenshots` | `Docs/Screenshots-Guide.md` |

## 2. Before anything is generated

1. **Concept by GPT, never by a 3D service;** the owner picks. Say in one line what makes this biome different from the ones that exist.
2. **Numbers of the game** in the plan document, `Environments/<Name>/Docs/`: camera, party, widths, heights.
3. **The list of pieces, sorted three ways:** what a kit or `SmartMaterials/` already has; what a script builds (square, repeating, small and many); what is generated (grown, broken, bent).
   Every generated piece passes `python Pipeline/generation/local3d/scale_check.py NAME=METRES[:far]` here, before its picture: what is too large for one generation is divided into parts at its own joints, one picture each.
4. **The pre-high:** the whole place as a sketch in UzCatalog before the first high. Every piece a stand-in of its true size in flat colours, laid out as it will be, houses with
   their rooms and animals included; afterwards each piece is replaced there by its newest state until the finished one (`Pipeline/panel/level_scene.py --sketched`).
5. **The pictures to the owner in one message.** Nothing is generated before the yes. The generator is **Direct3D-V3 1.1 on your own computer**, then TRELLIS.2, a paid service last: no credits, geometry only.

## 3. Pieces

1. **One picture per piece** by GPT (`Pipeline/environment/props/pictures.py`), `Concept/Props/<Name>.png`: the object alone, whole, on a plain light ground, filling the frame. With several substances also `<Name>-ID.png`, the
   same picture with one flat colour each (`pictures.py --id`).
   A thing that does not look alike from all sides gets the other three as well, `<Name>-left.png`, `-back.png`, `-right.png`; then all four are level, straight views, the front too.
2. Its line in `Project/props_tables.py` (size in metres, quarter turns, substances), then `PROPS_HOME=Environments/<Name> python Pipeline/generation/local3d/make_props.py <Prop> ...`: high, low, UV, substances.
   Look at its pictures from four sides: is the form right, does it stand **level**, does the front look to -Y? A wrong form is generated again (`--again`) from clearer pictures, or by TRELLIS.2 (`--again --trellis`); a wrong size or turn is a number and `--high`.
3. Stand-in paint at once, called a stand-in: the place is laid out and lit with it while the final paint is made.
4. **Before the first bake,** all pieces in one go: the substances from two sides (`areas.py`), the flat colours on the raw high beside its picture (`try_paint.py`). A mistake found here costs seconds.
5. **One group at a time, from its pictures to `Finished`:** the groups are the table `PACKS`; the next one, its generation included, starts when every piece of the one before is finished, looked at in UzCatalog and committed.
6. Bake, paint and delivery in lanes: `finish_all.py`. UzPainter's places are shared by all sessions of the machine; the scripts wait for them by themselves.
7. `Final/` with its LODs and maps for engines without Nanite, `preview.png`, and into UzCatalog **as each piece is finished**.
8. At least 10 pixels a centimetre: `Pipeline/environment/texel.py <Name>`. Tell the owner the number with the piece.
9. New materials go to `SmartMaterials/<Biome>/`.

A new biome copies no script: `PROPS_HOME=Environments/<Name>` and its own `Project/props_tables.py`, begun as a copy of `Pipeline/environment/props/examples/props_tables.py`.

## 4. The place

- **Nothing floats:** `Pipeline/environment/settle.py` sets every placed piece on what carries it, before the catalogue and before the engine. A level with a fault left in its list is not shown.
- **Blocks:** follow the 15 steps of the guide. The three that are most often left for later and must not be: walk it by script, put the hero with the real camera in early, measure the light against the reference.
- **Open map: the base first, and nothing on it before the owner has walked it:**
  1. The whole country from tables: 3 to 5 storeys in every region with cliffs between them, open ground in flat terraces like a rice field, ramps that join them, a closed edge, rock at half distance, ranges outside the map.
     It is built from reusable blocks on a grid, so that it is changed by changing a number, never sculpted.
  2. A check of the whole map on the real meshes: every place reached, nobody gets out, no holes without a way back, layers in the horizon in every direction.
  3. In Unreal with a character to run with and the camera behind it. The owner walks it and says yes.
  4. Only then one stretch at a time at its true place, with props and detail, each shown before the next.
- **Unreal:** one folder `/Game/<Place>/`; one session at a time in the editor (`Docs/MCP.md`); no window opened without being asked; nothing is touched while someone plays.

## 5. Close

- UzCatalog: the biome in `Environments/biomes.json`, its scenes in `Environments/<Name>/catalog.json`; look at it without a window before telling the owner.
- `Environments/<Name>/Docs/`: the plan with its state, then `<Name>-Learnings.md`. What is new for every place goes to the guide or to a lesson in `Docs/Lessons/`.
- Commit per finished unit.
