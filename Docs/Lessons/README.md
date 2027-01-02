# Lessons

One card per mistake that was really made and paid for. Each card says what was seen, why it happened, what cured it, how to check it and where the cure stops being true.

## How to use them

- **Before a stage:** open the page of the stage in [`Docs/Gates/`](../Gates/) and run its checks, the cheap ones first. For a kind of piece (plate, cloth, strap, quadruped, serpent ...) read its page in [`Docs/Archetypes/`](../Archetypes/).
- **When something looks wrong:** do not read this whole page; ask in English, the symptom and the probable cause in one line: `python Pipeline/knowledge/knowledge.py search "QUESTION"`, then `read ID` ([how it works](../../Pipeline/knowledge/README.md)).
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
- [reference-like-x-starts-from-a-picture-of-x](reference-like-x-starts-from-a-picture-of-x.md): when the owner names a model, the first file of the work is a picture of it; write from the picture, not from memory.
- [reference-apose-from-metahuman-base-renders](reference-apose-from-metahuman-base-renders.md): give the image model a render of the real base body and its skeleton as the pose; never an angle in words.
- [production-run-current-stage-before-prerequisite-expansion](production-run-current-stage-before-prerequisite-expansion.md): references are made and reviewed before any 3D; a missing tool is built only as far as the current stage needs.
- [props-from-photographs-of-real-objects](props-from-photographs-of-real-objects.md): ask for a museum photograph of a real, worn object with its dimensions, one object per picture, and take only the geometry.
- [views-front-and-back-one-width](views-front-and-back-one-width.md): seen from far away the back is the front in a mirror; measure width against width before the owner sees the board, models that only look pass a back a quarter too wide.
- [reference-back-view-shows-the-heels](reference-back-view-shows-the-heels.md): on a back view the hind toes point toward the head; claws facing the camera are a foot turned around, and the width check does not see it.
- [reference-clay-view-only-takes-the-colour-away](reference-clay-view-only-takes-the-colour-away.md): ask for clay that only loses its colour; "deep and crisp" in the prompt is cut deeper still by the generator.
- [reference-hands-seen-from-the-edge](reference-hands-seen-from-the-edge.md): the A-pose is the rest pose of the engine's own mannequin, traced from a render of a body that stands in it; never from memory, never straight arms.
- [reference-heights-from-a-survey-before-the-fit](reference-heights-from-a-survey-before-the-fit.md): check the heights and girths of a drawn figure against a survey of real people before fitting a mesh to it.
- [references-piece-that-seems-missing-is-looked-up-in-the-switches-first](references-piece-that-seems-missing-is-looked-up-in-the-switches-first.md): a scalloped collar that seemed not built was the rein with its cloth tongues, built by the script and switched off in that lane.
- [reference-approved-animal-view-is-measured-against-real-ones](reference-approved-animal-view-is-measured-against-real-ones.md): hock, back and stifle of an approved view were outside of the real range, and generator, rig and paint paid for it; a second generation by region did not help, because the picture was the limit.
- [reference-a-concept-has-one-hero-and-is-drawn-anew](reference-a-concept-has-one-hero-and-is-drawn-anew.md): one idea and one rich place, the rest calm; after a refusal a new picture from approved inputs, never picture on picture; six cuts of 440 pixels beside approved ones before it is shown.
- [reference-player-equipment-keeps-the-body-of-the-player](reference-player-equipment-keeps-the-body-of-the-player.md): the pose render of the player's body goes in first; heaviness comes from layered plates, not from a broader figure; name silhouette, value groups and calm places, and describe real metal instead of only forbidding noise.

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
- [generation-complexity-analysis-splits-the-high](generation-complexity-analysis-splits-the-high.md): a generator shares its detail over the picture; count the pixels of each region and give the head and what is ornate a generation of its own.
- [generation-a-large-piece-is-divided-before-its-pictures](generation-a-large-piece-is-divided-before-its-pictures.md): one generation holds about 930 pixels along the longest side; above 1 to 1.5 cm a pixel the piece gets parts.
- [generation-the-network-cut-out-eats-plain-walls](generation-the-network-cut-out-eats-plain-walls.md): pictures on a plain ground are cut out by that ground; the network loses smooth walls.
- [fit-a-piece-that-is-cut-keeps-its-inner-walls](fit-a-piece-that-is-cut-keeps-its-inner-walls.md): `clean.py --closed` before any cut or joining; rings of a tower meet by their corner lines.
- [generation-furniture-from-its-front-alone-has-invented-legs](generation-furniture-from-its-front-alone-has-invented-legs.md): a thing on legs gets its side and its back as pictures; look at six sides before it is praised.
- [generation-long-body-perspective-shrinks-hind-legs](generation-long-body-perspective-shrinks-hind-legs.md): a long body from four flat views needs a camera of about 4 degrees; measure every pair of legs before anything is built on the body.
- [generation-commit-memory-is-not-free-ram](generation-commit-memory-is-not-free-ram.md): the guard counts what Windows can promise, RAM plus page file; when a run ends for memory beside free RAM, enlarge the page file.
- [generation-torn-small-shells-taken-from-the-sibling](generation-torn-small-shells-taken-from-the-sibling.md): thin fingers may come out with torn shells; take the hands of the sibling and let the own wrist go over into them, never a plane cut at the cuff.
- [generation-an-open-plate-comes-back-walled](generation-an-open-plate-comes-back-walled.md): a plate open on one side gets a wall over the opening; look at that side before the long cleaning, open it or build the plate by script.
- [generation-soft-lights-of-a-picture-come-back-as-bulges](generation-soft-lights-of-a-picture-come-back-as-bulges.md): polished metal in a picture is light, not form: look at the clay from the side, and build a plain plate by script.
- [geometry-whole-body-in-one-generation-is-too-plain](geometry-whole-body-in-one-generation-is-too-plain.md): a large body needs generations by region like its head; judge the bare high beside the piece the owner named as the bar, not only beside its picture.
- [generation-views-that-disagree-about-a-cleft-give-a-third-claw](generation-views-that-disagree-about-a-cleft-give-a-third-claw.md): compare the clefts of every foot in the front and the side picture; a generator believes both and cuts both.
- [generation-a-part-sculpted-from-a-crop-is-laid-outline-on-outline](generation-a-part-sculpted-from-a-crop-is-laid-outline-on-outline.md): a generator completes what a crop cuts off, so the box of the sculpture is not the box of the crop; fit outline on outline inside the window of the crop, then in 3D from several turns; look at its front and far side before building on it

### Regions

- [painting-constant-gloss-layers-wash-out-the-sheet](painting-constant-gloss-layers-wash-out-the-sheet.md): wide layers with one roughness keep a sixth of the variation below them; .30 at most, measured in round 1.
- [painting-glow-is-cast-from-its-source](painting-glow-is-cast-from-its-source.md): a painted glow falls on what sees the fire, not on what is near it; a thin rib gets its ID from its shape.
- [regions-a-second-strokes-file-needs-its-own-view-names](regions-a-second-strokes-file-needs-its-own-view-names.md): two files of strokes with a view of the same name throw the strokes of one through the camera of the other.
- [regions-a-part-name-is-not-a-material](regions-a-part-name-is-not-a-material.md): a high in named parts still needs labels by surface: the gum bulged through the cheek and painted a patch there.

### Geometry

- [geometry-backface-is-not-thickness](geometry-backface-is-not-thickness.md): Two Sided draws the back of a sheet but gives it no thickness; model the layer.
- [geometry-boundary-tangents](geometry-boundary-tangents.md): a patch takes the outgoing tangents of its border as well as the positions, or the seam shows.
- [geometry-clean-leather-strap](geometry-clean-leather-strap.md): build a strap again as a clean band with a straight UV; do not remap an irregular one.
- [geometry-borrowed-relief-is-limited-and-crosses-no-step](geometry-borrowed-relief-is-limited-and-crosses-no-step.md): relief borrowed for a regrown patch is limited, and its donor patch crosses no step.
- [geometry-filtered-loop-order](geometry-filtered-loop-order.md): after points are dropped from a closed loop, start the loop again at the gap before sweeping it.
- [geometry-intersections-explicit-coverage](geometry-intersections-explicit-coverage.md): a manifold mesh can still cross itself; test the changed faces against the whole mesh.
- [geometry-late-part-carries-labels-by-parent-face](geometry-late-part-carries-labels-by-parent-face.md): add a forgotten part as closed shells; each new face carries the label and UV of its parent.
- [geometry-layer-under-overhang-shadow](geometry-layer-under-overhang-shadow.md): a layer that looks too dark may sit too deep; move it to its place before touching the paint.
- [geometry-layers-before-uv](geometry-layers-before-uv.md): missing layers and thickness are cured in the mesh; no UV and no normal map brings them back.
- [geometry-marks-from-the-guide-are-measured-again-on-the-generated-mesh](geometry-marks-from-the-guide-are-measured-again-on-the-generated-mesh.md): marks for a cut read off the guide were 1 to 2 cm off on the generated mesh; measure them again after placing.
- [geometry-mirror-the-good-half](geometry-mirror-the-good-half.md): a symmetric new piece is its good half mirrored, not the lopsided one of the generator.
- [geometry-a-generated-skin-may-be-two-layers](geometry-a-generated-skin-may-be-two-layers.md): speckles after simplifying, folds that stop a join: the skin is a double shell; four crossings of a line instead of two; keep the outer layer.
- [geometry-openings-per-layer](geometry-openings-per-layer.md): find out to which layer an opening belongs in the reference before closing it.
- [geometry-parametric-shell-construction](geometry-parametric-shell-construction.md): zip the borders of a cap by length, run bands on a field, and rest the rim on the whole support.
- [geometry-snapshot-semantic-lineage](geometry-snapshot-semantic-lineage.md): before freezing a border, trace where its points came from; the frozen part may be the fault.
- [gate-no-paint-on-failed-geometry](gate-no-paint-on-failed-geometry.md): no paint before geometry and fit have passed; a failed gate sends the piece back to the stage that caused it.
- [geometry-cloth-is-a-piece-of-its-own](geometry-cloth-is-a-piece-of-its-own.md): decide with the references that hanging cloth is a piece of its own; a skirt fused with the legs fails in every group of clips.
- [body-form-from-a-real-body-not-from-strokes](body-form-from-a-real-body-not-from-strokes.md): limbs drawn as cords after a board were refused twice; form from a free real body, girth from a survey, muscles as broad bellies beside photographs.
- [body-legs-and-hands-before-uv](body-legs-and-hands-before-uv.md): good weights, clean clips and a close outline do not say whether a leg is a leg; lay the bare clay beside a photograph.
- [geometry-bigger-form-needs-a-new-mesh](geometry-bigger-form-needs-a-new-mesh.md): moving the points of a low makes no new ones; a volume that was never modelled needs a new mesh, UV and pattern.
- [geometry-body-openings-from-the-mesh-own-faces](geometry-body-openings-from-the-mesh-own-faces.md): bring the small faces of the mesh to where the opening goes before hollowing it; no rim, no floor.
- [cloth-cone-folds-need-a-wide-cut-and-bending-resistance](cloth-cone-folds-need-a-wide-cut-and-bending-resistance.md): a narrow cut and a limp cloth give shallow waves that die out upward: cut 60 to 70 % wide at the hem, few folds, resistance; after it every free edge has moved.
- [geometry-band-offset-straight-down-from-a-steep-edge-is-squeezed](geometry-band-offset-straight-down-from-a-steep-edge-is-squeezed.md): a braid 9 mm wide, set 30 mm straight down from an arched top edge, was 1.5 mm wide where the arc falls steeply and baked as a dotted line of black specks.
- [geometry-relief-of-ornament-is-measured-beside-the-picture-before-the-bake](geometry-relief-of-ornament-is-measured-beside-the-picture-before-the-bake.md): rims 4 mm high and a twig of 1 mm passed as form and looked like drawn-on sheet metal once painted; lay the bare clay beside the picture at one size and measure both.
- [geometry-drape-is-smoothed-in-height-and-in-side-distance](geometry-drape-is-smoothed-in-height-and-in-side-distance.md): a flank plate kept a crease because only its side distance was smoothed, not the height; smooth both and walk the outline on the smoothed surface.
- [geometry-cloth-faces-are-wound-with-their-normals](geometry-cloth-faces-are-wound-with-their-normals.md): a two-sided cloth wound against its normals draws nearly black; test it.
- [geometry-bring-the-high-into-the-pose-of-the-rig-before-new-parts](geometry-bring-the-high-into-the-pose-of-the-rig-before-new-parts.md): a new hand, built on the skeleton in use, seemed to stand 4 to 6 cm beside the wrist of the high; first measure the angle of each bone in both, turn the limbs of the high into the rest pose of the rig, and save that as the high everything else is built on and measured against.
- [geometry-a-joint-that-is-only-seam-is-a-tube-fitted-to-both-limbs](geometry-a-joint-that-is-only-seam-is-a-tube-fitted-to-both-limbs.md): the elbow of a generated armoured body was seams and knobs all round; lay an even grid round the axis of the limb (upper limb, joint, lower limb), fit it only to the sound surface of both limbs, leave the whole bad half of the joint out, not only a ball round each knob, and draw the seams anew on the result.
- [geometry-seams-that-meet-end-to-end-are-one-line-that-runs-through](geometry-seams-that-meet-end-to-end-are-one-line-that-runs-through.md): small ticks and torn triangles stood at places where three seams of a panelled body meet; join the two that carry each other on into one smooth line before the mesh is built, and let the third end exactly on it.
- [geometry-bare-cloth-between-plates-hangs-in-least-bend](geometry-bare-cloth-between-plates-hangs-in-least-bend.md): an armpit pinched into folds; even the body where no plate holds it, then solve the cloth for the least bend with the foot of the edge free; look from below.
- [geometry-round-plated-form-is-one-low-wave-surface](geometry-round-plated-form-is-one-low-wave-surface.md): a plated skull came out broader than its high; one smooth form of few waves through all plates, seams cut in afterwards; breadth every 5 mm from the top shows it.
- [geometry-grooves-of-a-branching-form-are-bridged-by-a-field](geometry-grooves-of-a-branching-form-are-bridged-by-a-field.md): a foot eased over its own folded triangles kept a crease at every groove; a smooth field through the good points alone has none, the wall of the sole given to it too.
- [geometry-a-good-build-is-kept-before-the-next-cure](geometry-a-good-build-is-kept-before-the-next-cure.md): a build that passes is committed and kept under its own name before the next cure; new is sewn to passed on a closed loop of its own edges, and a seam changes over at one shared station.
- [high-an-outline-that-fits-says-nothing-of-the-form-between](high-an-outline-that-fits-says-nothing-of-the-form-between.md): a body 1.4 mm from the outline of the concept still had its muscles drawn on; judge a fit by something it was not fitted to.

