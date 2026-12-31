# Player characters: one body, equipment made once, one final mesh

**This is a design, not a proven method.** Nothing here has been through the whole pipeline yet. Values marked *(target)* are working values. Do the experiment of section 12 before you make a wardrobe with it, and write into this file what it changes.

It is for bodies that change their equipment: players, and NPCs that wear the same pieces. A monster that never undresses is one closed creature ([Production-Spec.md](Production-Spec.md)).

| | |
|---|---|
| **Goal** | any body the game has (sex, race, build, age) wears any equipment; the result is one optimised mesh; the same source feeds Unreal, a store and any other engine |
| **Goes in** | the approved pictures of the bodies, the concept of the piece |
| **Comes out** | one **kit** per item (section 1) and its exports (section 8) |
| **Done when** | the piece passes the checks of section 9 on every body |

Requirements it answers: bodies with morphs, and the armour goes with them (2, 3); no second mesh per body type (3); the upper layer covers the lower one and nothing pokes through (4); what is hidden does not exist in polygons or texture (4, 5); one final model with one material (5); many hairs and beards on any head, with free colours (6);
hair stays under a helmet and is cut only there (6); the body changes during the game (2, 7); few bones per piece (3, 5); independence of the engine (1, 8).

## 1. The idea

**One body mesh for everybody.** All sexes, races, ages and builds are the *same* mesh (same vertices, same UV, same names of bones) in different *shapes*. So everything attached to the body is made once: armour, a layer of skin, a tattoo, the map of hidden faces, a hair style. A new race is a new shape, not a new set of armours.

The **kit** is the neutral source: mesh (FBX), shapes, maps (PNG) and one `kit.json` that says what each thing is. Engines only read it; nothing of the design lives only inside an engine graph.

| Kit | Content |
|---|---|
| Body | the mesh, the skeleton, the shapes, layers of skin, the regions of the UV (section 5) |
| Equipment piece | one mesh with LODs, its shapes (one per body shape), slot, layer, coverage map, dye mask, rigid groups, list of bones |
| Hair, beard | the strands (source), the cards made from them, shapes, length groups, colour maps |
| Helmet | an equipment piece plus its hair volume and the line of its rim |

## 2. Body and shapes

- **Base mesh:** your own, from a source whose licence allows sale (the MakeHuman base mesh and its shape targets are CC0; read the licence again before you ship), reworked with your own UV and skeleton. A MetaHuman, Character Creator or DAZ mesh as the source ties every later piece to its licence and its engine.
- **Skeleton:** names and hierarchy of the Unreal Mannequin core. Bodies change the rest position of the bones, never the names or the parents, so animations are shared by retargeting.
- **A shape is two things:** new positions of the bones (proportion) and a displacement of the surface (form).

| Family of shapes | Examples | Applied |
|---|---|---|
| Identity | sex, race | when the character is built |
| Build | thin, heavy, muscular, shoulders, chest, waist, hips | when the character is built |
| Age | young, old | when the character is built |
| State | ill, starved, transformed | built again in steps as the state advances |
| Face | presets and sliders of jaw, nose, eyes, brow, ears | when the character is built |

- Shapes are **added up and baked** when the character is built; the game pays nothing per frame. Only a shape that moves on screen (a transformation scene) stays alive in the mesh.
- The body always has smooth, opaque coverage; there is never a nude body in the game or in a store.
- What does not fit the common mesh (tusks, horns, a tail) is a separate piece with a slot of its own.
- The quality of each body comes from a high of its own: one generation per sex and race, the common mesh wrapped onto it, the detail baked.
- **Skin, eyes, legs, hands and hair:** [Near-Human-Guide.md](Near-Human-Guide.md). Legs and hands of a base body pass their look beside photographs before anything is built on it.
- **The form is your own.** Proportions and faces come from your own concept and a survey of real people, never from the character you use as the bar for skin and light, not even as numbers.
- **Heroic by posture, face and silhouette on an athletic base,** not by bulk: the same base is worn by every NPC.

## 3. Equipment that follows the body

A piece is modelled **once, on one reference body**, and a tool computes its shape for every other body and build.

