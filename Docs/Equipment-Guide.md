# Equipment: from the order to the engine

Read this before you make a set of armour or clothes for a character, or tack for a mount. It is the way for what **comes off**. A figure that never undresses is one closed creature ([Production-Spec.md](Production-Spec.md)); the bodies, heads and hair of players are in the
[Player-Character-Guide.md](Player-Character-Guide.md); torn and flowing cloth is in the [Cloth-Guide.md](Cloth-Guide.md).

**State, 2026-12-31.** The tack of mounts went the whole way to the engine. The first set for a person, a suit of plate with coat, cape, sword and shield, went from the pictures to low, bake, paint, weights and a rider in the viewer; then plates were refused for their form and went back to their highs. So the way is walked to the viewer once. The owner called the result excellent apart from small details, on the same day; **that suit is the reference a new set starts from and is laid beside.** Its last corrections and the engine are still open. What is a trial is marked *(trial)* and gathered in section 11; what the first set cost and why is in section 13.

**The order, and it is not changed:** concept on the figure - split by slot - pictures of each part - high of each part, looked at in clay - size - put on the figure one piece alone, layer by layer - **the gate: each piece alone beside its picture** - low, levels, UV - bake and paint - weights, bones - every body - engine.

## 1. Split by slot, before any picture

| Do | Number or reason |
|---|---|
| One part for each slot: helmet, shoulders or cape, chest, gloves, trousers, boots. A belt goes with the chest or alone | a player mixes sets, so no piece may need a certain neighbour |
| **A pair is one piece:** boots, gloves, shoulder plates. One mesh and one sheet, placed twice when needed | [pairs in the gate](Lessons/fit-instances-and-derived-cut-in-the-rigid-gate.md) |
| Inside a part, stiff plates, cloth, straps and buckles keep their own surfaces and a number for each piece | each gets its own weights and paint later |
| **One mesh for each slot, joined after the fitting:** boot with greave, breastplate with coat, shoulder, elbow and thigh plates, glove with its metal, trousers with knee plates, cape with collar and chain | eight items for a suit. Each piece is fitted alone first (section 5); joined before that, a fault cannot be seen as the fault of one piece ([card](Lessons/assembly-size-from-the-picture-before-contact-one-part-at-a-time.md)) |
| **The suit is whole with its arms:** sword in its sheath at the hip, shield on the back, held by a belt and a strap that are seen | the whole figure is shown so from the first clay on; in the hands they belong to armed clips ([card](Lessons/rig-hand-items-need-clips-made-for-them.md)) |
| Tack: saddle and bridle are two pieces with nodes of their own on one skeleton; both come off | |
| Hand items stand alone: origin in the middle of the grip, +Z to the working end, front -Y, metres | [grip](Lessons/export-grip-pivot.md) |

The concept shows the **whole** set, front and back, on the figure that will wear it, and is approved before the split. It is also the ruler of section 4.

## 2. Pictures of the parts

- Four views of each part (front, left, back, right), **each part on a plain mould of the body** in the rest pose, never floating: the mould gives the room for arm, neck and leg. Skill [reference-package](../.claude/skills/reference-package/SKILL.md).
- The four views must agree with each other before they are used: same number of lames, straps and rivets, same heights. Views that contradict each other cannot be met by any mesh; a shoulder plate was drawn with three lames in front and four behind.
- **A picture of one part gives its form, not its size.** It is drawn to fill its frame.

## 3. Highs

| Part | Made by | Why |
|---|---|---|
| Free form, ornament, leather, folds: helmet, glove, seat | the 3D generator, one part at a time | |
| **Regular plates:** lames, elbow and knee cops, shoulder and thigh plates, **a plain breastplate** | **script,** from the approved pictures: a sheet with thickness, a rolled rim, each lame under the one above | seconds instead of an hour, and it is open inside |
| Straps, girths, blankets, reins, flaps | built on the body, each on the calm layer beneath it | a generated strap never lies on what it holds ([layer on layer](Lessons/fit-each-worn-layer-is-built-on-the-layer-below-it.md)) |
| Skirts, coats, capes | pattern and drape ([Cloth-Guide.md](Cloth-Guide.md)) | |

