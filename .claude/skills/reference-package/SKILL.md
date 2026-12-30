---
name: reference-package
description: Process for making the pictures of a new creature, character or piece of equipment before any 3D - the concept, the rest pose, the four matching views, the same four in unpainted clay for the 3D generator, the views without hair, the views board, and, for a character whose equipment comes off, the parts sheet and the views of each part. Use when starting the references of a new creature or character, when generating or correcting a view, when an outside picture has to become a reference, or when a part is prepared for the 3D generator.
---

# Reference package

Expected: 45 minutes for a closed creature, up to 1.5 hours with separate parts, 3 at most. One generation and at most one correction per view. A flaw that is only seen up close does not hold the package: the pictures have to make modelling possible, not be perfect.

What the generator does not see it invents, and what the pictures say differently from each other it averages into mush. Everything here serves that: **the same subject, the same pose, the same light, four true views.**

## Rules of every step

- **The owner approves the pictures before any 3D generation,** in colour, before they are turned into clay. Only the ordered picture is made; variants and sets are proposed, not made.
- **Every picture is made by GPT, never by a 3D service.** Two ways, both on the owner's own ChatGPT account:
  - one picture: `python Pipeline/generation/generators_3d.py gpt-image [--ref A.png --ref B.png] --prompt-file P.txt --out DIR [--aspect 1:1|2:3|3:2]` (the local 9Router); the picture is `DIR/image-0.png`, its record lies beside it;
  - a whole package in one session: `python Pipeline/mcp/codex_run.py --scope <Concept folder> --prompt BRIEF.md --image A.png --image-gen --reference-prep --timeout-min N`.
  - Both down: use the paid way the owner has already allowed (the rules of the project name it, its command and its limit) and report what it cost; without such a permission, say so at once and name the ways out. The owner may also bring pictures of their own.
- **One picture per generation, one correction per view.** The failed first one stays as `<name>-attempt1.png`; there is no third.
- **Work in parallel where nothing depends on anything:** the concept, then the front of the rest pose, one after the other; from there all other views at once, one session per picture, and the views of the parts, one session per part. Two sessions never write the same file.
- **Look at every saved picture yourself** against the brief and beside its neighbours, before you show it.
- **Folders:** pictures in `Creatures/<Family>/<Name>/Concept/` (parts in `Concept/Parts/<piece>/`), an outside picture unchanged in `Concept/source/`, drafts and briefs in `Temp/`. Beside each kept picture `<same name>.prompt.md` with the exact text and the pictures that went in.

## 1. Before the first picture

- **Ask the owner once: is the equipment split from the body, or is it one model?** A monster that never undresses is one model. Hand items, saddles and tack are always separate.
- **Decide the hair now.** Hair, beard, mane, tail tuft, fur or feathers made as cards or groom are left out of every generation view and are written in `Docs/hair.json` of the creature; a generator turned a mane and a tail into melted sheets. Only fixed, stylised, sculpted hair may be generated.
- **Real references first** (30 minutes): photographs of the real animal, body, garment or thing, side, front and back, several individuals. Measure the ratios that carry the form, give them to the prompt, and measure the approved views against them. A drawn board can be wrong in
  its heights: card [reference-heights-from-a-survey-before-the-fit](../../../Docs/Lessons/reference-heights-from-a-survey-before-the-fit.md).
- Choose the size class (`AGENTS.override.md` section 3) and the archetype ([Docs/Archetypes/](../../../Docs/Archetypes/)).

## 2. The concept

- Text: [Docs/Concept-Prompt-Base.md](../../../Docs/Concept-Prompt-Base.md); the art direction and the long rules: [Docs/References-3D-Normalizer.md](../../../Docs/References-3D-Normalizer.md). Output `<Name>-01-Front-v1.png` (or `-01-ThreeQuarter-`).
- **Standard of every picture:** plain uniform light-grey ground, soft neutral studio light with gentle fill, hardly any contact shadow, level orthographic-like camera, one subject, whole, with margin.
- **A mount gets two concept pictures, and the owner approves them side by side:** the bare creature, and the same creature from the same camera with its saddle, bridle and reins and the project's own mannequin riding it. From the creature alone nobody can tell whether it is a
  good mount: whether there is a place to sit, whether the size is right, whether the neck leaves the hands free. The bare concept is the first input picture, the mannequin's the second, the height of rider and seat stands in the prompt in centimetres. Views and clay stay without
  saddle and rider. In the package it is `"equipped": {"mounted": ...}`.
