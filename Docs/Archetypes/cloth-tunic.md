# Playbook: cloth garment

A tunic, a robe, trousers: cloth that lies on a body and moves with it.

1. **Views and high.** One clean, plain layer with closed edges; lace, fray and stitching are painted: [generation-meshy-plain-cloth-detail-in-paint](../Lessons/generation-meshy-plain-cloth-detail-in-paint.md). Layers and thickness are in the mesh: [geometry-layers-before-uv](../Lessons/geometry-layers-before-uv.md), [geometry-backface-is-not-thickness](../Lessons/geometry-backface-is-not-thickness.md).
2. **Fit.** An approved garment goes into every assembly unchanged; waist and armhole are never deformed: [fit-never-deform-cut-hidden](../Lessons/fit-never-deform-cut-hidden.md). The stack is moved as one, then the body is cut under it: [fit-clothing-stack-cut-at-surface](../Lessons/fit-clothing-stack-cut-at-surface.md). The cut is looked at in several poses: [coverage-multipose-widened-tunic](../Lessons/coverage-multipose-widened-tunic.md).
3. **Low and UV.** Clean retopology first, then panels on the sewing lines: [uv-garment-sewing-pattern-not-chart-soup](../Lessons/uv-garment-sewing-pattern-not-chart-soup.md); `.claude/skills/professional-uv/SKILL.md`. Thin tails and fringe are built apart: [low-tails-and-fringes-voxel](../Lessons/low-tails-and-fringes-voxel.md).
4. **Masks in 3D,** one per feature.
   - `Pipeline/painting/garment_blender_io.py` and `garment_material_masks.py` make them.
   - Hems and ruffles: `regularize_garment_hem.py` and `regularize_garment_trim.py`: [painting-hems-guided-per-panel](../Lessons/painting-hems-guided-per-panel.md).
5. **Paint** (`.claude/skills/pbr-painting/SKILL.md`, materials from `SmartMaterials/README.md`).
   - Weave in millimetres: [painting-cloth-weave-scale-and-value](../Lessons/painting-cloth-weave-scale-and-value.md).
   - Felt at half specular: [painting-felt-specular-veil](../Lessons/painting-felt-specular-veil.md).
   - AO gives form in any light, after its missed rays are filled: [painting-ao-ray-misses-and-definition](../Lessons/painting-ao-ray-misses-and-definition.md).
6. **Equipped variant.** The body under the garment is cut on a derived copy; the approved garment does not change.

## More cards for this kind

- [bake-invalid-when-mesh-or-uv-changes](../Lessons/bake-invalid-when-mesh-or-uv-changes.md): Tie the bake and masks to the round's mesh and UV
- [bake-per-corner-normals-tbn](../Lessons/bake-per-corner-normals-tbn.md): Per-corner normals and tangents must be finite and non-degenerate
- [bake-raw-and-coverage-stages](../Lessons/bake-raw-and-coverage-stages.md): Preserve the RAW bake and account for every change to used surface
- [export-coherent-round](../Lessons/export-coherent-round.md): The project, maps and derivatives must identify the same round
- [export-maps-native-precision](../Lessons/export-maps-native-precision.md): A saved paint project does not prove the delivered maps: compare at native precision
- [fit-clearance-penetration-scope](../Lessons/fit-clearance-penetration-scope.md): Minimum distance does not classify contact, intentional coverage or an open shell
- [geometry-intersections-explicit-coverage](../Lessons/geometry-intersections-explicit-coverage.md): Manifold and preserved points do not rule out intersections
- [low-bilateral-distance-regressions](../Lessons/low-bilateral-distance-regressions.md): Distance in both directions and the tail of the distribution protect the shape
- [painting-height-in-normal-only-once](../Lessons/painting-height-in-normal-only-once.md): Do not add Height to a normal that already contains it
- [painting-material-mask-from-high-thickness](../Lessons/painting-material-mask-from-high-thickness.md): Separate materials on the high by thickness and bake the ID; never label the low by position boxes
- [painting-swatch-colour-not-procedural](../Lessons/painting-swatch-colour-not-procedural.md): The material's colour comes from a swatch made from the reference, not from procedural noise
- [painting-texels-projection-resolution](../Lessons/painting-texels-projection-resolution.md): Separate detail, projection and delivery resolution
- [painting-visual-not-technical-quality](../Lessons/painting-visual-not-technical-quality.md): Technically complete painting is not visual quality: detail at three scales and recessed relief
- [painting-washed-out-colour-diagnosis](../Lessons/painting-washed-out-colour-diagnosis.md): Diagnose washed-out colour before adjusting the material
- [uv-normalize-every-island](../Lessons/uv-normalize-every-island.md): A UV with no overlap still requires density and a checker
