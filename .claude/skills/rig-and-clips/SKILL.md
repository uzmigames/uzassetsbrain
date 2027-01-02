---
name: rig-and-clips
description: Process for the skeleton, weights and clips of a creature or character and of what it wears - stiff plates and tack on one bone, helper bones for straps and pads, soft layers, cords and reins, a rider on a mount, starts, stops and turns steered by code, falls, and the first look in the running engine. Use when rigging, skinning, writing or checking clips, when armour bends, a strap goes through, a foot slides, a rider floats or a load follows a falling body, or when something held leaves the hand. How long and how far a movement goes is in the Animation-Guide.
---

# Rig and clips

Most of this was accepted on a saddled horse and its rider: 128 bones and helpers, 117 clips of the animal, 313 pairs with the rider. Read before a clip: [Animation-Guide](../../../Docs/Animation-Guide.md) (times, joints, weight, loops),
[Gates/rig.md](../../../Docs/Gates/rig.md), the [archetype](../../../Docs/Archetypes/) of the body. This file is the order, and what clothes, tack and a second body add.

## 1. Order

1. Skeleton of the archetype on the low; weights; `Pipeline/rig/body_rom_stage.py`: every joint to its ends. Look at shoulder, elbow, groin and neck bent, in clay.
2. What is worn gets its weights (section 2) and is looked at **in the widest pose there is** (gallop, rearing, head on the ground), not at rest.
3. Idle and walk alone, looked at in motion. **Then at once a small build in the engine:** body, one worn piece, these two clips. What fails there (axes, scale, order of the bones, box, hair light) would fail in all clips.
4. The other clips from what the guide names in "The way to a new clip"; passages between them are clips of their own ([card](../../../Docs/Lessons/animation-passages-are-clips-not-blends.md)).
5. Each clip from **two sides**, at real speed and by single frames, before a table of numbers is believed ([card](../../../Docs/Lessons/animation-measured-clips-are-looked-at-before-the-table.md)). Then sounds, engine, delivery.

## 2. What is worn

- **One stiff piece, one weight.** A plate, buckle, saddle tree or iron takes the same weights at every point; the piece is found by its name, not by nearness. Weights of the nearest skin bend iron:
  [card](../../../Docs/Lessons/rig-stiff-pieces-get-one-weight-each.md). A rivet belongs to the piece it holds; on the neighbour's bone it floats.
- **Pads, flaps, straps and stirrups get helper bones of their own,** solved frame by frame against the moving body and written into the clips. That took the clips over the limit from 102 to 28 of 115; the rest were looked at one by one.
- **A soft layer under plates takes the weights of the skin it lies on:** [card](../../../Docs/Lessons/rig-soft-layer-under-plates-takes-the-weights-of-the-skin.md).
- **Straps are measured against the cloth below them,** not against the animal: [card](../../../Docs/Lessons/rig-straps-are-checked-against-the-cloth-under-them.md).
- **A hanging cloth is solved as one sheet, against the whole moving animal** (from 1,279 to 99 of 2,316 frames deeper than 2 cm), length and depth together: [card](../../../Docs/Lessons/rig-loose-cloth-needs-length-and-depth-together.md).
- **A long skirt is a simulated net of points with the seen mesh bound to it,** not chains of bones: [card](../../../Docs/Lessons/rig-a-long-skirt-is-a-sheet-with-the-seen-mesh-bound-to-it.md). Short panels in layers are bound to each other:
  [card](../../../Docs/Lessons/rig-cloth-layers-are-bound-to-each-other.md).
- **A plate that reaches under the skin bends with the skin there:** [card](../../../Docs/Lessons/rig-a-plate-sunk-in-the-neck-bends-with-it.md). **A wide mouth gets a lip bone at each corner:**
  [card](../../../Docs/Lessons/rig-the-cheek-of-a-wide-mouth-gets-a-lip-bone.md).
