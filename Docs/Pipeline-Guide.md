# Pipeline guide: from the source to the delivery

How a piece moves, which tool each step uses, what must be true before the next step, and what one piece hands on to the next. The order and the times of a creature are in [Production-Spec.md](Production-Spec.md); the reasons and limits in `AGENTS.override.md`; the depth of each stage in its skill.

| Where | What it is |
|---|---|
| [Pipeline/README.md](../Pipeline/README.md) | the scripts, one folder per stage. Find one: `python Pipeline/catalog/catalog.py search WORDS` |
| [Lessons/](Lessons/README.md) | one card per lesson: symptom, cause, cure, check |
| [Gates/](Gates/) | the checks of each stage, taken from the cards, cheap ones first |
| [Archetypes/](Archetypes/) | what is special in a quadruped, a serpent, a winged biped, a belt, a tunic |

## 1. Four kinds of piece

| Piece | Source | Way |
|---|---|---|
| Closed creature (its equipment never comes off) | its parts, the head always apart, each from four clay views | sections 2 to 6, [Pipeline/creature/README.md](../Pipeline/creature/README.md) |
| Character with separate equipment, hand items | one generation per part | section 3 first, then each part like a creature |
| Prop, scenery | its own pictures, Direct3D-V3 1.1 | [Props-Guide.md](Props-Guide.md) |
| Level, open map | reuse, script, few generations | [Environment-Guide.md](Environment-Guide.md) |

## 2. The chain and what each step must prove

**Real measures -> approved views -> plan of the parts -> parts generated and fitted -> one closed high with its eyes -> regions -> faithful low -> shape checked against the high -> valid UV -> bake -> low with normal map beside the high -> masks -> paint -> maps checked -> render -> lesson written down.** The UV may be prepared beside the low, but it is checked again after any change of shape.

| Step | True before the next one starts | Tools | Skill |
|---|---|---|---|
| Pictures | the owner has approved them; four true views of one pose, measured against real references; hands open; no hair that will be cards; the same four as unpainted clay | `Pipeline/generation/generators_3d.py gpt-image`, `Pipeline/generation/reference_views_board.py` | [reference-package](../.claude/skills/reference-package/SKILL.md) |
| Plan of the parts | every region counted in pixels, the head apart, cuts under hidden seams; four views of each part, checked against the whole; the owner has seen the sheet | step 1b of [Production-Spec.md](Production-Spec.md) | reference-package, section 5 |
| High | each part in clay beside its own picture and fitted to its neighbours while the next one is generated; joined into one closed mesh, every seam looked at, the outline within 2 % of the views; counts of fingers, toes, horns, straps; legs and hands of a near-human judged bare; both eyes set as spheres | `Pipeline/generation/local3d/local3d.py`, `clean.py`; `Pipeline/creature/eyes.py` | [README of the generator](../Pipeline/generation/local3d/README.md) |
| Assembly (separate parts only) | rigid moves only; covered body cut; overlap audit; the whole high accepted once | `Pipeline/assembly/`, `geometry.crossings` of UzToolbox | [character-assembly](../.claude/skills/character-assembly/SKILL.md) |
| Region ID on the high | one material per region, borders on creases, looked at in light | `Pipeline/creature/regions.sh`, `thickness.py` | [pbr-painting](../.claude/skills/pbr-painting/SKILL.md) |
| Low | silhouette, layers and openings of the high; counts kept; triangle budget | `Pipeline/creature/simplify.py`, `slivers.py`, `check_low.py`; `Pipeline/retopology/` | section 4 |
| UV | no overlap, no flip, one density, islands that follow the construction, picture of the layout | `Pipeline/creature/uz_uv.py`; `Pipeline/uv/` | [professional-uv](../.claude/skills/professional-uv/SKILL.md) |
| Bake | no misses of the cage; no seams; the ID of the bake is the ID of the high | `Pipeline/creature/bake_stage.py` | pbr-painting |
| **Low + normal beside the high** | same neutral material, same light, front, back, sides, three quarters, close and at game distance: the same or nearly the same | UzCatalog, or `geometry.picture` of UzToolbox | pbr-painting |
| Paint | gates R1 to R6; unlit colour and lit material at game framing | `Pipeline/creature/uz_paint.py`, `paint_look.py`, `paint_record.py` | pbr-painting |
| Rig and clips | beside the paint, on the same low; the hair beside both | `Pipeline/rig/` | [README of the rig](../Pipeline/rig/README.md) |
| Engine and `Final/` | scale, root, materials, clips, physics asset tried in the engine | `Pipeline/engine/` | [README of the engine](../Pipeline/engine/README.md) |

- **A valid UV does not make up for a lost layer, and a normal map does not give back a silhouette.** When the low with its normal map differs clearly from the high, the cause is cured before any paint.
- **A change of shape, UV or triangulation makes every later result old:** bake, masks, paint, measures.
- **Any material may still be wrong after all checks.** Numbers say that nothing is broken; the eye says that it is good.

