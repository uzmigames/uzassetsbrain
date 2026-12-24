# Production spec: how a creature is made

The route of every new model. The house rules (`AGENTS.override.md`) hold the reasons and the limits; this file holds the order. Levels and props: [Environment-Guide.md](Environment-Guide.md), [Props-Guide.md](Props-Guide.md).

## 1. Pick the route before anything else

| Route | When | Construction |
|---|---|---|
| **C, closed creature** | monsters and NPCs that are never split in the game (the default) | ONE whole-character generation; one mesh through the whole chain |
| **P, player equipment** | equipment that players put on | one common body for every race and sex, equipment made once on it, one final mesh: [Player-Character-Guide.md](Player-Character-Guide.md). A design that still waits for its first experiment |

At the start of a new character ask the owner: is the equipment split, or is it one model? Always separate, whatever the answer: hand items (weapons, shields, staffs, books), saddles and tack, and hair made as cards or groom,
which is never in the high.

## 2. Route C, step by step (target 3 to 6 hours)

The runner registers each stage: `python Pipeline/production/run.py init "Creatures/<Family>/<Name>" --recipe <archetype> --piece 00-Body:body:<objects> --ref canonical=<picture>`, then `next`, `submit`, `review`, `accept`; `run.py --help` explains
them. Take the recipe of the archetype as it is.

1. **References** (45 min). Skill `reference-package`. The concept in the project standard (light-grey ground, soft light), then the rest pose from front, back, left and right, every picture by GPT. The owner approves them. The
   four approved views go once more through GPT as unpainted clay with the same outline: these are what the generator reads.
   **Pre-high** (15 min at most, beside the approval): the volumes of the creature at true size in simple shapes with flat colours, `Docs/sketch/sketch.glb`, shown in UzCatalog until the high replaces it. No review; the high never
   waits for it and is never made from it.
2. **High** (30 min). One generation of the whole character by Direct3D-V3 1.1 from the four clay views; TRELLIS.2 when that is not enough; a paid service only after both. The high never saves triangles; hands open, background
   between every finger. A small fault is cut off by script. [Commands](../Pipeline/generation/local3d/README.md).
   **Eyes, always:** before regions and low, look at both eyes up close and set one separate sphere in each socket (`Pipeline/creature/eyes_blender.py`).
   **Gate G1:** one reviewer at full view against the references, the automatic counts, the eyes up close.

**Steps 3 to 7 run from [Pipeline/creature/](../Pipeline/creature/README.md),** the same scripts for every creature. The creature's folder holds only its data.

3. **Region ID on the high** (20 min). Region labels by creases and construction, one material per region; the producer looks at the lit ID. The construction owns the labels: a contract of features from the reference, barriers at
   the creases kept through every change, thin features from explicit lists of faces; a colour picture only proposes a region's material.
4. **Low and LODs** (20 min). Voxel retopology or `geometry.simplify` of UzToolbox. The counts are kept on the low; the changes between LODs are looked at. Budgets: `AGENTS.override.md` section 3.
5. **UV** (20 min). Skill `professional-uv`. Split by object, never by face; within an object, seams on the borders of the regions, then per material: construction panels, repair of folds, normalising, packing, validation. All on
   the one sheet of the texture set. The producer looks at the picture of the layout.
6. **Bake** (15 min). Fixed cage, no misses.
7. **Paint** (45 to 90 min). Skill `pbr-painting`. UzPainter by command line, one material per region, masks from the baked ID, starting from `SmartMaterials/`; reference and concept give colour values only. Check the unlit
   BaseColor and the lit PBR at game framing. The baked ID must equal the labels of the high; tints never flatten roughness or variation.
   **Steps 7, 8 and the clips of step 9 run at the same time:** the rig starts when the low and its UV pass, the clips start when the rig is ready, both while the paint is being made.
   **Fur or feathers** are a step beside these, by an agent of its own from the minute the low passes: cards or groom per region, pictures with and without it, cheaper levels, tried on the clips. Decided with the references and
   written in the creature's `Docs/hair.json`.
8. **Rig** (20 min). By archetype (humanoid on the Unreal skeleton; quadruped, serpent, winged, tailed, six-legged by their own scripts in [Pipeline/rig/](../Pipeline/rig/README.md)). Tails and wings straight in the rest pose.
   Poses of the range of motion are rendered and looked at.
