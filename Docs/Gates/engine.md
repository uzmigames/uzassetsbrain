# Checks: engine

`Pipeline/engine/engine_check.py` imports and measures, `Pipeline/engine/ue_creature_live.py` builds the folders of the creature.

What went wrong here before, and how to see it in time. The cheap checks come first; an expensive one is run only when what it depends on has changed. The card holds the cause and the cure. A new card adds its line here.

| Cost | How | What to look at | Card |
|---|---|---|---|
| cheap | measure | hexapod_clips.measure(): leg_in_head_mm, leg_in_neck_mm, leg_in_sac_mm and leg_in_leg_mm on every frame of every clip, limits in judge() | [animation-arachnid-with-a-sac](../Lessons/animation-arachnid-with-a-sac.md) |
| cheap | measure | every clip of the finished file, four moments a frame: how deep the surface of the chain lies in the skinned body | [animation-chain-against-the-whole-body-between-frames](../Lessons/animation-chain-against-the-whole-body-between-frames.md) |
| cheap | measure | motion_continuity.py passage(): largest change of speed of a joint per frame and slide of a standing paw through every change of the Blueprint, at several moments of the clip that is left | [animation-passages-are-clips-not-blends](../Lessons/animation-passages-are-clips-not-blends.md) |
| cheap | measure | judge() on a passage: same pose and at most 1.0 m/s of difference in speed at both joins, no jolt away from a contact, no more than 2 still frames | [animation-passages-are-clips-not-blends](../Lessons/animation-passages-are-clips-not-blends.md) |
| cheap | measure | the set holds four idle breaks, one death with its death_start and five attacks; judge() passes on all of them | [animation-variety-comes-from-the-blow](../Lessons/animation-variety-comes-from-the-blow.md) |
| cheap | measure | distance between a striking paw and the skull and jaw on every frame of a claw attack | [animation-variety-comes-from-the-blow](../Lessons/animation-variety-comes-from-the-blow.md) |
| cheap | measure | Control Rig: turn every control and count the bones that move, with the rest error at 0; Animation Blueprint: a headless run that reaches every state | [engine-animation-blueprint-and-control-rig-in-code](../Lessons/engine-animation-blueprint-and-control-rig-in-code.md) |
| cheap | measure | console command listtextures in the running session: for each map of the creature the size in memory against the allowed size | [engine-blurred-coat-is-streaming-switched-off](../Lessons/engine-blurred-coat-is-streaming-switched-off.md) |
| cheap | measure | review/render-receipt.json: every pose of rom.actor_samples within 0.001 rad, rom.compression names the recorder setting | [engine-pose-test-must-not-play-compressed-data](../Lessons/engine-pose-test-must-not-play-compressed-data.md) |
| cheap | measure | three clips that differ played in the running map: every bone at four moments within 5 mm of the build, and at least one bone 5 cm from the rest | [engine-a-clip-is-judged-in-the-running-map](../Lessons/engine-a-clip-is-judged-in-the-running-map.md) |
| cheap | measure | the same Movie Render Queue frame rendered twice, with one console variable changed, compared side by side | [engine-prove-a-stain-by-switching-one-light](../Lessons/engine-prove-a-stain-by-switching-one-light.md) |
| cheap | measure | the recording ends by itself and its file exists; the report runs in the system Python | [engine-python-has-no-numpy](../Lessons/engine-python-has-no-numpy.md) |
| cheap | measure | imported static mesh bounds in cm against the asset height | [engine-single-project-preview](../Lessons/engine-single-project-preview.md) |
| cheap | measure | over all clips, the skinned points of every piece against the box that the bodies of the physics asset give; the least bounds scale that holds them is set on the component | [engine-what-hangs-out-of-the-box-keeps-an-old-shadow](../Lessons/engine-what-hangs-out-of-the-box-keeps-an-old-shadow.md) |
| cheap | measure | two different poses photographed one after the other in the running map, the second once more with the box of the component made larger; the two pictures are the same | [engine-what-hangs-out-of-the-box-keeps-an-old-shadow](../Lessons/engine-what-hangs-out-of-the-box-keeps-an-old-shadow.md) |
| cheap | measure | ue_creature_live.py: live.json with no failure, the ragdoll sheet looked at | [engine-unreal-59-package-refusals](../Lessons/engine-unreal-59-package-refusals.md) |
| cheap | measure | height of the pelvis on the first key of every exported FBX against the same clip in the .blend; loops in the air have the same height as the hover they join | [export-clip-keeps-the-place-of-the-clip-before](../Lessons/export-clip-keeps-the-place-of-the-clip-before.md) |
| cheap | by eye | the range-of-motion pose with folded wings, looked at before any other pose; the wing seen from below in flight in the engine | [geometry-wing-is-one-sheet-per-gap](../Lessons/geometry-wing-is-one-sheet-per-gap.md) |
| cheap | measure | bake miss on the sheets under 0.5 %, none further than 4 cm from the border | [geometry-wing-is-one-sheet-per-gap](../Lessons/geometry-wing-is-one-sheet-per-gap.md) |
| cheap | measure | rows of the strip turned more than 60 degrees against the pose of the clip, for every fast clip | [hair-locks-roll-over-on-two-rails](../Lessons/hair-locks-roll-over-on-two-rails.md) |
| cheap | by eye | photos under a bridge, behind a wall, a pillar and a rock, from the game camera | [level-hide-what-covers-the-hero](../Lessons/level-hide-what-covers-the-hero.md) |
| cheap | measure | the same script on the reference pictures and on every photo of a room: median, darkest and brightest twentieth, rings from the centre | [level-light-is-measured-islands](../Lessons/level-light-is-measured-islands.md) |
| cheap | by eye | contact sheet of all rooms from the game camera | [level-light-is-measured-islands](../Lessons/level-light-is-measured-islands.md) |
| cheap | by eye | grey preview of every room from the game camera | [level-written-room-measured-for-the-party](../Lessons/level-written-room-measured-for-the-party.md) |
| cheap | measure | a script that walks every line of the level: blocked points 0; every width under the standard is on purpose | [level-written-room-measured-for-the-party](../Lessons/level-written-room-measured-for-the-party.md) |
| cheap | measure | engine_export_stage.py lods: triangles under the target and largest distance under the limit of each level | [low-one-lod-maker-per-level](../Lessons/low-one-lod-maker-per-level.md) |
| cheap | by eye | re-import the exported GLB in Blender and render the same raking-light close as the source low with its baked normal map; the two must match | [preview-normal-map-colour-managed-reencode](../Lessons/preview-normal-map-colour-managed-reencode.md) |
| cheap | measure | share of each layer that lies under the one it should cover, at rest and in idle, walk and run | [rig-cloth-layers-are-bound-to-each-other](../Lessons/rig-cloth-layers-are-bound-to-each-other.md) |
| cheap | measure | how far the middle of each field leaves its place, by clip | [rig-wing-membrane-is-taut-cloth](../Lessons/rig-wing-membrane-is-taut-cloth.md) |
| cheap | measure | every frame against the one before, in blocks; mean brightness against its neighbours; three frames of the mp4 against the PNGs | [video-measure-every-frame-for-jumps](../Lessons/video-measure-every-frame-for-jumps.md) |
| medium | by eye | front close-ups of the idle breaks and the turns in place, and a camera that follows the body for the falls (hexapod_anim_review_blender.py) | [animation-arachnid-with-a-sac](../Lessons/animation-arachnid-with-a-sac.md) |
| medium | by eye | half a figure fills the picture, front, back and both sides, consecutive frames, every clip | [animation-measure-every-pair-of-parts](../Lessons/animation-measure-every-pair-of-parts.md) |
| medium | by eye | consecutive frames of every change, side and quarter view, never single stills | [animation-passages-are-clips-not-blends](../Lessons/animation-passages-are-clips-not-blends.md) |
| medium | measure | Pipeline/engine/ue_animbp_live.py: a pawn standing in a simulation plays every idle break and the death | [animation-variety-comes-from-the-blow](../Lessons/animation-variety-comes-from-the-blow.md) |
| medium | by eye | Movie Render Queue frames of each Preview level (front, three-quarter, back) through a temporary spawnable-camera sequence | [engine-single-project-preview](../Lessons/engine-single-project-preview.md) |
| medium | measure | engine_check.py on the delivered FBX files: bone positions of every clip, not only their rotations | [export-clip-keeps-the-place-of-the-clip-before](../Lessons/export-clip-keeps-the-place-of-the-clip-before.md) |
| medium | by eye | attack, turn and landing from the front and from behind | [hair-locks-roll-over-on-two-rails](../Lessons/hair-locks-roll-over-on-two-rails.md) |
| medium | by eye | belt, upper edge of each panel and hem up close, at rest and in the clips that move them most | [rig-cloth-layers-are-bound-to-each-other](../Lessons/rig-cloth-layers-are-bound-to-each-other.md) |
| medium | by eye | wing blow, jump and run in consecutive frames | [rig-wing-membrane-is-taut-cloth](../Lessons/rig-wing-membrane-is-taut-cloth.md) |
| expensive | measure | triangle against triangle for all pairs of parts on the whole dressed figure, with the solved cloth | [animation-measure-every-pair-of-parts](../Lessons/animation-measure-every-pair-of-parts.md) |