- **A glove needs a high that has the whole leather hand in it.** A high with the metal and the cuff alone has no fingers that could be fitted.
- **A leather hand made from the hand of the body takes over the faults of its rest pose.** The little finger was turned 9 degrees inward at its first bone and 20 outward at the second, and bent deeper than the ring finger: in the glove it hung alone, like a thumb. Before a hand is shown, compare spread and bend of each finger with its neighbour in numbers and look at it from the back of the hand. The finger takes the bend of the ring finger and a small even spread; its joint at the palm stays.
- **An open plate comes back from the generator with a wall over the opening.** Look at the open side and from below before the long cleaning. Only a wall: cut it out and round the edges. Bands and folds on it too: build it by script, do not generate again ([card](Lessons/generation-an-open-plate-comes-back-walled.md)).
- **Polished metal in a picture is light, not form.** Two soft lights on a calm breastplate came back as two pectorals. Take the lights out of the grey views, or build the plate by script; judge it from the side ([card](Lessons/generation-soft-lights-of-a-picture-come-back-as-bulges.md)).
- **Steel has weight:** plate about 3 mm, a rolled rim of 6 to 7 mm with a fine groove inside it, rivets as domes, each lame stepped by its own thickness. A thin sheet with sharp edges was called cardboard.
- **Clay beside its picture, same camera, four sides,** before the part is placed anywhere. Count lames, rivets and straps.
- **Test the proportion now:** length against width of the high and of the picture. More than 5 % apart is a fault of the high and no scale can mend it. Cut a plain band out of a smooth zone and fair both walls over about 35 mm. A cuirass 10 % too long lost a band of 45 mm and was then right within 1.3 %.

## 4. Size first, contact second

1. **Read the scale from the approved picture of the whole figure** in millimetres per pixel: the sole and the top of the head or helmet, checked at eyes and knees.
2. **Write a table:** top, bottom and width of every part in metres. The part meets it within **2 % of the height of the figure**.
   **Make the table again after the contact step, on the seated pieces, before the join,** with what holds each piece and where both ends of its strap go. A suit went through to the paint with knee plates a quarter too small ([card](Lessons/fit-every-plate-is-measured-on-the-figure-before-the-join.md)).
3. **Only inside these limits does contact decide.** A solver that knew only the distance to the skin made a chest 20 % too wide and 40 % too long, with nothing through the skin ([card](Lessons/assembly-size-from-the-picture-before-contact-one-part-at-a-time.md)).
4. **The real body may be thicker than the drawn one.** Then the picture wins. The body under closed steel is hidden; it does not have to fit in. Only the **rims** count: neck, arm holes, waist, wrist. Nothing may come through there.
5. A stiff part only moves, turns and takes **one** scale, 8 % at most when it is seated. Beyond that the fault is in the high.
6. **A soft part can be too long for its place.** Measure its radius along the limb: the gather of a sleeve sat at 150 mm of the forearm and the cuff of the glove was 285 mm long, so one ran into the other. Move the gather along the limb and shorten only the plain zone of the cuff; folds and rims keep their size. One scale over the whole cuff was tried and was worse.
7. **A guide for depth and order:** the whole figure generated in 3D from its approved concept shows what lies over what and how far it stands off, also where no picture looks. It leans by the angle of the camera; stand it upright on the mannequin by head and heels. It is a guide to look at and measure, never a part of the set.

## 5. Dressing the figure

**All parts are right as highs, together on the figure, before any low is made.** A fault found after the low costs low, UV, bake and paint again.

- **One piece alone, layer by layer from the skin outwards.** The piece is put on only over what is already good; what is worn does not move, with one exception, the leather or cloth right under a plate that is narrower than it (below); the next piece begins when this one was looked at beside its picture. All pieces solved together, and several workers on one figure, failed for hours; the same cloth and leather, one by one, were right within one to three runs ([card](Lessons/assembly-size-from-the-picture-before-contact-one-part-at-a-time.md)).

| Layer | Pieces, in this order |
|---|---|
| 1 cloth | trousers, coat |
| 2 leather | boot, glove |
| 3 steel | breastplate, greave, knee plate, tasset, elbow, shoulder |
| 4 last | helmet, cape |

