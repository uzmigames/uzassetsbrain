# Playbook: humanoid

A body with two arms and two legs: a monster (one closed mesh, its high generated in parts), a dressed character, or a bare skeleton. Players and NPCs that wear player equipment go by the [Player-Character-Guide](../Player-Character-Guide.md), what they wear by the [Equipment-Guide](../Equipment-Guide.md).

1. **References.**
   - An outside picture is redrawn first in the project standard: [reference-outside-image-normalize-first](../Lessons/reference-outside-image-normalize-first.md).
   - The pose is given by a render of the real base body, never in words: [reference-apose-from-metahuman-base-renders](../Lessons/reference-apose-from-metahuman-base-renders.md).
   - Measure the proportions in the picture before generating: [generation-input-image-measured-proportion](../Lessons/generation-input-image-measured-proportion.md).
   - Cloth is shown plain and closed: [generation-meshy-plain-cloth-detail-in-paint](../Lessons/generation-meshy-plain-cloth-detail-in-paint.md).
   - Heights and girths come from a survey of real people: [reference-heights-from-a-survey-before-the-fit](../Lessons/reference-heights-from-a-survey-before-the-fit.md).
   - Hands are seen from their edge: [reference-hands-seen-from-the-edge](../Lessons/reference-hands-seen-from-the-edge.md).
2. **High.** Generated in the parts of the complexity analysis, the head apart; arms and hands in the rest pose of the engine's own mannequin ([texts and numbers](../Concept-Prompt-Base.md), section 6), hair out, hand items apart. Eyes right after it; they sit deep: [fit-eyeball-deep-under-the-brow](../Lessons/fit-eyeball-deep-under-the-brow.md).
3. **Assembly of a dressed character.**
   - Rigid moves only, one transform per side of a pair: [fit-never-deform-cut-hidden](../Lessons/fit-never-deform-cut-hidden.md), [fit-instances-and-derived-cut-in-the-rigid-gate](../Lessons/fit-instances-and-derived-cut-in-the-rigid-gate.md).
   - The clothes are aligned as one stack, then the body is cut under the cloth: [fit-clothing-stack-cut-at-surface](../Lessons/fit-clothing-stack-cut-at-surface.md).
   - Judge beside the reference, then audit in flat colours: [assembly-placement-review-reference-side-by-side](../Lessons/assembly-placement-review-reference-side-by-side.md), [assembly-flat-colour-overlap-audit](../Lessons/assembly-flat-colour-overlap-audit.md).
   - Every ordered correction sits in a registered file: [assembly-owner-correction-must-be-registered](../Lessons/assembly-owner-correction-must-be-registered.md).
4. **Low and UV.** Skin, eyes, legs, hands and hair of a near-human: [Near-Human-Guide](../Near-Human-Guide.md).
   - Legs and hands bare beside photographs first: [body-legs-and-hands-before-uv](../Lessons/body-legs-and-hands-before-uv.md); joints and nails: [low-hands-need-joints-and-nails](../Lessons/low-hands-need-joints-and-nails.md).
   - Look at the low in clay beside the high: [low-quadriflow-melts-stylized-features](../Lessons/low-quadriflow-melts-stylized-features.md).
   - Give the head more of the sheet than the limbs: [painting-texture-sets-by-anatomy](../Lessons/painting-texture-sets-by-anatomy.md).
   - With a MetaHuman as donor: [low-metahuman-conform-pose-fit](../Lessons/low-metahuman-conform-pose-fit.md), [low-metahuman-native-hands-from-template](../Lessons/low-metahuman-native-hands-from-template.md), [metahuman-neck-seam-weights](../Lessons/metahuman-neck-seam-weights.md), [engine-metahuman-fbx-import-layout](../Lessons/engine-metahuman-fbx-import-layout.md).
5. **Rig and pose.**
   - The solver scores what the gate scores: [rig-solver-measures-what-the-gate-measures](../Lessons/rig-solver-measures-what-the-gate-measures.md).
   - Pose through controls: [rig-control-rig-rigify-offset](../Lessons/rig-control-rig-rigify-offset.md); from a picture: `.claude/skills/pose-by-reference/SKILL.md`.
   - Hands: [rig-pose-coupled-converging-fingers](../Lessons/rig-pose-coupled-converging-fingers.md), [rig-hand-fanned-metacarpals](../Lessons/rig-hand-fanned-metacarpals.md), [rig-pose-exact-intersection-validation](../Lessons/rig-pose-exact-intersection-validation.md).
   - The grip is measured for each item: [rig-grip-is-measured-per-item](../Lessons/rig-grip-is-measured-per-item.md); a long weapon is held from the chest: [animation-long-weapon-is-held-from-the-chest](../Lessons/animation-long-weapon-is-held-from-the-chest.md).
   - Every pair of parts is measured in every clip: [animation-measure-every-pair-of-parts](../Lessons/animation-measure-every-pair-of-parts.md).
