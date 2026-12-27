# Playbook: hand item

Staff, wand, book, lantern, weapon, shield. Always a piece of its own.

1. **Size and pivot.** Measure after every import or change of source: [export-physical-scale-of-source](../Lessons/export-physical-scale-of-source.md). The delivery has its origin at the centre of the grip and its axis toward the working end, so that it fits any hand: [export-grip-pivot](../Lessons/export-grip-pivot.md), `Pipeline/archive/blender/assembly/equip_pivot.py`.
2. **Shape.**
   - Name the layer of an opening before closing it: [geometry-openings-per-layer](../Lessons/geometry-openings-per-layer.md).
   - Trace where a border came from before freezing it: [geometry-snapshot-semantic-lineage](../Lessons/geometry-snapshot-semantic-lineage.md).
   - A patch takes the tangents of its border too: [geometry-boundary-tangents](../Lessons/geometry-boundary-tangents.md).
3. **Materials.** Tell wood, iron, leather and cloth apart by geometry: [painting-material-mask-from-geometry](../Lessons/painting-material-mask-from-geometry.md), [painting-material-mask-from-high-thickness](../Lessons/painting-material-mask-from-high-thickness.md).
4. **Book.** Flat swatches of the reference projected in 3D ([painting-swatch-colour-not-procedural](../Lessons/painting-swatch-colour-not-procedural.md)); covers and spine need a second axis: [painting-projection-end-faces-spine](../Lessons/painting-projection-end-faces-spine.md).
5. **In the hand.** Touching is not holding: [rig-contact-is-not-a-rigid-grip](../Lessons/rig-contact-is-not-a-rigid-grip.md).

## More cards for this kind

- [bake-halo-from-low-support-geometry](../Lessons/bake-halo-from-low-support-geometry.md): A persistent halo in the bake may come from the low's support geometry
- [bake-invalid-when-mesh-or-uv-changes](../Lessons/bake-invalid-when-mesh-or-uv-changes.md): Tie the bake and masks to the round's mesh and UV
- [export-coherent-round](../Lessons/export-coherent-round.md): The project, maps and derivatives must identify the same round
- [export-maps-native-precision](../Lessons/export-maps-native-precision.md): A saved paint project does not prove the delivered maps: compare at native precision
- [export-round-trip-normals-microfaces](../Lessons/export-round-trip-normals-microfaces.md): Reimport to check the export's normals and microfaces
- [geometry-intersections-explicit-coverage](../Lessons/geometry-intersections-explicit-coverage.md): Manifold and preserved points do not rule out intersections
- [low-bilateral-distance-regressions](../Lessons/low-bilateral-distance-regressions.md): Distance in both directions and the tail of the distribution protect the shape
- [painting-ao-ray-misses-and-definition](../Lessons/painting-ao-ray-misses-and-definition.md): The high's AO: check for ray misses before using it, and use it to give definition that does not depend on the light
- [painting-height-in-normal-only-once](../Lessons/painting-height-in-normal-only-once.md): Do not add Height to a normal that already contains it
- [painting-leather-stains-and-crackle](../Lessons/painting-leather-stains-and-crackle.md): Leather needs stains and crackle at the scale of use
- [painting-material-isolation-all-channels](../Lessons/painting-material-isolation-all-channels.md): Isolate materials by geometry and in every channel
- [painting-texels-projection-resolution](../Lessons/painting-texels-projection-resolution.md): Separate detail, projection and delivery resolution
- [painting-visual-not-technical-quality](../Lessons/painting-visual-not-technical-quality.md): Technically complete painting is not visual quality: detail at three scales and recessed relief
- [painting-washed-out-colour-diagnosis](../Lessons/painting-washed-out-colour-diagnosis.md): Diagnose washed-out colour before adjusting the material
- [qa-proportions-measured-without-foreshortening](../Lessons/qa-proportions-measured-without-foreshortening.md): Proportion hypotheses in a review need a comparable measurement
