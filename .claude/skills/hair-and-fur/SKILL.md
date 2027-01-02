---
name: hair-and-fur
description: Process for making the hair of a creature or character after its bare high - mane, tail, feathering at the feet, head hair, a short coat as geometry, face hair, lashes and whiskers. Covers the clay mass, lines that fall by weight, a strand sheet, cards and their normals, chains of bones, the tone against the coat, levels and engine traps. Use when making, moving, dyeing, thinning or judging hair or fur, when hair looks like ribbons, paper, planks or wet plastic, or when it stands off, folds or goes through a body in a clip. The painted coat under it is pbr-painting, section 7b.
---

# Hair and fur

Long hair, feathering and coats below were accepted on one animal (withers 1.7 m) in five colours. Head hair of a near-human stands as a still, its movement is still being tried. Not proven: a full round mane, feathers of a whole
bird, curls. A script of this pack builds only the first guide lines (`Pipeline/generation/quadruped_hair.py`) and joins finished cards to the body (`Pipeline/hair/dress.py`); the steps between are written here as what each has to reach.

## 1. Before any card

- **Hair is never in the high.** The views for the generator are free of hair; where the hair goes, how long and which pieces, is decided with the references. It is a step of its own beside paint and rig, after low and UV.
  Card: [hair-cards-after-the-high](../../../Docs/Lessons/hair-cards-after-the-high.md). A tail needs the real dock (the fleshy root) under the hair.
- **Roots come from landmarks or regions of the body, never from vertex numbers;** the next change of the low would lose them.
- **What kind is it?** Hair longer than about 10 cm: sections 2 to 4. The coat grown long at one place: section 5. The coat: section 6. A tuft that ends in the air: [bristle](../../../Docs/Lessons/painting-bristle-is-long-and-has-no-outline.md).

## 2. Long hair, in this order

1. **A clay mass first,** one grey solid beside the picture in the same camera: length, side, thickness, where it parts. Wrong here is wrong for ever, and it costs minutes.
2. **Lines that fall by their weight.** Stiff only for the first 5 cm, then left to fall on the body until nothing moves, not for a count of steps. Reached: free ends 0 degrees off plumb, no line inside the skin. A wave is laid on the fallen
   line afterwards, one of its own for every lock. Hair of about 8 cm is a bent rod and rises more than .7 of its length.
   Look at the lines as tubes from four sides **before any card**. Card: [hair-falls-by-its-weight](../../../Docs/Lessons/hair-falls-by-its-weight.md).
3. **A sheet baked from strands,** never drawn as stripes: locks, small locks and single hairs, from closed to a few hairs (19 kinds were enough), with root to tip and a number for every hair.
4. **Locks.** Lines run together into big locks, each a round bundle that is closed at the root, thinner in the middle and ends in a point. The lowest lines stay where they fell and close the ground. **First one lock beside the picture, then
   the whole.**
5. **Normals** two thirds from the round of the whole mass or lock, never from the single card, so that a shine runs on. **Depth** is counted at every corner (how open it lies) and darkens what lies inside.
   Card for 2 to 5: [hair-black-ribbons-need-counted-depth](../../../Docs/Lessons/hair-black-ribbons-need-counted-depth.md).
6. **One sheet to judge:** picture, before, now; same camera, same light; whole, middle and near.

Head hair of a person: the same way with cards under 13 mm, about 25 to a lock, hairs of .15 to .2 mm, a scalp cap and a hairline of single hairs: [Near-Human-Guide, section 5](../../../Docs/Near-Human-Guide.md).

**A lion.** Nobody has made one with this yet. Start: the clay mass as a collar round face, neck, chest and between the forelegs; roots by region; the length is a field that begins at the length of the coat (section 5), so that there is no line where
the mane starts; the hair falls to both sides and down, not to one; the tuft of the tail as a small tail. Dark and pale go by whole locks.

## 3. Tone

**Set it in the rendered picture, never in the map:** same light, one box on the hair and one on the coat, median in linear light. Photographs of white horses: mane .82 to .86 times the coat and 4 to 7 b (Lab) warmer, tail .23 to .66. To reach it the map
went from 1.11 to .78 of the coat. A white mane as white as the coat looks like a toy. Black hair starts at .0085 (linear); at .03 it turns grey. Cards: [tone](../../../Docs/Lessons/hair-tone-is-set-in-the-rendered-picture.md),
[white on white](../../../Docs/Lessons/hair-white-on-a-white-coat-stands-below-the-coat.md). Judge in two lights: under a strong key hair came out 1.3 to 1.75 times the coat, in even light .7 to .8.
**Before all else the tone against the body:** every root takes the colour of the painted skin under it, dark depth and light tips start from there; a check that needs no file of its own runs on every build of the viewer (`python Pipeline/creature/hair_tone.py MODEL.glb`: edge at most +9 L*, contrast of the locks at least .19, white at most 6 %).
**The check by place is a tool too, run before any hair is shown:** `python Pipeline/hair/tone_check.py MODEL.glb --ratios Pipeline/hair/tones/<creature>.json`, on the painted body only (a grey one is refused). A place is named by the bones its hair rides; ranges come
from an accepted picture (`--accept`) or the approved concept (`--concept --accept`), never by feel. A coat of two tones is a share of pale locks on a dark base of the paint's family, counted on the concept, not one factor over the sheet.

