# Lessons

One card per mistake that was really made and paid for. Each card says what was seen, why it happened, what cured it, how to check it and where the cure stops being true.

## How to use them

- **Before a stage:** open the page of the stage in [`Docs/Gates/`](../Gates/) and run its checks, the cheap ones first. For a kind of piece (plate, cloth, strap, quadruped, serpent ...) read its page in [`Docs/Archetypes/`](../Archetypes/).
- **When something looks wrong:** look for the symptom below, or search: `python Pipeline/catalog/catalog.py search TERMS --type lesson [--stage STAGE]`.
- **Numbers are examples.** A measure in a card belongs to the piece it was taken on. Take the method and measure your own piece.
- **Read the state.** `cause: hypothesis` and `fix: pending` in the head of a card mean what they say: the cause or the cure has not been proved.
- **A card is not a rule.** The rules are in `AGENTS.override.md`; where the two differ, the rules win and the card is corrected.

## How to add one

1. One mistake, one card. Search first: if the mistake is known, raise `recurrences` in its card and add what is new.
2. Write it as soon as the cure has been checked, in the same work block, while the numbers are at hand.
3. File name = `id`: lower case, words joined by hyphens, beginning with the area (`bake-`, `rig-`, `props-` ...).
4. The title says the lesson, not the topic: "Do not add Height to a normal that already contains it", not "Height and normals".
5. No names of people, characters or projects, and no paths of one machine. "A quadruped with chains on its back" tells a stranger more than its name. Paths start at the root of the repository.
6. Add its line to the index below, and its checks to the page of the stage in `Docs/Gates/`.
7. Run `python Pipeline/catalog/catalog.py build`: it checks the heads of all lessons and scripts.

```markdown
<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "bake-short-name-of-the-mistake",
 "title": "The lesson in one sentence",
 "stages": ["bake"],
 "archetypes": ["quadruped"],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {"check": "manual-measurement", "cost": "cheap", "scope": "what is measured, on what, with the limit"}
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "your name or team",
 "date": "2026-01-31"
}
LESSON_JSON_END -->
# The lesson in one sentence

**Symptom.** What was seen, with the number that showed it.

**Cause.** Why, as far as it is proved.

**Fix.** What cured it, with the script or the setting.

**Check.** How to know in time next time.

**Limit.** Where this does not hold, or what stays open.
```

| Field | Values |
|---|---|
| `stages` | one or more of `references`, `generation`, `regions`, `geometry`, `fit`, `coverage`, `assembled_high`, `low_uv`, `bake`, `painting`, `render`, `rig`, `engine`, `export`, `qa`, `operation`, `process`, `tooling` |
| `archetypes` | may be empty: `humanoid`, `quadruped`, `tailed_biped`, `winged_biped`, `hexapod`, `serpent`, `environment`, `cloth-tunic`, `wrapped-cloth-sash`, `leather-strap-belt`, `plate-armour`, `shoulder-accessory`, `hand-accessory` |
| `cause` | `confirmed` or `hypothesis` |
| `fix` | `validated` or `pending` |
| `checks[].check` | `visual`, `manual-measurement`, or the id of a tool, the `id` in the head of its script (`python Pipeline/catalog/catalog.py search TERMS --type tool`) |
| `checks[].cost` | `cheap`, `medium` or `expensive` |
| `rule` | `null`, or `file#anchor` of the rule it stands on |
| `sources` | may be empty; every path in it has to exist |
| `status` | `active` or `superseded` |

## Index

Each card stands once, under the stage where the mistake is made. The pages in `Docs/Gates/` list it under every stage that has to look for it.

### References

- [reference-outside-image-normalize-first](reference-outside-image-normalize-first.md): redraw an outside picture on the plain grey background, light and rest pose of the project before it becomes the concept.
- [reference-apose-from-metahuman-base-renders](reference-apose-from-metahuman-base-renders.md): give the image model a render of the real base body and its skeleton as the pose; never an angle in words.
- [production-run-current-stage-before-prerequisite-expansion](production-run-current-stage-before-prerequisite-expansion.md): references are made and reviewed before any 3D; a missing tool is built only as far as the current stage needs.
- [props-from-photographs-of-real-objects](props-from-photographs-of-real-objects.md): ask for a museum photograph of a real, worn object with its dimensions, one object per picture, and take only the geometry.

