# Checks: assembled high

`Pipeline/assembly/assembled_high.py` puts the pieces together, `Pipeline/archive/blender/qa/assembly_overlap_audit.py` compares neighbours.

What went wrong here before, and how to see it in time. The cheap checks come first; an expensive one is run only when what it depends on has changed. The card holds the cause and the cure. A new card adds its line here.

| Cost | How | What to look at | Card |
|---|---|---|---|
| cheap | by eye | a look into the open mouth from five sides: one row of teeth on every ridge, no gum outside of the lips | [assembly-the-head-keeps-its-own-tooth-ridges](../Lessons/assembly-the-head-keeps-its-own-tooth-ridges.md) |
| cheap | by eye | a look into the open mouth from the front, the side and below; closed by the jaw bone, the lips meet along the whole line | [references-a-mouth-that-opens-is-generated-open](../Lessons/references-a-mouth-that-opens-is-generated-open.md) |
| cheap | measure | before the join: slices and the top profile of both skins over each other, the seam where they agree within 2 cm; after it the seam in clay from left, right, behind, above and below | [assembly-a-head-made-apart-needs-the-neck-of-the-body](../Lessons/assembly-a-head-made-apart-needs-the-neck-of-the-body.md) |
| cheap | by eye | flat-colour full views and the coloured hotspot closes (outside, front, back) of every pair before the assembled-high review | [assembly-flat-colour-overlap-audit](../Lessons/assembly-flat-colour-overlap-audit.md) |
| cheap | measure | before opening an assembly attempt: for each correction ordered since the last accepted assembly, the piece, the registered fit attempt that carries it and its hash in assembly-manifest.json | [assembly-owner-correction-must-be-registered](../Lessons/assembly-owner-correction-must-be-registered.md) |
| cheap | by eye | the state report lists the registered source of every piece and which ordered corrections are in and which are not | [assembly-owner-correction-must-be-registered](../Lessons/assembly-owner-correction-must-be-registered.md) |
| cheap | measure | open each fit/placed.blend headless: the object must be in a scene, or matrix_world must equal matrix_basis for an unparented object | [fit-placed-blend-outside-scene-reads-identity](../Lessons/fit-placed-blend-outside-scene-reads-identity.md) |
| cheap | by eye | the bare high beside the piece the owner named as the bar, same view and light, head and body apart, before low, UV, bake or paint | [geometry-whole-body-in-one-generation-is-too-plain](../Lessons/geometry-whole-body-in-one-generation-is-too-plain.md) |
| cheap | by eye | every pair of joined parts in clay with light from the side: no groove at the flank, no leg like a pipe | [geometry-whole-body-in-one-generation-is-too-plain](../Lessons/geometry-whole-body-in-one-generation-is-too-plain.md) |
| cheap | measure | top, bottom and width of every piece on the figure against the approved picture of the whole, within 2 % of the height of the figure | [assembly-size-from-the-picture-before-contact-one-part-at-a-time](../Lessons/assembly-size-from-the-picture-before-contact-one-part-at-a-time.md) |
| cheap | by eye | each piece alone over what is already worn, four sides, beside its own picture, before the next piece is started | [assembly-size-from-the-picture-before-contact-one-part-at-a-time](../Lessons/assembly-size-from-the-picture-before-contact-one-part-at-a-time.md) |
| cheap | by eye | the garment before and after the fit and its picture, four sides, one sheet: same folds, no torn edge, no skin through | [fit-soft-piece-is-carried-by-a-net-out-of-one-closed-volume](../Lessons/fit-soft-piece-is-carried-by-a-net-out-of-one-closed-volume.md) |
| cheap | measure | radius of a sleeve or a cuff along the limb before the fit: where the gather and the rim lie against where the next piece begins | [fit-soft-piece-is-carried-by-a-net-out-of-one-closed-volume](../Lessons/fit-soft-piece-is-carried-by-a-net-out-of-one-closed-volume.md) |
| medium | measure | Pipeline/archive/blender/qa/assembly_overlap_audit.py on the one scene holding every placed piece: exact triangle intersections per neighbouring pair (overlaps.json) | [assembly-flat-colour-overlap-audit](../Lessons/assembly-flat-colour-overlap-audit.md) |
| medium | measure | depth and place of the crossing for every pair of parts that touch, on the coarse whole before detail, and after each new part | [assembly-parts-of-several-makers-share-one-file-of-places](../Lessons/assembly-parts-of-several-makers-share-one-file-of-places.md) |