- **A machine puts it on.** Placing parts by typed numbers cost two evenings on one set and was refused twice. A person corrects only what the machine leaves over.
- **How a soft piece is put on:** body and worn pieces become one closed volume (distance field, cells of 5 mm, gaps up to 16 mm closed). A net of nodes about 30 mm apart, joined only where the mesh is joined, carries the piece: each node moves as stiffly with its neighbours as it can and is pushed out of the volume by 3 to 4 mm. About 40 s for a piece, and the folds stay whole; it is done on a copy, the approved high stays ([card](Lessons/fit-soft-piece-is-carried-by-a-net-out-of-one-closed-volume.md)).
- **A stiff part never bends.** It moves and turns until it lies on what is worn; its straps are soft and are drawn round the limb after the plate has its seat.
- **A plate narrower than the leather under it:** the plate settles 7 mm in, and the leather and cloth under it give way: they are drawn in to its inner wall, running out softly round its rims. Seen working on a greave over a boot.
- **A plate that hangs is hung, not seated.** An open skirt is a hollow shell to the distance field: the tassets settled inside the line of the skirt and dented it by 45 mm. Leave the upper edge at the belt and swing the plate out about it (5 degrees here) until it lies on the cloth; the dent under it runs out down to the hem, not in a step under the last lame.
- **A closed helmet:** draw one cut through the middle of head, helmet and breastplate. The visor has to lie before the face and the lowest lame outside the neck ring all round; a solver of contacts pushes the helmet back, and from the front that is not seen (it was 50 mm).
- **A strap made anew starts at the cut ends of the old one** and is the tightest line from one to the other round the limb, one for each height; the old one stood off the calf like a box.
- **A gather of cloth that lies where a plate has to sit** is slid along the limb first. Then everything that lies over that cloth is put on again, in order.
- **The lower piece ends inside the upper one:** cut 40 mm past the opening, the trouser leg in the boot, the sleeve in the glove. With the whole leg inside, the leather cracked over the hem. Skin inside boot and glove is not shown.
- **Cloth under a closed plate is cut 30 mm inside its rim and gathered to the opening** (a collar to .94 of its width). Cloth pushed onto the skin to make room gave a crushed coat, a skirt wrapped round each thigh and a glove like a paw. A skirt that stands in the way moves back as one piece.
- **A plate that guards a joint is seated by the bones, not by the picture:** middle on the joint, facing away from the inner bend, its strap through the bend. The front view showed an elbow plate on the side of the arm, and it was refused there twice.
- **A shoulder plate is built where it is worn,** round the line of the upper arm: a bowl over the ball of the shoulder, lames that go round more than half of the arm with 4 to 8 mm of air. A plate made loose and seated afterwards stood off the arm and carried the sleeve like a cushion. Built in place it stood right at the first try, 3 mm from the collar of the cape and 8 from the breastplate.
- **No lame is cut away and no plate is stretched to make it fit.** Where height and width ask for different scales the piece is built new. A thigh plate was right at the bottom and a quarter too short.
- **What ends under an edge is led under it:** cloth 7 mm under a rim of steel, a gathered panel 18 mm under a braided hem. Otherwise it comes out through the edge and the edge looks chewed.
- **Look at it with the body inside:** eight sides, from above and from below ([card](Lessons/assembly-a-piece-is-shown-only-with-the-body-inside-it.md)), then beside the approved picture. Zero crossings is no sign of a good fit.

### Layers, always in this order

| Zone | From the skin outwards |
|---|---|
| Wrist | shirt, sleeve, **glove** |
| Waist | trousers, **chest piece**, belt |
| Shin | trousers, **boot** |
| Neck and shoulder | shirt, chest piece, shoulder part of the cape, cape, helmet or hood |
| Mount | skin, **coat or wool**, blanket, felt, leather, rivets |

The order is fixed because nobody knows what a player combines. So a part is tested against **the room of its slot, not against another part**. Room from the skin *(trial)*: at the wrist a sleeve up to 8 mm, a glove 9 to 24; at the waist trousers up to 10, a chest piece 11 to 40; at the shin trousers up to 10, a boot 11 to 35;
at the neck a chest piece up to 14, a cape 15 to 35, a helmet from 36.