1. **Soft parts** (cloth, leather, mail) follow the surface under them, smoothly, and keep their distance from the skin.
2. **Rigid parts** (plates, buckles, gems) are marked as **rigid groups**: each group only moves, turns and scales as a whole. A plate never bends like rubber.
3. **When the computed shape is not good enough** on one body, a corrected shape is saved for that piece on that body: the same mesh, UV, texture and material, never a second model.

This is the one exception to "never deform a model to fit another" (`AGENTS.override.md` section 2): the shape is computed from the difference between two bodies and stored beside the original, which is never touched.

**Bones:** a piece carries only the bones that move it and their parents, under the names of the body's skeleton (a helmet one, a bracer the forearm and its twists): UzToolbox `skin.trim`, one list for all levels. The engine joins what is worn into one skeleton by name. What moves by itself (cape, skirt, straps) has a chain named after the piece; the system joins it to the character.

**Slots:** head, shoulders, chest, hands, waist, legs, feet, back, shirt, tabard; weapons and shields on sockets.

## 4. Layers and the cut

Every piece has a **layer number**. A higher layer always wins.

| Layer | What | Distance from the skin *(target)* |
|---|---|---|
| 0 | skin | 0 |
| 1 | tight underlayer: shirt, tights | 2-4 mm |
| 2 | clothing: tunic, trousers, robe | 4-12 mm |
| 3 | padding, leather, mail | 12-22 mm |
| 4 | plates | 22-35 mm |
| 5 | belts, straps, pouches | on top of what is under them |
| 6 | tabard, coat, cape, shoulder pieces | on top of everything |

**The cut is written on the body, not between pairs of pieces.** This is what makes hundreds of pieces possible:

- Each piece has a **coverage map** in the UV of the *body*: which skin it hides.
- Each piece knows, for each of its own points, **which point of the body is under it** (a second UV channel, `BodyUV`).
- So one map per piece cuts the skin **and every lower layer**; nobody ever pairs boots with trousers.

The map has three values: **keep**; **shrink**, the band near an edge, pulled inwards so that it cannot poke through; **remove**, never visible, deleted. The hidden-face map of MetaHuman uses the same three, so it can be exported to it.

- The map is **computed**: a face is removed only if no camera sees it, in every pose of the movement test, on every body.
- Openings stay honest: what is seen inside a sleeve or a collar is kept, and the edge of the upper piece has an inner lip.
- Skirts, capes and tabards hang away from the body: they cut nothing and are never cut (`free`).

## 5. One mesh, one material

At each change of equipment the system builds the character again: add the shapes, cut, join the meshes, join the skeletons, pack the textures, make the LODs. Out comes **one skeletal mesh with one opaque material**.

- **Hair is the one exception:** it is transparent and needs a material of its own. Two materials then, or one when no hair is seen.
- **UV by region:** in the UV of the body, head, torso, upper arms, forearms, hands, hips, thighs, shins and feet each own a rectangle. A region that is covered whole leaves the final texture too.
- **Texture memory is the price,** because each different character has a texture of its own (computed: three maps, 1 byte per texel, with mips):

| Final texture (BaseColor, Normal, ORM) | One character | 100 different characters | Use *(target)* |
|---|---|---|---|
| 4096 | 64 MiB | 6.25 GiB | editor, cutscene, screenshot |
| 2048 | 16 MiB | 1.56 GiB | the player's own character, the party |
| 1024 | 4 MiB | 0.39 GiB | other players |
| 512 | 1 MiB | 0.10 GiB | crowds |

- **NPCs** are built once in the editor and saved as normal assets: no cost in the game.
- **What is saved and sent over the network is the recipe,** never the mesh: numbers of shapes, skin, hair, items and dyes.

## 6. Hair, beard and helmets

