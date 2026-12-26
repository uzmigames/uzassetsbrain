# Checks: bake

`Pipeline/painting/bake_checks.py` judges the maps; `Pipeline/creature/bake_views_blender.py` shows low with normal beside the high.

What went wrong here before, and how to see it in time. The cheap checks come first; an expensive one is run only when what it depends on has changed. The card holds the cause and the cure. A new card adds its line here.

| Cost | How | What to look at | Card |
|---|---|---|---|
| cheap | by eye | lit full views of the baked low at game framing beside the clay high | [bake-close-up-artifacts-record-and-advance](../Lessons/bake-close-up-artifacts-record-and-advance.md) |
| cheap | measure | Compare the file/object/UVMap, transforms, triangulation and source of the bake/masks with the current round's dependencies. | [bake-invalid-when-mesh-or-uv-changes](../Lessons/bake-invalid-when-mesh-or-uv-changes.md) |
| cheap | measure | texels whose baked material ID differs from the material of their own low part, in patches wider than the slip of a border (4 px at 4096) | [bake-loose-plate-in-front-is-a-miss](../Lessons/bake-loose-plate-in-front-is-a-miss.md) |
| cheap | by eye | close picture of every soft piece under a hard edge (gum, skin under a roof) with the first paint or the ID map on it | [bake-loose-plate-in-front-is-a-miss](../Lessons/bake-loose-plate-in-front-is-a-miss.md) |
| cheap | measure | the device recorded by the tool (render_device in rom-report.json, device in the AO bake report): OPTIX or CUDA when --gpu is given | [blender-gpu-factory-startup](../Lessons/blender-gpu-factory-startup.md) |
| cheap | measure | stretch of every face against the old mesh; over 25 % on half of the faces the piece gets a new mesh and UV | [geometry-bigger-form-needs-a-new-mesh](../Lessons/geometry-bigger-form-needs-a-new-mesh.md) |
| cheap | by eye | 45 degrees from both sides, from ahead and from the side, nothing covering the place, at rest and in one moving clip | [geometry-bigger-form-needs-a-new-mesh](../Lessons/geometry-bigger-form-needs-a-new-mesh.md) |
| cheap | by eye | the swept piece from below and from above; the points of the section listed, each segment connecting real neighbours | [geometry-filtered-loop-order](../Lessons/geometry-filtered-loop-order.md) |
| cheap | by eye | the range-of-motion pose with folded wings, looked at before any other pose; the wing seen from below in flight in the engine | [geometry-wing-is-one-sheet-per-gap](../Lessons/geometry-wing-is-one-sheet-per-gap.md) |
| cheap | measure | bake miss on the sheets under 0.5 %, none further than 4 cm from the border | [geometry-wing-is-one-sheet-per-gap](../Lessons/geometry-wing-is-one-sheet-per-gap.md) |
| cheap | measure | in the bake report and the RAW: texels with Z < 0 per part, mapped to the face (inner or outer), before painting | [low-shared-lines-per-panel](../Lessons/low-shared-lines-per-panel.md) |
| cheap | measure | used texels with AO < 0.02 grouped into spots and crossed with the coverage of the normal bake and the distance to the high; hidden faces, ray misses and real holes of the high told apart | [painting-ao-ray-misses-and-definition](../Lessons/painting-ao-ray-misses-and-definition.md) |
| cheap | by eye | the Emissive map on the model alone, from outside: no light on skin that does not see the source | [painting-glow-is-cast-from-its-source](../Lessons/painting-glow-is-cast-from-its-source.md) |
| cheap | measure | texels of each region on the left against the right half | [painting-glow-is-cast-from-its-source](../Lessons/painting-glow-is-cast-from-its-source.md) |
| cheap | by eye | the high with its labels as colours and the thickness in bands, in a close-up of each junction next to the reference crop, before the ID is baked | [painting-material-mask-from-high-thickness](../Lessons/painting-material-mask-from-high-thickness.md) |
| cheap | measure | after the ID bake, the share of each mask changed when the label changed; identical shares mean that an old high was baked | [painting-material-mask-from-high-thickness](../Lessons/painting-material-mask-from-high-thickness.md) |
| cheap | by eye | re-import the exported GLB in Blender and render the same raking-light close as the source low with its baked normal map; the two must match | [preview-normal-map-colour-managed-reencode](../Lessons/preview-normal-map-colour-managed-reencode.md) |
| cheap | by eye | flat colours on the high beside its picture; the substances of every piece from two sides | [props-colour-and-substance-before-the-bake](../Lessons/props-colour-and-substance-before-the-bake.md) |
| medium | measure | identify the object, modifiers/keys, space and the oriented evaluated triangulation of the saved file; compare them before the bake or a lookup | [bake-evaluated-triangulation-saved](../Lessons/bake-evaluated-triangulation-saved.md) |
| medium | by eye | Compare the low's rim/stone step with the high and the reference; compare the bake after the geometry/cage fix in the same views. | [bake-halo-from-low-support-geometry](../Lessons/bake-halo-from-low-support-geometry.md) |
| medium | measure | every corner normal/tangent/bitangent is finite and non-zero; the TBN rank and handedness; no coincident faces with opposite winding | [bake-per-corner-normals-tbn](../Lessons/bake-per-corner-normals-tbn.md) |
| medium | measure | compare UV per corner with (u,v) pairs, cyclic rotation and the same winding; do not use np.sort(axis=0) | [bake-per-corner-normals-tbn](../Lessons/bake-per-corner-normals-tbn.md) |
| medium | measure | the RAW, invalid, hit, centre, triangle and stage masks exist with their hashes; flagged versus changed texels, centre without hit, the edge ring and every fallback on used texels are counted | [bake-raw-and-coverage-stages](../Lessons/bake-raw-and-coverage-stages.md) |
| medium | by eye | lapel, lining, ruffle, openings and thickness in clay from several views; low with its normal map against the approved high and the reference | [geometry-layers-before-uv](../Lessons/geometry-layers-before-uv.md) |
| medium | by eye | strap, holes, buckle front and back, tip and underside against the high; the checker; the RAW bake with no repair on used surface | [low-belt-parametric-construction](../Lessons/low-belt-parametric-construction.md) |
| medium | measure | qa/pose-fit-report.json of the low_uv stage: distance low->high p50/p95/max per region (hands, arms, rest) before and after the fit; hands and arms p95 under 10 mm after | [low-metahuman-conform-pose-fit](../Lessons/low-metahuman-conform-pose-fit.md) |
| medium | by eye | ref_match render and unlit BaseColor: no dark spot where the AO missed; folds, joints and stitching have definition even without directional light | [painting-ao-ray-misses-and-definition](../Lessons/painting-ao-ray-misses-and-definition.md) |
| expensive | by eye | compare the RAW and the repaired map from the same cameras, without replacing used vectors to pass the gate | [bake-raw-and-coverage-stages](../Lessons/bake-raw-and-coverage-stages.md) |