**Contact is measured from surface to surface,** not from boxes or centres. Tack stands on the wool or the coat, not on the bare animal: a saddle fitted to the skin sinks in or floats when the hair is there. A rider is judged seat against seat ([card](Lessons/animation-seated-figure-against-the-seat-surface.md)).

### The gate before the low

Nothing gets a low before all of this is written down ([card](Lessons/process-a-set-is-looked-at-piece-by-piece-before-the-low.md)). On the first set the gate was a look at the whole figure; two painted slots were lost.

1. **A table of every hard piece, on the figure:** width, height, height of the middle, ours against the approved view at one scale. Over 10 % or 2 cm goes back.
2. **What holds it:** both ends of every strap, and what each piece hangs from.
3. **A sheet for each piece alone:** four sides and three quarter beside its picture. The one who signs names what is wrong first.
4. **Bent:** elbow and knee at 90 degrees, arm raised, seat of a rider. No gap in the armpit, no plate in a plate.
5. **It is in the viewer in clay,** so that the owner can turn it while a change costs minutes. A piece made again replaces the old one there by itself, also when the old one was already painted.
6. **The one or two places that draw the eye** (badge, clasp, pommel): named and looked at alone, filling the picture. Under 1000 pixels across at the density of the slot: a high and a texture set of their own ([card](Lessons/low-the-ornament-everybody-looks-at-needs-its-own-texture-set.md)).

## 6. Low, levels, UV

- **One sheet for each part,** 4096: edges of the low run along every border of material; islands as in the skill [professional-uv](../.claude/skills/professional-uv/SKILL.md).
- **The levels of every part are made at once,** right after the low and before the bake: base, hair, tack, armour, hand item. A part without levels is found on the last day.
- **What the first level shows is in all of them** (strap, buckle, rivet row), smaller or painted, never missing. Compare them at the size at which they take over, about 400, 200 and 100 pixels.
- **What the first suit took** (triangles of the low; the levels are a half and about a quarter of it, more where two sheets lie close): boots 9,000 the pair, trousers 7,800, gloves 10,100 the pair, helmet 10,100, chest with coat and plates 19,700, cape 12,000, shield 4,900, sword with sheath and belt 6,700.
- Two sheets close together, a plate or a lining, may each move by less than half their distance in the levels, or the inner one comes through ([card](Lessons/low-two-sheets-close-together-stay-whole-in-the-levels.md)).
- **Keep a step that carries moved points through a finished low** (low, levels, bake file, weights) with sheet and maps kept: an edge can then be mended without a new paint. It is for millimetres, not for a new form.
- Both sides of thin cloth get the same cuts ([card](Lessons/low-two-sides-of-a-thin-cloth-keep-the-same-cuts.md)); refuse needle triangles, they open as black slits ([card](Lessons/low-level-close-up-slits-and-black-patches.md)). After each repair look again: a repair can make the next fault.

## 7. Bake and paint

- A part that swings, and a plate in front of another, prints no shade on what is behind it ([swing](Lessons/bake-swinging-pieces-print-no-shade.md), [plate](Lessons/bake-loose-plate-in-front-is-a-miss.md)).
- **Rivets, stones and strap ends are the black places of a bake:** the ray starts inside them. Rays of 4, 10 and 14 mm, hidden faces out of the copy for the bake ([card](Lessons/bake-a-ray-that-starts-inside-a-closed-body-prints-black.md)).
- **The materials are made once for the set,** each on the slot where it is hardest (steel on the greave, wool on the cape, leather on the boot), signed there, and then used unchanged by the others. A slot brings only its own masks. An improved steel means that the older slot is painted again, or the pieces do not look like one suit.
- **Steel is tuned to the lamp of the room** ([card](Lessons/painting-steel-is-tuned-to-the-lamp-of-the-room.md)): metal 1, bare tone, open plate at roughness .48 to .64, only rims and ridges down to .27.
- **Dry wool stays matt,** .74 to .96, and so falls under a floor of variation that was made for wet creatures; that is accepted for cloth, by name, and written down. An embroidery is laid as it is seen, not along the cloth ([card](Lessons/painting-embroidery-is-laid-as-it-is-seen.md)).
- **One neutral paint for each part, made to be dyed.** Other colours are hues, not further texture sets. At most four areas: cloth, leather, metal, trim, packed with [dye_mask_pack.py](../Pipeline/painting/dye_mask_pack.py). Rust, blood and other strong colours of their own stay outside the mask.
- Keep the ID picture with its legend, the layer stack and the masks. Without them no part can be dyed later.
- **Merged maps are planned, not built:** the engine is to pack the worn parts into one sheet, near at 4K and far at 2K. Until then every part keeps its own.