- **Before it is shown, lay it beside the previews of two approved pieces:** weight of the bones, wear, saturation, hair, horn. Card [reference-concept-beside-the-approved-pieces](../../../Docs/Lessons/reference-concept-beside-the-approved-pieces.md).
- An older approved design is made again from its own text, not designed anew.
- **An outside picture** (a friend's, a client's, from the internet) is the source of the identity, never the reference itself. Keep it unchanged, and make the concept from it in the standard above: its design, style and proportions, not its background, light or pose. Card
  [reference-outside-image-normalize-first](../../../Docs/Lessons/reference-outside-image-normalize-first.md).

## 3. The rest pose, from the front

Input: the approved concept (the authority for everything but the pose) and the authority of the pose. Only the limbs move; garments hang from them. Output `<Name>-02-APose-Front-v1.png` (`-02-Rest-Front-` for other bodies).

| Body | Rest pose |
|---|---|
| Humanoid | the rest pose of the engine's own mannequin, to the degree: elbows bent 39, forearms 40 degrees forward, palms inward and down, every finger free. Not a straight arm beside the body, not a 45-degree A, not a T |
| Quadruped | natural stance, four legs planted and apart, head level, tail straight back |
| Winged | wings open far enough to show root, bones and membrane, never crossing the body |
| Tails, serpents, tentacles, every chain of bones | straight and fully open, never curled or folded; the motion comes from the rig |
| Many legs | every leg visible from root to tip; count them in the picture |

- **The pose is traced, never described:** the first input of every rest view is a render of a body that stands in the engine's own rest pose, seen from the same side; the block of the view goes into the text whole. Never ask the front or
  back view for gaps between the fingers: the picture model then turns the palm to the camera. Texts to copy: [Concept-Prompt-Base](../../../Docs/Concept-Prompt-Base.md), section 6; card [reference-hands-seen-from-the-edge](../../../Docs/Lessons/reference-hands-seen-from-the-edge.md).
- **No hand item in the hand,** and nothing that crosses the body.
- **A body that already exists** (a base the character will sit on) is the authority of the pose itself. Draw it in its rest pose, orthographic clay, from the front, back, both sides and three quarters, and give the matching render with every view. `python Pipeline/production/concept_rest.py --out DIR --character NAME --ref CONCEPT.png --rest-front F.png --rest-back B.png --rest-side S.png`
  makes three views that way. A pose described in words ("45 degrees") gave arms far above those of the base, and every sleeve and both hands paid for it. Card [reference-apose-from-metahuman-base-renders](../../../Docs/Lessons/reference-apose-from-metahuman-base-renders.md).
  - Check it as an overlay on the render of the base, at one scale (soles and eyes): an arm off the axis, a cuff short of the wrist, unequal sides or another size of head or foot costs one correction.

## 4. The four views

From the approved rest pose make the **left, back and right**, and, for people to look at, a front three quarters. The camera goes round the same posed subject; input is always the approved front and the concept, never the text alone. Output `<Name>-02-APose-{Left,Back,Right,ThreeQuarter}-v1.png`. Text to start from: section 11 of the
[normalizer](../../../Docs/References-3D-Normalizer.md).

