# Playbook: leather strap and belt

1. **Support.** Take the approved garment and body, and write down which files they are: when they change, the strap is fitted again: [fit-invalid-when-support-changes](../Lessons/fit-invalid-when-support-changes.md).
2. **Geometry.**
   - Plain strap: `Pipeline/retopology/strap_band_builder.py`, a constant section without twist, with a UV in straight strips: [geometry-clean-leather-strap](../Lessons/geometry-clean-leather-strap.md).
   - Belt with holes and buckle: a low built from measures (`Pipeline/archive/blender/retopology/belt_low_parametric.py`): [low-belt-parametric-construction](../Lessons/low-belt-parametric-construction.md).
   - A loop with points taken out starts again at the gap: [geometry-filtered-loop-order](../Lessons/geometry-filtered-loop-order.md).
3. **Central piece** (gem, buckle). It keeps its approved UV and paint and only changes place; the strap passes under it. Look at the joint in close-up, with the checker and with the paint.
4. **Paint.**
   - Raster of the low with `Pipeline/painting/garment_blender_io.py extract` and `garment_material_masks.py fields`; masks with `strap_band_masks.py`.
   - Colour from a flat leather swatch of the reference: [painting-swatch-colour-not-procedural](../Lessons/painting-swatch-colour-not-procedural.md).
   - Stains and cracks: [painting-leather-stains-and-crackle](../Lessons/painting-leather-stains-and-crackle.md).
5. **Paint check.** Reference and render side by side. Leather easily comes out lighter than the reference: [painting-washed-out-colour-diagnosis](../Lessons/painting-washed-out-colour-diagnosis.md).

## More cards for this kind

- [bake-invalid-when-mesh-or-uv-changes](../Lessons/bake-invalid-when-mesh-or-uv-changes.md): Tie the bake and masks to the round's mesh and UV
- [bake-raw-and-coverage-stages](../Lessons/bake-raw-and-coverage-stages.md): Preserve the RAW bake and account for every change to used surface
- [export-coherent-round](../Lessons/export-coherent-round.md): The project, maps and derivatives must identify the same round
- [fit-never-deform-cut-hidden](../Lessons/fit-never-deform-cut-hidden.md): Fit by placement and by cutting the hidden layer, never by deformation
- [painting-ao-ray-misses-and-definition](../Lessons/painting-ao-ray-misses-and-definition.md): The high's AO: check for ray misses before using it, and use it to give definition that does not depend on the light
- [painting-material-isolation-all-channels](../Lessons/painting-material-isolation-all-channels.md): Isolate materials by geometry and in every channel
- [painting-visual-not-technical-quality](../Lessons/painting-visual-not-technical-quality.md): Technically complete painting is not visual quality: detail at three scales and recessed relief
