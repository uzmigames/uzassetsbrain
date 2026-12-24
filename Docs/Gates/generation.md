# Checks: generation

`Pipeline/generation/measure_figure.py` measures the figure, `Pipeline/creature/eyes_blender.py` sets the eyes after the high is accepted.

What went wrong here before, and how to see it in time. The cheap checks come first; an expensive one is run only when what it depends on has changed. The card holds the cause and the cure. A new card adds its line here.

| Cost | How | What to look at | Card |
|---|---|---|---|
| cheap | measure | bounding box in metres, scene unit/scale_length, matrix/scale and export/reimport axes against the size in the contract and the reference | [export-physical-scale-of-source](../Lessons/export-physical-scale-of-source.md) |
| cheap | by eye | the grey high from the side: every opening of the concept is open and what is behind it is dark | [generation-glow-becomes-a-surface](../Lessons/generation-glow-becomes-a-surface.md) |
| cheap | measure | on the input picture, two or three ratios of the part (waist to length, base to waist, tip to waist) against the spec, before the generation; Pipeline/generation/measure_figure.py for a whole figure | [generation-input-image-measured-proportion](../Lessons/generation-input-image-measured-proportion.md) |
| cheap | measure | genus of the closed mid mesh; slices through the thick parts; hit fraction of the bake | [generation-local-mesh-is-hollow-inside](../Lessons/generation-local-mesh-is-hollow-inside.md) |
| cheap | by eye | the generator's previews (front, back, sides) compared with the reference views before importing | [generation-meshy-clean-worn-photo](../Lessons/generation-meshy-clean-worn-photo.md) |
| cheap | by eye | the part views before generation: plain surfaces, closed hem, one layer outside everything it should not wrap | [generation-meshy-plain-cloth-detail-in-paint](../Lessons/generation-meshy-plain-cloth-detail-in-paint.md) |
| cheap | by eye | boards of the generated high against its views: holes, slits, drips and bumps on full views | [generation-meshy-plain-cloth-detail-in-paint](../Lessons/generation-meshy-plain-cloth-detail-in-paint.md) |
| cheap | measure | clay boards of the candidates beside the rest views at the same framing; count the claws, tusks and open pits, then compare the side silhouette divided by its own height | [generation-one-4k-view-beats-four-2k-views](../Lessons/generation-one-4k-view-beats-four-2k-views.md) |
| cheap | measure | each generated piece is one closed mesh (components, open edges, non-manifold) and, assembled only by position, rotation and uniform scale, has a clearance of 0.3-2.5 mm and zero overlaps with its neighbours | [generation-split-by-rig-unit](../Lessons/generation-split-by-rig-unit.md) |
| cheap | by eye | board of the clay assembly (ref_match) next to the reference at its framing: dorsal, 3/4 and side | [generation-split-by-rig-unit](../Lessons/generation-split-by-rig-unit.md) |
| cheap | measure | grooves all round the body, closed hooks and closed plates counted on the finished mesh and equal to the design, before the first review | [geometry-ringed-body-by-construction](../Lessons/geometry-ringed-body-by-construction.md) |
| cheap | measure | triangle-level contacts between every hair card and the body: 0 | [hair-cards-after-the-high](../Lessons/hair-cards-after-the-high.md) |
| cheap | measure | hair lengths and root positions against the reference with hair (height of the tail tip, mane, forelock, tufts) | [hair-cards-after-the-high](../Lessons/hair-cards-after-the-high.md) |
| cheap | by eye | flat colours on the high beside its picture; the substances of every piece from two sides | [props-colour-and-substance-before-the-bake](../Lessons/props-colour-and-substance-before-the-bake.md) |
| cheap | by eye | the picture before it is sent; the clay model beside it | [props-from-photographs-of-real-objects](../Lessons/props-from-photographs-of-real-objects.md) |
| cheap | measure | height of the foot and of the top at both ends of a wall, gate or door; two sections side by side | [props-square-by-script-grown-by-generator](../Lessons/props-square-by-script-grown-by-generator.md) |
| cheap | by eye | each A-pose view overlaid on its base render at one scale (sole and eye lines): arm axis, cuff at the base wrist, equal sides, palm direction, head and foot size, before run.py references | [reference-apose-from-metahuman-base-renders](../Lessons/reference-apose-from-metahuman-base-renders.md) |
| cheap | measure | shoulder-to-cuff length and arm angle of each sleeve against the base arm, on the overlay or on the generated garment | [reference-apose-from-metahuman-base-renders](../Lessons/reference-apose-from-metahuman-base-renders.md) |
| cheap | measure | real mesh islands, anatomical labels and weight groups counted apart | [skeleton-regional-generation-and-articulation](../Lessons/skeleton-regional-generation-and-articulation.md) |
| medium | `engine-ue-metahuman-base` | bind-receipt.json of the base stage: skeleton (every UE body bone and root), identity_root, units (height 1.5-2.1 m, feet on the floor), weights (coverage >= 0.999 on Body, Head, Eyes, Teeth), separate_parts, renders, facing | [engine-metahuman-fbx-import-layout](../Lessons/engine-metahuman-fbx-import-layout.md) |
| medium | by eye | framing and position after the round trip, without compensating with the camera | [export-physical-scale-of-source](../Lessons/export-physical-scale-of-source.md) |
| medium | by eye | the junction, the cavity and the see-through of the cut in every reference view, with no old caps crossing the new piece | [geometry-regional-skull-swap](../Lessons/geometry-regional-skull-swap.md) |
| medium | by eye | the cards rendered with their atlas alpha from front, back, side and three-quarter plus root closes, beside the reference with hair: hidden roots, varied tips, no hard strips or abrupt bends | [hair-cards-after-the-high](../Lessons/hair-cards-after-the-high.md) |
| medium | by eye | isolated hands, feet and skull against the references, and their movement, before UV and painting | [skeleton-regional-generation-and-articulation](../Lessons/skeleton-regional-generation-and-articulation.md) |