### Generation

- [generation-input-image-measured-proportion](generation-input-image-measured-proportion.md): measure the proportions in the picture before generating; a picture of the wrong length can be squashed, a mesh cannot.
- [generation-glow-becomes-a-surface](generation-glow-becomes-a-surface.md): put the fire out in the views; a glow comes back as a solid wall and is painted later as Emissive.
- [generation-meshy-clean-worn-photo](generation-meshy-clean-worn-photo.md): feed a piece its own clean picture at the angles in which it is worn; several views help only when they agree.
- [generation-meshy-plain-cloth-detail-in-paint](generation-meshy-plain-cloth-detail-in-paint.md): show cloth plain and closed; lace, openwork and fray come back as bumps, holes and drips.
- [generation-one-4k-view-beats-four-2k-views](generation-one-4k-view-beats-four-2k-views.md): in Meshy, one three-quarter picture at 4K keeps thin parts that four views at 2K melt.
- [generation-split-by-rig-unit](generation-split-by-rig-unit.md): cut an exposed skeleton into the rigid groups of its rig, not into one body and not into single bones.
- [skeleton-regional-generation-and-articulation](skeleton-regional-generation-and-articulation.md): weights and labels do not make joints on a fused mesh; prove hand, foot and jaw in motion before the low.
- [generation-local-mesh-is-hollow-inside](generation-local-mesh-is-hollow-inside.md): a local generator leaves tunnels inside; fill everything that cannot see the open before low, bake and paint.
- [geometry-regional-skull-swap](geometry-regional-skull-swap.md): generate one bad region again by itself, fit it on what both share and join it with a boolean, not with boxes.
- [geometry-ringed-body-by-construction](geometry-ringed-body-by-construction.md): keep the head of the generation and build the rings, plates and hooks that repeat.
- [props-square-by-script-grown-by-generator](props-square-by-script-grown-by-generator.md): walls, gates and everything that repeats are built by script; generate only what is grown, broken or bent.

### Regions

- [painting-glow-is-cast-from-its-source](painting-glow-is-cast-from-its-source.md): a painted glow falls on what sees the fire, not on what is near it; a thin rib gets its ID from its shape.

### Geometry

- [geometry-backface-is-not-thickness](geometry-backface-is-not-thickness.md): Two Sided draws the back of a sheet but gives it no thickness; model the layer.
- [geometry-boundary-tangents](geometry-boundary-tangents.md): a patch takes the outgoing tangents of its border as well as the positions, or the seam shows.
- [geometry-clean-leather-strap](geometry-clean-leather-strap.md): build a strap again as a clean band with a straight UV; do not remap an irregular one.
- [geometry-filtered-loop-order](geometry-filtered-loop-order.md): after points are dropped from a closed loop, start the loop again at the gap before sweeping it.
- [geometry-intersections-explicit-coverage](geometry-intersections-explicit-coverage.md): a manifold mesh can still cross itself; test the changed faces against the whole mesh.
- [geometry-late-part-carries-labels-by-parent-face](geometry-late-part-carries-labels-by-parent-face.md): add a forgotten part as closed shells; each new face carries the label and UV of its parent.
- [geometry-layer-under-overhang-shadow](geometry-layer-under-overhang-shadow.md): a layer that looks too dark may sit too deep; move it to its place before touching the paint.
- [geometry-layers-before-uv](geometry-layers-before-uv.md): missing layers and thickness are cured in the mesh; no UV and no normal map brings them back.
- [geometry-mirror-the-good-half](geometry-mirror-the-good-half.md): a symmetric new piece is its good half mirrored, not the lopsided one of the generator.
- [geometry-openings-per-layer](geometry-openings-per-layer.md): find out to which layer an opening belongs in the reference before closing it.
- [geometry-parametric-shell-construction](geometry-parametric-shell-construction.md): zip the borders of a cap by length, run bands on a field, and rest the rim on the whole support.
- [geometry-snapshot-semantic-lineage](geometry-snapshot-semantic-lineage.md): before freezing a border, trace where its points came from; the frozen part may be the fault.
- [gate-no-paint-on-failed-geometry](gate-no-paint-on-failed-geometry.md): no paint before geometry and fit have passed; a failed gate sends the piece back to the stage that caused it.