## 4. Movement

- **The chains are made on the hair that is there.** Chains of an earlier hair ended .10 to .46 m away and threw it over the saddle. Their roots lie on the crest itself.
- **A lock hangs on the two chains beside its root,** by the way from its root: with the neck for the first 2 cm, on the chains alone from 34 cm. A shorter passage folded it like a tent in the gallop. Tail hair takes the tail bones 5 cm from its root.
- **Four bones on a point are fitted over many poses, not cut off:** [card](../../../Docs/Lessons/hair-four-joints-are-fitted-not-cut.md). Hair that lies on a cloth takes the weights of the cloth as far as the tie:
  [card](../../../Docs/Lessons/hair-that-lies-on-a-skinned-cloth-takes-the-weights-of-the-cloth.md). A tie goes with its plait.
- Simulated strips are at least 5 cm wide, with a third line of points 8 cm above, or they roll over: [card](../../../Docs/Lessons/hair-locks-roll-over-on-two-rails.md).
- **Look at grazing (or head down), walk and gallop** before the hair is shown in clips. Seen and left open: at a deep graze the mane opens a hole at the withers.

## 5. Feathering: the coat grown long

- **It is the coat, not a small mane.** Plain lit material of the coat, normals turned to the leg, colour taken from the leg above it, roughness about .9 (at .47 the flat cards were grey strokes). Card:
  [hair-grown-from-a-coat-is-lit-as-the-coat](../../../Docs/Lessons/hair-grown-from-a-coat-is-lit-as-the-coat.md).
- **Length is a field** that begins at the length of the coat and has no upper edge: [card](../../../Docs/Lessons/hair-fringe-out-of-a-coat-needs-a-length-field.md). The hair rises off the leg over the first 3.5 cm.
- **Outside, closed locks that end in a point. At the hoof a hem of three kinds of short line,** all round: closed tongues (roots 4 to 9 mm above the rim, ends 3 to 7 mm below it), pointed strands (6 to 14 mm above), thin hairs (6 to 20 mm above,
  ends down to 18 mm below); 130, 170 and 260 for one foot. A line is cut 4 mm below its end; cut at the end it is blunt.
- **Refused:** closed leaves of one height (paper shingles); only open strands (the rim shows through); a closed layer below to fill slits (planks); a bell with an upper edge (a cuff).
- Still seen close up: a pale band of about 5 mm on white, a darker cuff at the roots on black and grey.

## 6. Short coat and face

- **The painted coat carries the picture; hair as geometry is for the near level only.** At the whole figure it is hardly seen; 178,000 strands looked the same as 530,000. What helps is a broken outline: 1.4 raised hairs on a square centimetre, 1.5 to
  2.3 times as long as the rest.
- **Hair is no smoother than the skin under it** (roughness .63 to .70): [card](../../../Docs/Lessons/hair-cards-no-smoother-than-the-skin-under-them.md).
- **Face:** about 2,300 strands. Short on the bridge, longer under the jaw and in the ear; whiskers longer and paler; lashes with a pale tip; colour from the painted skin under each root.
- Fur is made region by region and the count of bare skin goes only as far as the hair is meant to reach: [card](../../../Docs/Lessons/hair-measure-only-as-far-as-the-hair-reaches.md). The picture decides, not the count.
- **Feathers that move** (decided, not yet seen in motion): bones for beat, fold and fan, the shader for the trembling of each feather; its four numbers per vertex are written while the plates are made: [card](../../../Docs/Lessons/hair-feathers-move-by-bones-and-tremble-in-the-shader.md).

## 7. Levels

All levels at once with those of the body, each looked at at its own size (whole figure 400, 200 and 100 pixels high). Few wide cards, not the near set thinned out; plaits are built again from their lines
([card](../../../Docs/Lessons/low-levels-of-a-braid-are-built-from-its-lines.md)). Order of size: feathering of four feet 113,560, 43,638, 14,936, 6,922 triangles. Cards laid against their winding go dark: take the side from level 0.

## 8. Renderer and engine

- The third map of a strand sheet tells of strands, not of a surface. Read as roughness and metal it gives wet bronze: [card](../../../Docs/Lessons/hair-in-a-renderer-without-hair-light-looks-wet.md).
- Settings made on black hair turn pale hair black: [card](../../../Docs/Lessons/engine-hair-scatter-set-on-black-turns-pale-hair-black.md). Look at white and black in the engine, not at one.
- Hair that hangs out of the box of the body keeps an old shadow: the box is taken over all clips, [card](../../../Docs/Lessons/engine-what-hangs-out-of-the-box-keeps-an-old-shadow.md).
- Judge worn hair with that choice of saddle, plait or hood on: [card](../../../Docs/Lessons/render-worn-hair-is-judged-in-the-viewer-with-the-choice-worn.md).

## 9. Accepted when

- [ ] beside the picture, the mass has the same outline, and no lock looks like its neighbour;
- [ ] the ends are thin and loose; no ribbon, no blunt cut, no line where hair begins;
- [ ] measured against the coat in the rendered picture, on the palest and the darkest colour;
- [ ] no hair in the skin and none in the air, standing, with the head down and in the gallop, from two sides;
- [ ] every level looked at at its distance; once in the engine.
