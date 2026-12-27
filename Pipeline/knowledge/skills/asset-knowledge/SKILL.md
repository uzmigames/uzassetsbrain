---
name: asset-knowledge
description: Looks up what was already learned about making game assets - references, 3D generation, retopology, low poly, UV, bake, painting, hair, cloth, rig, weights, animation, LODs, Unreal, levels, work with several agents. Use before starting such a stage, and as soon as a model, texture, hair, rig, clip or export looks wrong, before guessing at the cause.
---

# Asset knowledge

The server `knowledge` holds one card for every mistake that was made and paid for, and the guides and skills of the pipeline, chapter by chapter.

1. **Before a stage:** `contents` once, then `read` with `{"ids": ["checks-bake"]}`: the page `checks-<stage>` (bake, rig, painting ...) and, for a creature, `archetype-<kind>`.
2. **When something looks wrong:** `search` with `{"query": "..."}`. Always in English, whatever language the user speaks: the symptom in the words of the trade, then the probable cause. "dark line along the UV border after the bake, padding too small or cage misses the high".
3. Take the one or two titles that fit and `read` them in one call: `{"ids": ["...", "..."]}`. Nothing fits: once more with other words for the same thing, then go on without it and say so.
4. A number in a card belongs to the piece it was measured on. Take the method and measure your own piece. `cause: hypothesis` and `fix: pending` mean what they say.
5. Paths such as `Pipeline/uv/...` are scripts of https://github.com/uzmigames/uzassetsbrain. Without a clone of it, do what the script does by other means, or offer the clone to the user.

Tell the user in their own language what was found, and name the id of the card.