### Fit and coverage

- [fit-never-deform-cut-hidden](fit-never-deform-cut-hidden.md): fit by position, rotation and uniform scale, and cut the hidden layer on a derived copy; never bend a piece.
- [fit-depth-measured-on-bone](fit-depth-measured-on-bone.md): the front views place a shoulder pad left, right, up and down; its depth is measured on the bone.
- [fit-clearance-penetration-scope](fit-clearance-penetration-scope.md): a smallest distance does not say whether two pieces touch, cross or cover on purpose; write down its scope.
- [fit-clothing-stack-cut-at-surface](fit-clothing-stack-cut-at-surface.md): move the clothes as one stack until the body sits inside, then cut the body just under the cloth.
- [coverage-multipose-widened-tunic](coverage-multipose-widened-tunic.md): look at the coverage cut in several poses, and check the stack before blaming the cloth.
- [fit-eyeball-deep-under-the-brow](fit-eyeball-deep-under-the-brow.md): an eyeball sits deep, its centre above the visible iris, so that the brow covers its top.
- [fit-instances-and-derived-cut-in-the-rigid-gate](fit-instances-and-derived-cut-in-the-rigid-gate.md): a pair gets one rigid transform per side; a covered cut is proved by a map back to the source faces.
- [fit-invalid-when-support-changes](fit-invalid-when-support-changes.md): when the piece underneath changes, every fit that rests on it is open again.
- [fit-placed-blend-outside-scene-reads-identity](fit-placed-blend-outside-scene-reads-identity.md): link an object to a scene before saving or reading its place, or its matrix reads as identity and the gate passes for nothing.

### Assembled high

- [assembly-flat-colour-overlap-audit](assembly-flat-colour-overlap-audit.md): fits that pass alone can cross together; audit the whole assembly with one flat colour per piece.
- [assembly-owner-correction-must-be-registered](assembly-owner-correction-must-be-registered.md): before assembling, list the corrections ordered since the last one and the registered file that holds each.
- [assembly-placement-review-reference-side-by-side](assembly-placement-review-reference-side-by-side.md): have somebody else judge the placement beside the reference and answer in millimetres and degrees.

### Low and UV

- [low-bilateral-distance-regressions](low-bilateral-distance-regressions.md): measure high to low and low to high, and read p99 and the maximum; a better p95 can hide a worse tail.
- [low-count-parts-not-planes-on-a-lying-body](low-count-parts-not-planes-on-a-lying-body.md): count a lying body by its parts, grooves, teeth and tips; horizontal cuts say nothing there.
- [low-shared-lines-per-panel](low-shared-lines-per-panel.md): the rows of a panel are chosen for all its columns together, or the edges zigzag.
- [low-belt-parametric-construction](low-belt-parametric-construction.md): a belt low is built from measures, with its holes and its buckle, not reduced from the high.
- [low-tails-and-fringes-voxel](low-tails-and-fringes-voxel.md): thin tails are built as clean cloth and fringe as cards; the voxel low does not get there.
- [low-quadriflow-melts-stylized-features](low-quadriflow-melts-stylized-features.md): QuadriFlow melts small ears and noses; voxel plus decimation keeps them.
- [low-simplify-thin-layer-glue](low-simplify-thin-layer-glue.md): the simplifier can glue the two sheets of a thin layer; lock that edge and run again.
- [low-metahuman-conform-pose-fit](low-metahuman-conform-pose-fit.md): pose a conformed MetaHuman low onto the high through its skeleton before measuring or baking.
- [low-metahuman-native-hands-from-template](low-metahuman-native-hands-from-template.md): give the donor the longer hands of the high through its bones, never by wrapping the surface.
- [metahuman-neck-seam-weights](metahuman-neck-seam-weights.md): average the weights on both sides of the neck seam, or it opens in every pose.
- [uv-garment-sewing-pattern-not-chart-soup](uv-garment-sewing-pattern-not-chart-soup.md): clean the garment's low first, then cut its UV on the sewing lines: 17 islands instead of 439.
- [uv-handles-one-island-per-component](uv-handles-one-island-per-component.md): count the handles of the low first; a surface with a handle never opens flat. Then one island per physical part.
- [uv-measured-margins-resolution](uv-measured-margins-resolution.md): the gap that counts is the one measured on the sheet, not the number given to the packer.
- [uv-normalize-every-island](uv-normalize-every-island.md): no overlap is not enough; bring every island to one density and look at the checker.
- [uv-variable-profile-slim](uv-variable-profile-slim.md): where the section of a wrap changes, unfold it with SLIM; keep the UV by construction for constant sections.
- [bmesh-vert-separate-rips-given-edges](bmesh-vert-separate-rips-given-edges.md): pass an empty list to `vert_separate`; every edge you name is ripped open.
- [painting-texture-sets-by-anatomy](painting-texture-sets-by-anatomy.md): measure pixels per centimetre by region, and give more of the sheet to what is looked at.
- [props-look-at-substance-and-parts](props-look-at-substance-and-parts.md): numbers pass while meat is labelled as wood; look at three pictures of every prop of a batch.
- [hair-cards-after-the-high](hair-cards-after-the-high.md): keep hair out of the views; make it afterwards from guide curves, cards and an atlas of strands.

