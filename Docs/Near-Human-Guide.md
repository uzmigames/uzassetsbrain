# Near-human figures: skin, eyes, legs, hands, hair

For every figure that people read as a person, a creature with human skin included. Not for hide, scale or wet flesh: those follow the skill [pbr-painting](../.claude/skills/pbr-painting/SKILL.md), sections 6 to 8.

People forgive a monster and not a face. Choose a **reference human** before the first round: a commercial character of top quality or good photographs. It stands in every sheet beside the concept and your model, same camera, same light. It is looked at and measured, never copied, and its pictures stay out of the repository.

**State of this guide, 2026-12-26.** Sections 1 and 3 and the zones and shine of section 2 were seen working on one figure. The ranges of section 4 are measured on real people and on five good bodies. What is still being tried says so.

| Step | Before | Lesson |
|---|---|---|
| Real heights and girths under the drawn board | the high | [reference-heights-from-a-survey-before-the-fit](Lessons/reference-heights-from-a-survey-before-the-fit.md) |
| Legs and hands bare, in clay, beside photographs | the UV | [body-legs-and-hands-before-uv](Lessons/body-legs-and-hands-before-uv.md) |
| Lids, edges where materials meet, joints and nails, own sheets for skin and eyes | the UV | [fit-lids-clear-the-eyeball-in-every-look](Lessons/fit-lids-clear-the-eyeball-in-every-look.md), [low-edges-where-materials-meet](Lessons/low-edges-where-materials-meet.md) |
| The portrait light | the first colour | [render-light-for-skin-before-the-paint](Lessons/render-light-for-skin-before-the-paint.md) |

## 1. Light first

Look at the unpainted head in one even skin colour, at the bust camera, and set the light there. Every later round is judged in it, and once in the normal view.

- Large soft lamps; a second one that opens the shade; a warm bounce from below; rims. The material lets light go into the skin and spread by some millimetres, red the farthest; thin parts let it through; the fine relief is laid on after the spreading.
- Measured, not described: lit cheek 155 to 170 of 255, forehead about 195, 99 % of the picture under 190, background about 50.
- A grey veil is usually light, not paint: surroundings mirrored whole, or a glow added once per lamp. Switch one thing off at a time.

## 2. Skin

**One line:** a clean pale colour, soft zones of blood, pores only in the relief, calm shine, and a light that goes into the skin.

**Sheets.** Bare skin has its own 4096 set, the eyes theirs; decide it before the UV. Head 40 to 50 pixels a centimetre, body 15 to 25. One sheet for head, boots and wings together left 25 on the face and 24 pixels for an iris.

**Colour.** Zones are computed in space (distance from a point of the face, in centimetres), not in the UV, with edges 1 to 2 cm soft. Change against the base, in Lab:

| Layer | Where | L | a | b |
|---|---|---|---|---|
| Pale bone | forehead, chin, upper chest | +1 to +3 | -2 to -3 | 0 to +1 |
| Neck | below the jaw | -2 | -3 to -5 | +2 |
| Blood, wide | cheeks, tip of the nose, ears, knuckles, finger tips, elbows, knees | -2 to -5 | +4 to +7 | 0 to +2 |
| Blood, small | wings of the nose, wet edge of the lids, tip of the ear | -7 to -12 | +7 to +13 | +1 to +5 |
| Lids | 1 cm round the eye | -8 | +1 to +3 | -1 to -4 |
| Veins | temple, neck, chest, inside of the arm: thin web of 1 to 2 mm at a third of the strength | -8 to -10 | -3 | -5 |
| Lips | soft edge of 1 to 2 mm, darker line between them | -12 to -14 | +7 to +12 | -3 to -6 |

On very pale skin the zones have to be stronger. A colour picked from the concept is lit: the base goes 6 to 10 L below it ([painting-concept-is-lit-the-map-is-not](Lessons/painting-concept-is-lit-the-map-is-not.md)).

**Never in the colour:** occlusion, shade of brow, nose or jaw, dirt or grunge over everything, blotches of 4 to 16 mm. The rule "photographs and grunge under every large material" is for cloth, leather, metal and hide, not for this skin.

**Relief, by size.** Over 2 mm it comes from the high; .2 to 2 mm are pores and fine lines in the normal map (slope .05 to .10 in the face); under .6 mm a repeated pattern of the engine. Measure 1 to 4 mm as a band of its own: it falls between the high and the pores, and an empty band there reads as "too smooth". How to fill it is still being tried.

**Shine.** One level for the person; lids and lips .11 smoother than the cheek, neck, arms and legs up to .085 rougher. No pore in the roughness (change under 1 mm at most .005): pores go into a cavity map that takes 30 to 50 % from the shine. Roughness of .46 to .59 on open skin worked in one viewer; every renderer needs its own number.

**Occlusion in the ORM** is opened up: 1 - .12 x (1 - baked). Dark only in the nostril, the ear, between the lips and under clothes.

**Check.** `python Pipeline/creature/skin_check.py BASE.png ORM.png NORMAL.png MASK.png --ppc 45 --hollows BAKED_AO.png`, then the picture, which decides. Its limits were set on one good and one faulty skin. Do not use `paint_bar.py` here: its floors ask for more noise than such skin has.