### Fit and coverage

- [fit-never-deform-cut-hidden](fit-never-deform-cut-hidden.md): fit by position, rotation and uniform scale, and cut the hidden layer on a derived copy; never bend a piece.
- [fit-depth-measured-on-bone](fit-depth-measured-on-bone.md): the front views place a shoulder pad left, right, up and down; its depth is measured on the bone.
- [fit-clearance-penetration-scope](fit-clearance-penetration-scope.md): a smallest distance does not say whether two pieces touch, cross or cover on purpose; write down its scope.
- [fit-clothing-stack-cut-at-surface](fit-clothing-stack-cut-at-surface.md): move the clothes as one stack until the body sits inside, then cut the body just under the cloth.
- [fit-every-plate-is-measured-on-the-figure-before-the-join](fit-every-plate-is-measured-on-the-figure-before-the-join.md): a painted suit was refused plate by plate for size, place and straps that ended in the air; table of every piece against the figure, made on the seated pieces.
- [fit-the-hand-of-a-glove-comes-from-the-body-not-the-generator](fit-the-hand-of-a-glove-comes-from-the-body-not-the-generator.md): the thumb of a generated glove stood 9 cm from the thumb of the body; wrist to fingertips is the body's own hand made thicker.
- [fit-each-worn-layer-is-built-on-the-layer-below-it](fit-each-worn-layer-is-built-on-the-layer-below-it.md): felt laid on a plated body broke at its edge; it takes its form from the calm blanket.
- [fit-soft-piece-is-carried-by-a-net-out-of-one-closed-volume](fit-soft-piece-is-carried-by-a-net-out-of-one-closed-volume.md): cloth pushed point by point tore twice; body and worn pieces as one volume, the garment carried by nodes 30 mm apart, its end cut 40 mm inside the next piece.
- [fit-side-of-the-nearest-face-lies-on-thin-sheets](fit-side-of-the-nearest-face-lies-on-thin-sheets.md): distances between thin worn layers came out as false depths of 20 to 30 mm; ask with the winding number, and test the test.
- [coverage-multipose-widened-tunic](coverage-multipose-widened-tunic.md): look at the coverage cut in several poses, and check the stack before blaming the cloth.
- [fit-eyeball-deep-under-the-brow](fit-eyeball-deep-under-the-brow.md): an eyeball sits deep, its centre above the visible iris, so that the brow covers its top.
- [fit-instances-and-derived-cut-in-the-rigid-gate](fit-instances-and-derived-cut-in-the-rigid-gate.md): a pair gets one rigid transform per side; a covered cut is proved by a map back to the source faces.
- [fit-invalid-when-support-changes](fit-invalid-when-support-changes.md): when the piece underneath changes, every fit that rests on it is open again.
- [fit-placed-blend-outside-scene-reads-identity](fit-placed-blend-outside-scene-reads-identity.md): link an object to a scene before saving or reading its place, or its matrix reads as identity and the gate passes for nothing.
- [fit-lids-clear-the-eyeball-in-every-look](fit-lids-clear-the-eyeball-in-every-look.md): build the lids new and clear of the ball in every look the clips use, before the UV.
- [fit-surface-chart-from-an-older-body-folds-on-the-new-one](fit-surface-chart-from-an-older-body-folds-on-the-new-one.md): a chart of the head made on an older body folded over itself on the new one: the piece drawn through it was cut to rags and lay over the eye.
- [fit-part-copied-without-its-carrier-floats](fit-part-copied-without-its-carrier-floats.md): ornaments copied from a bridle with a brow band hung 6.5 mm in the air on a halter without one; the count of pieces that hang together catches it. Second case: things hung from a belt were set at the outermost depth of a flaring skirt and stood in the air; hang them by rigid moves from a loop on the belt, contact printed per thing.
- [fit-a-strap-on-feathers-presses-them-in-its-own-coordinates](fit-a-strap-on-feathers-presses-them-in-its-own-coordinates.md): moving points by the nearest skin crumples feathers; press only the height, along and across the strap, and let it fade far.

### Assembled high

- [references-a-mouth-that-opens-is-generated-open](references-a-mouth-that-opens-is-generated-open.md): a head whose mouth opens in a clip is drawn, generated and kept open; the inside of the mouth is a model of its own.
- [assembly-a-head-made-apart-needs-the-neck-of-the-body](assembly-a-head-made-apart-needs-the-neck-of-the-body.md): the neck of the head's pictures is drawn as wide as the body's at the seam; the join runs where both skins agree within 2 cm.
- [assembly-the-head-keeps-its-own-tooth-ridges](assembly-the-head-keeps-its-own-tooth-ridges.md): a palate or tongue made apart is trimmed inside the ridges of the head; the head keeps its own teeth, gums and fangs.
- [assembly-flat-colour-overlap-audit](assembly-flat-colour-overlap-audit.md): fits that pass alone can cross together; audit the whole assembly with one flat colour per piece.
- [assembly-owner-correction-must-be-registered](assembly-owner-correction-must-be-registered.md): before assembling, list the corrections ordered since the last one and the registered file that holds each.
- [assembly-a-piece-is-shown-only-with-the-body-inside-it](assembly-a-piece-is-shown-only-with-the-body-inside-it.md): seat it by the air between its inner wall and the skin, then look from eight sides, above and below; the frame of its picture says nothing of the body.
- [assembly-size-from-the-picture-before-contact-one-part-at-a-time](assembly-size-from-the-picture-before-contact-one-part-at-a-time.md): a suit fitted by contact alone, all pieces at once, grew a barrel chest; size from the picture of the whole figure first, then one piece alone, layer by layer from the skin outwards.
- [assembly-placement-review-reference-side-by-side](assembly-placement-review-reference-side-by-side.md): have somebody else judge the placement beside the reference and answer in millimetres and degrees.
- [assembly-parts-of-several-makers-share-one-file-of-places](assembly-parts-of-several-makers-share-one-file-of-places.md): surfaces and places in one imported file, crossings counted for every pair before detail; a level strap on sloping leather was found late.

### Low and UV

