# Playbook: winged biped

Recipe `winged_biped` of `Pipeline/production/run.py` (`winged_humanoid` for an upright body with two arms and two wings). Wings straight and fully open in the rest pose.

1. **Wing.** The reference shows the skin without holes and without a torn edge. On the low every gap between two struts is one open sheet; holes and torn edge are an opacity map: [geometry-wing-is-one-sheet-per-gap](../Lessons/geometry-wing-is-one-sheet-per-gap.md).
2. **Fold.** Write the folded pose as angles before the first weight; neighbouring rods keep their order: [rig-lay-the-wing-fold-out-as-angles-first](../Lessons/rig-lay-the-wing-fold-out-as-angles-first.md).
   - The membrane moves as a taut skin that gives a few centimetres, not as soft cloth: [rig-wing-membrane-is-taut-cloth](../Lessons/rig-wing-membrane-is-taut-cloth.md).
   - A wing of feathers cannot fold as one skin; it exists twice: [rig-feathered-wing-exists-twice](../Lessons/rig-feathered-wing-exists-twice.md).
3. **Paint.**
   - A membrane needs high roughness, or it looks like plastic: [painting-wide-thin-sheet-is-rough](../Lessons/painting-wide-thin-sheet-is-rough.md).
   - Every sculpted scale has its own tone: [painting-one-tone-per-sculpted-scale](../Lessons/painting-one-tone-per-sculpted-scale.md); lips and furrows are found in metres: [painting-relief-by-real-size](../Lessons/painting-relief-by-real-size.md).
   - Gloss stays out of fine masks: [painting-white-specks-are-fine-gloss](../Lessons/painting-white-specks-are-fine-gloss.md).
4. **Clips.** Contacts are measured with the winding number of trunk and limbs, without the open sheets: [rig-contact-measure-on-open-skin](../Lessons/rig-contact-measure-on-open-skin.md). Joins share the solved pose: [animation-clip-ends-inherit-the-solved-pose](../Lessons/animation-clip-ends-inherit-the-solved-pose.md).
5. **Export and engine.** Clear the pose before each clip, or a hover ends on the ground: [export-clip-keeps-the-place-of-the-clip-before](../Lessons/export-clip-keeps-the-place-of-the-clip-before.md). A death in the air is tested in the air: [engine-animation-blueprint-and-control-rig-in-code](../Lessons/engine-animation-blueprint-and-control-rig-in-code.md). LODs: [low-one-lod-maker-per-level](../Lessons/low-one-lod-maker-per-level.md).