6. **Engine.** The FBX is converted to centimetres on the exported copy: [export-skeletal-fbx-root-scale](../Lessons/export-skeletal-fbx-root-scale.md).

## Bare skeleton

1. **Generate by rigid group,** not the whole body at once and not single bones: [generation-split-by-rig-unit](../Lessons/generation-split-by-rig-unit.md). A body in one piece is a study: [skeleton-regional-generation-and-articulation](../Lessons/skeleton-regional-generation-and-articulation.md).
2. **A bad part of a fused body** (the skull, for example) is generated again, fitted and joined with a boolean: [geometry-regional-skull-swap](../Lessons/geometry-regional-skull-swap.md).
3. **Sculpting to a judgement does not converge;** freeze targets measured on the reference: [review-measured-targets-not-adjectives](../Lessons/review-measured-targets-not-adjectives.md).
4. **Bone paint.** Cavities and sutures come from the high: [painting-bone-cavities-sutures-from-high](../Lessons/painting-bone-cavities-sutures-from-high.md).
5. **Weights** on a fused mesh: labels spread from seeds and stopped at the creases: [rig-bone-segmentation-by-crease](../Lessons/rig-bone-segmentation-by-crease.md).
6. **Two bodies are kept:** the complete one for work, and the equipped one, in which what clothing and armour cover is cut. The cut regions are exclusive and proved in both directions: [qa-exclusive-regions-oriented-topology](../Lessons/qa-exclusive-regions-oriented-topology.md).

## More cards for this kind

- [bake-evaluated-triangulation-saved](../Lessons/bake-evaluated-triangulation-saved.md): Equal polygons do not prove an equal evaluated triangulation
- [bake-invalid-when-mesh-or-uv-changes](../Lessons/bake-invalid-when-mesh-or-uv-changes.md): Tie the bake and masks to the round's mesh and UV
- [bmesh-merged-objects-need-index-update](../Lessons/bmesh-merged-objects-need-index-update.md): Several meshes in one bmesh: update the vertex indices before counting parts
- [bmesh-vert-separate-rips-given-edges](../Lessons/bmesh-vert-separate-rips-given-edges.md): bmesh.utils.vert_separate rips every edge it is given: pass an empty list to split only a vertex's disjoint fans
- [coverage-multipose-widened-tunic](../Lessons/coverage-multipose-widened-tunic.md): Before deforming the clothing, check the stack's fit; test the coverage cut in several poses; place a shoulder pad by the silhouette of the reference
- [export-coherent-round](../Lessons/export-coherent-round.md): The project, maps and derivatives must identify the same round
- [fit-clearance-penetration-scope](../Lessons/fit-clearance-penetration-scope.md): Minimum distance does not classify contact, intentional coverage or an open shell
- [fit-placed-blend-outside-scene-reads-identity](../Lessons/fit-placed-blend-outside-scene-reads-identity.md): A fit placed.blend saved without a scene reads back with an identity matrix_world: the rigid gate passes trivially and the assembly loses the placement
- [painting-isolate-layer-contribution](../Lessons/painting-isolate-layer-contribution.md): Diagnose stains by exporting each layer's contribution
- [preview-normal-map-colour-managed-reencode](../Lessons/preview-normal-map-colour-managed-reencode.md): A normal map scaled inside Blender and re-encoded by the glTF exporter goes through the view transform: sawtooth patches per UV island
- [process-route-sheet-before-character](../Lessons/process-route-sheet-before-character.md): A new character moves only through the production runner; a stage without a proven tool blocks
- [production-run-current-stage-before-prerequisite-expansion](../Lessons/production-run-current-stage-before-prerequisite-expansion.md): References come before the 3D of a character, even when the runner offers the next stage
- [qa-proportions-measured-without-foreshortening](../Lessons/qa-proportions-measured-without-foreshortening.md): Proportion hypotheses in a review need a comparable measurement
- [rig-contact-is-not-a-rigid-grip](../Lessons/rig-contact-is-not-a-rigid-grip.md): Isolated contact does not prove a grip; uniform weights do not prove a rigid piece
- [rig-pose-depth-ambiguity](../Lessons/rig-pose-depth-ambiguity.md): Fitting a pose to one image: crouching seen from above looks like standing seen from the front; use priors that the picture justifies
- [rig-pose-landmark-semantics](../Lessons/rig-pose-landmark-semantics.md): Pose landmarks: read the structure at 6× before naming it; joint, surface and hidden points are not interchangeable
- [rig-pose-swing-twist](../Lessons/rig-pose-swing-twist.md): Limb rotation as a single vector: anatomical limits lose meaning at large angles; use swing-twist
- [uv-measured-margins-resolution](../Lessons/uv-measured-margins-resolution.md): Judge the measured margin, not the pack parameter
