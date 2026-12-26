You are Astra. Image task (your role), opened by the production runner for the character **{character}**, stage body/concept_rest. Use the built-in image generation tool (use case: identity-preserve). Answer in English, numbered, and write only inside `{out}`.

## Inputs, in the order attached
1. The canonical concept of the character: identity, face, skin, build, proportions, hair. Its clothes and its pose are NOT to be reproduced.
2. Rest-pose render, front view, of the rigged base body (orthographic clay, the rest pose of Unreal's mannequin: elbows bent, forearms forward, palms inward and down, feet flat).
3. Rest-pose render, back view, same framing.
4. Rest-pose render, side view (from the character's left), same framing.

## Make exactly three images
Each one is the character of input 1 redrawn EXACTLY on the pose and framing of the matching render: the same arm angle, leg spacing, hand opening, head straight, the same height in frame and the same centring. Photoreal, neutral even lighting, no cast shadows on the body, plain uniform light-grey background, no props, no text, no frame.

- `{out}/images/front.png` on input 2 (front).
- `{out}/images/back.png` on input 3 (back): the back of the same character, consistent with the front in height, limb lengths and anatomy.
- `{out}/images/side.png` on input 4 (side): the left profile of the same character, consistent with the front.

Rules for the body:
- One plain opaque underwear layer only (fitted shorts; a plain top as well for a female character); no other garment, accessory or weapon. Skin, wounds, decay, scars and build exactly as the concept shows them; where the concept does not show a region (back, soles), continue its anatomy and condition plausibly and say so in the answer.
- Hands turned exactly as in the render of the same view; five fingers per hand, counted in the side view; feet flat on the floor.
  - FRONT VIEW - ARMS AND HANDS: the standard rest pose of Unreal Engine's mannequin, exactly as in the pose render. The arms stand 36 degrees out from the body. The elbows are bent 40 degrees, so both forearms come FORWARD, toward the camera, and look shortened. The palms look inward and down. Each hand is seen over its index-finger side, with part of its back: the thumb hangs straight down on the side of the body, with a wide open arch between it and the index finger; index, middle, ring and little finger are lightly curled and stand stepped one beside the other, all four of them visible. Not a fist, not a flat hand, no palm toward the camera, no fingers melted together.
  - BACK VIEW - ARMS AND HANDS: the standard rest pose of Unreal Engine's mannequin, exactly as in the pose render. The arms stand 36 degrees out from the body. The elbows are bent 40 degrees, so both forearms go FORWARD, away from the camera, and look shortened. The palms look inward and down. Each hand is seen over its little-finger side: the little finger is nearest, ring, middle and index finger stand stepped behind it, lightly curled; the thumb hangs down on the side of the body, seen past the hand. Not a fist, not a flat hand, no palm toward the camera, no fingers melted together.
  - SIDE VIEW - ARMS AND HANDS: the standard rest pose of Unreal Engine's mannequin, exactly as in the pose render. The upper arm hangs down; the elbow is bent 40 degrees, so the forearm goes FORWARD and the hand is in front of the hip, not beside the thigh. The camera sees the back of the hand: four lightly curled fingers side by side with a clear gap between every two, the thumb under them on the far side. The fingers are counted here.
- Hair cropped very short or shaved: the hair is built as a separate piece later, and hair fused into the generated skin ruins the scalp. No hair over the eyes, ears or neck.
- Keep the render's proportions for the pose only; the character's own build (thin, heavy, hunched shoulders) comes from the concept, applied to this pose.

## Output record
Write `{out}/images/refs.json`: for each image, the file, its pixel size, its sha256 computed from the saved bytes, the exact prompt you submitted and the input images used; plus `limits`: what the concept did not show and what you inferred. Use the largest native square size the tool returns; do not upscale.

## Rules
- Do not edit, move or delete any input. Do not post in the channel. No other files outside `{out}`.
- Answer: 1. what you generated and where, 2. the tool rejections or retries, 3. the regions you inferred, 4. anything that differs from the render's pose.