### Bake

- [bake-invalid-when-mesh-or-uv-changes](bake-invalid-when-mesh-or-uv-changes.md): a new mesh or UV throws away its bake and masks; tie each map to the hashes of its source.
- [bake-evaluated-triangulation-saved](bake-evaluated-triangulation-saved.md): two files with equal polygons can triangulate differently; tie the maps to the triangles that are saved.
- [bake-per-corner-normals-tbn](bake-per-corner-normals-tbn.md): black texels can come from a broken corner normal; repair the normal, not the pixel.
- [bake-raw-and-coverage-stages](bake-raw-and-coverage-stages.md): keep the raw bake and account for every texel that a later step replaces.
- [bake-halo-from-low-support-geometry](bake-halo-from-low-support-geometry.md): a halo that stays means the low has lost a step of the high; repair that place.
- [bake-loose-plate-in-front-is-a-miss](bake-loose-plate-in-front-is-a-miss.md): a ray that hits a plate hanging in front is a miss; recognise it by the material of the piece.
- [bake-close-up-artifacts-record-and-advance](bake-close-up-artifacts-record-and-advance.md): judge the bake at game distance; specks seen only in close-up are written down and left.
- [blender-gpu-factory-startup](blender-gpu-factory-startup.md): under `--factory-startup` Cycles falls back to the processor until the compute device type is set.
- [preview-normal-map-colour-managed-reencode](preview-normal-map-colour-managed-reencode.md): scale normal maps outside Blender; inside, they go through the view transform and break up.
- [props-colour-and-substance-before-the-bake](props-colour-and-substance-before-the-bake.md): try the colours on the raw high in ten seconds, before a batch is baked and painted.

### Painting