- [low-a-level-edited-in-one-of-two-arrays-comes-out-whole](low-a-level-edited-in-one-of-two-arrays-comes-out-whole.md): count the triangles of every level in the finished file.
- [low-bilateral-distance-regressions](low-bilateral-distance-regressions.md): measure high to low and low to high, and read p99 and the maximum; a better p95 can hide a worse tail.
- [low-count-parts-not-planes-on-a-lying-body](low-count-parts-not-planes-on-a-lying-body.md): count a lying body by its parts, grooves, teeth and tips; horizontal cuts say nothing there.
- [low-distance-only-over-points-a-face-uses](low-distance-only-over-points-a-face-uses.md): measure the low against the high only over points that a face uses, and by part before the low is changed; loose points of left-out parts made a p95 of 65 mm.
- [low-shared-lines-per-panel](low-shared-lines-per-panel.md): the rows of a panel are chosen for all its columns together, or the edges zigzag.
- [low-seam-strips-share-one-edge-field](low-seam-strips-share-one-edge-field.md): plates and seams from one distance to the edge of the strips; round corners, fine seams end on the rim of the wide ones, every junction looked at under two lamps.
- [low-crooked-groove-lip-is-a-station-step-too-long](low-crooked-groove-lip-is-a-station-step-too-long.md): edges ran across the bed where a seam ends beside another; closer stations there, no single points off the rows.
- [low-hand-by-script-fingers-first-then-palm](low-hand-by-script-fingers-first-then-palm.md): a hand from its bones; fingers joined before the palm, gaps of 5 mm, weight shared widely only at the bottom of the web, four poses on the real bones. The mesh came out clean, the form was refused.
- [low-millimetres-outside-the-high-are-read-in-sections](low-millimetres-outside-the-high-are-read-in-sections.md): the nearest point counts a filled crease like a bulge; lay sections of high and low over each other before curing the number.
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
- [low-tiny-tunnels-stop-the-reduction](low-tiny-tunnels-stop-the-reduction.md): reduce a rough part as far as it goes; if it stops early, cut the strands with tiny tunnels out of the high.
- [low-edges-where-materials-meet](low-edges-where-materials-meet.md): draw the line between two materials first; the low, the ID and the texture sheets follow it.
- [low-hands-need-joints-and-nails](low-hands-need-joints-and-nails.md): three rings at every finger joint and nails as plates of their own; look at the closed fist before the UV.
- [low-two-sides-of-a-thin-cloth-keep-the-same-cuts](low-two-sides-of-a-thin-cloth-keep-the-same-cuts.md): pale specks in a skirt at LOD1 to LOD3 were its lining; give the lining the triangles of the outer side, turned round, and move both sides of a point together.
- [low-two-sheets-close-together-stay-whole-in-the-levels](low-two-sheets-close-together-stay-whole-in-the-levels.md): plates, linings and capes of two sheets: the reduction may move each by less than half their distance.
- [low-clearing-a-level-is-measured-after-it](low-clearing-a-level-is-measured-after-it.md): lifting a level off the body cured one place and opened another, and once it had not run at all; the same count before and after, in the build itself.
- [low-one-closed-wrap-is-nearer-in-millimetres-and-worse-to-the-eye](low-one-closed-wrap-is-nearer-in-millimetres-and-worse-to-the-eye.md): teeth, claws and fins stay bodies of their own, repeated relief goes into the normal map; distance refuses a low, it never accepts one.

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
- [bake-hits-foretold-on-the-processor](bake-hits-foretold-on-the-processor.md): random points on the low, a ray both ways, the nearest crossing; a minute on the processor foretells the hit fraction of a bake of thin sheets.
- [bake-low-under-half-the-thickness-meets-the-underside](bake-low-under-half-the-thickness-meets-the-underside.md): the baker takes the nearest skin; a chord of the low that sinks through half a thin cloth meets the underside and misses. Grid along the folds, the face lifted, and only then more points.
- [bake-sculpted-weave-under-four-texels-reads-as-plaster](bake-sculpted-weave-under-four-texels-reads-as-plaster.md): a herringbone of 3.4 mm sculpted into the high was 3.5 texels a thread and came out as rough plaster; folds and seams carry the form, the weave comes from the material.
- [bake-swinging-pieces-print-no-shade](bake-swinging-pieces-print-no-shade.md): flaps, stirrups and straps stay out of the occlusion bake of the cloth below; a smaller piece in place of a larger one uncovers its printed shade as a black wedge.
- [bake-a-ray-that-starts-inside-a-closed-body-prints-black](bake-a-ray-that-starts-inside-a-closed-body-prints-black.md): a rivet or stone that stands 4 to 12 mm over the low swallows the start of a short ray; take its hidden faces out of the copy for the bake.
- [bake-relief-only-sinks-from-the-mesh](bake-relief-only-sinks-from-the-mesh.md): a height map takes the surface down, never out: small outward limit, 0 for thin parts, one range for all sheets, slopes at most 1 cm a cm, depth in cm beside the map.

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
- [painting-embroidery-is-laid-as-it-is-seen](painting-embroidery-is-laid-as-it-is-seen.md): a drawing on folded cloth is placed by what the eye sees from the front of it, not by the length of the cloth.
- [painting-steel-is-tuned-to-the-lamp-of-the-room](painting-steel-is-tuned-to-the-lamp-of-the-room.md): one lamp and no sky: smoother steel on an upright plate is blacker; open plate at .48 to .64, only ridges and rims smooth.
- [painting-cloth-weave-scale-and-value](painting-cloth-weave-scale-and-value.md): set the weave in millimetres on the model, and keep light threads under about 15 %.
- [painting-hems-guided-per-panel](painting-hems-guided-per-panel.md): a hem follows one smooth line per panel; a tear cuts it and does not lead it.
- [painting-shell-lines-as-curves-on-the-relief](painting-shell-lines-as-curves-on-the-relief.md): thin joints between hard shells are smoothed curves snapped to the groove of the relief; masks made from the relief by width come out ragged.
- [painting-leather-stains-and-crackle](painting-leather-stains-and-crackle.md): leather wants cracks projected in 3D and uneven wear; a crack texture at mid-grey only lightens it.
- [painting-bone-cavities-sutures-from-high](painting-bone-cavities-sutures-from-high.md): take the dark of cavities and sutures from the relief of the high, and give the teeth their own region.
- [painting-projection-end-faces-spine](painting-projection-end-faces-spine.md): a side projection smears on end faces; blend to a second axis or use triplanar.
- [painting-texels-projection-resolution](painting-texels-projection-resolution.md): more pixels do not repair a bad UV; measure texels per detail at the delivery size.
- [painting-variant-is-a-recoloured-stack](painting-variant-is-a-recoloured-stack.md): a colour variant repaints the layers with other swatches; a tint over the finished map looks like a tint.
- [painting-every-mask-before-the-first-export](painting-every-mask-before-the-first-export.md): count the masks before the paint and the regions after it; an interrupted run still delivers maps.
- [painting-bristle-is-long-and-has-no-outline](painting-bristle-is-long-and-has-no-outline.md): a painted tuft is at least ten times longer than wide, with a frayed end and no line round it.
- [painting-concept-is-lit-the-map-is-not](painting-concept-is-lit-the-map-is-not.md): the concept is a lit picture; compare each part with it as a ratio to one large part, and look at the unlit map before correcting.
- [painting-near-human-skin-zones-by-hue](painting-near-human-skin-zones-by-hue.md): ivory bone, red where blood is near, cold hollows; no occlusion and no dirt in the colour of such skin.
- [painting-relief-of-skin-by-size](painting-relief-of-skin-by-size.md): small relief of 1 to 4 mm falls between the high and the pores; measure it as a band of its own and do not deepen the pores instead.
- [review-paint-never-changes-who-it-is](review-paint-never-changes-who-it-is.md): detail may change, but what is wider than 4 mm in the colour of a face stays; show the whole face beside the last one first.
- [painting-smooth-animal-relief-of-skin-left-out](painting-smooth-animal-relief-of-skin-left-out.md): veins, bone edges and tendons of a short-haired animal are drawn by named courses in space; "comes later" goes into the plan of the later stage.
- [painting-coat-counted-from-landmarks](painting-coat-counted-from-landmarks.md): the coat of a smooth animal is one colour field counted from landmarks; mane, tail and feet are dyed against it and measured.
- [painting-projected-views-bring-clouds-measure-the-calm](painting-projected-views-bring-clouds-measure-the-calm.md): the accepted white coat was four times calmer over a hand's breadth than the brown one projected from views; count the spread of lightness at 15 cm, 4 cm, 1.2 cm and hair by hair.
- [painting-recipe-field-that-the-builder-never-reads](painting-recipe-field-that-the-builder-never-reads.md): count the fields of the recipes against those the builder reads; what cannot be made is named in the report.
- [painting-one-relief-one-strength](painting-one-relief-one-strength.md): all materials write one height map in millimetres with one strength; two that do not agree draw a step at their border.
- [painting-the-approved-picture-is-measured-with-the-rule-of-the-bar](painting-the-approved-picture-is-measured-with-the-rule-of-the-bar.md): before a number is chased, picture and paint are measured with the same rule in the same zones; it tells which band is really missing.
- [painting-bark-on-large-leaves-two-to-one](painting-bark-on-large-leaves-two-to-one.md): a photograph at its own size puts small shingles on a large leaf; two to one along the fibre holds, three to one shreds, one tone per leaf.
- [painting-wet-flesh-is-told-by-where-the-shine-lies](painting-wet-flesh-is-told-by-where-the-shine-lies.md): a paint can pass the bar of flat paint and still look dry; `paint_bar.py --wet` asks where the dark and the shine lie, blood has a source, a path and an end.
- [painting-light-rim-lies-on-the-crest-of-the-lip](painting-light-rim-lies-on-the-crest-of-the-lip.md): a line at the border of the region hides under a blunt lip; measure the bend by distance and paint the crest.

### Hair, fur, feathers

- [hair-cards-after-the-high](hair-cards-after-the-high.md): keep hair out of the views; make it afterwards from guide curves, cards and an atlas of strands.
- [hair-style-drawn-as-guide-locks-not-calculated](hair-style-drawn-as-guide-locks-not-calculated.md): trace the main locks over the concept before any card and fill the hair between them; a lock drawn as a whole arc reads as a hoop, and the widths come from the accepted hair of the same kind.
- [hair-black-ribbons-need-counted-depth](hair-black-ribbons-need-counted-depth.md): gather lines into locks that narrow to a point, bake the sheet from strands, count how deep each corner lies; near-black base colour.
- [hair-fringe-out-of-a-coat-needs-a-length-field](hair-fringe-out-of-a-coat-needs-a-length-field.md): no upper edge: length as a field that starts at the coat, thin hairs before the locks, cells without a full first row, a closed layer under the locks, the root in the colour of the painted limb taken darker; count before a layer is blamed for a patch.
- [hair-cards-no-smoother-than-the-skin-under-them](hair-cards-no-smoother-than-the-skin-under-them.md): give cards the roughness of the paint under them or more; a flat card has no relief that breaks the light.
- [hair-grown-from-a-coat-is-lit-as-the-coat](hair-grown-from-a-coat-is-lit-as-the-coat.md): hair that is the coat grown long gets the plain matt material and the mean colour of the coat; a ratio of hair to limb that moves with the light is two rules of light, and no dye cures it.
- [hair-in-a-renderer-without-hair-light-looks-wet](hair-in-a-renderer-without-hair-light-looks-wet.md): the third map of hair is strand data, not roughness and metal; black hair needs less reflection, not only more roughness, or it turns from oil to clay.
- [hair-tone-is-set-in-the-rendered-picture](hair-tone-is-set-in-the-rendered-picture.md): set the factor between hair and skin from the rendered picture, light by light; equal numbers in the maps are not equal tones.
- [hair-white-on-a-white-coat-stands-below-the-coat](hair-white-on-a-white-coat-stands-below-the-coat.md): a white mane a tenth lighter than its white coat read as a wig; measure photographs, then set it below the coat and warmer in the rendered picture, dark end lowered, light end kept.
- [hair-cap-lies-under-the-short-hairs](hair-cap-lies-under-the-short-hairs.md): lay the scalp cap about 0.25 mm over the skin, under every hair, and end it before horns.
- [hair-falls-by-its-weight](hair-falls-by-its-weight.md): let every lock fall over head and body as a thin rod first; add the wave to the fallen line afterwards.
- [hair-locks-roll-over-on-two-rails](hair-locks-roll-over-on-two-rails.md): give a simulated strip a third line of points above it and bind it softly to its neighbours, or it rolls over.
- [hair-measure-only-as-far-as-the-hair-reaches](hair-measure-only-as-far-as-the-hair-reaches.md): a band of bare skin wider than the hair judged hardly sees it; count as far as the hair goes, part by part, and let the picture judge.
- [hair-four-joints-are-fitted-not-cut](hair-four-joints-are-fitted-not-cut.md): roots given the weights of the skin leave it when the mix is cut to the four heaviest joints; fit four joints over poses, and measure the stretch of the skin first: where it is long, the binding closes nothing.
- [hair-cards-of-a-new-piece-stay-in-the-half-of-the-sheet-dyed-for-them](hair-cards-of-a-new-piece-stay-in-the-half-of-the-sheet-dyed-for-them.md): a coat dye writes over one half of the hair sheet; lay the cards of a new piece in the other, and let the script refuse the rest.
- [hair-short-coat-cells-are-built-from-single-locks](hair-short-coat-cells-are-built-from-single-locks.md): cells of a short coat are laid from single locks, each card in a tone of the painted skin, raised only where the outline runs; look at the whole from the side for grain.
- [hair-that-lies-on-a-skinned-cloth-takes-the-weights-of-the-cloth](hair-that-lies-on-a-skinned-cloth-takes-the-weights-of-the-cloth.md): a fifth of a hair chain sank plaits into the cloth while grazing; judge in the model's own clips.
- [hair-big-mass-is-a-volume-before-it-is-locks](hair-big-mass-is-a-volume-before-it-is-locks.md): trace the mass as a volume over the picture, then lay the locks in its layers; locks that only fall, or wider cards, never build it.
- [hair-fleece-is-a-closed-layer-under-few-locks](hair-fleece-is-a-closed-layer-under-few-locks.md): a fleece is a closed layer of the wool's colour under few fine locks that lie on it; cards alone leave black holes, because a shadowed place keeps only the fill. One region on the painted body before the whole animal.
- [hair-card-keeps-the-shape-of-its-cell](hair-card-keeps-the-shape-of-its-cell.md): widen a hair card towards the shape of its strand cell and lay fewer of them; a cell drawn 1 to 8 on a card of 1 to 26 is a closed ribbon.
- [hair-a-mass-carries-its-crown-only-under-a-broad-roof](hair-a-mass-carries-its-crown-only-under-a-broad-roof.md): lines leave a clay mass by its nearest face, so a mass that is a tent from the front sheds them as a flat curtain; give it a broad roof, comb backward, and bound every curve by the length of its hair
- [hair-lines-grown-through-a-sculpted-mass-keep-their-lane](hair-lines-grown-through-a-sculpted-mass-keep-their-lane.md): lines drawn toward the mean of their lock meet in one point from the front; no line nearer to the middle than its root, a lock fans out toward its tips; a line is free only after it was under the mass, an end that rises is cut; lanes do not cure a narrow mass
- [hair-wool-is-read-by-its-fibres](hair-wool-is-read-by-its-fibres.md): one lock beside a photograph of fleece before the animal; geometry in locks of 3 to 12 cm reads as a toy, a generated sculpture is at most hidden volume; the high is a groom of strands.
- [hair-game-wool-is-thin-wisps-of-the-groom-with-colour-as-an-input](hair-game-wool-is-thin-wisps-of-the-groom-with-colour-as-an-input.md): the game build of a fleece is wisps of 3 to 5 mm cut from the middle hair of every small lock over a sunk dark hull, lit as one fleece; the colour is a step of its own that reads the body paint and a tone file by region, so a variant never builds geometry again. A random tone for each lock averages out where locks overlap; streaks along the fall survive, and the tone gate runs on one trial first.
- [hair-where-it-grows-is-chosen-by-place-not-by-the-name-of-the-part](hair-where-it-grows-is-chosen-by-place-not-by-the-name-of-the-part.md): a list of part names left the upper throat bare, because it was called "chin"; the area of hair is a field over the skin, checked by a map of root density and a view from below.
- [high-feathers-in-layers-are-solved-together-and-counted-at-full-fineness](high-feathers-in-layers-are-solved-together-and-counted-at-full-fineness.md): one smooth ground, neighbours in parallel planes, all sheets solved at once with a limited rise; a coarse trial hides the crossings.
- [high-fur-as-closed-locks-sinks-its-edges-into-the-skin](high-fur-as-closed-locks-sinks-its-edges-into-the-skin.md): dark flecks are the gap under a free edge; lower lift, more overlap, little lean, and a tuft of a thousand thin bodies.