## 8. Weights and bones

- **A stiff part has one bone and one weight** ([card](Lessons/rig-stiff-pieces-get-one-weight-each.md)); a buckle on a strap too, or it bends by up to 15 %. Plates over a joint ride on helper bones, with a share of the turn of the limb and a stop at both ends: elbow and knee .5, shoulder .6 without the roll of the arm, thigh plate .95 without the roll, sheath .4, neck lames .5.
- **The weights of the body are looked at before clothes copy them,** with the arm rolled as far as the clips roll it; a fault in the shoulder of the figure is in every sleeve ([card](Lessons/rig-a-stiff-shoulder-shell-takes-the-whole-roll-of-the-arm.md)).
- **A sleeve bends round one ring** that goes with the half bone of the elbow together with its strap and plate; the girth alone does not show a strap that goes askew ([card](Lessons/rig-a-sleeve-bends-round-one-ring-that-carries-its-strap.md)).
- Cloth under plates takes the weights of the skin ([card](Lessons/rig-soft-layer-under-plates-takes-the-weights-of-the-skin.md)). A strap follows what it lies on; a rivet follows the helper bone of its strap.
- A cord keeps its radius **and** a margin ([card](Lessons/rig-cord-keeps-more-distance-than-its-own-radius.md)). Blanket and rein are formed for the gallop, not only for rest.
- **A worn part carries only the bones it uses,** their parents and the sockets, under the names of the base skeleton. UzToolbox `skin.trim`, one list for all levels, after the weights are accepted and before any export. A bridle went from 136 bones to 34 with 0 mm of difference in 117 clips; two saddles left untrimmed were over the limit alone.
  The engine joins by name. Its limit is 256 bones; keep a dressed figure under 240. The body keeps its whole skeleton.
- **The bones of the first suit:** boots 10, trousers 15, helmet 11, chest 22, gloves 53, cape 68, sheath 10; the dressed figure 154.
- **A cape is solved for clips of its own and again on a mount:** part of the movement of the body carries it ([card](Lessons/rig-cape-in-fast-clips-is-carried-by-the-body.md)); when the rider sits down it is thrown back once over the cantle.
- A load has bones of its own and comes off in a fall ([card](Lessons/animation-rigid-load-comes-off-in-a-fall.md)). The rest: skill [rig-and-clips](../.claude/skills/rig-and-clips/SKILL.md).

## 9. One mesh for every body

- **No second mesh for a race or sex.** Every body is written once as a light **fitting body** with the same points; a part is tied to it (`fit.ties`) and gets its shape on each body (`fit.shape`), as files or as morphs, in one or two seconds. UzToolbox, `docs/fitting.md` there.
- Cloth follows with 6 mm of air; a stiff part moves, turns and takes one scale, refused over 15 %.
- **Accepted when:** at most 0.2 % of the points in the skin, 1 % of a stiff part; plates bend 0; looked at in rest, walk, run and attack.
- What is covered is cut on the body, once for each part, never by pairs of parts: [Player-Character-Guide.md](Player-Character-Guide.md), section 4.

## 10. Showing it, and the engine

- **Each step of each part is seen in the viewer before the next one starts:** clay, on the figure, low, levels, bake, paint, weights. Its row comes with the order, says what is new and what is missing, and a refused trial leaves the list. **When a way of working is given up, all files it had put into the row leave in the same step:** a row that still held an old cape was judged as the new work. The row shows only pieces that were found good.
- **A small build goes into the engine early:** one part, one clip, with the trimmed bones. Bridles, skins and a held rein that met the engine on the last day brought back faults of the rig.
- A thing held in two ways (rein in the hand, rein on the neck) has two shapes in one mesh ([card](Lessons/engine-held-thing-in-two-shapes-lives-in-one-clip.md)).
- **The set is worn in the viewer as soon as weights exist,** on foot and on a mount, chosen from a list like a weapon. There the owner sees faults that no sheet shows: a waist wrung between two clips ([card](Lessons/animation-an-upper-body-over-other-legs-has-a-limit-of-turn.md)), a cape that flies forward, a shoulder that opens.
- Look at the dressed figure in every clip, then at each part taken off alone.

