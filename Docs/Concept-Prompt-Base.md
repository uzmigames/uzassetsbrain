# Concept prompt base

The text for the first concept picture of a creature or character. Replace every `[FIELD]`, delete the blocks that do not apply, and send the result as one prompt. The art direction behind it: [References-3D-Normalizer.md](References-3D-Normalizer.md). What comes after the concept: skill [reference-package](../.claude/skills/reference-package/SKILL.md).

The fields `[GAME]`, `[SETTING]`, `[TONE]` and `[CAMERA]` belong to your project: write them once and keep them the same for every asset. Example: "a fantasy role-playing game", "a grounded medieval world of stone, wood and iron", "mature and restrained", "a high isometric camera".

## 1. The prompt

```text
Use case: realistic 3D [character / creature] asset reference (design concept) for [GAME], seen from [CAMERA].
Create one design reference image of an ORIGINAL [character / monster] for [SETTING]. Tone: [TONE]. Sharply resolved realistic 3D game-character render, the quality of a sculpted and hand-painted AAA model; not an illustration, painting, cartoon, anime, miniature or cinematic scene. Do not reproduce any character of an existing game, film or book, and no real person's likeness.

ATTACHED IMAGE: [what the reference is]. Take from it ONLY [face / palette / wing colour / render finish / background and light]. Do NOT copy [body / pose / clothing / head].

SUBJECT: [NAME], [one sentence: what it is, its role, how it threatens or helps]. [For a person: an adult, about NN years old.] Height [NNN] cm[, wingspan NNN cm].

SILHOUETTE (most important, it must read from far away as a black shape): [posture and mass]. Recognised at first glance by [two to four signs].

HEAD AND FACE: [skull or face shape, eyes, mouth, ears, expression].
HORNS: [count, where they start, curve, surface].
HAIR: [length, colour, how it falls].
FIGURE: [build and proportions]. Hands with exactly [five] fingers each, [nails or claws].
WINGS: [count, bones, membrane, edges, how open], clearly separate from the arms and the head.
TAIL: [count, length, tip shape, side of the frame], clearly separate from the body and the clothing.

CLOTHING: a real outfit that a costume maker could cut and sew, every piece recognisable, with visible seams, hems, buckles and lacing. Materials: [cloth, leather, metal].
- [Piece 1: type, cut, material, colour, how it closes]
- [Piece 2]
- [Footwear]
- [One accent: brooch, belt, buckle]

HAND ITEM: [item, material], held in the [right / left] hand, on the [LEFT / RIGHT] side of the frame, fully visible from end to end and never crossing the body.
GLOW: [the one place that glows, and its colour]. Nowhere else glows.
POSE: standing, [attitude], weight on [feet], looking [where].

VALUE GROUPS: [lightest area, where the eye goes first]; [middle group]; [dark group]; [one small accent]. Large quiet forms, few details, clear silhouette from far away.

VIEW: three-quarter front view from the subject's left side, [face turned to the camera / head toward the LEFT of the frame]. Level camera at chest height, long-lens orthographic-like look with minimal perspective.

PRESENTATION: ONE subject, ONE view, ONE image. The complete subject with every tip (horns, wings, tail, feet, hand item) inside the frame with comfortable margins, every limb readable against the background. [Square / Landscape 3:2] frame. Plain uniform light-grey studio background and floor, soft broad neutral studio lighting with gentle fill, evenly exposed readable volumes, minimal soft contact shadow, uniform sharp focus. No flames, smoke, sparks, bloom, fog, particles or blood on the floor. No scenery, pedestal, text, labels, logo, watermark, border, collage, depth of field or motion blur.
```

## 2. A block for a family

When several creatures belong together, write one block for all of them and put it after `HEAD AND FACE` every time. It fixes the common look in **three clear groups of value** and one accent; the bodies stay different.

```text
FAMILY LOOK, in three clear value groups: (1) DARK: [material, surface, matte or wet]; (2) PALE: [material, what is seen in it]; (3) COLOUR: [the one strong hue, and on which parts]. Desaturated palette; [one accent and its place] is the single saturated accent, never spread over the body.
```

Attach the picture of an approved member of the family for the finish and the palette only, and say so.

## 3. What made a prompt fail or work

- **Say what to take from an attached picture and what not to copy.** Otherwise the body, the pose or the clothing comes along.
- **Name garments by their real type and cut.** "A gown grown from wing membrane" was refused: clothes that do not exist.
- **Give one shape** to the tip of a tail and to the edge of a wing ("flat spade-shaped tip", "clean scallops, not torn").
- **Measures as ratios,** taken from real references before the prompt: "the head from poll to lip is two fifths of the height at the withers", not "a noble head".
- **State counts in words** ("EXACTLY SIX, in three pairs") and count them in the result: six tentacles were asked for, five came.
- **One glow only,** with its place named.
- **The hand item stays apart from the body:** it becomes a separate piece in 3D.
- **Long hair is fine in the concept.** It leaves the views of the 3D generation and is made afterwards as cards or groom.
- **Vary the body, not the skin.** The same humanoid with other clothes, colours or effects is not a new creature.

