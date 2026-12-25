You are Codex. Image task (your role), opened by the production runner for the character **{character}**, stage body/concept_rest. Use the built-in image generation tool (use case: identity-preserve). Answer in English, numbered, and write only inside `{out}`.

## Inputs, in the order attached
1. The canonical concept of the character: identity, face, skin, build, proportions, hair. Its clothes and its pose are NOT to be reproduced.
2. Rest-pose render, front view, of the rigged base body (orthographic clay, A pose, arms clear of the torso, fingers apart, feet flat).
3. Rest-pose render, back view, same framing.
4. Rest-pose render, side view (from the character's left), same framing.

## Make exactly three images
Each one is the character of input 1 redrawn EXACTLY on the pose and framing of the matching render: the same arm angle, leg spacing, hand opening, head straight, the same height in frame and the same centring. Photoreal, neutral even lighting, no cast shadows on the body, plain uniform light-grey background, no props, no text, no frame.

- `{out}/images/front.png` on input 2 (front).
- `{out}/images/back.png` on input 3 (back): the back of the same character, consistent with the front in height, limb lengths and anatomy.
- `{out}/images/side.png` on input 4 (side): the left profile of the same character, consistent with the front.

Rules for the body:
- One plain opaque underwear layer only (fitted shorts; a plain top as well for a female character); no other garment, accessory or weapon. Skin, wounds, decay, scars and build exactly as the concept shows them; where the concept does not show a region (back, soles), continue its anatomy and condition plausibly and say so in the answer.
- Five separate fingers per hand with visible gaps, as in the render; feet flat on the floor.
- Hair cropped very short or shaved: the hair is built as a separate piece later, and hair fused into the generated skin ruins the scalp. No hair over the eyes, ears or neck.
- Keep the render's proportions for the pose only; the character's own build (thin, heavy, hunched shoulders) comes from the concept, applied to this pose.

## Output record
Write `{out}/images/refs.json`: for each image, the file, its pixel size, its sha256 computed from the saved bytes, the exact prompt you submitted and the input images used; plus `limits`: what the concept did not show and what you inferred. Use the largest native square size the tool returns; do not upscale.

## Rules
- Do not edit, move or delete any input. Do not post in the channel. No other files outside `{out}`.
- Answer: 1. what you generated and where, 2. the tool rejections or retries, 3. the regions you inferred, 4. anything that differs from the render's pose.
