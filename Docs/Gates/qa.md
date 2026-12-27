# Checks: review and QA

What a review may reject for is in `AGENTS.override.md` section 1.

What went wrong here before, and how to see it in time. The cheap checks come first; an expensive one is run only when what it depends on has changed. The card holds the cause and the cure. A new card adds its line here.

| Cost | How | What to look at | Card |
|---|---|---|---|
| cheap | measure | a pair of copies must count twice the parts of one copy | [bmesh-merged-objects-need-index-update](../Lessons/bmesh-merged-objects-need-index-update.md) |
| cheap | measure | paths, hashes and rounds of the paint project, .blend, maps, GLB/FBX and review pictures in the manifest | [export-coherent-round](../Lessons/export-coherent-round.md) |
| cheap | by eye | the native crop of the reference beside the same view of the high, with each layer and opening named | [geometry-openings-per-layer](../Lessons/geometry-openings-per-layer.md) |
| cheap | by eye | grey preview of every room from the game camera | [level-written-room-measured-for-the-party](../Lessons/level-written-room-measured-for-the-party.md) |
| cheap | measure | a script that walks every line of the level: blocked points 0; every width under the standard is on purpose | [level-written-room-measured-for-the-party](../Lessons/level-written-room-measured-for-the-party.md) |
| cheap | measure | high against low: parts without a partner 0, grooves lost 0, teeth lost 0, outer tips lost 0, largest visible distance under its limit | [low-count-parts-not-planes-on-a-lying-body](../Lessons/low-count-parts-not-planes-on-a-lying-body.md) |
| cheap | by eye | a front view coloured by the substance of each face, and the pictures of the parts and of the UV sheet, for every prop | [props-look-at-substance-and-parts](../Lessons/props-look-at-substance-and-parts.md) |
| cheap | measure | before a missed outline limit is believed: the share of pixels in which the two masks differ, and the offset again with the holes of the figure filled | [qa-outline-from-a-colour-mask-fill-the-holes](../Lessons/qa-outline-from-a-colour-mask-fill-the-holes.md) |
| cheap | measure | the claimed proportion as a ratio with the same denominator on both sides of the comparison | [qa-proportions-measured-without-foreshortening](../Lessons/qa-proportions-measured-without-foreshortening.md) |
| cheap | measure | count by the criterion that the sentence claims, and write it beside the number | [review-counts-need-their-criterion](../Lessons/review-counts-need-their-criterion.md) |
| cheap | measure | the quantity the reviewer describes measured on the reference itself (e.g. tip width over waist at 21 stations), frozen with method and tolerance, before anything is sculpted | [review-measured-targets-not-adjectives](../Lessons/review-measured-targets-not-adjectives.md) |
| cheap | measure | the landmark lines laid over the enlarged reference, each end at the real end of the part; then cross-section, flanges, rings and tip of the piece in closes from 4 sides | [review-measured-targets-not-adjectives](../Lessons/review-measured-targets-not-adjectives.md) |
| cheap | by eye | the hand against the same crop of the reference, then from around and below: palm, phalanges, opposed thumb and direction of the handle | [rig-contact-is-not-a-rigid-grip](../Lessons/rig-contact-is-not-a-rigid-grip.md) |
| cheap | measure | the evaluated mesh of a rigid piece against its rest shape after removing the best rotation and translation | [rig-contact-is-not-a-rigid-grip](../Lessons/rig-contact-is-not-a-rigid-grip.md) |
| cheap | measure | error of every landmark in the frozen camera after the transfer, beside the pose before | [rig-pose-partial-transfer-reopens-landmarks](../Lessons/rig-pose-partial-transfer-reopens-landmarks.md) |
| medium | measure | identify the object, modifiers/keys, space and the oriented evaluated triangulation of the saved file; compare them before the bake or a lookup | [bake-evaluated-triangulation-saved](../Lessons/bake-evaluated-triangulation-saved.md) |
| medium | measure | the RAW, invalid, hit, centre, triangle and stage masks exist with their hashes; flagged versus changed texels, centre without hit, the edge ring and every fallback on used texels are counted | [bake-raw-and-coverage-stages](../Lessons/bake-raw-and-coverage-stages.md) |
| medium | measure | bytes and native pixels of two exports against the delivery frozen by hash; identity told apart from equivalence | [export-maps-native-precision](../Lessons/export-maps-native-precision.md) |
| medium | measure | reimport the exported copy and compare geometry, UV per corner, triangulation, normals and microfaces with the saved source | [export-round-trip-normals-microfaces](../Lessons/export-round-trip-normals-microfaces.md) |
| medium | measure | dihedral angle per corresponding edge and face orientation in the patch and its transition, not only the global maximum | [geometry-boundary-tangents](../Lessons/geometry-boundary-tangents.md) |
| medium | by eye | neutral and grazing-light clay in the views of the reference and of the version before | [geometry-boundary-tangents](../Lessons/geometry-boundary-tangents.md) |
| medium | measure | explicit test on the saved file: non-adjacent, adjacent and coplanar crossings and multi-fan vertices, with its coverage declared | [geometry-intersections-explicit-coverage](../Lessons/geometry-intersections-explicit-coverage.md) |
| medium | by eye | clay and two-way distance in the same views after the local repair | [geometry-intersections-explicit-coverage](../Lessons/geometry-intersections-explicit-coverage.md) |
| medium | measure | the origin of each protected region or point, traced to an identified source and to its meaning in the reference | [geometry-snapshot-semantic-lineage](../Lessons/geometry-snapshot-semantic-lineage.md) |
| medium | by eye | intentional openings and the volume of the region named in the native reference before a snapshot becomes the target | [geometry-snapshot-semantic-lineage](../Lessons/geometry-snapshot-semantic-lineage.md) |
| medium | measure | high→low and low→high in the same region, including face interiors, thickness, voids and profile, p99 and maximum, and the points that got worse | [low-bilateral-distance-regressions](../Lessons/low-bilateral-distance-regressions.md) |
| medium | by eye | support, opening and construction against the reference and the version before, neighbouring regions included | [low-bilateral-distance-regressions](../Lessons/low-bilateral-distance-regressions.md) |
| medium | by eye | BaseColor exports at 1K with one layer hidden at a time, unlit | [painting-isolate-layer-contribution](../Lessons/painting-isolate-layer-contribution.md) |
| medium | measure | regions disjoint and complete, counts in total and per region; equality of faces and vertices in both directions, with winding and multiplicity | [qa-exclusive-regions-oriented-topology](../Lessons/qa-exclusive-regions-oriented-topology.md) |
| medium | by eye | the same view without foreshortening; shape told apart from a reading caused by shadow or contrast | [qa-proportions-measured-without-foreshortening](../Lessons/qa-proportions-measured-without-foreshortening.md) |
| medium | by eye | share of the frame, aspect, camera distance and physical scale; equal crops without warping or different adjustments | [render-comparable-framing](../Lessons/render-comparable-framing.md) |
| medium | measure | crossing triangles of the posed mesh for every pair, left and right, with the pairs written down | [rig-pose-partial-transfer-reopens-landmarks](../Lessons/rig-pose-partial-transfer-reopens-landmarks.md) |
| expensive | by eye | compare the RAW and the repaired map from the same cameras, without replacing used vectors to pass the gate | [bake-raw-and-coverage-stages](../Lessons/bake-raw-and-coverage-stages.md) |
| cheap | by eye | when two checks disagree: a third, independent one (a render of the low and of the high in the real renderer) before the next stage | [qa-two-measures-that-disagree-are-settled-by-a-third](../Lessons/qa-two-measures-that-disagree-are-settled-by-a-third.md) |
| cheap | measure | for a depth that fails: where the deep points lie, seen or hidden, before the visible part is moved | [qa-two-measures-that-disagree-are-settled-by-a-third](../Lessons/qa-two-measures-that-disagree-are-settled-by-a-third.md) |
