# Checks: painting

`Pipeline/qa/gate_prepaint.py` is run before the paint, `Pipeline/creature/paint_views_blender.py` and `Pipeline/creature/paint_look.py` show the result.

What went wrong here before, and how to see it in time. The cheap checks come first; an expensive one is run only when what it depends on has changed. The card holds the cause and the cure. A new card adds its line here.

| Cost | How | What to look at | Card |
|---|---|---|---|
| cheap | measure | the geometry and fit gate is "pass" in the version's manifest before the paint project is created | [gate-no-paint-on-failed-geometry](../Lessons/gate-no-paint-on-failed-geometry.md) |
| cheap | measure | genus of the closed mid mesh; slices through the thick parts; hit fraction of the bake | [generation-local-mesh-is-hollow-inside](../Lessons/generation-local-mesh-is-hollow-inside.md) |
| cheap | measure | used texels with AO < 0.02 grouped into spots and crossed with the coverage of the normal bake and the distance to the high; hidden faces, ray misses and real holes of the high told apart | [painting-ao-ray-misses-and-definition](../Lessons/painting-ao-ray-misses-and-definition.md) |
| cheap | measure | the same view under ref_match with Specular IOR Level 0 (diagnostic only): RGB median, L p10/p50/p90 and saturation per region against the normal render and the reference; if the albedo matches without specular, the veil is the cause | [painting-felt-specular-veil](../Lessons/painting-felt-specular-veil.md) |
| cheap | by eye | reference beside render: the felt reads as saturated and matte, with no grey film on the areas facing the light | [painting-felt-specular-veil](../Lessons/painting-felt-specular-veil.md) |
| cheap | by eye | the Emissive map on the model alone, from outside: no light on skin that does not see the source | [painting-glow-is-cast-from-its-source](../Lessons/painting-glow-is-cast-from-its-source.md) |
| cheap | measure | texels of each region on the left against the right half | [painting-glow-is-cast-from-its-source](../Lessons/painting-glow-is-cast-from-its-source.md) |
| cheap | by eye | ID render (one flat colour per material) WITH light, front and back, close-up of each fitting: the borders follow the real edge of the part; no teeth, islands or misplaced bands | [painting-material-mask-from-geometry](../Lessons/painting-material-mask-from-geometry.md) |
| cheap | measure | bands measured on the profile of the current low (mean radius per height) and, for one-sided parts, how far they stand out along a fixed axis; the values recorded in the script | [painting-material-mask-from-geometry](../Lessons/painting-material-mask-from-geometry.md) |
| cheap | by eye | the high with its labels as colours and the thickness in bands, in a close-up of each junction next to the reference crop, before the ID is baked | [painting-material-mask-from-high-thickness](../Lessons/painting-material-mask-from-high-thickness.md) |
| cheap | measure | after the ID bake, the share of each mask changed when the label changed; identical shares mean that an old high was baked | [painting-material-mask-from-high-thickness](../Lessons/painting-material-mask-from-high-thickness.md) |
| cheap | by eye | the mask of the darker scales on the high: whole scales are lit, with their border on the lips and valleys of the sculpture | [painting-one-tone-per-sculpted-scale](../Lessons/painting-one-tone-per-sculpted-scale.md) |
| cheap | measure | the number of pieces and the vertices per piece; a few pieces that hold a whole limb mean that the division has failed | [painting-one-tone-per-sculpted-scale](../Lessons/painting-one-tone-per-sculpted-scale.md) |
| cheap | by eye | the mask of the worn lips on the high: thin lines on the free edges, and flat plates stay empty | [painting-relief-by-real-size](../Lessons/painting-relief-by-real-size.md) |
| cheap | by eye | close-up at the scale of the reference enlarged 4x: the character of the material matches (hammering, pores, fibres) | [painting-swatch-colour-not-procedural](../Lessons/painting-swatch-colour-not-procedural.md) |
| cheap | measure | texels per centimetre of each region on the low | [painting-texture-sets-by-anatomy](../Lessons/painting-texture-sets-by-anatomy.md) |
| cheap | measure | every layer that has a colour got a new one, and no new colour is left without its layer (an assert in the script) | [painting-variant-is-a-recoloured-stack](../Lessons/painting-variant-is-a-recoloured-stack.md) |
| cheap | by eye | original and variant in UzCatalog with the same camera and clip | [painting-variant-is-a-recoloured-stack](../Lessons/painting-variant-is-a-recoloured-stack.md) |
| cheap | by eye | unlit BaseColor and relief channels (Normal, Height, Roughness): broad, intermediate and fine detail with recessed cavities | [painting-visual-not-technical-quality](../Lessons/painting-visual-not-technical-quality.md) |
| cheap | by eye | four sides in UzCatalog at game distance: the light on the skin lies in patches and folds, not in points | [painting-white-specks-are-fine-gloss](../Lessons/painting-white-specks-are-fine-gloss.md) |
| cheap | by eye | the sheet from behind and from below, lit, beside the unlit BaseColor | [painting-wide-thin-sheet-is-rough](../Lessons/painting-wide-thin-sheet-is-rough.md) |
| cheap | measure | mean colour of the sheet unlit against the concept, then lit | [painting-wide-thin-sheet-is-rough](../Lessons/painting-wide-thin-sheet-is-rough.md) |
| cheap | by eye | flat colours on the high beside its picture; the substances of every piece from two sides | [props-colour-and-substance-before-the-bake](../Lessons/props-colour-and-substance-before-the-bake.md) |
| medium | `render-ref-view-crops` | render of the saved piece from the calibrated cameras of the reference views, next to the reference | [gate-no-paint-on-failed-geometry](../Lessons/gate-no-paint-on-failed-geometry.md) |
| medium | by eye | openings, thickness and the materials on both sides of the saved low | [geometry-backface-is-not-thickness](../Lessons/geometry-backface-is-not-thickness.md) |
| medium | by eye | the PBR render and the Base Color of the same region side by side; if only the PBR is dark, render without the suspected occluder | [geometry-layer-under-overhang-shadow](../Lessons/geometry-layer-under-overhang-shadow.md) |
| medium | by eye | ref_match render and unlit BaseColor: no dark spot where the AO missed; folds, joints and stitching have definition even without directional light | [painting-ao-ray-misses-and-definition](../Lessons/painting-ao-ray-misses-and-definition.md) |
| medium | by eye | eye sockets, teeth and sutures on the painted model against the reference, and in the BaseColor | [painting-bone-cavities-sutures-from-high](../Lessons/painting-bone-cavities-sutures-from-high.md) |
| medium | by eye | continuous direction, fibres at the material's scale, wear from contact and folds, lining, and the look at game distance | [painting-cloth-weave-scale-and-value](../Lessons/painting-cloth-weave-scale-and-value.md) |
| medium | measure | the mask as it lies on the real low: width and distribution in mm and in texels at the final resolution | [painting-depth-three-scales](../Lessons/painting-depth-three-scales.md) |
| medium | by eye | the mask and the relief on the low in close-up and at game distance | [painting-depth-three-scales](../Lessons/painting-depth-three-scales.md) |
| medium | by eye | the normal input of the material traced back to its maps and round; clay with and without the fine relief under a fixed light | [painting-height-in-normal-only-once](../Lessons/painting-height-in-normal-only-once.md) |
| medium | by eye | the trim is continuous across the seams and leaves out inner cutouts, in ID, BaseColor and PBR | [painting-hems-guided-per-panel](../Lessons/painting-hems-guided-per-panel.md) |
| medium | by eye | BaseColor exports at 1K with one layer hidden at a time, unlit | [painting-isolate-layer-contribution](../Lessons/painting-isolate-layer-contribution.md) |
| medium | by eye | wear of varying width, islands left intact, fine cracks, a few larger marks, and continuity across the thickness | [painting-leather-stains-and-crackle](../Lessons/painting-leather-stains-and-crackle.md) |
| medium | by eye | the flat ID from the front, back, section and cover; then Height, Normal, Roughness and Metallic | [painting-material-isolation-all-channels](../Lessons/painting-material-isolation-all-channels.md) |
| medium | by eye | the end face and the chamfer in the mask, the BaseColor and the PBR render, in close-up and at viewing distance | [painting-projection-end-faces-spine](../Lessons/painting-projection-end-faces-spine.md) |
| medium | `render-board-ref-vs-render` | reference beside render in the calibrated views, and L p10/p50/p90 in the shared area (diagnostic) | [painting-swatch-colour-not-procedural](../Lessons/painting-swatch-colour-not-procedural.md) |
| medium | by eye | texels per size of the detail, filtering, direction and projection, and mips at the delivery resolution, in close-up and at viewing distance | [painting-texels-projection-resolution](../Lessons/painting-texels-projection-resolution.md) |
| medium | by eye | detail of the region that is looked at most, under the common render standard | [painting-texture-sets-by-anatomy](../Lessons/painting-texture-sets-by-anatomy.md) |
| medium | `render-board-ref-vs-render` | the exact export on the low under ref_match, at the framing of the reference and of the game and in close-ups, next to the reference | [painting-visual-not-technical-quality](../Lessons/painting-visual-not-technical-quality.md) |
| medium | by eye | display, HDRI and BaseColor first, then normal, roughness and specular, in equal close-ups under a fixed light | [painting-washed-out-colour-diagnosis](../Lessons/painting-washed-out-colour-diagnosis.md) |
| medium | by eye | BaseColor and PBR of the pieces under the same version of the common standard, with camera and display recorded | [render-common-conditions](../Lessons/render-common-conditions.md) |