### Render and pictures

- [render-a-photo-set-starts-from-an-approved-picture-of-the-place](render-a-photo-set-starts-from-an-approved-picture-of-the-place.md): the approved picture of the place first, one large light form, one carved piece that is seen at once, few finished things, a little dirt; no grey shapes in the tab.
- [render-common-conditions](render-common-conditions.md): compare pieces only under one light and one standard, BaseColor and PBR.
- [render-comparable-framing](render-comparable-framing.md): a smaller picture has fewer pixels, not less detail; compare crops at one scale.
- [render-orientation-between-engines](render-orientation-between-engines.md): the same HDRI is turned differently in two programs; calibrate with a grey card and a mirror sphere.
- [render-actual-preset-snapshot](render-actual-preset-snapshot.md): save camera, floor, background and light, and read them back; the name of a preset proves nothing.
- [render-viewer-takes-a-light-shell-for-skin](render-viewer-takes-a-light-shell-for-skin.md): a viewer that finds skin by its warm light colour also finds ivory and painted shells; say it in the packed map, in the copy for that viewer.
- [video-measure-every-frame-for-jumps](video-measure-every-frame-for-jumps.md): one picture a second hides jumps; compare every frame with the one before, in blocks.
- [render-light-for-skin-before-the-paint](render-light-for-skin-before-the-paint.md): large soft lamps, a fill, a warm bounce and light that spreads in the skin come before the first round of colour.
- [render-time-of-a-frame-before-a-release](render-time-of-a-frame-before-a-release.md): tests with still pictures say nothing about speed; time a frame in motion before the release.
- [render-test-of-the-tool-is-not-shown-as-the-work](render-test-of-the-tool-is-not-shown-as-the-work.md): a technical test in the gallery is judged as the work; a set in work stays out until its first picture stands beside the best earlier one.
- [render-a-trial-in-the-shared-cache-gets-the-old-maps](render-a-trial-in-the-shared-cache-gets-the-old-maps.md): a trial piece newer than the delivery stays in the cache of the finished sets and is drawn with the old maps; trials are packed into a folder of their own.
- [render-tone-each-sample-before-coverage](render-tone-each-sample-before-coverage.md): light hair against the light: film curve on each sample first, then coverage; look at it in motion.
- [render-narrow-eye-light-and-missing-map-of-a-coat](render-narrow-eye-light-and-missing-map-of-a-coat.md): a narrow eye lamp gathers its watts on the head and burns it, one to two watts are enough; a coat with a map missing gets none and draws dark with glitter: check both before the paint is blamed.
- [render-camera-square-to-a-hanging-cloth-hides-its-folds](render-camera-square-to-a-hanging-cloth-hides-its-folds.md): square to the cloth, soft folds vanish and a board looks folded by its shading: count and measure the folds, and add one low grazing view along the hem.
- [render-worn-hair-is-judged-in-the-viewer-with-the-choice-worn](render-worn-hair-is-judged-in-the-viewer-with-the-choice-worn.md): picture it in the viewer with the choice worn and with nothing worn.
- [render-a-heavy-high-costs-in-its-shadow-maps](render-a-heavy-high-costs-in-its-shadow-maps.md): the whole mesh was drawn again for every lamp; a coarse mesh casts the shadows while the model turns, and the picture itself keeps every detail.

### Rig, pose and animation

