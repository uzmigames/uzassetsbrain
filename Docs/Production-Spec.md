# Production spec: how a creature is made

The route of every new model. The house rules (`AGENTS.override.md`) hold the reasons and the limits; this file holds the order. Levels and props: [Environment-Guide.md](Environment-Guide.md), [Props-Guide.md](Props-Guide.md).

## 1. Pick the route before anything else

| Route | When | Construction |
|---|---|---|
| **C, closed creature** | monsters and NPCs that are never split in the game (the default) | generated in the parts of the complexity analysis, the head always apart, joined on the high (step 1b); one mesh through the whole chain |
| **P, player equipment** | equipment that players put on | one common body for every race and sex, equipment made once on it, one final mesh: [Player-Character-Guide.md](Player-Character-Guide.md). A design that still waits for its first experiment |

At the start of a new character ask the owner: is the equipment split, or is it one model? Always separate, whatever the answer: hand items (weapons, shields, staffs, books), saddles and tack, and hair made as cards or groom,
which is never in the high.

## 2. Route C, step by step (target 3 to 6 hours)

The runner registers each stage: `python Pipeline/production/run.py init "Creatures/<Family>/<Name>" --piece 00-Body:body:<objects> --ref canonical=<picture>`, then `next`, `submit`, `review`, `accept`; `run.py --help` explains
them. One recipe, `Pipeline/production/recipes/creature.json`, serves every build and is taken when none is named; it names no script of Blender. What one creature needs of its own goes into a copy, `recipes/creature.<creature>.json`, named with `--recipe`.

0. **Real references** (30 min). Photographs of the real animal, body, garment or thing, side, front and back, several individuals; for a creature that does not exist, part by part (a bat for the wing, a goat for the leg). The ratios that carry the form are measured as a
   range, go into the prompt, and the approved views and the high are measured against them. Outside the range is corrected or said to be on purpose. For study only: note source and licence, no photograph becomes a texture.