- **Left and right are the creature's own.** Its left side is seen with the nose toward the viewer's left, its right side with the nose toward the viewer's right.
- **A side is a true profile.** When a buckle or the breadth of the chest shows, it is an oblique view and a defect.
- **What is not equal on both sides keeps its side.** No mirroring.
- **Hands show opposite sides in opposite views:** the thumb edge in front, the little-finger edge behind. A back view with the thumb in front is a copy of the front. Nails are only on the back of the hand.
- **Counts are the same in all four:** legs, fingers, horns, straps, tentacles. Say them in words in the text and count them in the picture. When a leg hides behind another, change that one place; the text alone does not make it visible.
- Same height in the frame, same proportions. `python Pipeline/generation/measure_figure.py FRONT.png BACK.png` compares two figures by numbers.

**Views board:** `python Pipeline/generation/reference_views_board.py OUT.png "FRONT=..." "3/4=..." "LEFT=..." "BACK=..." "RIGHT=..."` puts them at one height on one ground line; nothing is generated or retouched. Show it to the owner; build it again after each correction.

## 5. The owner says yes, then clay

The approved front, left, back and right go once more through GPT, each with its coloured view: an unpainted sculpture in one matte light grey, **the outline untouched**, only the colour taken away, stains and shadows gone. A generator reads painted stripes and shadows as form; in clay it cannot. **Nothing is added or deepened:** asked for "deep and crisp", the picture model drew veins and ribs, and the generator cut them deeper still (card [reference-clay-view-only-takes-the-colour-away](../../../Docs/Lessons/reference-clay-view-only-takes-the-colour-away.md)).

- Output `<Name>-03-Clay-{Front,Left,Back,Right}-v1.png`. The text that works, and the commands of the generation: [Pipeline/generation/local3d/README.md](../../../Pipeline/generation/local3d/README.md), "Make the high of a creature".
- Lay the clay over the coloured view: the same outline, the same size in the frame, the same fingers, the same depth.
- **Measure, in colour before the owner sees them and again in clay:** `python Pipeline/generation/local3d/view_check.py --views FRONT BACK LEFT RIGHT`. The back is as wide as the front (0.94 to 1.06), the clay as its colour view (0.95 to 1.05); outside of it the wrong view is made again. Card
  [views-front-and-back-one-width](../../../Docs/Lessons/views-front-and-back-one-width.md).
- **Before the generation, the plan of the parts:** the head always apart, then what is ornate, thin or small in the whole. Four views for each part from the approved ones, filling the frame, then clay; the owner sees them in one sheet, colour and clay, with the gain in pixels and the
  minutes. A blown-up crop is too soft. Rule and checks: [Production-Spec](../../../Docs/Production-Spec.md), step 1b. This is not the parts sheet by game slot of the next section.
- **A mouth that opens in any clip is drawn open** in the head's four views, jaw down about 30 degrees, and its inside gets pictures of its own (card [references-a-mouth-that-opens-is-generated-open](../../../Docs/Lessons/references-a-mouth-that-opens-is-generated-open.md)).
- **Two measures on the pictures before the generation:** the clefts of every foot at the same place in front and side view (card [generation-views-that-disagree-about-a-cleft-give-a-third-claw](../../../Docs/Lessons/generation-views-that-disagree-about-a-cleft-give-a-third-claw.md)); a part made apart as wide at its seam as the whole is there (card [assembly-a-head-made-apart-needs-the-neck-of-the-body](../../../Docs/Lessons/assembly-a-head-made-apart-needs-the-neck-of-the-body.md)).
- **Direct3D-V3 1.1 takes these four.** TRELLIS.2 takes one picture and comes second; a paid service comes last, and only when both were not enough. When a paid service is used, one picture at its highest resolution gave more than four at a lower one: card
  [generation-one-4k-view-beats-four-2k-views](../../../Docs/Lessons/generation-one-4k-view-beats-four-2k-views.md).
- **The face gets few pixels** in a picture of the whole creature (about 110 across). It is the first place to look at in the high; the eyes become separate spheres anyway.

**Pre-high,** beside the approval and never longer than 15 minutes: the volumes of the creature at true size, simple shapes by script in flat colours of the concept, `Docs/sketch/sketch.glb`, shown in UzCatalog until the high replaces it. The high neither waits for it nor is made from it. **One look before the owner sees it:** closed shapes (`python Pipeline/generation/glb_check.py --sketch FILE.glb`: under 1 % open edges, not on its side), then a picture from the side and from the front; what a person would take for a broken model is mended first. Its label calls it a sketch.