- [animation-foot-frame-comes-from-the-sole](animation-foot-frame-comes-from-the-sole.md): take the heading of a foot from the middle line of its sole; ankle and ball lie some degrees beside it, and the shoe stands crooked by as much.
- [animation-soles-before-arms](animation-soles-before-arms.md): the step that puts the soles on the ground moves the hips; clear the arms from the body after it, never before.
- [animation-straight-leg-of-the-actor-bends-backward](animation-straight-leg-of-the-actor-bends-backward.md): the bend of the knee needs a side of its own where the leg of the actor is straight; measure also the stretches that no list shows.
- [animation-strike-goes-where-the-clip-looks](animation-strike-goes-where-the-clip-looks.md): a fighter stands aslant; an attack clip looks along the striking hand, not along the hips of the first frame.
- [animation-a-long-body-strikes-from-the-ground-it-lies-on](animation-a-long-body-strikes-from-the-ground-it-lies-on.md): a serpent's blow is measured at the place of the player; the lying part stays, the return is slow, a leap pushes off while it touches the ground.
- [animation-a-chain-that-follows-late-needs-its-delay-at-the-end](animation-a-chain-that-follows-late-needs-its-delay-at-the-end.md): the clip goes on past its last key for the longest delay; measure the join in m/s.
- [animation-a-cut-is-carried-by-the-chest-and-leads-with-the-edge](animation-a-cut-is-carried-by-the-chest-and-leads-with-the-edge.md): chest first, blade turning from the first move of the hand, a long arc and run-out; measure the whole way, not only the contact.
- [rig-frozen-mesh-keeps-its-own-bind-pose](rig-frozen-mesh-keeps-its-own-bind-pose.md): keep two poses in the rig, the one of the frozen mesh for binding and the standard one for resting, and never move the points to the second.
- [rig-ribs-and-upper-limbs-keep-their-own-bone](rig-ribs-and-upper-limbs-keep-their-own-bone.md): ribs follow the trunk only, and upper arm and thigh own the skin of their column.
- [rig-shells-that-touch-need-a-yielding-band](rig-shells-that-touch-need-a-yielding-band.md): where two rigid shells touch without cloth between them, blend a band of weights: 2.5 cm in most places, 9 cm between seat and thigh.
- [rig-solver-measures-what-the-gate-measures](rig-solver-measures-what-the-gate-measures.md): a weight solver has to score with the poses, limits and unit of the gate that judges it.
- [rig-a-helper-joint-without-a-partner-stops-a-mirrored-clip](rig-a-helper-joint-without-a-partner-stops-a-mirrored-clip.md): a mirrored clip fails when helper joints are numbered through both sides.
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
- [geometry-cloth-falls-in-a-contact-solver-when-net-and-start-are-clean](geometry-cloth-falls-in-a-contact-solver-when-net-and-start-are-clean.md): real folds in half a minute; even net, contact distance, a start that touches nothing
- [animation-paws-step-never-slide](animation-paws-step-never-slide.md): a paw stays where it stands until it steps, and the step is blended in the joints.
- [animation-falls-are-baked-physics](animation-falls-are-baked-physics.md): author the blow, simulate the fall and bake it into the clip; a keyed dead body stays stiff.
- [animation-limp-chain-is-a-rope](animation-limp-chain-is-a-rope.md): a limp chain is a rope with low friction lying on the skin, not a row of pendulums.
- [animation-thick-tentacles-fall-in-joint-angles](animation-thick-tentacles-fall-in-joint-angles.md): dead tentacles whip or hang in the air as points with distances; chains of joint angles with soft contacts fall well.
- [animation-solved-extra-chain-follows-its-new-track](animation-solved-extra-chain-follows-its-new-track.md): when a track is laid anew for another use, every extra chain that was solved from it is solved again; the lining of a cloth is not its outside.
- [animation-rigid-load-comes-off-in-a-fall](animation-rigid-load-comes-off-in-a-fall.md): a stiff load on a falling animal has a bone of its own and tears off; on the saddle it goes into the ground.
- [animation-passages-are-clips-not-blends](animation-passages-are-clips-not-blends.md): starts, stops and changes of gait are clips of their own; blends carry on the inertia elsewhere.
- [animation-ridden-mount-follows-the-code](animation-ridden-mount-follows-the-code.md): a steered body is moved by the code and dressed by the clips; controls are measured from the key to the effect.
- [rig-hands-on-reins-go-with-the-head-of-the-mount](rig-hands-on-reins-go-with-the-head-of-the-mount.md): hands placed from the saddle alone lose the reins when the neck stretches; the palm is pulled toward the bit ring.
- [animation-seated-figure-against-the-seat-surface](animation-seated-figure-against-the-seat-surface.md): a seat is judged by the surfaces of leg, saddle and strap in every clip; control returns when he sits or lands.
- [animation-clip-ends-inherit-the-solved-pose](animation-clip-ends-inherit-the-solved-pose.md): clips that meet in a pose must also share the turn the solver chose there.
- [animation-fault-at-the-peak-is-born-in-the-start-posture](animation-fault-at-the-peak-is-born-in-the-start-posture.md): hands in the saddle at the peak were in it in the start posture already; measure the ends and the plain gaits first.
- [animation-variety-comes-from-the-blow](animation-variety-comes-from-the-blow.md): several idles and attacks, each with its own reach, height and rhythm; locomotion can stay one clip each.
- [animation-an-upper-body-over-other-legs-has-a-limit-of-turn](animation-an-upper-body-over-other-legs-has-a-limit-of-turn.md): the difference between trunk and hips is spread over five spine bones, shared with the hips and ends at 48 degrees.
- [animation-arachnid-with-a-sac](animation-arachnid-with-a-sac.md): with six legs round a sac, measure every leg against head and sac on every frame, and let the sac give way.
- [rig-feathered-wing-exists-twice](rig-feathered-wing-exists-twice.md): a feathered wing cannot fold as one skin; build the shut wing as a shell of its own and swap.
- [animation-long-weapon-is-held-from-the-chest](animation-long-weapon-is-held-from-the-chest.md): write the fist of a pole weapon in the frame of the chest, scan for the second hand, count the twist of both shoulders.
- [rig-cloth-layers-are-bound-to-each-other](rig-cloth-layers-are-bound-to-each-other.md): hang the outer cloth layer on the inner one and let the play grow evenly downward; a solver without self-collision knows no layers.
- [animation-chain-against-the-whole-body-between-frames](animation-chain-against-the-whole-body-between-frames.md): measure a loose chain against the skinned mesh of the finished build, also between two frames; capsules and single frames miss it.
- [rig-press-a-chain-out-last](rig-press-a-chain-out-last.md): evening after pressing puts a chain back into the skin; even it first, give way early, press out last.
- [rig-loose-pieces-on-the-ground-swing-by-one-angle](rig-loose-pieces-on-the-ground-swing-by-one-angle.md): the nearest free place flips from side to side; one evened swing about the root, to a fixed side.
- [animation-contact-longer-than-the-reach-whips-the-leg](animation-contact-longer-than-the-reach-whips-the-leg.md): speed times contact time may not exceed what the leg spans; lower the body, shorten the contact, or go slower.
- [rig-straps-are-checked-against-the-cloth-under-them](rig-straps-are-checked-against-the-cloth-under-them.md): straps solved against the skin alone push the blanket through the leather; measure cloth against leather in every clip.
- [rig-short-strap-between-stiff-pieces-pays-for-them](rig-short-strap-between-stiff-pieces-pays-for-them.md): a short strap between two dense stiff ornaments is what the solve stretches; weigh its edges by hand, judge every strap by name.
- [animation-joint-snaps-in-one-frame](animation-joint-snaps-in-one-frame.md): compare the turn of every bone, and the end of every strap, with the frames beside it; a snap stands alone, a blow does not.
- [animation-snap-at-the-seam-is-a-landing](animation-snap-at-the-seam-is-a-landing.md): measure a loop as a ring; the leg that lands at phase 0 snaps there, and a lower body cures it, not a higher step.
- [animation-file-holds-fewer-bones-than-the-solver](animation-file-holds-fewer-bones-than-the-solver.md): read the written file back and compare it with the solved clip; ease the hardest pose where four bones are not enough.
- [animation-knee-looks-where-the-foot-looks](animation-knee-looks-where-the-foot-looks.md): take the direction of the knee from the heading of the foot, not from joints that lie nearly on one line.
- [animation-guard-blend-over-moving-keys-is-a-jump](animation-guard-blend-over-moving-keys-is-a-jump.md): the blend lasts as long as the body needs to leave the guard, the first key comes after it; test the speed of both hands at both ends.
- [animation-measured-clips-are-looked-at-before-the-table](animation-measured-clips-are-looked-at-before-the-table.md): clips that hold only a difference halve the numbers; draw a dozen before a table is believed.
- [animation-measure-every-pair-of-parts](animation-measure-every-pair-of-parts.md): middle lines of limbs prove nothing about wings, hair and cloth; measure all pairs and name the ones left out.
- [rig-grip-is-measured-per-item](rig-grip-is-measured-per-item.md): close each finger on the handle until it touches, once per item; a variant with another weapon needs new hands.
- [rig-wing-membrane-is-taut-cloth](rig-wing-membrane-is-taut-cloth.md): simulate the membrane as one tight sheet with 5 cm of play and little air; arm and fingers stay on the clip.
- [rig-a-written-clip-freezes-fingers-toes-and-eyes](rig-a-written-clip-freezes-fingers-toes-and-eyes.md): fingers, toes and eyes freeze or move as one when only the big masses are written; measure standstill bone by bone.
- [rig-clip-arrays-carry-their-bone-names](rig-clip-arrays-carry-their-bone-names.md): an accepted clip that looks broken in a new viewer was read in the wrong bone order; match by name, file by file.
- [rig-pose-partial-transfer-reopens-landmarks](rig-pose-partial-transfer-reopens-landmarks.md): after copying one limb between poses, check all landmarks again; grip, depth and elbow are solved together.
- [rig-stiff-pieces-get-one-weight-each](rig-stiff-pieces-get-one-weight-each.md): weights from the nearest skin bend iron and wood; one weight a piece, edges and depth measured together.
- [rig-a-worn-piece-carries-only-the-bones-it-uses](rig-a-worn-piece-carries-only-the-bones-it-uses.md): a saddle exported with the whole skeleton had more bones than the engine takes; trim after the weights, join by name.
- [rig-plate-on-a-moving-joint-rides-on-the-skin-under-it](rig-plate-on-a-moving-joint-rides-on-the-skin-under-it.md): plates grown on shoulder and haunch gape when each hangs on one leg bone; fit each, with its neighbours, to the skin under it in every frame.
- [rig-loose-cloth-needs-length-and-depth-together](rig-loose-cloth-needs-length-and-depth-together.md): a cloth pushed out of the legs place by place passes the depth and is torn; hold lengths and depth in one solve, judge the edges first.
- [rig-soft-layer-under-plates-takes-the-weights-of-the-skin](rig-soft-layer-under-plates-takes-the-weights-of-the-skin.md): mail solved to keep its own length opened a bare neck in every grazing clip; with the weights of the skin below it the opening fell to under a third.
- [rig-weights-of-levels-per-half-and-island](rig-weights-of-levels-per-half-and-island.md): a reduced level welds what only touches in the low; let each piece vote for its source, stiff ones by island, cloth by half, and measure the stiff edges in every level.
- [rig-lower-layer-takes-the-weights-of-the-layer-above](rig-lower-layer-takes-the-weights-of-the-layer-above.md): two layers weighted apart move apart by more than their gap; weight the upper one first and give its weights to the lower one where it is covered.
- [rig-cape-in-fast-clips-is-carried-by-the-body](rig-cape-in-fast-clips-is-carried-by-the-body.md): still air works as wind on a cape solved in the world; let a share of the movement of the chest carry it, given inside every small step.
- [rig-short-cloth-that-flips-every-tick-is-moved-outside-the-small-steps](rig-short-cloth-that-flips-every-tick-is-moved-outside-the-small-steps.md): a mantle right in every still flipped every other tick; what moves its points works inside the small steps, like its places and the plates. Count each sheet, look at every tick.
- [rig-a-long-skirt-is-a-sheet-with-the-seen-mesh-bound-to-it](rig-a-long-skirt-is-a-sheet-with-the-seen-mesh-bound-to-it.md): chains of bones made a coat skirt stand like boards; a net of points with the seen mesh bound to it, whole triangles only, and a short leash in the saddle.
- [rig-a-covered-layer-is-drawn-beneath-the-one-that-covers-it](rig-a-covered-layer-is-drawn-beneath-the-one-that-covers-it.md): streaks of the under-skirt through the coat; each covered point is only drawn 15 mm beneath what covers it, the solver is left alone.
- [rig-a-body-added-for-one-cloth-is-met-by-that-cloth-only](rig-a-body-added-for-one-cloth-is-met-by-that-cloth-only.md): capsules added for the mantle made the untouched cape leap in the saddle; a body says which sheet it is for.
- [rig-cape-is-free-as-a-whole-damped-and-held-by-collision](rig-cape-is-free-as-a-whole-damped-and-held-by-collision.md): a cape is free from collar to hem; calm by damping, held by a limit to the back and capsules of the whole arm, never by a stiff upper part; a cure seen on the mount is looked at on foot and in the engine too.
- [rig-hand-items-need-clips-made-for-them](rig-hand-items-need-clips-made-for-them.md): a clip for empty hands swings the shield through cape, leg and mount; order the armed walk and ride together with the item.
- [rig-cord-keeps-more-distance-than-its-own-radius](rig-cord-keeps-more-distance-than-its-own-radius.md): a rein or a rope is solved as a line but drawn as a tube; measure the radius first and ask for the radius and a margin.
- [rig-converted-clip-older-than-its-mended-source](rig-converted-clip-older-than-its-mended-source.md): a fault only the engine shows can be an old copy; convert again and compare byte by byte before an import.
- [rig-clips-are-read-by-their-key-times](rig-clips-are-read-by-their-key-times.md): the number of keys is not the number of frames; lay the frames over the last key time and read every track there.
- [rig-weights-of-a-stand-in-bring-its-hard-edges](rig-weights-of-a-stand-in-bring-its-hard-edges.md): weights from the nearest point of a stand-in tear the scales of a new head; one row a scale, an even passage between, the inside of the mouth with its floor.
- [animation-a-fall-touches-the-ground-with-the-shape-that-is-shown](animation-a-fall-touches-the-ground-with-the-shape-that-is-shown.md): after a new head or armour the contact points of a fall are taken anew from every shown stiff piece.
- [rig-gap-at-the-end-of-the-lid-axis-closes-by-moving](rig-gap-at-the-end-of-the-lid-axis-closes-by-moving.md): a gap at the corner of the shut eye closes by moving the lid; turning it further does nothing there.
- [rig-left-over-tracks-of-old-bones-pull-the-new-head](rig-left-over-tracks-of-old-bones-pull-the-new-head.md): give the share of bones that the new head does not use to its skull and jaw.
- [rig-a-measuring-step-starts-from-a-fixed-point](rig-a-measuring-step-starts-from-a-fixed-point.md): a measure that begins at its own last result drifts with every build; start fixed, build twice, compare.
- [rig-the-throat-under-a-shut-jaw-gets-its-own-bone](rig-the-throat-under-a-shut-jaw-gets-its-own-bone.md): the skin under the jaw goes up, not round the hinge; a helper bone lifts it while the jaw shuts.
- [rig-teeth-cross-as-a-pure-hinge-shuts-the-jaw](rig-teeth-cross-as-a-pure-hinge-shuts-the-jaw.md): long teeth go through each other as the jaw turns shut; the jaw slides back over the last degrees and stops early.
- [rig-the-cheek-of-a-wide-mouth-gets-a-lip-bone](rig-the-cheek-of-a-wide-mouth-gets-a-lip-bone.md): a cheek hangs as a board at the widest opening; a lip bone turns half the jaw angle and draws back.
- [rig-a-plate-sunk-in-the-neck-bends-with-it](rig-a-plate-sunk-in-the-neck-bends-with-it.md): splinters through the neck in a bend; a stiff plate under the skin takes the weights of the skin point by point.
- [rig-shut-lid-black-normals-from-the-fold](rig-shut-lid-black-normals-from-the-fold.md): a shut lid is a black hole though its form is right; its skin kept the normals of the fold, store those of the shut surface.
- [rig-an-upright-neck-grazes-with-every-joint-and-a-lower-forehand](rig-an-upright-neck-grazes-with-every-joint-and-a-lower-forehand.md): spread the bend over every joint of the neck and sink the forehand; one joint alone tears the skin.
- [rig-a-stiff-shoulder-shell-takes-the-whole-roll-of-the-arm](rig-a-stiff-shoulder-shell-takes-the-whole-roll-of-the-arm.md): clavicle and twist joints need weight; test bends must also roll the arm as far as the clips do.
- [rig-a-sleeve-bends-round-one-ring-that-carries-its-strap](rig-a-sleeve-bends-round-one-ring-that-carries-its-strap.md): a bone with half the bend carries the ring of cloth, strap and plate together; long bend in the crook, turn of the hand over the forearm.