1. **References** (45 min). Skill `reference-package`. The concept in the project standard (light-grey ground, soft light; a mount also saddled and ridden by the project's mannequin, both pictures approved side by side), then the rest pose from front, back, left and right, every picture by GPT; for a humanoid it is the rest pose of the engine's own mannequin, traced from a pose render ([section 6](Concept-Prompt-Base.md)). For an animal or a figure of real build the views are measured against photographs first: skill `body-anatomy`. The owner approves them. The
   four approved views go once more through GPT as unpainted clay with the same outline, only the colour taken away, nothing added or deepened: these are what the generator reads.
   **Pre-high** (15 min at most, beside the approval): the volumes of the creature at true size in simple shapes with flat colours, `Docs/sketch/sketch.glb`, shown in UzCatalog until the high replaces it. No review; the high never
   waits for it and is never made from it.
1b. **Complexity analysis and plan of the parts** (30 min, then the pictures of the parts), always, before any generation. Per region: its pixels in the view of the whole, its detail, its pixels in a frame of its own, the decision, the cut, the minutes.
   - The head is always apart; then what is ornate, thin or small: wings, outfit, collar, boots, hands, tail. A part that gains nothing stays with its neighbour. Every visible place belongs to a part.
   - **Does any clip open the mouth (bite, roar, speech)? Then the head's views show it open,** the jaw turned down about 30 degrees, and its inside (palate, gums, teeth, tongue) is a part of its own with its own concept, views and generation. The model rests with
     its mouth open to the end; the jaw bone closes it in the clips. Never cut open a sealed mouth on the low. [Card](Lessons/references-a-mouth-that-opens-is-generated-open.md).
   - Cuts where the seam is hidden (collar, belt, cuff, boot top), along the construction, with an overlap.
   - Four views for each part by GPT from the approved ones, filling the frame, without a new design; then clay. Check them against the whole and each other: same stance, one height for every edge in all four, nails only on the back of the hand.
   - The owner sees one sheet before the first generation: the whole with a coloured frame per part, below one row per part, four sides in colour and four in clay, with gain and minutes.
2. **High** (about 22 min of the graphics card per part). The hardest part first and alone, then the others, by Direct3D-V3 1.1 from the four clay views; TRELLIS.2 when that is not enough; a paid service only after both. The high never saves triangles; arms and hands
   in the rest pose of the engine's own mannequin, every finger free. A small fault is cut off by script. [Commands](../Pipeline/generation/local3d/README.md).
   **Fitting beside it, on the processor:** each part is looked at in clay beside its own picture, also from above, from below and in slices, and laid on its neighbours in the minute it is cleaned: move, rotation, one uniform scale, cutting what is hidden. A mismatch is
   told in centimetres before the next part is generated.
   **Legs, always:** `python Pipeline/generation/local3d/view_check.py RAW.glb FRONT.png BACK.png LEFT.png` measures each pair of legs and the feet; a body that fails does not go on. Human legs and hands: bare clay beside photographs ([Near-Human-Guide](Near-Human-Guide.md), section 4).
   **Joined** into one closed mesh when all parts are fitted; every seam looked at up close, the outline laid over the approved views (over 2 % off is corrected). Nothing after the high starts before the high is good: no paint saves a soft one.
   **Eyes, always:** before regions and low, look at both eyes up close and set one separate sphere in each socket (`Pipeline/creature/eyes.py`).
   **Gate G1:** one reviewer at full view against the references, the automatic counts, the eyes up close.

**Steps 3 to 7 run from [Pipeline/creature/](../Pipeline/creature/README.md),** the same scripts for every creature. The creature's folder holds only its data.

3. **Region ID on the high** (20 min). Region labels by creases and construction, one material per region; the producer looks at the lit ID. The construction owns the labels: a contract of features from the reference, barriers at
   the creases kept through every change, thin features from explicit lists of faces; a colour picture only proposes a region's material.
4. **Low** (20 min). Voxel retopology or `geometry.simplify` of UzToolbox. The counts are kept on the low. Budgets: `AGENTS.override.md` section 3.
   **A close look before the UV:** edges along every border of two materials, hands open and closed, lids, whether the head will speak. After it the points are frozen: rig, clips and paint stand on them.
5. **UV** (20 min). Skill `professional-uv`. Split by object, never by face; within an object, seams on the borders of the regions, then per material: construction panels, repair of folds, normalising, packing, validation. All on
   the one sheet of the texture set. The producer looks at the picture of the layout.
   **LODs, a step of its own, as soon as the low and its UV pass** (20 min; beside the bake, it holds nothing up). Every piece with a low gets its levels here and not at the delivery: the base, hair and fur, saddle, armour, skins,
   garments, items in the hand. LOD1 to LOD3 are made from the frozen low: same UV, same materials, bones and weights when the rig is there. No maker wins on every level: name one per level
   ([lesson](Lessons/low-one-lod-maker-per-level.md)). Every level keeps every counted part and shows all that LOD0 shows, and is looked at beside LOD0 at the size at which it takes over, and in motion once there are clips.
   A changed low or a new round of hair makes its levels again. The catalogue shows the step between Low and Bake.
6. **Bake** (15 min). Fixed cage, no misses. **Beside it the map of the dye areas** (up to four a material, from the regions of the bake: cloth, leather, metal, trim; coat, skin, horn), so that every piece can change its colours. After the paint it is made again without blood, rust and dirt and packed into the alpha of the ORM: two bits name the area, six its strength; never averaged, never in the normal map.
7. **Paint** (it ends in the round in which it stands beside the approved pieces; no round after that). Skill `pbr-painting`; near-human skin by the [Near-Human-Guide](Near-Human-Guide.md), light first. UzPainter by command line, one material per region, masks from the baked ID, starting from `SmartMaterials/`; reference and concept give colour values only. Check the unlit
   BaseColor and the lit PBR at game framing. The baked ID must equal the labels of the high; tints never flatten roughness or variation.
   **Steps 7, 8 and the clips of step 9 run at the same time:** the rig starts when the low and its UV pass, the clips start when the rig is ready, both while the paint is being made.
   **Hair, fur or feathers** (skill `hair-and-fur`) are a step beside these, by an agent of its own from the minute the low passes: cards or groom per region, pictures with and without it, cheaper levels, tried on the clips. Decided with the references and
   written in the creature's `Docs/hair.json`.
8. **Rig** (20 min). Skill `rig-and-clips`. By archetype (humanoid on the Unreal skeleton; quadruped, serpent, winged, tailed, six-legged by their own scripts in [Pipeline/rig/](../Pipeline/rig/README.md)). Tails and wings straight in the rest pose.
   Poses of the range of motion are rendered and looked at.
9. **Clips, and the engine when it is ordered** (clips beside the paint; engine 20 min). Skill `rig-and-clips`. A model is finished without a commercial engine: the import, the Control Rig, the Blueprint and gate G2 are done only when the owner orders them for that model, and then as written here. Without the order the clips are looked at in UzCatalog.
   - **A small build into the engine early:** the body, one worn piece, idle and walk, as soon as those two are accepted. Faults of scale, bones, hair and materials show there and cost little; after the whole set they cost every clip.
   - **The set, all in place, with speeds and turn rates declared:** idle, walk, walk_backward, walk_turn_left/right, run, run_turn_left/right, turn_left/right, jump_start/loop/land, swim_idle, swim_forward, swim_turn_left/right,
     sleep_enter/loop/exit, attacks, flinches, hit_reaction, knockdowns, death.
   - **The walk first and alone,** from a body of the same kind (a slender humanoid from captured human motion, a heavy biped from a heavy biped), looked at in consecutive frames beside that start and accepted. Then idle and run; then the groups (attacks, breaks, passages,
     reactions) in parallel, by one brief and one shared library. A changed idle, walk or run means that the passages are made again.
   - **A clip is accepted** from pictures that half a figure fills, front, back and both sides, with every pair of parts measured, the turn of every bone compared from frame to frame, and the grip measured for each item.
   - **Variety where the player looks at the same thing again and again:** at least four idle breaks (stretch, look, sniff, roar) and five attacks or more. Locomotion has one standard clip each.
   - **One death, well made:** animated from the blow to the body at rest, no ragdoll. A big, heavy creature (from about 3.5 m) collapses in the centre: the legs go out from under it and the mass comes straight down where it stood,
     never over to a side.
   - **How long, how far, in which order:** the bands of [Animation-Guide.md](Animation-Guide.md), asked before a clip is written and measured after it (`Pipeline/rig/clip_bands.py`).
   - **How clips move:** a paw on the ground never slides, it waits for its own step. A knockdown is authored up to the blow, then simulated and baked (`limp_body.py`). Limp chains are ropes on the skin and the ground (`limp_rope.py`).
   - **How clips connect:** starts, stops and changes of gait are clips of their own (walk_start, run_start, walk_stop, run_stop, walk_to_run, run_to_walk; those that leave a loop in four versions, one per quarter of the stride), with
     the pose and the speed of the loop at each join. The Animation Blueprint cuts where two clips join and uses Dead Blending everywhere else. Refused: more than 1.0 m/s of speed difference at a join, a jolt away from a contact,
     more than 2 still frames, a paw that slips over 0.3 cm a frame or drags over 2.5 % of the height. Measured with `motion_continuity.py`, looked at in consecutive frames from the side and the quarter, never in stills. A cutscene
     is one performance written for its shots, never game clips glued together.
   - **The package in Unreal, by one command:** `Pipeline/engine/ue_creature_live.py` imports, makes sockets, the physics asset, the Control Rig and the Animation Blueprint, and tries them live; `ue_gait_live.py` measures the changes
     of gait.
   - **Weapons, saddle, hair and cloth go up with the creature,** each on its socket with its levels, maps and material. What is worn on the skeleton is trimmed to the bones it uses first (`skin.trim`). Read the list from `Final/` before and after the upload. Unreal always holds the newest `Final/`, under the same asset names.
   - **Gate G2 (only with the order):** the automatic checks and the producer's look at the frames from the engine at game framing.
10. **`Final/`.** FBX low and high, hair, PBR textures, sounds, the paint project, the Blender assembly of a model with several parts, the UzEngine set when it is wanted: `engine_export_stage.py` into the creature's `Temp/`, then
    `final_delivery_stage.py --deliver <that>/deliver --creature <creature> --final`. It is made as soon as low, paint, rig and clips are ready and does not wait for the engine. Then `python Pipeline/panel/portal.py --build` and a look:
    UzCatalog must show `finished`; look at every level of detail there, the item in the hand first. `preview.png`, the render of the painted model, goes to the root of its folder.
11. **Close the project.** `Docs/<Name>-Learnings.md`; what has value in `Temp/` moves to `Docs/`; `Temp/` is deleted; a lesson for other models becomes a card in [Lessons/](Lessons/README.md).

## 3. Gates and reviews

- **Two reviews, one reviewer and one round each:** G1 (the high) and the painted model. Everything else is numeric and automatic, with a look by the producer (layout, baked low, lit ID, range of motion).
- **Only two reasons fail:** it breaks the next stage, or at game distance it is not the creature of the concept. The rest is one line in the occurrence register. A failure orders one repair (three points at most, 30 minutes) and
  the repaired version goes on. The runner does this by itself (`lean_review.py`).
- **The regions and the low start while the high is being reviewed,** in the minute the bare high stands, each with an agent of its own; so do the first mass of the hair and the joints of the skeleton. All four need only the high. Put one behind the other in one agent, they cost half an hour of standing still (seen 2026-12-29).
- **Table of faults** before the owner looks and before `Final/`: the dressed figure up close in some 45 fixed places, with paint and in clay, once more without hair and wings. Place, fault, cause, cure, state. What is seen at game framing is cured, the rest stays with its reason.
- **A gate that fails twice changes the technique,** it does not restart the creature.

## 4. Roles

- **Producer:** the session that has the creature, from the start to the delivery. It runs workers for independent tasks and never lets the process stop.
- **Second look:** another strong model that did not produce the piece, on the two reviews and on a change of technique. The pipeline was run with Claude Opus and Claude Fable in turn.
- **Workers:** one task each, inside their attempt folder. The five specialists of `.claude/agents/` are written for this.
- The process stops only for the delivery, the owner's word, or a tool or credit that no agent can supply, named at once.

## 5. Scaling

Several creatures at a time only after the first one has gone the whole way to the engine on this computer. The creature never waits for a tool: a step that is needed a second time becomes an operation of the toolbox, with a test, built beside it.