- **What is worn can be taken off.** Saddle and bridle are nodes of their own on the same skeleton, one choice for both; the animal under them is whole (skin, paint, hair) and is looked at bare from all sides, at rest, galloping and lying.
- **It carries only the bones it uses.** After the weights are accepted and before any export: `skin.trim` of UzToolbox, one list for all levels, and a `keep` list for sockets and for bones that clips move without weight (held reins). A bridle went from 136 bones to 34 without a difference in 117 clips. The dressed figure, joined by name, stays under the limit of the engine.
- **A cord or rein** keeps a distance larger than its own radius: [card](../../../Docs/Lessons/rig-cord-keeps-more-distance-than-its-own-radius.md). Cloth and rein are cut long enough for the gallop, not for the pose at rest.
- If a new solve measures exactly like the last one, look first whether it was written into the file.

## 3. A body that is steered

**The code moves it, the clip dresses it** ([card](../../../Docs/Lessons/animation-ridden-mount-follows-the-code.md)). Clips stay in place. Accepted for a heavy horse: it reacts in the frame of the key; canter 6.9 m/s after .38 s, gallop 12 m/s after .77 s,
stop in .68 s; turns 217, 180 and 131 degrees a second from slow to fast. Real distances of gathering and braking felt slow to the player. A foot does not slide: the speed of the clip belongs to the speed of the ground.

## 4. A rider, or any second body

1. **The mount is finished first,** with its saddle; the rider is made on each of its clips, frame by frame, so that a pair has one length.
2. **Seat by surface against surface.** Skin of thigh and seat against the leather, in the frame of the saddle, in every clip. Bones alone passed while the leg was 5 cm inside: [card](../../../Docs/Lessons/animation-seated-figure-against-the-seat-surface.md).
3. **Then the soles on the stirrup irons, then the hands** ([soles before arms](../../../Docs/Lessons/animation-soles-before-arms.md)). The iron belongs to the foot while it is ridden: if something moves the iron (physics, another solve), look again that
   the sole still stands on it.
4. **The hips open wide:** past about 70 degrees the twist bone may flip; look at every frame for a jump of one frame.
5. **The rein exists in two shapes,** held in the hand and lying on the neck, through twin bones and one weight: [card](../../../Docs/Lessons/engine-held-thing-in-two-shapes-lives-in-one-clip.md). In the engine by an overlay clip, not by copy nodes; measure the skinned bones in the running map.
6. **Up and down are timed for the game:** 1.4 s up, .93 s down, and the control comes back at a mark in the clip, before its end. A clip played backwards has its contacts in the wrong order; make it again.
7. No hard cut between pairs: one jumped 10 cm.

## 5. Falls and death

A fall is computed physics written into a clip ([card](../../../Docs/Lessons/animation-falls-are-baked-physics.md)). **A stiff load does not follow a falling body:** saddle or pack have bones of their own, tear off and lie beside it; the worst depth went from 327 to
9 mm ([card](../../../Docs/Lessons/animation-rigid-load-comes-off-in-a-fall.md)). A rider leaves before that.

## 6. In the engine

- **A picture from the editor's own world is no proof that something moves.** Start the map, press the keys, take several moments: [card](../../../Docs/Lessons/engine-a-clip-is-judged-in-the-running-map.md).
- Blueprint and Control Rig in code: [card](../../../Docs/Lessons/engine-animation-blueprint-and-control-rig-in-code.md). The clips carry the names of their bones; the order of bones differs from program to program:
  [card](../../../Docs/Lessons/rig-clip-arrays-carry-their-bone-names.md).
- The box of the body is taken over all clips, with hair and cloth, or the figure vanishes at the edge of the screen.

## 7. Checks

| What | How |
|---|---|
| joints to their ends | `body_rom_stage.py`, `rom_contacts.py` |
| part through part | `mesh_crossings.py`, `limb_contacts.py`; every pair, also leg against head |
| a jump in one frame | `motion_continuity.py` |
| the fall | `fall_quality.py` |
| what is worn | `worn_rig.py`, then the widest poses by eye from two sides |
| clips in the engine | `Pipeline/engine/clip_contract.py`, `engine_check.py`, then the running map |

All in `Pipeline/rig/` where no folder is named. A report names the pairs that were not measured.

**Accepted when** idle, walk, gallop, stop, turn and death were looked at in motion from two sides, with everything worn, and once in the running map. **Not proven:** the held rein in the engine in turns and jumps, a slope, a slalom, a long trot;
two layers of cloth pressed between thigh and calf in a deep crouch.