### Engine

- [engine-root-motion-set-after-the-compile-leaves-the-capsule-behind](engine-root-motion-set-after-the-compile-leaves-the-capsule-behind.md): compile again after the mode is set; measure the way of the capsule.
- [engine-single-project-preview](engine-single-project-preview.md): one Unreal project, the Basic level as preview, real units and imported normals in the FBX.
- [engine-unreal-59-package-refusals](engine-unreal-59-package-refusals.md): five things Unreal 5.9 refuses from Python when a creature is packed, with the way round each.
- [engine-a-dome-with-collision-keeps-a-ragdoll-moving](engine-a-dome-with-collision-keeps-a-ragdoll-moving.md): a backdrop dome with collision round a ragdoll keeps it creeping, one leg swinging, or throws it apart; ask by an overlap query what touches the body before the push, and switch the dome off by its collision profile.
- [engine-animation-blueprint-and-control-rig-in-code](engine-animation-blueprint-and-control-rig-in-code.md): a Control Rig that compiles can still move nothing; turn every control and count the bones.
- [engine-metahuman-fbx-import-layout](engine-metahuman-fbx-import-layout.md): a MetaHuman FBX brings a root turned into an object and half a head skeleton; merge them before use.
- [engine-clip-off-the-thirtieth-stops-the-editor](engine-clip-off-the-thirtieth-stops-the-editor.md): a clip whose length is no multiple of 1/30 s stops the editor, also at the next start: pad one key, delete the bad file.
- [engine-a-follower-skips-bones-without-a-rest](engine-a-follower-skips-bones-without-a-rest.md): twist bones without a rest in the shared skeleton tear a body that follows them: log the distance, let them go with the arm; an old map is refilled, not deleted.
- [engine-pose-test-must-not-play-compressed-data](engine-pose-test-must-not-play-compressed-data.md): test poses with every key stored; the codec's error can be larger than the limit.
- [engine-a-shared-state-lasts-as-long-as-the-longer-clip](engine-a-shared-state-lasts-as-long-as-the-longer-clip.md): mount and rider share one state; its length is the longer of the two clips, or the other is cut.
- [engine-a-figure-is-judged-by-playing-it](engine-a-figure-is-judged-by-playing-it.md): stills hide sliding feet, starts and stops; play it from a file of keys, measure the standing foot and look at strips.
- [engine-a-clip-is-judged-in-the-running-map](engine-a-clip-is-judged-in-the-running-map.md): off screen the editor's own world shows the rest while the clip is sound; play it in the running map and compare the bones.
- [engine-bone-tracks-by-script-mirror-one-axis](engine-bone-tracks-by-script-mirror-one-axis.md): bones through an FBX reach the engine as (x, -y, z) from their parent; a pose test measures against the clip that runs.
- [engine-blurred-coat-is-streaming-switched-off](engine-blurred-coat-is-streaming-switched-off.md): a blurred texture in a picture is streaming; load the mips before the shot.
- [engine-hair-scatter-set-on-black-turns-pale-hair-black](engine-hair-scatter-set-on-black-turns-pale-hair-black.md): with the sky light off, what is pure black gets no lamp (lighting channels are lost when a Blueprint is built again); pale manes are lit as a matt surface, not by the hair model.
- [engine-prove-a-stain-by-switching-one-light](engine-prove-a-stain-by-switching-one-light.md): a strange colour goes when one light goes: find which before repainting.
- [low-level-close-up-slits-and-black-patches](low-level-close-up-slits-and-black-patches.md): a level with a bright slit has a steep sliver, one with black patches has undersides that came through; look at it from near.
- [low-level-matched-by-place-not-by-uv](low-level-matched-by-place-not-by-uv.md): lay a level on the finished model by place alone; hair and fringes may have got other UVs than their low.
- [hair-feathers-move-by-bones-and-tremble-in-the-shader](hair-feathers-move-by-bones-and-tremble-in-the-shader.md): bones for beat, fold and fan, the shader for each feather; four numbers per vertex are written while the plates are made, on every level. Not yet seen in motion.
- [low-levels-of-a-braid-are-built-from-its-lines](low-levels-of-a-braid-are-built-from-its-lines.md): the thinning of loose strips does not fit a braid; build each level from the lines.
- [engine-what-hangs-out-of-the-box-keeps-an-old-shadow](engine-what-hangs-out-of-the-box-keeps-an-old-shadow.md): a tail tip lit in one block with a straight edge is stale virtual shadow outside the component's box; scale the box of that piece by what the clips measure, and photograph poses in sequence.
- [engine-python-has-no-numpy](engine-python-has-no-numpy.md): record inside Unreal as JSON and compute outside it.
- [low-one-lod-maker-per-level](low-one-lod-maker-per-level.md): name one LOD maker per level instead of loosening the limit.
- [low-the-ornament-everybody-looks-at-needs-its-own-texture-set](low-the-ornament-everybody-looks-at-needs-its-own-texture-set.md): a badge with the density of the plate under it had 280 pixels; focal places get a high and a texture set of their own
- [level-written-room-measured-for-the-party](level-written-room-measured-for-the-party.md): write the sizes a party needs first, build the rooms from a table and let a script walk them.
- [level-light-is-measured-islands](level-light-is-measured-islands.md): measure the brightness of the reference pictures; weak fill, separate fires, one light on the hero.
- [level-hide-what-covers-the-hero](level-hide-what-covers-the-hero.md): what is built over a road vanishes whole; what stands in front of the hero opens as a hole.
- [level-touching-is-not-standing](level-touching-is-not-standing.md): ask whether the foot stands, the door leads somewhere and the room is closed; a chain of touching pieces answers none of them.
- [engine-held-thing-in-two-shapes-lives-in-one-clip](engine-held-thing-in-two-shapes-lives-in-one-clip.md): twin bones carry the held shape, nothing is skinned to them, and an overlay clip on the real bones, at one weight, brings it in; copy nodes read back right and moved nothing.
- [engine-what-hangs-turns-over-when-the-space-changes](engine-what-hangs-turns-over-when-the-space-changes.md): what hangs on a mount turns over when the rider leaves or the animal brakes; space of the component, damping as a share, larger boxes, a clamp on the push.
- [engine-borrowed-bone-list-overwrites-another-set](engine-borrowed-bone-list-overwrites-another-set.md): a set moves only the bones its meshes have weight on; two sets on one node stop the pack; sole to tread is measured per set, clip and side.

### Export

- [export-fast-preview-by-cells-melts-two-skins](export-fast-preview-by-cells-melts-two-skins.md): black patches and crumbs on a garment in the viewer: the fast preview gathered both skins into one sheet; count the edges with more than two triangles against the model.
- [export-paint-upside-down-is-found-by-the-symmetry-of-the-body](export-paint-upside-down-is-found-by-the-symmetry-of-the-body.md): panels torn over the wrong limbs in the engine: v is upside down; compare the colour left and right.
- [export-coherent-round](export-coherent-round.md): paint project, maps and models of one delivery come from one round; name what is still old.
- [export-maps-native-precision](export-maps-native-precision.md): compare delivered maps with a fresh export at their own size and bit depth; a saved project proves nothing.
- [export-physical-scale-of-source](export-physical-scale-of-source.md): generators deliver every piece at the same size; measure and scale after every import.
- [export-grip-pivot](export-grip-pivot.md): a hand item has its origin at the grip, a hat at the centre of its opening.
- [export-round-trip-normals-microfaces](export-round-trip-normals-microfaces.md): import the export again; tiny faces and normals change on the way.
- [export-skeletal-fbx-root-scale](export-skeletal-fbx-root-scale.md): a skeletal FBX in metres gives Unreal a root scaled 100; convert units on the exported copy.
- [export-clip-keeps-the-place-of-the-clip-before](export-clip-keeps-the-place-of-the-clip-before.md): clear the pose before every clip, or one without pelvis keys takes the place of the last.
- [export-shut-lips-share-the-nearest-point](export-shut-lips-share-the-nearest-point.md): weights taken from the nearest point glue lips and lids that are shut at rest; carry them corner by corner and count the bridging triangles.
- [fbx-geometry-probe-disable-texture-search](fbx-geometry-probe-disable-texture-search.md): switch the image search off when an FBX is read only for its geometry.
- [export-stops-at-a-piece-it-does-not-know](export-stops-at-a-piece-it-does-not-know.md): new saddles, manes and bridles came in after the export was written; it names every piece it knows, stops at any other and at an unpainted one, and never renumbers a choice.
- [export-a-piece-added-later-brings-bones-the-clips-do-not-have](export-a-piece-added-later-brings-bones-the-clips-do-not-have.md): compare the bones of the build with the delivered skeleton; new ones mean skeleton and all clips again, old bones measured the same.
- [export-a-set-is-what-the-piece-adds-not-every-bone-of-its-skin](export-a-set-is-what-the-piece-adds-not-every-bone-of-its-skin.md): feet beside the stirrups after a repack; pieces bound to another saddle's bone list took over its irons.
- [export-a-limit-is-set-after-the-whole-list-was-run](export-a-limit-is-set-after-the-whole-list-was-run.md): two samples gave a limit that a fifth of the files broke; run the whole list into scratch, look at every value, then set it.
- [export-look-at-every-picture-before-a-package-leaves](export-look-at-every-picture-before-a-package-leaves.md): a check of names and paths let internet photographs and pictures of another game into a package; one contact sheet of all pictures before packing.
- [export-with-an-old-build-of-the-tool-drops-the-new-map](export-with-an-old-build-of-the-tool-drops-the-new-map.md): the script took the "newest candidate" of the tool, which was a week old: a new build right after each new feature, and the export names and demands it.

### Review and QA

- [review-measured-targets-not-adjectives](review-measured-targets-not-adjectives.md): "too thick" and "too thin" swing for ever; freeze a width measured on the reference.
- [review-counts-need-their-criterion](review-counts-need-their-criterion.md): write what was counted beside every number.
- [qa-proportions-measured-without-foreshortening](qa-proportions-measured-without-foreshortening.md): an oblique picture shortens fingers and jaws; measure in a straight view, as a ratio.
- [qa-exclusive-regions-oriented-topology](qa-exclusive-regions-oriented-topology.md): each vertex belongs to exactly one region, and "nothing else changed" is proved in both directions.
- [bmesh-merged-objects-need-index-update](bmesh-merged-objects-need-index-update.md): update the vertex indices after merging meshes, or the count of parts is wrong.
- [qa-outline-from-a-colour-mask-fill-the-holes](qa-outline-from-a-colour-mask-fill-the-holes.md): fill the holes of a figure mask before measuring its outline; grey parts inside have the colour of the ground.
- [review-near-human-beside-a-reference-human](review-near-human-beside-a-reference-human.md): put a reference human into the sheet of the first round; the rules for hide and leather make human skin dirty.
- [review-form-change-seen-on-the-whole-figure](review-form-change-seen-on-the-whole-figure.md): "cured" means gone in the finished build, close, on both sides and in motion; a smaller number is only "better".
- [owner-verdict-needs-a-fair-view](owner-verdict-needs-a-fair-view.md): newest file, newest program, right light, camera on the piece; only then the question, and nothing is listed that was not seen open.
- [qa-two-measures-that-disagree-are-settled-by-a-third](qa-two-measures-that-disagree-are-settled-by-a-third.md): a quick painter showed skin through a cloth and the depth measure showed none: a render of low and high settled it. A depth that fails is asked where its deep points lie.