**Several small creatures in one paid generation:** only for simple ones up to 2 m, three at most, each filling its own cell with wide background between them, all from the same three-quarter view. They share the detail of one generation, and it shows: an ox had 110,000 triangles among six and 756,000 alone. A big or detailed one goes alone.

## 6. Separate parts

Only for a character whose equipment comes off in the game. The parts of a closed creature are another thing: section 5, plan of the parts.

1. **Parts sheet.** One picture with every part apart at one scale, split by **game slot**: head with neck, hands; helm (a hood is a helm); one body garment, or trousers and chest, with its inner layers, belt and neck accessory; footwear with socks or wraps; each hand item. No couplers on belts. The sheet fixes the grouping and the
   proportions; it has too few pixels to be a source of quality. The owner approves the grouping. Output `<Name>-03-Parts-Sheet-v1.png`.
2. **Views of each part:** front, back, left, three quarters, in the frame of the character and in the way it is worn. Inputs: first the full views of the character (look, material, quality), last the crop of the sheet (only which elements belong to the part). Garments on an invisible body, sleeves in the A-pose; a hand item upright with a
   frame of its own (a book: front cover, back cover, spine).
3. **Pairs are one part:** both hands, both boots, both bracers together, at their A-pose places, made by editing crops of the A-pose views. If that fails twice: one side from its own views, the other its mirrored copy.
4. **Hands and gloves have views of their own,** the hand filling most of the frame, open, fingers spread, thumb apart, four orthographic views. Count five digits on a human hand after the generation. A chest piece with gloves shows them in its views, or the generator invents hands with four fingers. When the base has good hands, use those and
   generate none.
5. **Plain cloth.** A garment is one clean layer outside everything it must not wrap, with plain surfaces and closed edges. Lace became bumps and slits, a frayed hem became drips. Pattern, fray and wear are painted later; a small item that melts into the cloth (a brooch) becomes its own part. Card
   [generation-meshy-plain-cloth-detail-in-paint](../../../Docs/Lessons/generation-meshy-plain-cloth-detail-in-paint.md).
6. **Glow is not a surface.** Flames, halos and light drawn round a part come out as solid lumps; leave them out. Card [generation-glow-becomes-a-surface](../../../Docs/Lessons/generation-glow-becomes-a-surface.md).
7. **A cape is two parts:** a shoulder piece and a panel that hangs from it, each cut from the A-pose views as worn.
8. **Split where the rig splits:** what must move by itself is a part of its own. Card [generation-split-by-rig-unit](../../../Docs/Lessons/generation-split-by-rig-unit.md).

Then the parts are put together: skill [character-assembly](../character-assembly/SKILL.md).

## 7. Colour ID, when the regions are hard to see

For parts with many materials one more edit per view: the same outline, every material one flat colour on black, with a legend. It only **proposes** which material a region has: the labels are made on the high from its creases (skill [pbr-painting](../pbr-painting/SKILL.md)). Painting the ID over a clay render of the high itself fits exactly:
`Pipeline/creature/region_views.py` draws the views and writes their cameras, `Pipeline/creature/map_labels.py` puts the colours back onto the faces.

## 8. Register and generate

`python Pipeline/production/run.py references` registers the approved package; `run.py --help` explains the options. Then the high: step 2 of [Docs/Production-Spec.md](../../../Docs/Production-Spec.md).

## Check before you show

- [ ] One subject, one view, whole, plain ground, no effects, no text
- [ ] The identity of the concept: face, proportions, materials, colours
- [ ] Four true views of one pose; sides not swapped, nothing mirrored
- [ ] Counts equal in every view; hands open, gaps between the fingers in the side views
- [ ] No hair that will be cards or groom; no hand item in the hand
- [ ] Tails, wings and chains straight and open
- [ ] Every garment can be named and could be sewn