- [painting-visual-not-technical-quality](painting-visual-not-technical-quality.md): maps without an error can still look poor; every material needs three scales and recesses that read as deep.
- [painting-swatch-colour-not-procedural](painting-swatch-colour-not-procedural.md): the colour of a material comes from a flat swatch made from the reference, not from noise.
- [painting-material-isolation-all-channels](painting-material-isolation-all-channels.md): borders between materials come from geometry and hold in every channel, not only in colour.
- [painting-material-mask-from-geometry](painting-material-mask-from-geometry.md): measure the bands on the current low; masks inherited from an older version land in the wrong place.
- [painting-material-mask-from-high-thickness](painting-material-mask-from-high-thickness.md): cloth, hinge and post are told apart by their thickness on the high; bake that as the ID.
- [painting-depth-three-scales](painting-depth-three-scales.md): measure the size of wear on the model; the nominal scale of a mask says little.
- [painting-relief-by-real-size](painting-relief-by-real-size.md): find lips and furrows by curvature in metres; smoothing steps mean something else on every triangle size.
- [painting-one-tone-per-sculpted-scale](painting-one-tone-per-sculpted-scale.md): give each sculpted scale a tone of its own, divided on the high from seeds.
- [painting-ao-ray-misses-and-definition](painting-ao-ray-misses-and-definition.md): fill the black of missed rays from a second bake, then use AO to give form in any light.
- [painting-height-in-normal-only-once](painting-height-in-normal-only-once.md): deliver the combined normal, or the normal plus Height, never both.
- [painting-isolate-layer-contribution](painting-isolate-layer-contribution.md): find a stain by exporting with one layer hidden at a time.
- [painting-washed-out-colour-diagnosis](painting-washed-out-colour-diagnosis.md): look at the unlit BaseColor first; often the light or the specular is at fault, not the colour.
- [painting-felt-specular-veil](painting-felt-specular-veil.md): felt under full specular gets a grey veil; give it half.
- [painting-white-specks-are-fine-gloss](painting-white-specks-are-fine-gloss.md): fine masks on skin carry colour only; gloss belongs in broad patches and deep folds.
- [painting-wide-thin-sheet-is-rough](painting-wide-thin-sheet-is-rough.md): a membrane that looks like plastic needs about 0.8 roughness, not another colour.
- [painting-cloth-weave-scale-and-value](painting-cloth-weave-scale-and-value.md): set the weave in millimetres on the model, and keep light threads under about 15 %.
- [painting-hems-guided-per-panel](painting-hems-guided-per-panel.md): a hem follows one smooth line per panel; a tear cuts it and does not lead it.
- [painting-leather-stains-and-crackle](painting-leather-stains-and-crackle.md): leather wants cracks projected in 3D and uneven wear; a crack texture at mid-grey only lightens it.
- [painting-bone-cavities-sutures-from-high](painting-bone-cavities-sutures-from-high.md): take the dark of cavities and sutures from the relief of the high, and give the teeth their own region.
- [painting-projection-end-faces-spine](painting-projection-end-faces-spine.md): a side projection smears on end faces; blend to a second axis or use triplanar.
- [painting-texels-projection-resolution](painting-texels-projection-resolution.md): more pixels do not repair a bad UV; measure texels per detail at the delivery size.
- [painting-variant-is-a-recoloured-stack](painting-variant-is-a-recoloured-stack.md): a colour variant repaints the layers with other swatches; a tint over the finished map looks like a tint.

### Render and pictures

- [render-common-conditions](render-common-conditions.md): compare pieces only under one light and one standard, BaseColor and PBR.
- [render-comparable-framing](render-comparable-framing.md): a smaller picture has fewer pixels, not less detail; compare crops at one scale.
- [render-orientation-between-engines](render-orientation-between-engines.md): the same HDRI is turned differently in two programs; calibrate with a grey card and a mirror sphere.
- [render-actual-preset-snapshot](render-actual-preset-snapshot.md): save camera, floor, background and light, and read them back; the name of a preset proves nothing.
- [video-measure-every-frame-for-jumps](video-measure-every-frame-for-jumps.md): one picture a second hides jumps; compare every frame with the one before, in blocks.

### Rig, pose and animation