**A round of paint never changes who it is:** [review-paint-never-changes-who-it-is](Lessons/review-paint-never-changes-who-it-is.md).

## 3. Eyes and lids

- The eye is a separate ball with its bone in the middle. White never white, a dark ring round the iris, the iris behind a clear window, roughness about .05.
- Generated lids are torn. Cut the ring out and build it new: edge on the ball, rim, plate, crease; the moist line and the tear duct are pieces of their own; lashes stand on the front of the rim, longer at the outer corner.
- The edge clears the ball in every look that the clips use, not only straight ahead.
- A head that is to speak is planned as such before the UV: inside of the mouth, jaw bone, more rings round lips and eyes.

## 4. Legs and hands

Draw them over a dummy with real measures. A drawn tube becomes a mesh of a tube. Then judge the bare clay: numbers first, the eye second, by somebody who did not make it.

**Heights and girths of people, in thousandths of the stature** (ANSUR II, US Army 2012; 1,777 men, 936 women of normal weight; mean and one spread):

| | Man | Woman | | Man | Woman |
|---|---|---|---|---|---|
| fullest seat, height | 506 ± 17 | 510 ± 15 | girth, top of the thigh | 332 ± 20 | 355 ± 20 |
| crotch | 484 ± 14 | 482 ± 15 | girth, just over the kneecap | 221 ± 11 | 233 ± 14 |
| **middle of the kneecap** | **278 ± 9** | **275 ± 9** | girth, thickest calf | 213 ± 12 | 220 ± 12 |
| outer ankle bone | 41 ± 3 | 39 ± 3 | girth, thinnest ankle | 127 ± 6 | 129 ± 8 |
| foot, length | 154 ± 5 | 150 ± 5 | hand, length | 110 ± 4 | 111 ± 4 |

**Form of the leg,** from the same survey and five good 3D bodies. The leg is counted hip joint 0, knee 1, ankle 2; girths in % of the length of the leg:

| | Range |
|---|---|
| middle of the thigh, girth | 53 to 66 man, 54 to 74 woman |
| over the kneecap | 40 to 51.5 man, 42 to 54 woman |
| thickest calf | 40 to 50 man, 41 to 51 woman, at place 1.22 to 1.42 |
| calf : ankle | 1.53 to 1.92 |

**Form of the hand,** in parts of its length (wrist joint to tip of the middle finger): wrist to middle knuckle .45 to .585; breadth over the knuckles .41 to .50 man, .39 to .48 woman; index at the middle joint .082 to .112 wide; last joint : middle joint .82 to .935; a finger tip is wider than thick (.60 to .93). Length of the hand : leg .19 to .255.

**The look, point by point.** One fault holds the piece.

- [ ] Kneecap: a flat shield on the joint, its ligament below, a hollow at each side; not a ball. It looks where the foot looks.
- [ ] Thigh tapers to the knee; the inner muscle over the knee hangs lower than the outer one.
- [ ] Calf: two heads, the inner one lower; the tendon over the heel thin from the side. From the side thigh and shin make an S.
- [ ] Inner ankle bone higher than the outer one. Toes on the ground, falling away in one arc, no tip curled under.
- [ ] Back of the hand: knuckles with hollows between them, tendons; no glove.
- [ ] Fingers: joints wider than what lies between, never one width; creases on the joints; nails set in.
- [ ] Thumb turned against the palm, its nail looks aside. In the fist it lies outside over the fingers, which close side by side.

**Leaving a range on purpose** (heroic, slim, high heels): the whole limb in one direction, never one place alone, with the reason written down. Mass may change; the places of kneecap, calf and knuckles never.

**Limits.** The ranges of form were set with the five bodies that pass them, so only the survey is independent. A knob for a kneecap passes every number: the numbers never decide alone. Photographs for this show legs and hands only, never whole undressed people, and never go into the repository.

## 5. Head hair

Cards in layers. What stood: the cards, the sheet and the levels. Their movement on the fallen shape was still being tried.

1. **The hair falls by its weight,** it is not styled: [hair-falls-by-its-weight](Lessons/hair-falls-by-its-weight.md). Look at the lines as tubes from four sides before any card.
2. **First one lock beside the concept,** then the head.
3. **A lock is a bundle of about 25 cards,** each under 13 mm wide, from a dense base to single loose hairs that end one after the other. On the sheet every hair is .15 to .2 mm thick.
4. **The normals come from the round of the whole lock,** never from a card, so that a shine runs on.
5. **A second colour is a whole thin bundle,** never a share of every lock.
6. **Hairline of short single hairs,** in the colour of the skin at the root only. The outer 5 mm are ribbons of single hairs: cards of sparse hairs vanish from a distance and the scalp shows as white teeth.
7. **A scalp cap closes the ground and lies under the short hairs:** [hair-cap-lies-under-the-short-hairs](Lessons/hair-cap-lies-under-the-short-hairs.md).
8. **The set for the game is made as a set of its own,** with fewer and wider cards, not the full one thinned out. Each level is looked at at its own distance.
9. **Movement:** strips held only near the skull, bound to their neighbours, with a third line of points: [hair-locks-roll-over-on-two-rails](Lessons/hair-locks-roll-over-on-two-rails.md).