### Time

| Step | Expected | At most | Tries |
|---|---|---|---|
| Pictures and plan of the parts | 45 min to 1.5 h, and 30 min for the plan | 3 h | one generation and one correction per view |
| High | about 22 min of the graphics card per part, the fitting beside it | by the number of parts | 2 per part |
| Assembly of separate equipment and its check | 1 h | 2 h | one placement and one correction per part |
| Low and UV | 0.5 h | 1.5 h | 2 |
| Bake | 0.5 h | 1.5 h | 2 |
| Paint | until it stands beside the approved pieces | no limit | no limit |
| Rig | 1 h | 3 h | 2 |
| Export, engine | 0.5 h | 1 h | 2 |

At the upper limit stop, say what is measured and what another way would cost. A first creature on a new computer takes longer.

## 3. Character from separate parts

1. Pictures of the whole character, then of each part ([reference-package](../.claude/skills/reference-package/SKILL.md) section 6).
2. One high per part. Each comes at a scale of its own.
3. Assembly: one part at a time, rigid, in the rest pose of the rig; then the overlap audit and one acceptance of the whole.
4. From there each part is its own piece: low, UV, bake, paint; pieces of one texture set share one sheet.
5. Back into the assembly one at a time, always from the version of the high that was accepted there.
6. Monster: joined into one skinned mesh. Player equipment stays apart ([Player-Character-Guide.md](Player-Character-Guide.md)).

**The depth picture.** A front view gives x and z; the depth was guessed per part and came out wrong (hands outside the sleeves, a hood behind the face). For a character of many layers let GPT make one depth picture of the approved front: same framing, white is near, black is far, the order of the layers written in the text (brim before
face, collar over drape, hands and book nearest). Check that every border between layers can be read, put it beside the front picture in the scene of the assembly, and compare per part what lies in front of what. It catches a wrong order early; it is no measure. An estimator of depth from one picture was tried first: good order on
crops, no metres, and it takes dark cloth behind pale skin for far away.

### A high sculpted in parts

A high can also come from a sculpting tool instead of a generator: closed parts with names, standing where they belong, several tens of millions of triangles. It needs no clay views and no plan of parts for a generator; the approved concept, the regions, the low, the UV, the bake and the paint stay as they are.

- **The whole before the detail.** The body stands in coarse cells until its outline lies over the concept from every side; then it is frozen in one written line, and only then detail begins. Detail on a wrong outline is lost work.
- **Coarse within minutes, parts changed one by one.** The owner sees the coarse whole at once and judges early; each better part takes the place of the old one in the same view. The view is proved with that first whole: [live-entry-stands-still-when-agents-must-remember](Lessons/live-entry-stands-still-when-agents-must-remember.md).
- **The concept first, then its views.** After the yes: straight views, near views, and for a hard part (foot, hand, saddle) the part alone from several sides, each drawn with the accepted picture as its reference. Where a view differs from it, the accepted picture wins.
- **The form between the outlines is judged by itself,** in side light: [high-an-outline-that-fits-says-nothing-of-the-form-between](Lessons/high-an-outline-that-fits-says-nothing-of-the-form-between.md). Feathers, fur and leather on them: [feathers](Lessons/high-feathers-in-layers-are-solved-together-and-counted-at-full-fineness.md), [fur](Lessons/high-fur-as-closed-locks-sinks-its-edges-into-the-skin.md), [strap](Lessons/fit-a-strap-on-feathers-presses-them-in-its-own-coordinates.md).
- **Several makers share one file of places:** [assembly-parts-of-several-makers-share-one-file-of-places](Lessons/assembly-parts-of-several-makers-share-one-file-of-places.md).
- **Parts that touch are made together,** by one script that writes both and measures the fit. A root goes about a centimetre into its ground and runs into it; a fin that stands on the trunk like a cone is sent back.
- **A mouth that opens is measured open** before the head is frozen: turned about its joint in small steps, with the angle at which the teeth come free.
- **Pairs are made once and mirrored.** The low is then made as one half and mirrored too, and both halves may share their place in the UV.
- **The hand-over names what the next stages need:** the parts as nodes, axes and unit, root and tip of every limb, the axis of the jaw, the centres of the eyes, what moves with what, what was left to the paint (marks under half a millimetre, light), and after each new version the list of parts that changed.
- **A part name is not a material:** [regions-a-part-name-is-not-a-material](Lessons/regions-a-part-name-is-not-a-material.md).
- **It is looked at uncut.** A thinned preview tears thin plates: [export-fast-preview-by-cells-melts-two-skins](Lessons/export-fast-preview-by-cells-melts-two-skins.md).
- **Thin things are lost first in the low:** thorns, claws, the edge of a fin, a feather. They get their weight, or a bent plate with alpha, before the first reduction.