- [rig-ribs-and-upper-limbs-keep-their-own-bone](rig-ribs-and-upper-limbs-keep-their-own-bone.md): ribs follow the trunk only, and upper arm and thigh own the skin of their column.
- [rig-solver-measures-what-the-gate-measures](rig-solver-measures-what-the-gate-measures.md): a weight solver has to score with the poses, limits and unit of the gate that judges it.
- [rig-bone-segmentation-by-crease](rig-bone-segmentation-by-crease.md): on a fused skeleton, walk from seeds along the surface and make concave creases expensive; the labels then meet at the joints.
- [rig-control-rig-rigify-offset](rig-control-rig-rigify-offset.md): pose through controls with limits; copy Rigify through offset bones, because it rolls the limbs.
- [rig-pose-landmark-semantics](rig-pose-landmark-semantics.md): enlarge the reference six times before naming a joint; knuckle rows are easily taken for each other.
- [rig-pose-depth-ambiguity](rig-pose-depth-ambiguity.md): one image fits a crouch as well as a stand; hold camera and pelvis with reasons, and check the balance in 3D.
- [rig-pose-swing-twist](rig-pose-swing-twist.md): split a limb's turn into swing and twist, or its anatomical limits mean nothing.
- [rig-pose-coupled-converging-fingers](rig-pose-coupled-converging-fingers.md): tie the last finger joint to the middle one and let the fingers converge; free joints make a claw.
- [rig-hand-fanned-metacarpals](rig-hand-fanned-metacarpals.md): a hand that looks too big may only be fanned; knuckles stand 17-21 mm apart.
- [rig-contact-is-not-a-rigid-grip](rig-contact-is-not-a-rigid-grip.md): touching is not holding; and a rigid plate hangs on one bone, not on equal shares of several.
- [rig-pose-exact-intersection-validation](rig-pose-exact-intersection-validation.md): count crossing triangles on the posed mesh; distances to simple stand-ins missed hundreds.
- [rig-contact-measure-on-open-skin](rig-contact-measure-on-open-skin.md): counting ray hits fails on a creature with open wings; use the winding number of trunk and limbs.
- [rig-lay-the-wing-fold-out-as-angles-first](rig-lay-the-wing-fold-out-as-angles-first.md): write the folded wing as angles and keep its rods in order before the first weight.
- [geometry-wing-is-one-sheet-per-gap](geometry-wing-is-one-sheet-per-gap.md): a wing that folds is one open sheet per gap, holes in an opacity map, with bones for its pleats.
- [animation-paws-step-never-slide](animation-paws-step-never-slide.md): a paw stays where it stands until it steps, and the step is blended in the joints.
- [animation-falls-are-baked-physics](animation-falls-are-baked-physics.md): author the blow, simulate the fall and bake it into the clip; a keyed dead body stays stiff.
- [animation-limp-chain-is-a-rope](animation-limp-chain-is-a-rope.md): a limp chain is a rope with low friction lying on the skin, not a row of pendulums.
- [animation-passages-are-clips-not-blends](animation-passages-are-clips-not-blends.md): starts, stops and changes of gait are clips of their own; blends carry on the inertia elsewhere.
- [animation-clip-ends-inherit-the-solved-pose](animation-clip-ends-inherit-the-solved-pose.md): clips that meet in a pose must also share the turn the solver chose there.
- [animation-variety-comes-from-the-blow](animation-variety-comes-from-the-blow.md): several idles and attacks, each with its own reach, height and rhythm; locomotion can stay one clip each.
- [animation-arachnid-with-a-sac](animation-arachnid-with-a-sac.md): with six legs round a sac, measure every leg against head and sac on every frame, and let the sac give way.

### Engine

- [engine-single-project-preview](engine-single-project-preview.md): one Unreal project, the Basic level as preview, real units and imported normals in the FBX.
- [engine-unreal-59-package-refusals](engine-unreal-59-package-refusals.md): five things Unreal 5.9 refuses from Python when a creature is packed, with the way round each.
- [engine-animation-blueprint-and-control-rig-in-code](engine-animation-blueprint-and-control-rig-in-code.md): a Control Rig that compiles can still move nothing; turn every control and count the bones.
- [engine-metahuman-fbx-import-layout](engine-metahuman-fbx-import-layout.md): a MetaHuman FBX brings a root turned into an object and half a head skeleton; merge them before use.
- [engine-pose-test-must-not-play-compressed-data](engine-pose-test-must-not-play-compressed-data.md): test poses with every key stored; the codec's error can be larger than the limit.
- [engine-blurred-coat-is-streaming-switched-off](engine-blurred-coat-is-streaming-switched-off.md): a blurred texture in a picture is streaming; load the mips before the shot.
- [engine-prove-a-stain-by-switching-one-light](engine-prove-a-stain-by-switching-one-light.md): a strange colour goes when one light goes: find which before repainting.
- [engine-python-has-no-numpy](engine-python-has-no-numpy.md): record inside Unreal as JSON and compute outside it.
- [low-one-lod-maker-per-level](low-one-lod-maker-per-level.md): name one LOD maker per level instead of loosening the limit.
- [level-written-room-measured-for-the-party](level-written-room-measured-for-the-party.md): write the sizes a party needs first, build the rooms from a table and let a script walk them.
- [level-light-is-measured-islands](level-light-is-measured-islands.md): measure the brightness of the reference pictures; weak fill, separate fires, one light on the hero.
- [level-hide-what-covers-the-hero](level-hide-what-covers-the-hero.md): what is built over a road vanishes whole; what stands in front of the hero opens as a hole.

### Export

