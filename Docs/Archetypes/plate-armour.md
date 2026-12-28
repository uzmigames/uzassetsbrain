# Playbook: plate armour

A rigid metal piece: shoulder pad, bracer, breastplate.

1. **Picture and high.** The piece alone, metal only, at the angles in which it is worn; one view, or front and side: [generation-meshy-clean-worn-photo](../Lessons/generation-meshy-clean-worn-photo.md). Direct3D-V3 takes its four views as always (`Pipeline/generation/local3d/README.md`).
2. **Placement.**
   - Write the calibrated views as JSON, without the perspective ones.
   - `Pipeline/assembly/place_by_reference_views.py` with `masks`, then `orient`, then `place`.
   - Depth comes from the bone: [fit-depth-measured-on-bone](../Lessons/fit-depth-measured-on-bone.md).
3. **Construction.** `Pipeline/archive/blender/assembly/piece_world_ops.py world`; for a symmetric piece `mirror` at the middle ([geometry-mirror-the-good-half](../Lessons/geometry-mirror-the-good-half.md)); then `proportion`, only on a new piece. Shells built by script: [geometry-parametric-shell-construction](../Lessons/geometry-parametric-shell-construction.md).
4. **Geometry check.** `Pipeline/render/render_ref_view_crops.py` and `board_ref_vs_render.py` in every view. The support is never deformed.
5. **Low and UV.** Shoulder pads worked with a voxel of 0.8 mm, 3,000 triangles and 40 px/cm: `geometry.remesh` and `geometry.simplify` of UzToolbox, `Pipeline/uv/uv_xatlas_charts.py` and `uv_xatlas_apply.py`, `uv_fold_repair_pack.py`, `normalize_uv_islands.py`, `validate_uv_mesh.py`. Procedure: `.claude/skills/professional-uv/SKILL.md`.
6. **Bake.** `Pipeline/painting/bake_normal_pair.py`, with the raw map and its stages kept: [bake-raw-and-coverage-stages](../Lessons/bake-raw-and-coverage-stages.md).
7. **Paint.** Iron and rust from `SmartMaterials/README.md`; masks with `Pipeline/painting/iron_material_masks.py`; detail at three scales: [painting-visual-not-technical-quality](../Lessons/painting-visual-not-technical-quality.md), [painting-depth-three-scales](../Lessons/painting-depth-three-scales.md).
8. **Delivery.** Compare the exported maps at their own precision: [export-maps-native-precision](../Lessons/export-maps-native-precision.md).

What moves in the rig hangs on one bone; equal weights on several bend a plate: [rig-contact-is-not-a-rigid-grip](../Lessons/rig-contact-is-not-a-rigid-grip.md).

## More cards for this kind

- [bake-invalid-when-mesh-or-uv-changes](../Lessons/bake-invalid-when-mesh-or-uv-changes.md): Tie the bake and masks to the round's mesh and UV
- [export-coherent-round](../Lessons/export-coherent-round.md): The project, maps and derivatives must identify the same round
- [fit-clearance-penetration-scope](../Lessons/fit-clearance-penetration-scope.md): Minimum distance does not classify contact, intentional coverage or an open shell
- [fit-invalid-when-support-changes](../Lessons/fit-invalid-when-support-changes.md): When the support changes, the fit of the piece resting on it becomes invalid
- [fit-never-deform-cut-hidden](../Lessons/fit-never-deform-cut-hidden.md): Fit by placement and by cutting the hidden layer, never by deformation
- [geometry-backface-is-not-thickness](../Lessons/geometry-backface-is-not-thickness.md): Two Sided does not create thickness or construction
- [geometry-intersections-explicit-coverage](../Lessons/geometry-intersections-explicit-coverage.md): Manifold and preserved points do not rule out intersections
- [low-bilateral-distance-regressions](../Lessons/low-bilateral-distance-regressions.md): Distance in both directions and the tail of the distribution protect the shape
- [painting-material-isolation-all-channels](../Lessons/painting-material-isolation-all-channels.md): Isolate materials by geometry and in every channel
- [painting-swatch-colour-not-procedural](../Lessons/painting-swatch-colour-not-procedural.md): The material's colour comes from a swatch made from the reference, not from procedural noise
- [qa-proportions-measured-without-foreshortening](../Lessons/qa-proportions-measured-without-foreshortening.md): Proportion hypotheses in a review need a comparable measurement