### Process

- [process-route-sheet-before-character](process-route-sheet-before-character.md): a model moves only through the runner; a stage without a proven tool blocks instead of being improvised.
- [process-stage-time-and-cycle-budget](process-stage-time-and-cycle-budget.md): every stage has an expected time, a limit and a number of attempts; two like failures change the method.
- [process-restart-carries-repairs](process-restart-carries-repairs.md): a restart takes the cured tool errors along; only the references are new.
- [process-runner-parallel-lanes](process-runner-parallel-lanes.md): one command per piece at a time; a finished result is recovered with `submit`, not made again.
- [process-adoption-slice-reopen-flat-order](process-adoption-slice-reopen-flat-order.md): compare the status before and after a recipe change; only what depends on it may open again.
- [process-decision-evidence-hash-basis](process-decision-evidence-hash-basis.md): say what a hash was taken of, the file or its content.
- [process-parallel-worker-integration](process-parallel-worker-integration.md): each worker owns its files and one merges the shared ones; look for test files that git ignores.
- [process-early-compaction-costs-tokens](process-early-compaction-costs-tokens.md): do not compact agents early unless the context left after a compaction is far below the window; measure on the transcripts.
- [reference-concept-beside-the-approved-pieces](reference-concept-beside-the-approved-pieces.md): name the style as visible things and compare weight, wear, saturation, hair and horn with two approved pieces.
- [process-a-permission-given-twice-is-a-standing-one](process-a-permission-given-twice-is-a-standing-one.md): the second yes to the same kind of spending becomes a rule with a limit; act inside it and report the cost.
- [process-no-work-ahead-on-a-stand-in](process-no-work-ahead-on-a-stand-in.md): find the step that everything else waits for and see it running before any work on a stand-in.
- [process-start-from-the-approved-piece](process-start-from-the-approved-piece.md): name the approved piece in the brief, keep its structure, make one before many, and lay the result beside it.
- [process-an-order-has-an-end-written-before-its-start](process-an-order-has-an-end-written-before-its-start.md): the state at which a piece is finished stands in its brief; there it is delivered, what is left over is one line in the report.
- [process-one-seen-fault-is-no-reason-to-compute-everything-again](process-one-seen-fault-is-no-reason-to-compute-everything-again.md): measure all, compute only what is seen to be wrong, two workers at most; read a limit back from the process it is meant for.
- [process-a-set-is-looked-at-piece-by-piece-before-the-low](process-a-set-is-looked-at-piece-by-piece-before-the-low.md): a suit signed as a whole lost two painted slots; one sheet for each piece, faults written first, before any low.
- [process-a-new-model-invents-steps-unless-the-sheet-says-what-is-not-made](process-a-new-model-invents-steps-unless-the-sheet-says-what-is-not-made.md): write the closed list of pictures and steps, name the prompt to copy, and say who may choose; a sheet that only says what to do is filled up.
- [process-a-document-is-rewritten-from-the-route](process-a-document-is-rewritten-from-the-route.md): write down the route of today first, compare every chapter with it, and rewrite what rests on the old one.
- [live-entry-stands-still-when-agents-must-remember](live-entry-stands-still-when-agents-must-remember.md): give the putting together of many pieces to one script that watches, not to the memory of every worker.
- [owner-directed-stage-continuation](owner-directed-stage-continuation.md): the newest word of the owner on scope wins; record it as their decision, never as a passed review.
- [process-agent-pinned-to-a-refused-model-never-runs-again](process-agent-pinned-to-a-refused-model-never-runs-again.md): an agent keeps the model of the conversation it started in; after a change of model it is refused forever, and a new agent takes over from the disk.
- [process-an-accepted-state-is-frozen-as-a-copy-with-its-sums](process-an-accepted-state-is-frozen-as-a-copy-with-its-sums.md): the delivery is made from the frozen copy and compared with it, so a later trial in the work folder cannot slip in.

### Operation

- [process-timeouts-and-background-waits](process-timeouts-and-background-waits.md): every tool has a timeout and long jobs run in the background; never wait in a foreground loop.
- [process-what-a-long-script-needs-at-its-end-is-made-before-its-start](process-what-a-long-script-needs-at-its-end-is-made-before-its-start.md): read the last lines of a long script first; the weights are fitted before the coat that photographs the piece on the animal.
- [process-shell-heredoc-mangles-backslashes](process-shell-heredoc-mangles-backslashes.md): patch files with a script file or the editor; a heredoc turns `\b` into a byte.
- [operation-background-paths-and-saving](operation-background-paths-and-saving.md): absolute paths, and a look at the file after every export that runs without a window.
- [operation-cleanup-asks-every-reader-of-a-cache](operation-cleanup-asks-every-reader-of-a-cache.md): a cleanup that asked one list deleted models that saved photo sets still named; ask everything that names a file.
- [operation-detached-job-dies-with-its-host](operation-detached-job-dies-with-its-host.md): a job started as detached still died with the editor that hosts the session; ask for the breakaway, stop the queue between two pieces before a restart.
- [operation-a-hold-on-all-scratch-stops-every-cleanup](operation-a-hold-on-all-scratch-stops-every-cleanup.md): one hold on all cleaning stood for days and the project reached 794 GB; a hold is one folder with a reason, lifted on delivery.
- [operation-deletion-list-by-folder-hides-originals](operation-deletion-list-by-folder-hides-originals.md): a list by folder names called current projects and highs "old rounds"; sum by file ending first, and delete only what the question described.
- [operation-recovery-before-cleanup](operation-recovery-before-cleanup.md): make the maps again from what will be kept before deleting the rest.
- [operation-delivered-folder-hides-paused-remake](operation-delivered-folder-hides-paused-remake.md): a delivery says nothing about scratch; paused work holds itself with `HOLD.md` before anything is cleaned.
- [operation-run-without-a-name-redraws-what-is-finished](operation-run-without-a-name-redraws-what-is-finished.md): without a name a script refuses to write over finished results and names the option that allows it.
- [operation-message-to-workflow-agent-duplicates](operation-message-to-workflow-agent-duplicates.md): a message to an agent inside a running workflow starts a second copy that writes the same files.
- [operation-substance-painter-by-script](operation-substance-painter-by-script.md): only for a project that still uses it: check job, project, resources and channels of the open session, never the state kept from the last one.
- [operation-a-session-opened-by-a-system-reminder-is-titled-with-it](operation-a-session-opened-by-a-system-reminder-is-titled-with-it.md): the tab title is pushed live by the CLI and cannot be renamed from the state file; the person renames it with /title.

### Tooling