- [export-coherent-round](export-coherent-round.md): paint project, maps and models of one delivery come from one round; name what is still old.
- [export-maps-native-precision](export-maps-native-precision.md): compare delivered maps with a fresh export at their own size and bit depth; a saved project proves nothing.
- [export-physical-scale-of-source](export-physical-scale-of-source.md): generators deliver every piece at the same size; measure and scale after every import.
- [export-grip-pivot](export-grip-pivot.md): a hand item has its origin at the grip, a hat at the centre of its opening.
- [export-round-trip-normals-microfaces](export-round-trip-normals-microfaces.md): import the export again; tiny faces and normals change on the way.
- [export-skeletal-fbx-root-scale](export-skeletal-fbx-root-scale.md): a skeletal FBX in metres gives Unreal a root scaled 100; convert units on the exported copy.
- [export-clip-keeps-the-place-of-the-clip-before](export-clip-keeps-the-place-of-the-clip-before.md): clear the pose before every clip, or one without pelvis keys takes the place of the last.
- [fbx-geometry-probe-disable-texture-search](fbx-geometry-probe-disable-texture-search.md): switch the image search off when an FBX is read only for its geometry.

### Review and QA

- [review-measured-targets-not-adjectives](review-measured-targets-not-adjectives.md): "too thick" and "too thin" swing for ever; freeze a width measured on the reference.
- [review-counts-need-their-criterion](review-counts-need-their-criterion.md): write what was counted beside every number.
- [qa-proportions-measured-without-foreshortening](qa-proportions-measured-without-foreshortening.md): an oblique picture shortens fingers and jaws; measure in a straight view, as a ratio.
- [qa-exclusive-regions-oriented-topology](qa-exclusive-regions-oriented-topology.md): each vertex belongs to exactly one region, and "nothing else changed" is proved in both directions.
- [bmesh-merged-objects-need-index-update](bmesh-merged-objects-need-index-update.md): update the vertex indices after merging meshes, or the count of parts is wrong.

### Process

- [process-route-sheet-before-character](process-route-sheet-before-character.md): a model moves only through the runner; a stage without a proven tool blocks instead of being improvised.
- [process-stage-time-and-cycle-budget](process-stage-time-and-cycle-budget.md): every stage has an expected time, a limit and a number of attempts; two like failures change the method.
- [process-restart-carries-repairs](process-restart-carries-repairs.md): a restart takes the cured tool errors along; only the references are new.
- [process-runner-parallel-lanes](process-runner-parallel-lanes.md): one command per piece at a time; a finished result is recovered with `submit`, not made again.
- [process-adoption-slice-reopen-flat-order](process-adoption-slice-reopen-flat-order.md): compare the status before and after a recipe change; only what depends on it may open again.
- [process-decision-evidence-hash-basis](process-decision-evidence-hash-basis.md): say what a hash was taken of, the file or its content.
- [process-parallel-worker-integration](process-parallel-worker-integration.md): each worker owns its files and one merges the shared ones; look for test files that git ignores.

### Operation

- [process-timeouts-and-background-waits](process-timeouts-and-background-waits.md): every tool has a timeout and long jobs run in the background; never wait in a foreground loop.
- [process-shell-heredoc-mangles-backslashes](process-shell-heredoc-mangles-backslashes.md): patch files with a script file or the editor; a heredoc turns `\b` into a byte.
- [operation-background-paths-and-saving](operation-background-paths-and-saving.md): absolute paths, and a look at the file after every export that runs without a window.
- [operation-recovery-before-cleanup](operation-recovery-before-cleanup.md): make the maps again from what will be kept before deleting the rest.
- [operation-message-to-workflow-agent-duplicates](operation-message-to-workflow-agent-duplicates.md): a message to an agent inside a running workflow starts a second copy that writes the same files.

### Tooling

- [toolbox-headless-tests](toolbox-headless-tests.md): tools and tests never open a window; a picture they cannot take is marked as pending.
- [test-deadline-races-under-load](test-deadline-races-under-load.md): count a deadline from the event that was seen, not from the start of the test.
- [tooling-json-depth-bound-linear-scan](tooling-json-depth-bound-linear-scan.md): refuse deep JSON with one scan of the text; a parse callback was 44 times slower.