## 4. Choosing the low

| Way | When | What was seen |
|---|---|---|
| `Pipeline/creature/simplify.py` (weights per part) or `geometry.simplify` of UzToolbox | closed creatures, static pieces | the default; keeps the outline when thin parts get a weight; look for needle triangles |
| Voxel remesh, smoothing, decimation, shrinkwrap onto its own high (`geometry.remesh`, `geometry.simplify`, `geometry.lay_on` of UzToolbox) | noisy organic highs, books, bodies, rigid pieces with relief | voxel 1.2 to 1.5 mm on a human-sized piece; a direct decimation carried small folds along and folded the whole UV |
| Built from parameters (`belt_low_parametric.py`, `strap_band_builder.py`, `pauldron_shell.py`, `pauldron_parametric.py`, `retopo_radial_grid.py`) | belts, straps, buckles, plates, hats | clean strips and round holes; a radial grid loses layers that lie over each other |
| By hand, or assisted | cloth that needs loops for its folds | a garment needs its inner layer, lapel and thickness; a shell of one layer lost lacing and ruffle |
| QuadriFlow (`retopo_quadriflow.py`) | to be tried on thick, closed, clean meshes | refused on thin cloth: it jumps between the inner and the outer face |

Budgets: `AGENTS.override.md` section 3. A low without its bake looks smooth; that is not a proof that detail was lost.

## 5. What carries over from one piece to the next

- **Use the proven recipe and change only material, scale and construction.** A pilot or an idea in test is no general rule.
- **One light and one colour setting at every stage** ([Render-Comparison](../Pipeline/render/Render-Comparison.md)). Compare a new piece beside an accepted one in that light, without changing the accepted one and without making different materials equally bright.
- **One density for all islands before any paint,** trials included. More resolution or a mask does not cure a bad UV.
- **Look at the borders of materials on all faces,** also where cloth lies under metal: relief leaks there. Switch colour, height and normal off one by one to see where a fault comes from.
- **Colour and relief are separate.** Check what is really in the exported channels. The final normal already holds the height: do not add it again in the render.
- **Dirt is local, hollows stay readable, edges are worn where they are touched.** An even veil of dirt over everything is the usual fault.
- **Look at cloth close, in slanting light and without colour,** and at the whole piece from the distance of the game.
- **Judge colour in neutral light with fixed settings.** The RGB of a photograph is not the albedo.
- **Write the recipe by names:** material, layer, mask, value, projection, blend, opacity. Numbers of an open session cannot be used again.
- **Three things are not the same:** the technical check, "good enough to go on", and the owner's approval. Say which one you have.

### What a very good piece had

The first garment an owner called the standard for all later ones had, in this order: the full construction of the high in the low (lapel, lacing, inner layer, ruffle); one density on every island; masks computed in 3D, not in UV; relief taken from the high, not painted; three scales of detail (panel, trim, weave); hems made regular where
the generator had torn them, by a smooth guide line and not tooth by tooth; earth only where it gathers; and a comparison before and after each change under one camera and one light.

## 6. Keep

For each piece, in the creature's folder:

- the original of the generator, untouched, with its pictures and settings;
- the last accepted version of each source (`.blend`, `.uzp`, data files) and the one before it; everything older goes;
- the report of the stage: numbers that were computed, pictures that show them, what is known and left as it is;
- the occurrence register: `python Pipeline/production/occurrences.py current CREATURE --piece P` before you show or build on a piece.

The runner registers a new model's stages (`python Pipeline/production/run.py status <creature>`). An export, a conversion or a look at something finished needs none of it.

## 7. Notes on tools

**A paid service (Meshy), only after both local generators.** Newest model, highest geometry resolution, no remesh, no polygon limit, no texture, no automatic pose or rig; the credits are told to the owner first.
- `Pipeline/generation/meshy_run.py` does one job from picture to clay board; `meshy_session.py` is the session under it. The key comes from `MESHY_API_KEY` or `.env`, never from a command line.
- One picture allows the highest geometry resolution; several pictures a lower one. Read the service's own page before you rely on a limit or a price.
- When the answer to a submission is unknown, look into the history of the service before sending again; the same job is never submitted twice.
- `inspect_glb.py` checks the structure of the file: triangles, materials, buffers. It does not judge the anatomy.

**A high is not ready for a game** by being generated: scale, orientation, pivot, inner surfaces, low, UV, material, rig and the movement of the cloth are all still to come. A picture in A-pose is no rig, and a shiny picture has no PBR maps.

**Blender** is leaving: no new script starts it. Only the final 4K picture of a set (`Pipeline/screenshots/photograph.py`) still does, without a window, by `$UZ_BLENDER`. Everything on the graphics card runs one at a time (`Pipeline/render/gpu_turn.py`). Never drive the mouse or the keyboard. Which servers there are: [MCP.md](MCP.md).