- **No hair on a character before its base body and face are accepted.**
- **The source is strands, the game uses cards.** One style is made once as strands; the cards come from it, and the strands serve as groom for cutscenes. Cards can be cut, reshaped and joined like any other piece; grooms cannot.
- **On any head:** every head is the same mesh, so a style fits all of them through the same shapes as the armour. The beard is tied to the jaw and the cheeks.
- **Colour is never painted into the hair.** The texture says only *where* on the strand a point is and *which* strand it is; root colour, tip colour, start of the gradient, streaks and grey are chosen. Beard and brows follow the hair or have their own.
- **Helmets, three steps in this order:**
  1. **Squeeze:** near the rim the hair is pushed toward the head until it passes inside the opening.
  2. **Cut:** what is inside the **hair volume** of the helmet is deleted, the line at least 1 cm *(target)* inside the rim.
  3. **Emerge:** what is left (nape, sides, braids, beard under the chin) comes out from under the rim, already squeezed.
- Each helmet says what it does to each group (fringe, top, sides, nape, moustache, beard): keep, squeeze or cut.
- **Plan B,** only if the cut reads badly: the helmet hides the style and shows one of a few ready pieces of "hair that comes out of a helmet" in the player's colour.

## 7. Skin, dyes and states

- Skin is a stack in the common UV: body, tone, age, state, marks. A layer made once works on all bodies.
- **The base is always plain:** concept, high and base texture carry no scar, wound, tattoo, paint, dirt or blood. A mark is always an optional layer. Wrinkles and age spots are the layer of age.
- A **state** is a bundle: shape, layer of skin, colour of the eyes, effect on the hair. 60 % of a state means 60 % of all of them.
- Equipment uses a four-channel **dye mask**: `Pipeline/painting/dye_mask_pack.py` packs it, `Pipeline/engine/ue_variants.py` makes the material instances.

## 8. Exports from the same kit

| Target | How |
|---|---|
| Unreal game | Mutable shapes, cuts, joins and packs; its graphs are written by a script from the kit, never by hand |
| MetaHuman wardrobe | the MetaHuman bodies are two more shapes of the body; the piece exports on them with that skeleton and its hidden-face map; hair goes as groom |
| Store, modular | one skeletal mesh per piece with its short list of bones, for any Mannequin project |
| Any other engine | a builder of its own reads the same kit: add shapes, delete faces, join, pack |

## 9. Checks of a piece

| Check | Pass *(target)* |
|---|---|
| Lower layer that pokes through, at rest and in the movement test, on every body | none at game distance |
| Rigid groups | no bending |
| Holes: a removed face seen by a camera | 0 |
| Hidden triangles still in the final mesh | under 5 % |
| Bones outside the slot's list | 0 |
| Materials of the final character | 2 at most |
| Same mesh, UV and textures on every body | yes |

## 10. Faces for cutscenes (last)

Players have no facial shapes: jaw, eyes and eyelids are bones, enough to blink and to speak roughly. For an important character the common head gets the 52 facial shapes of ARKit; every head is the same mesh, so the set is made **once**. Nothing of this is built before the rest works.

## 11. How a piece is made

Pictures on the reference body, high, low, UV, bake and paint run as in [Production-Spec.md](Production-Spec.md) and [Pipeline-Guide.md](Pipeline-Guide.md); the placement on the body as in the skill [character-assembly](../.claude/skills/character-assembly/SKILL.md). New for equipment, after the low: rigid groups and layer, shapes for every body, coverage
map, the checks of section 9, the exports.

## 12. The experiment that has to come first

**Does a piece made once dress very different bodies, and does the engine give back one clean mesh?** On purpose with cheap input: no new model, no paint, no credits. A body from the CC0 mesh in its extremes (a man, a woman, a short broad one, a very tall one, plus heavy and thin) and any ready armour as a test dummy.

| Step | What | Go on when |
|---|---|---|
| 1 | Body: mesh, Mannequin core skeleton, UV with one rectangle per region | same vertex count and UV on all bodies |
| 2 | Armour on the reference body: slot, layer, rigid groups | every plate belongs to one group |
| 3 | Computed shapes for the other bodies; depth of what pokes through, stretch of each group | nothing seen at game distance; a list of what needs a corrected shape |
| 4 | Coverage maps, `BodyUV`, the cut | 0 holes in the movement test |
| 5 | Kit into the engine, graph written by a script | one mesh per character, 2 materials at most |
| 6 | Measure | time to build, triangles, memory, bones |

After it, one at a time: hair and helmet (three hairs, one beard, three helmets, two heads); states at 0, 50 and 100 %; the exports; and the first real set through the whole pipeline.