- [toolbox-headless-tests](toolbox-headless-tests.md): tools and tests never open a window; a picture they cannot take is marked as pending.
- [test-deadline-races-under-load](test-deadline-races-under-load.md): count a deadline from the event that was seen, not from the start of the test.
- [test-a-suite-grows-into-its-time-limit](test-a-suite-grows-into-its-time-limit.md): split a suite into shares before it reaches the limit of the hosted machine; it says the time of every test; spelling check here before a push.
- [tooling-json-depth-bound-linear-scan](tooling-json-depth-bound-linear-scan.md): refuse deep JSON with one scan of the text; a parse callback was 44 times slower.
- [tooling-one-function-for-every-tab](tooling-one-function-for-every-tab.md): players and creatures go through the same code; a new function is looked at in every tab.
- [tooling-click-test-uses-mouse-time-and-saving](tooling-click-test-uses-mouse-time-and-saving.md): press at the reported place, frames that last, saving on; and see the test fail without the control.
- [tooling-one-name-stands-once-in-a-list](tooling-one-name-stands-once-in-a-list.md): two rows of one name brought the open viewer down; the list keeps every name once, and the program bears a double one.
- [tooling-build-that-stands-still-may-be-suspended](tooling-build-that-stands-still-may-be-suspended.md): no error, no processor time: look whether all threads of the compiler are suspended before waiting an hour or doubting the code.
- [tooling-copied-build-folder-writes-to-the-old-place](tooling-copied-build-folder-writes-to-the-old-place.md): a copied project keeps build folders that point to the old place, so a build writes there; read `CMAKE_HOME_DIRECTORY` before the first build.
- [tooling-keep-heavy-work-off-the-cores-of-the-person](tooling-keep-heavy-work-off-the-cores-of-the-person.md): limit heavy work from outside to half of the cores, by its chain of parents; ask again after its starter has ended, and read the load of each half.
- [tooling-search-for-agents-is-tried-by-an-agent](tooling-search-for-agents-is-tried-by-an-agent.md): the query in the language of the cards, field names an agent guesses, the symptom behind every title; tried by a small model in an empty folder.
- [tooling-archived-script-still-named-by-a-recipe](tooling-archived-script-still-named-by-a-recipe.md): before a script moves to the archive, search its name in the recipes too; a stage of the next model would stop at a tool that is gone.
- [tooling-derived-file-lies-under-the-content-it-was-made-from](tooling-derived-file-lies-under-the-content-it-was-made-from.md): results under the hash of their inputs, one move into the store, a lock per result; a changed piece then costs only itself.
- [tooling-test-hurries-a-thread-that-may-drop](tooling-test-hurries-a-thread-that-may-drop.md): a test that fails only on a busy computer waits for a state of the program, never for a fixed pause.
- [tooling-workflow-line-is-tried-in-its-own-shell](tooling-workflow-line-is-tried-in-its-own-shell.md): a comma outside quotes is a list in PowerShell; try a changed workflow line with the shell of the runner before the push.
- [tooling-state-on-a-board-comes-from-the-files](tooling-state-on-a-board-comes-from-the-files.md): a list of steps kept by hand goes stale; read each step from what it left on the disk, keep the note for what no file tells.
- [tooling-the-age-of-a-file-does-not-show-a-change](tooling-the-age-of-a-file-does-not-show-a-change.md): one piece in work makes the whole file new; compare form, maps and bones before an accepted copy is made again.
- [tooling-a-script-imported-by-a-build-loads-its-heavy-tools-late](tooling-a-script-imported-by-a-build-loads-its-heavy-tools-late.md): load heavy libraries in the function that needs them, or the build that imports the script takes them too.
- [tooling-a-piped-test-reports-the-exit-of-the-last-command](tooling-a-piped-test-reports-the-exit-of-the-last-command.md): a failing test piped into tail exits 0; use pipefail or a log and $?.
- [tooling-thinned-mesh-has-turned-triangles](tooling-thinned-mesh-has-turned-triangles.md): black dots on the light copy of a high come from the thinning; compare with the full mesh before the sculpture is repaired.
- [tooling-two-smooth-steps-with-another-order-of-arguments](tooling-two-smooth-steps-with-another-order-of-arguments.md): a mask for one part that covers the whole piece comes from a helper whose arguments are counted the other way round.
- [tooling-hair-tools-import-order-and-order-of-answers](tooling-hair-tools-import-order-and-order-of-answers.md): import the settling module before NumPy, give the look lines or cards, read the answers of the clearing in their order; count the points inside the body by place along the line
- [tooling-two-outlines-crossed-double-what-stands-in-pairs](tooling-two-outlines-crossed-double-what-stands-in-pairs.md): a form cut out of two views has four ears or a bird four legs.
- [tooling-read-only-flag-kills-the-agent](tooling-read-only-flag-kills-the-agent.md): the read-only flag on a started agent kills it before the first file when the model comes up in auto; start it without the flag and put the rule in the task.
- [high-a-leaf-relief-from-code-reads-as-cast-when-lobes-are-long](high-a-leaf-relief-from-code-reads-as-cast-when-lobes-are-long.md): fronds, stem, rolls, each over the last, long lobes that leave the rib slowly
- [process-a-denied-command-is-done-again-with-another-tool](process-a-denied-command-is-done-again-with-another-tool.md): a brief says that a denied action waits for the person; the coordinator looks for denials in the record of each agent.
- [process-a-second-look-judges-the-whole-not-the-list-of-cures](process-a-second-look-judges-the-whole-not-the-list-of-cures.md): every look begins with the whole piece beside the named bar; cured points alone pass nothing, and the coordinator looks before building on it.
- [process-a-known-torn-model-is-taken-out-of-the-window-at-once](process-a-known-torn-model-is-taken-out-of-the-window-at-once.md): a fault is closed when the shown file is counted again; sound pieces go in one by one, torn ones are left out, no base body under a glove.
- [tooling-drawn-until-finished-never-ends-while-something-moves](tooling-drawn-until-finished-never-ends-while-something-moves.md): a picture for a file is drawn with the scene standing still; a loop "until finished" hangs the window while a clip plays.
- [process-a-job-that-waits-for-the-owner-is-told-at-once](process-a-job-that-waits-for-the-owner-is-told-at-once.md): nothing new for three minutes: read the queue of the card; base tones first, the yes to run beside the open viewer before the long bake.
- [tooling-a-remade-model-stays-hidden-behind-its-old-paint](tooling-a-remade-model-stays-hidden-behind-its-old-paint.md): mark an ordered remake, so that the new form is shown in clay with its own steps; read the row back from the index.
- [process-a-poor-bare-hand-spoils-every-glove-made-from-it](process-a-poor-bare-hand-spoils-every-glove-made-from-it.md): joints, picture, high of the hand alone, the owner's look, low and poses, only then gloves; two locks.
- [process-a-verdict-holds-only-for-the-state-it-saw](process-a-verdict-holds-only-for-the-state-it-saw.md): a maker called again after its review is open again when it ends; count each notice once and compare times as moments.
- [high-remesh-leaves-steps-like-contour-lines-on-thin-sheets](high-remesh-leaves-steps-like-contour-lines-on-thin-sheets.md): after the voxel remesh each point is moved along its normal to the raw surface, under two cells; 12 seconds.
- [low-far-levels-tear-the-picture-and-show-the-lining](low-far-levels-tear-the-picture-and-show-the-lining.md): carry UV per corner within its own island; take lining and lapped undersides out before the last two levels.
- [painting-relief-of-a-generated-high-makes-false-seams-and-worn-edges](painting-relief-of-a-generated-high-makes-false-seams-and-worn-edges.md): calm the bake of plain parts before the masks; find the faulty layer by switching layers off one by one.
- [painting-a-material-told-face-by-face-speckles](painting-a-material-told-face-by-face-speckles.md): black flecks are crossing sheets of the mesh (count normals against the face and the enclosed volume, not holes) or a material told face by face; one outer skin, materials by the form, a pattern has a size in centimetres.
- [export-mirrored-axes-turn-the-tangent-sign](export-mirrored-axes-turn-the-tangent-sign.md): a mirrored axis turns the bitangent; measure its direction in the written file with a reader that is not the writer.
- [hair-a-surface-baked-from-a-groom-is-set-against-the-strands-by-number](hair-a-surface-baked-from-a-groom-is-set-against-the-strands-by-number.md): weaken the slits until brightness and contrast at lock size meet the strands.
- [engine-a-compiled-merge-object-is-proved-only-by-an-update](engine-a-compiled-merge-object-is-proved-only-by-an-update.md): update and bake one instance after each compile and compare levels, maps and bones with the kit.
- [engine-hidden-skin-is-asked-limb-by-limb](engine-hidden-skin-is-asked-limb-by-limb.md): skin through armour at calves and ribs: a depth picture sees only the other boot or the sleeve; one picture for each limb.
- [engine-torn-light-on-a-merged-set-look-at-the-pixels-of-each-live-map](engine-torn-light-on-a-merged-set-look-at-the-pixels-of-each-live-map.md): read the raw channels of each live map; link pins by exact name; give the grid a reference picture of the full side.
- [low-clean-the-border-of-a-cut-before-reduction](low-clean-the-border-of-a-cut-before-reduction.md): take away spikes and points where the border meets itself, or the reduction makes false loops.
- [fit-a-worn-piece-is-made-of-the-body-it-is-shown-on](fit-a-worn-piece-is-made-of-the-body-it-is-shown-on.md): a glove or half mask is built out of the body that wears it, not laid on by a scale; in a view on another figure the body inside it is hidden.
- [fit-every-piece-stands-alone-on-the-bare-body](fit-every-piece-stands-alone-on-the-bare-body.md): every piece is built and checked alone on the bare body (skin over cloth, open edges, four sides); what a combination hides is a mask beside the piece, never a cut, and the body is never hidden as a cure.
- [low-quick-reduction-of-a-thin-shell-leaves-a-second-skin](low-quick-reduction-of-a-thin-shell-leaves-a-second-skin.md): dark crumbs after a quick reduction are an inner skin 1 mm under the outer one; drop what is not seen from outside, do not seal a wall with holes.
- [low-close-slits-and-drop-crumbs-of-a-cleaned-high](low-close-slits-and-drop-crumbs-of-a-cleaned-high.md): a cleaned high still has open slits and loose crumbs; close the slits and drop the crumbs before the reduction.
- [low-cutting-the-unseen-away-before-reducing-tears-the-seen](low-cutting-the-unseen-away-before-reducing-tears-the-seen.md): a quick filter of hidden triangles leaves hundreds of holes in the seen skin; reduce the whole model and count holes in the shown file.
- [bake-dye-areas-fit-the-alpha-of-the-orm-as-area-and-strength](bake-dye-areas-fit-the-alpha-of-the-orm-as-area-and-strength.md): the map of the dye areas is a step beside the bake; two bits name the area, six its strength, in the alpha of the ORM; never average the byte.
- [bake-dye-areas-carry-the-material-names-of-the-shown-file](bake-dye-areas-carry-the-material-names-of-the-shown-file.md): an area list with other material names than the shown file gives no colours and no error; compare the names after every export.
- [rig-many-limbs-that-gather-get-a-lane-each-before-the-timing](rig-many-limbs-that-gather-get-a-lane-each-before-the-timing.md): stalks or arms that gather or stream back cross whatever the timing is; give each pair its own lane first.
- [rig-a-staff-stands-beside-the-body](rig-a-staff-stands-beside-the-body.md): both fists across the belt read as a spear; upright in one hand, gripped above the middle, planted in the idle and carried higher in the walk.
- [rig-a-stance-is-the-whole-body-not-an-arm-over-an-idle](rig-a-stance-is-the-whole-body-not-an-arm-over-an-idle.md): a hold over an idle is a man who holds things; write one key pose of the whole body and try three rough attack ends from it.
- [rig-a-finger-closes-about-one-hinge](rig-a-finger-closes-about-one-hinge.md): a free solver twists the fingers round a handle; one hinge a finger, move the handle; a fold that outlives the weights is an undercut in the form.
- [rig-a-grip-is-measured-with-the-glove-on](rig-a-grip-is-measured-with-the-glove-on.md): gauntlet and elbow plate came through the shield; measure the worn arm against the board, move the board, keep the wrist straight.
- [fit-a-coarse-net-steps-between-its-cells](fit-a-coarse-net-steps-between-its-cells.md): a grid of creases 3 cm wide and turned triangles after the fit: the move of the net steps between two cells; even out the move, not the cloth, and count the turned triangles.
- [export-a-long-run-writes-each-piece-when-it-is-done](export-a-long-run-writes-each-piece-when-it-is-done.md): a chain of build, check and export ran 40 minutes and left nothing, stopped by the limit of its shell: write each piece when it is done, skip what is there, and give the chain a limit longer than its sum.
- [export-two-runs-of-one-export-need-a-lock](export-two-runs-of-one-export-need-a-lock.md): two sessions ran the same export of one set at once; the export takes a lock file with its process number and refuses while a living process holds it.
- [qa-a-piece-filtered-out-of-the-whole-shows-the-cuts-of-the-whole](qa-a-piece-filtered-out-of-the-whole-shows-the-cuts-of-the-whole.md): a piece shown by a filter on the whole has the holes the other pieces hide; a fault of a piece is judged on its own file, the one its row opens.
- [qa-which-count-tells-a-broken-surface](qa-which-count-tells-a-broken-surface.md): a pass of "under 1 % of triangles with a corner normal away" could not be met by a sound garment; edges with more than two triangles against the model, open loops and the share with all three corners away tell a broken surface.
- [fit-a-garment-pressed-under-another-is-pressed-as-one-cloth](fit-a-garment-pressed-under-another-is-pressed-as-one-cloth.md): a sleeve pressed under a mantle point by point got a comb of spikes at the collar and a torn dent on the upper arm; the depth fades with the distance along the cover, with the height over it, and the move is evened over the cloth; the count of edges grown by more than 3 mm per step finds the step that tears.
- [fit-a-lining-comes-through-its-cloth-when-a-net-carries-both](fit-a-lining-comes-through-its-cloth-when-a-net-carries-both.md): a robe generated with cloth and lining 3 mm apart showed its lining through the cloth after the fit; only the cloth goes through the net, its move is evened in space, the lining stays as a strip at the openings; the share of backs seen, beside the generated model, names the step.
- [fit-trousers-go-round-the-legs-not-round-the-picture](fit-trousers-go-round-the-legs-not-round-the-picture.md): trousers put on by a move stood 4 to 6 cm beside the shins under the skirt; cut round each leg, dropped with both legs inside, the tube measured against the leg at five heights, the boot mask along its rim.
- [geometry-a-second-skin-inside-a-boot-flickers-black](geometry-a-second-skin-inside-a-boot-flickers-black.md): black patches on boots came and went with the camera: a lining 0 to 1 mm inside looked the other way; keep it only at the rim, 2 mm inside, and count opposite faces nearer than 2 mm on every piece.
- [fit-a-cut-by-a-plane-takes-the-crest-of-a-fold-beside-it](fit-a-cut-by-a-plane-takes-the-crest-of-a-fold-beside-it.md): the cut that takes a sleeve end off also took the crests of a fold at the elbow and left two tears; of what a cut marks only the large connected patch is taken, and the open loops are counted against the model.
- [tooling-a-header-saved-while-a-build-runs-breaks-the-program](tooling-a-header-saved-while-a-build-runs-breaks-the-program.md): half of the files were compiled with the old shape of a class and half with the new one; nobody edits while a build runs, and the cure is to touch the header and build again.
- [high-a-hand-reads-by-its-masses-and-its-plates-are-built-as-rings](high-a-hand-reads-by-its-masses-and-its-plates-are-built-as-rings.md): stick hands were refused; masses of the palm, calm knuckles, plates swept as rings, cloth last.
- [geometry-shells-over-a-body-get-their-gaps-from-one-line](geometry-shells-over-a-body-get-their-gaps-from-one-line.md): one view judges the form; the second edge of a strip is a band of the first; the collar gets its own cone.
- [rig-a-flyer-is-delivered-spread-with-its-joints-in-a-file](rig-a-flyer-is-delivered-spread-with-its-joints-in-a-file.md): wings spread flat, tail straight, joints and axes in a file, fixed before the mesh.
- [geometry-smoothing-a-finished-mesh-needs-points-that-move-freely](geometry-smoothing-a-finished-mesh-needs-points-that-move-freely.md): along the normal 644 triangles turned over, free 0; a second pass gives the volume back.