9. **Clips and engine** (clips beside the paint; engine 20 min).
   - **The set, all in place, with speeds and turn rates declared:** idle, walk, walk_backward, walk_turn_left/right, run, run_turn_left/right, turn_left/right, jump_start/loop/land, swim_idle, swim_forward, swim_turn_left/right,
     sleep_enter/loop/exit, attacks, flinches, hit_reaction, knockdowns, death.
   - **Variety where the player looks at the same thing again and again:** at least four idle breaks (stretch, look, sniff, roar) and five attacks or more. Locomotion has one standard clip each.
   - **One death, well made:** animated from the blow to the body at rest, no ragdoll. A big, heavy creature (from about 3.5 m) collapses in the centre: the legs go out from under it and the mass comes straight down where it stood,
     never over to a side.
   - **How clips move:** a paw on the ground never slides, it waits for its own step. A knockdown is authored up to the blow, then simulated and baked (`limp_body.py`). Limp chains are ropes on the skin and the ground (`limp_rope.py`).
   - **How clips connect:** starts, stops and changes of gait are clips of their own (walk_start, run_start, walk_stop, run_stop, walk_to_run, run_to_walk; those that leave a loop in four versions, one per quarter of the stride), with
     the pose and the speed of the loop at each join. The Animation Blueprint cuts where two clips join and uses Dead Blending everywhere else. Refused: more than 1.0 m/s of speed difference at a join, a jolt away from a contact,
     more than 2 still frames, a paw that slips over 0.3 cm a frame or drags over 2.5 % of the height. Measured with `motion_continuity.py`, looked at in consecutive frames from the side and the quarter, never in stills. A cutscene
     is one performance written for its shots, never game clips glued together.
   - **The package in Unreal, by one command:** `Pipeline/engine/ue_creature_live.py` imports, makes sockets, the physics asset, the Control Rig and the Animation Blueprint, and tries them live; `ue_gait_live.py` measures the changes
     of gait.
   - **Gate G2:** the automatic checks and the producer's look at the frames from the engine at game framing.
10. **`Final/`.** FBX low and high, hair, PBR textures, sounds, the paint project, the Blender assembly of a model with several parts, the UzEngine set when it is wanted: `engine_export_stage.py` into the creature's `Temp/`, then
    `final_delivery_stage.py --deliver <that>/deliver --creature <creature> --final`. It is made as soon as low, paint, rig and clips are ready and does not wait for the engine. Then `python Pipeline/panel/portal.py --build` and a look:
    UzCatalog must show `finished`. `preview.png`, the render of the painted model, goes to the root of its folder.
11. **Close the project.** `Docs/<Name>-Learnings.md`; what has value in `Temp/` moves to `Docs/`; `Temp/` is deleted; a lesson for other models becomes a card in [Lessons/](Lessons/README.md).

## 3. Gates and reviews

- **Two reviews, one reviewer and one round each:** G1 (the high) and the painted model. Everything else is numeric and automatic, with a look by the producer (layout, baked low, lit ID, range of motion).
- **Only two reasons fail:** it breaks the next stage, or at game distance it is not the creature of the concept. The rest is one line in the occurrence register. A failure orders one repair (three points at most, 30 minutes) and
  the repaired version goes on. The runner does this by itself (`lean_review.py`).
- **The regions and the low start while the high is being reviewed.**
- **A gate that fails twice changes the technique,** it does not restart the creature.

## 4. Roles

- **Producer:** the session that has the creature, from the start to the delivery. It runs workers for independent tasks and never lets the process stop.
- **Second look:** another strong model that did not produce the piece, on the two reviews and on a change of technique. The pipeline was run with Claude Opus and Claude Fable in turn.
- **Workers:** one task each, inside their attempt folder. The five specialists of `.claude/agents/` are written for this.
- The process stops only for the delivery, the owner's word, or a tool or credit that no agent can supply, named at once.

## 5. Scaling

Several creatures at a time only after the first one has gone the whole way to the engine on this computer. No tool-building during a creature: a problem of a tool is written down and fixed afterwards, with a test.
