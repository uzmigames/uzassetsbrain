# Checks: render and pictures

Every comparison uses `Pipeline/render/Render-Comparison-Standard.json`.

What went wrong here before, and how to see it in time. The cheap checks come first; an expensive one is run only when what it depends on has changed. The card holds the cause and the cure. A new card adds its line here.

| Cost | How | What to look at | Card |
|---|---|---|---|
| cheap | measure | the device recorded by the tool (render_device in rom-report.json, device in the AO bake report): OPTIX or CUDA when --gpu is given | [blender-gpu-factory-startup](../Lessons/blender-gpu-factory-startup.md) |
| cheap | measure | roughness of the card sheet by kind against the painted part under it, before the first picture | [hair-cards-no-smoother-than-the-skin-under-them](../Lessons/hair-cards-no-smoother-than-the-skin-under-them.md) |
| cheap | by eye | the darkest cards in light that grazes them | [hair-cards-no-smoother-than-the-skin-under-them](../Lessons/hair-cards-no-smoother-than-the-skin-under-them.md) |
| cheap | measure | long hair of a coat against the limb beside it, median of two boxes, from behind and close, under a key lamp and in the even light: the two ratios are alike | [hair-grown-from-a-coat-is-lit-as-the-coat](../Lessons/hair-grown-from-a-coat-is-lit-as-the-coat.md) |
| cheap | by eye | the fringe of the darkest coat under a key lamp: no flat strokes lighter than the limb | [hair-grown-from-a-coat-is-lit-as-the-coat](../Lessons/hair-grown-from-a-coat-is-lit-as-the-coat.md) |
| cheap | measure | the same script on the reference pictures and on every photo of a room: median, darkest and brightest twentieth, rings from the centre | [level-light-is-measured-islands](../Lessons/level-light-is-measured-islands.md) |
| cheap | by eye | contact sheet of all rooms from the game camera | [level-light-is-measured-islands](../Lessons/level-light-is-measured-islands.md) |
| cheap | measure | the same view under ref_match with Specular IOR Level 0 (diagnostic only): RGB median, L p10/p50/p90 and saturation per region against the normal render and the reference; if the albedo matches without specular, the veil is the cause | [painting-felt-specular-veil](../Lessons/painting-felt-specular-veil.md) |
| cheap | by eye | reference beside render: the felt reads as saturated and matte, with no grey film on the areas facing the light | [painting-felt-specular-veil](../Lessons/painting-felt-specular-veil.md) |
| cheap | measure | before a missed outline limit is believed: the share of pixels in which the two masks differ, and the offset again with the holes of the figure filled | [qa-outline-from-a-colour-mask-fill-the-holes](../Lessons/qa-outline-from-a-colour-mask-fill-the-holes.md) |
| cheap | measure | brightness of lit cheek, shaded cheek, forehead and background at the bust camera, beside a reference picture | [render-light-for-skin-before-the-paint](../Lessons/render-light-for-skin-before-the-paint.md) |
| cheap | by eye | the unpainted head in an even skin colour in the portrait light, before the first round of colour | [render-light-for-skin-before-the-paint](../Lessons/render-light-for-skin-before-the-paint.md) |
| cheap | measure | milliseconds of a frame in the real window with a clip playing, whole figure and close | [render-time-of-a-frame-before-a-release](../Lessons/render-time-of-a-frame-before-a-release.md) |
| cheap | measure | every picture that a gallery lists for a model: seen beside the first picture of the best earlier set, in the program that the owner has open | [render-test-of-the-tool-is-not-shown-as-the-work](../Lessons/render-test-of-the-tool-is-not-shown-as-the-work.md) |
| cheap | by eye | state before and new state side by side in clay with light from the side, close and at the distance of the whole figure | [review-form-change-seen-on-the-whole-figure](../Lessons/review-form-change-seen-on-the-whole-figure.md) |
| cheap | by eye | front, 35 and 70 degrees on both sides, side and above, at rest and in the two clips that move the place most, with whatever covers it (hair, arm) hidden in half of the pictures | [review-form-change-seen-on-the-whole-figure](../Lessons/review-form-change-seen-on-the-whole-figure.md) |
| cheap | measure | every frame against the one before, in blocks; mean brightness against its neighbours; three frames of the mp4 against the PNGs | [video-measure-every-frame-for-jumps](../Lessons/video-measure-every-frame-for-jumps.md) |
| cheap | by eye | one lock beside the reference, close and at game distance, same camera and light, before the whole mane or head | [hair-black-ribbons-need-counted-depth](../Lessons/hair-black-ribbons-need-counted-depth.md) |
| cheap | measure | every line of hair is at rest: the farthest that one still moves in a step, and the angle of the free ends off plumb | [hair-black-ribbons-need-counted-depth](../Lessons/hair-black-ribbons-need-counted-depth.md) |
| cheap | by eye | the hair in grazing, walk and gallop, with chains made on the hair that is there now | [hair-black-ribbons-need-counted-depth](../Lessons/hair-black-ribbons-need-counted-depth.md) |
| cheap | measure | a script that writes results, started without a name where finished ones exist, stops and names the option that allows it | [operation-run-without-a-name-redraws-what-is-finished](../Lessons/operation-run-without-a-name-redraws-what-is-finished.md) |
| medium | by eye | the normal input of the material traced back to its maps and round; clay with and without the fine relief under a fixed light | [painting-height-in-normal-only-once](../Lessons/painting-height-in-normal-only-once.md) |
| medium | by eye | display, HDRI and BaseColor first, then normal, roughness and specular, in equal close-ups under a fixed light | [painting-washed-out-colour-diagnosis](../Lessons/painting-washed-out-colour-diagnosis.md) |
| medium | by eye | the real camera, floor, background, environment and light read back from the scene and compared with the saved snapshot | [render-actual-preset-snapshot](../Lessons/render-actual-preset-snapshot.md) |
| medium | by eye | BaseColor and PBR of the pieces under the same version of the common standard, with camera and display recorded | [render-common-conditions](../Lessons/render-common-conditions.md) |
| medium | by eye | share of the frame, aspect, camera distance and physical scale; equal crops without warping or different adjustments | [render-comparable-framing](../Lessons/render-comparable-framing.md) |
| medium | by eye | a diffuse card and a mirror sphere in both programs after converting the whole camera and the orientation of the environment | [render-orientation-between-engines](../Lessons/render-orientation-between-engines.md) |
| medium | measure | other models drawn by the old and the new program, compared pixel by pixel | [render-time-of-a-frame-before-a-release](../Lessons/render-time-of-a-frame-before-a-release.md) |
| medium | measure | a model with relief from many cameras round it: pixels of the background inside its outline, 0; then a tight fold and a wall close up, relief on and off | [bake-relief-only-sinks-from-the-mesh](../Lessons/bake-relief-only-sinks-from-the-mesh.md) |
| cheap | by eye | one low view grazing along the hem of every hanging cloth, beside the square view | [render-camera-square-to-a-hanging-cloth-hides-its-folds](../Lessons/render-camera-square-to-a-hanging-cloth-hides-its-folds.md) |
| cheap | measure | folds counted and their depth measured by height before a cloth is called flat or passed | [render-camera-square-to-a-hanging-cloth-hides-its-folds](../Lessons/render-camera-square-to-a-hanging-cloth-hides-its-folds.md) |
| cheap | measure | a slow view of a heavy high: milliseconds of each pass first; the shadow of every lamp counts as a whole drawing | [render-a-heavy-high-costs-in-its-shadow-maps](../Lessons/render-a-heavy-high-costs-in-its-shadow-maps.md) |