## 4. Generate and save

```bash
python Pipeline/generation/generators_3d.py gpt-image --ref "<reference.png>" --prompt-file "<prompt.txt>" \
  --out "Creatures/<Family>/<Name>/Temp/concept/<run>" --aspect 1:1
```

GPT through the local 9Router, on the owner's own ChatGPT account; never a 3D service for a picture. `--ref` may be repeated or left out; `--aspect` is 1:1, 2:3 or 3:2.

- Picture: `Creatures/<Family>/<Name>/Concept/<Name>-01-ThreeQuarter-v1.png`, saved as it came. Never overwrite a version.
- Record beside it, `<same name>.prompt.md`:

```text
# <file>.png: record of the generation
Status: proposal, waits for the owner's choice.
What the owner asked for: <in one or two sentences>
What changed from the version before: <...>
Tool, model, settings; input pictures; size of the output
## Exact prompt
<the full prompt>
```

## 5. Check before showing

- [ ] Counts: fingers, horns, wings, tail, straps
- [ ] Every tip inside the frame; one subject, one view
- [ ] Silhouette recognisable when the picture is as small as a thumbnail
- [ ] Every garment can be named and could be sewn
- [ ] Hand item whole and apart from the body
- [ ] Plain background, no effects, one glow at most

## 6. The rest pose of a humanoid: Unreal's own, always

The A-pose of every humanoid is the reference pose of the engine's own mannequin, not an A-pose in general: the fingers are rigged and every clip is retargeted from it. It is never described from memory. Two things go into every request of a rest view, front, back or side:

1. **The pose render of that view** as the first input picture: a body of your own that stands in that pose, measured against the skeleton of the engine's mannequin, 3 degrees off at most.
2. **The block of the view** below, whole.

What a picture made from words gets wrong: straight arms beside the body. In the real pose the elbow is bent 39 degrees and the forearm comes 40 degrees forward; the palm looks 49 degrees down from the horizontal; neighbouring fingers stand 6 to 8 degrees apart and are bent 15 to 21, the thumb 26 degrees from the index finger. A front view hides the forward part, so the side view is always made and always looked at.

```text
FRONT VIEW - ARMS AND HANDS: the standard rest pose of Unreal Engine's mannequin, exactly as in the pose render. The arms stand 36 degrees out from the body. The elbows are bent 40 degrees, so both forearms come FORWARD, toward the camera, and look shortened. The palms look inward and down. Each hand is seen over its index-finger side, with part of its back: the thumb hangs straight down on the side of the body, with a wide open arch between it and the index finger; index, middle, ring and little finger are lightly curled and stand stepped one beside the other, all four of them visible. Not a fist, not a flat hand, no palm toward the camera, no fingers melted together.

BACK VIEW - ARMS AND HANDS: the standard rest pose of Unreal Engine's mannequin, exactly as in the pose render. The arms stand 36 degrees out from the body. The elbows are bent 40 degrees, so both forearms go FORWARD, away from the camera, and look shortened. The palms look inward and down. Each hand is seen over its little-finger side: the little finger is nearest, ring, middle and index finger stand stepped behind it, lightly curled; the thumb hangs down on the side of the body, seen past the hand. Not a fist, not a flat hand, no palm toward the camera, no fingers melted together.

SIDE VIEW - ARMS AND HANDS: the standard rest pose of Unreal Engine's mannequin, exactly as in the pose render. The upper arm hangs down; the elbow is bent 40 degrees, so the forearm goes FORWARD and the hand is in front of the hip, not beside the thigh. The camera sees the back of the hand: four lightly curled fingers side by side with a clear gap between every two, the thumb under them on the far side. The fingers are counted here.
```

## 7. The clay views

The clay view takes the colour away and nothing else. Never "sculpted deep and crisp", "every muscle", "raised veins": the generator cuts what it is shown deeper still. Lay each clay view beside its colour view before a generation. The whole text: [local3d](../Pipeline/generation/local3d/README.md), "Make the high of a creature". Its core:

```text
TASK: take only the COLOUR away. The very same object in one single matte clay, a neutral MEDIUM GREY without any colour. The form stays exactly as deep, as soft and as calm as the picture shows it: nothing deeper, nothing sharper, nothing added; no rib, vein, furrow or line that the picture does not show.
```
