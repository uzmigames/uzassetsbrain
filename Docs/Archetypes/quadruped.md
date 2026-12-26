# Playbook: quadruped

Recipe `quadruped` (`animal` for a plain animal) of `Pipeline/production/run.py`. Rig and clips: the quadruped scripts in `Pipeline/rig/`.

1. **Views.** All four legs apart, tail straight, hair out, fire and glow out: [generation-glow-becomes-a-surface](../Lessons/generation-glow-becomes-a-surface.md). When Meshy has to make the high, one 4K three-quarter picture: [generation-one-4k-view-beats-four-2k-views](../Lessons/generation-one-4k-view-beats-four-2k-views.md).
   - A long body makes the generator shrink the hind legs: [generation-long-body-perspective-shrinks-hind-legs](../Lessons/generation-long-body-perspective-shrinks-hind-legs.md).
2. **Low and UV.** Count the handles of every part first; chains, plates and skulls that touch are fused by the generator: [uv-handles-one-island-per-component](../Lessons/uv-handles-one-island-per-component.md).
3. **Paint.** A glow inside the body falls on what sees it: [painting-glow-is-cast-from-its-source](../Lessons/painting-glow-is-cast-from-its-source.md).
4. **Rig.** Ribs stay with the trunk, and upper arm and thigh own their column of skin; judge leg clips only after that: [rig-ribs-and-upper-limbs-keep-their-own-bone](../Lessons/rig-ribs-and-upper-limbs-keep-their-own-bone.md).
5. **Clips.**
   - Paws step, they never slide: [animation-paws-step-never-slide](../Lessons/animation-paws-step-never-slide.md).
   - Falls are simulated from the blow on and baked: [animation-falls-are-baked-physics](../Lessons/animation-falls-are-baked-physics.md).
   - Loose chains are ropes: [animation-limp-chain-is-a-rope](../Lessons/animation-limp-chain-is-a-rope.md).
   - Starts, stops and changes of gait are clips: [animation-passages-are-clips-not-blends](../Lessons/animation-passages-are-clips-not-blends.md); the joins share the solved pose: [animation-clip-ends-inherit-the-solved-pose](../Lessons/animation-clip-ends-inherit-the-solved-pose.md).
   - Several idles and attacks: [animation-variety-comes-from-the-blow](../Lessons/animation-variety-comes-from-the-blow.md).
6. **Engine.** [engine-animation-blueprint-and-control-rig-in-code](../Lessons/engine-animation-blueprint-and-control-rig-in-code.md), [export-clip-keeps-the-place-of-the-clip-before](../Lessons/export-clip-keeps-the-place-of-the-clip-before.md), [low-one-lod-maker-per-level](../Lessons/low-one-lod-maker-per-level.md). A blurred coat in a picture is streaming: [engine-blurred-coat-is-streaming-switched-off](../Lessons/engine-blurred-coat-is-streaming-switched-off.md).
7. **Fur.** A step of its own beside paint and rig (`Docs/hair.json` of the creature); long hair is left out of the high: [hair-cards-after-the-high](../Lessons/hair-cards-after-the-high.md).