## 11. Not proven yet

| What | State | It is proven when |
|---|---|---|
| Plates put on by machine, over cloth and leather | All plates of one suit were laid on within an hour, one alone after the other. Contact was right; size, place and form of five of them were not, and were cured by hand-given numbers or a new build | plates within 10 mm and 3 degrees of the accepted place, nothing through at game framing, **and a second set without one typed value** |
| Cloth and leather put on by machine | Trousers, coat, boot and glove of one set stand beside their pictures, each alone over the one below, about 40 s a piece. The cut and the places of gather and cuff were still given by hand | the same second set |
| One mesh for each slot in motion | joined, painted, weighted and seen in walk, run, blows and on a mount; plates do not bend. With the arm raised one looked through the armpit; the mended coat was not yet seen in motion | arm raised and blow from overhead without a gap |
| Shoulder plate in the real clips | the third one, built in its place on the arm, stands beside its picture in clay; with the arm raised it was turned by a simple rule, not by the rig | seen in the clips, and the owner accepts it |
| Reading the sizes of the parts from the picture by machine | by hand until now | the table of section 4 comes out within 2 % |
| One mesh on every body | shown on a man, a woman, a neutral body and two **stand-ins** for a broad and a short race, with test armour. Open: real bodies of these races; helmets and gloves; room for ears, tusks, horns and hair; strap ends that wander up to 57 mm on wide bodies | a real set on real bodies |
| Any mix of parts (rooms of section 5, edges tucked under the next part, covered body removed) | a design with working numbers | 100 mixes drawn by lot on four bodies, under 5 % hidden triangles, and a second set that needs no change of the first |
| Skirts and capes on a moving figure in a mixed set | cloth works alone, not together with the shapes for other bodies | a run and an attack without cloth in the legs |
| A whole suit signed; merged maps; trimmed parts and the cloth of a cape in the engine | the first suit went to paint and weights and stands in the viewer; nothing of it was run in an engine | seen in the running engine |

When one of these passes, its line leaves this table and its number goes into the section above, in the same commit.

## 12. Before you say it is finished

0. The gate of section 5 is written down for every piece, with a date after its last change.
1. Every part stands within 2 % of the picture of the whole, and the figure looks like that picture from four sides.
2. Eight sides, above and below: no body at a rim, no plate in a plate, no crushed cloth.
3. All parts have all levels; each part taken off alone leaves no hole in the figure.
4. Bones of each part and of the dressed figure are in the report; plates bend 0.
5. Every part dyes in its areas and only there.
6. It was seen in the engine in motion.

## 13. What the first suit cost, and what the second one does otherwise

| Time | What happened | The second set |
|---|---|---|
| an evening and half a night | parts placed by typed numbers, refused twice | never; the machine of section 5 from the start |
| about 2 hours | all pieces solved together, by several workers | never; one piece alone |
| 1 hour | cloth, leather, steel, helmet one after the other: the figure stood | this is the way |
| 2.5 hours | low, levels and bake of eight slots | the same, after the gate |
| 2 hours | paint of eight slots, bones beside it | the same; steel, wool and leather are there |
| the rest of the morning | thigh, elbow, shoulder, knee plates and breast refused one by one; chest and trousers back to the high | the gate before the low, an hour at most |

**What made it good in the end:** one piece alone over what is already good, cloth to steel; plates by script with real thickness and rolled rims; each material made once for the whole suit and signed on its hardest slot; every sheet beside the concept and an accepted piece; and the owner turning the figure in the viewer, on foot and mounted, while pieces were still being made.

**Three habits that caused most of the lost time:** signing the whole instead of each piece; judging by contact, which a small plate in the wrong place passes; copying the place of a joint plate from a front view.

Cheap checks in [Gates/fit.md](Gates/fit.md), [Gates/assembled_high.md](Gates/assembled_high.md) and [Gates/coverage.md](Gates/coverage.md). How a single part is imported, placed and cut: skill [character-assembly](../.claude/skills/character-assembly/SKILL.md).
