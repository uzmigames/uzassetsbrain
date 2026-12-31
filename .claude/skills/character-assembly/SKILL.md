---
name: character-assembly
description: Process for putting together a character that was generated as separate pieces (body, garments, armour, accessories, hand items), each with a scale of its own. Covers real scale and orientation, placing one part at a time with rigid moves only, seating armour and hanging items, cutting the covered body, the overlap audit, the review beside the reference, the assembled-high checkpoint, capes, eyeballs and the swap of one bad part of a fused mesh. Use when assembling, adjusting or reviewing a character of several parts, or when fitting a new piece to a body. A closed creature that is one generation does not need it.
---

# Assembling a character from separate parts

Expected: 1 hour, at most 2. One placement and one correction per part; a flaw that is seen only up close is recorded in the occurrence register and the work goes on. Values and methods in detail: [REFERENCE.md](REFERENCE.md). House rules that apply: `AGENTS.override.md`, on construction and process.

First ask whether an assembly is needed at all: a creature whose equipment never comes off is **one** generation ([Production-Spec](../../../Docs/Production-Spec.md)). This skill is for characters with separate equipment, for hand items, and for teeth and other parts added to a finished body.

**A set that comes off, for a player or a mount,** is made by the [Equipment-Guide](../../../Docs/Equipment-Guide.md); read it first. Its order holds here: a machine dresses the figure before anybody places a part by hand; size from the approved picture before contact; one piece alone, layer by layer from the skin outwards, over what is already good. What follows is how a single part is imported, placed, cut and checked.

## 1. Rules that are not negotiable

- **Rigid moves only.** Fit is position, rotation, uniform scale, and a cut of what is hidden. No shrinkwrap, Surface Deform, cloth simulation on a posed body, shape key or field that bends a piece until it clears another one. Every such pass gained millimetres of clearance and lost the
  garment: humps at the back, collapsed thickness, armholes that opened again. If a piece does not fit, look for the cause at its source: scale, orientation, pose, attachment, or a generation of the wrong thing.
  One exception, for a set that comes off: a **soft** part may be fitted again to the body and the layers of its set, by the dressing tool, on a copy. Plates never bend.
- **An approved piece is frozen.** Do not narrow its waist, bend its shoulders, remesh it or stretch its UV and paint to make other equipment fit. A correction is a new candidate, looked at alone and on the body before it goes back.
- **A body that crosses the inside of a garment is no reason to reject or regenerate the garment.** The covered body is cut (section 5). Four correct shirts were once thrown away for it, and ten hours with them.
- **Zero collisions is not a good fit.** It says nothing about natural folds, silhouette or anatomy; and a frozen body does not prove that an armhole sits where the arm is.
- **The poses come from the rig.** The assembly is made in the rest pose of the rig; no part is bent to follow the arms of a picture.
- **Sources are never edited.** Placement lives in a file of its own; every cut is made on a derived copy.

## 2. What a generated piece brings with it

- **One generation per piece,** the body from a plain anatomical picture in the A-pose, each item from its own isolated views (skill [reference-package](../reference-package/SKILL.md)). The dense originals stay read-only.
- **Every piece has its own normalised size** (the longest side near a constant, about 1.9 units from some generators). The imported size means nothing. The real scale is a decision of the assembly: the height of the character and the proportions measured on the picture of the equipped character.
- **"Height" can be the wrong axis.** A book scaled by Z came out 93 cm tall; it needed its size per axis from the picture (24 x 17 x 6 cm), and a uniform scale from there.
- **Clothes carry the volume of an invisible mannequin.** A tunic can be 71 cm deep on a body of 33 cm. That is a fault of the source: ask for the garment on the real body, from views made over the base, instead of squeezing it afterwards. The other way round, a body a little thicker than the armour drawn for it, is no fault: the picture wins, the covered body is hidden, and only the rims count.
- **Left and right are not equal,** and the inside of hats, bracers and belt loops is invented by the generator.
- **Orientation:** the front of the picture is usually -Y (Z up). Items drawn at three quarters arrive turned. For a hand compare the real palm, the back and the thumb with the frame of the body before placing or mirroring it; one hand needed a turn of 180 degrees round its long axis, which keeps left and right.
- **A shell can have ridges inside** that no real object has, and the bake carries them on. Look into the cavity before reducing it; a hollow is cut with a boolean on a derived high, and rims, crown, plates, rivets and a usable thickness stay. A cutter that is too large opens the crown.

## 3. Import and normalise

For each piece:

1. import, apply the transform to the mesh, centre it on its bounding box;
2. scale it to its size in metres, measured, not guessed;
3. **set `rotation_mode = 'XYZ'` before writing `rotation_euler`**, or compose quaternions: the glTF importer leaves objects in quaternion mode, and a planned rotation is then silently ignored;
4. give it a flat preview material per class (skin, cloth, leather, iron), and store the source file on the object;
5. after a source was exchanged, measure again: metres, `scale_length`, object scale, axes. A hidden alternative can stay at 1.9 m under an identity matrix for weeks.

**Scale from the picture.** Use one ruler on the picture and on the render: the width of the head. Measure widths (belt, chest under the shoulder pads, hem), heights (shoulder pad against chin, belt against ribs) and ratios (waist to chest). A waist twice too wide is a wrong scale, not a lack of fine adjustment.
The limit is 2 % of the height of the figure, and contact decides only inside it. Compare the ratio of a piece with its own source as well (height to width of a belt, holes that must stay round): a scale that is not uniform makes an elliptic buckle, and somebody sees it.

## 4. One part at a time

For a set this is the correction after the machine, in the order cloth, leather, steel, last helmet and cape ([Equipment-Guide](../../../Docs/Equipment-Guide.md), section 5); what is worn already does not move, it only gives way under a plate narrower than it. A part whose numbers were typed by hand pushes the next one. **Before the low stands a gate:** every piece measured, seen alone beside its picture and bent ([guide](../../../Docs/Equipment-Guide.md), "The gate before the low").

1. **Start from an empty scene** with the calibrated picture and the front camera, and a depth picture beside it when the order of the layers is not obvious.
2. **Body first, in the rest pose of the rig.** Head and hands stay where the base has them, at its scale. Hands are placed by translation to the wrist of the base; they are not turned to follow a sleeve. A sleeve that misses the wrist is a fault of the garment's source.
3. **Clothes before accessories:** coat, tunic and sash make the silhouette; belts, pouches and trinkets come after them.
4. **Add one part.** Call `view_layer.update()` before reading its bounds (the matrix of an object that was just appended is old). Place it by landmarks in metres; write the matrix into the placement file.
5. **Look at it in 3D:** front over the picture, side, three quarters, and a close view of every contact. A match from the front only is not a placement: a hat can look right and float 4 cm.
6. **A part that goes into another** (hand into sleeve, neck into collar) is placed against the opening in 3D: the inserted end sits inside, does not touch the cloth, and is looked at from outside, inside and below.
7. It advances when it passes; a failed one is corrected alone. A pass that touches every piece at once undoes what was right before.

The tools: `Pipeline/assembly/place_by_reference_views.py` (from the pictures), `fit_rigid_clearance.py` (armour on the body), `pivot_strap_clearance.py` (loose straps), `rigid_equipment_fit_blender.py` (an approved piece from a placement file), `pose_reference.py` (reads a
placement the owner made by hand, and compares yours with it), `equip_pivot.py` (origin of hand and head items). How each kind of piece is seated: [REFERENCE.md](REFERENCE.md#seating-rigid-pieces).

**Hand items:** origin at the centre of the grip, +Z toward the working end, front -Y, metres. Head items: origin at the centre of the headband, at the equipped size. In the rest pose an item lies across the open palm at the grip without crossing it; the fingers close in the pose of the rig (skill [pose-by-reference](../pose-by-reference/SKILL.md)).

**Pairs and copies.** A pair generated together (both hands, both boots) may need two transforms: `fit/instances.json` names each side, each connected component in exactly one of them. An item that appears twice (brooches) is placed as rigid copies of one source. Card
[fit-instances-and-derived-cut-in-the-rigid-gate](../../../Docs/Lessons/fit-instances-and-derived-cut-in-the-rigid-gate.md).

**The gate:** `python Pipeline/qa/gate_rigid_fit.py --source SRC.blend --source-object NAME --placed FIT.blend --placed-object NAME --output PIECE/qa/rigid-fit-verdict.json`. It passes only when the placed mesh is its source moved by one similarity; `--index-map` for a cut copy,
`--instances` for pairs. `gate_composite_fit.py` does it for a piece made of several meshes.

## 5. The covered body

- On a **derived copy** of the body remove what the clothes cover, including what passes through the cloth. Do not push the cloth away from a body nobody sees, and do not build hidden anatomy for a monster that never undresses. A complete skeleton for the animation does not need a complete body mesh.
- **What is visible stays whole:** neck, armholes, slits, wrists. The cut lies under the cloth with a margin of overlap; no edge and no stump shows.
- Keep `source_index` (the map back to the source) with the copy, and the rule of the cut with its counts.
- Look at it from the front, back, both sides, three quarters, **and in the poses the rig allows**: a cut that is good at rest can open when the arm rises. Card [coverage-multipose-widened-tunic](../../../Docs/Lessons/coverage-multipose-widened-tunic.md).
- An inner layer loses only the faces that come out through the layer above it, computed again from the original each time the upper layer moved. Card [fit-clothing-stack-cut-at-surface](../../../Docs/Lessons/fit-clothing-stack-cut-at-surface.md).
- In the export the covered geometry is really gone, not hidden in the editor.

## 6. The overlap audit

Pieces that passed one by one can still cross when they meet. Put everything into one scene in metres and count the crossings of each pair of neighbours with UzToolbox, `geometry.crossings`. From Python it is `crossings()` of `Pipeline/rig/contacts.py`; one resting pose is a clip of one frame:

```
report, found = crossings(None, weld(points)[triangles], {"tunic": faces_a, "trousers": faces_b}, [("tunic", "trousers")], [("rest", [0], points[None])], WORK)
```

`report` gives the count and the depth of each pair, `found["rest"]["tunic", "trousers"]` the crossing faces of both, which are then coloured and looked at from outside, front and back.

Count the exact crossings per pair of neighbours (tunic and trousers, cape and tunic, hat and head, sleeves and hands, boots and trousers). Correct every crossing that shows, every part that pokes out, every old cut and every open edge. Ends that are meant to
go in (wrist in cuff, pin in cloth) cross by design and are judged in the picture. Card [assembly-flat-colour-overlap-audit](../../../Docs/Lessons/assembly-flat-colour-overlap-audit.md).

**Cure a clash at the layer that causes it.** A hat lifted 45 mm to clear an eye sat perched on the head: lowered 19 mm, tilted 5 degrees back and scaled 0.97 it cleared the eye by 7 mm. A cape pushed 13 cm back by a high fold of the tunic hung behind the shoulders: scaled 0.95 onto the shoulders, with the hidden
fold cut on a copy of the tunic, it sat.

## 7. The review

- Same cameras for every version: front, back, both sides, front and rear three quarters, plus a close view of each contact. Same light and exposure for all pieces ([Render-Comparison](../../../Pipeline/render/Render-Comparison.md)): clay for the construction, painted for the material.
- Put the reference beside the assembly, view by view. Card [assembly-placement-review-reference-side-by-side](../../../Docs/Lessons/assembly-placement-review-reference-side-by-side.md).
- A reviewer who did not place the parts reads **every** close view and answers with concrete corrections: the piece, where, in which view, and the move in metres and degrees. Order: P1 silhouette, visible crossing, body that shows through; P2 proportion, gaps, loose pieces; P3 detail. Say also what is good and must stay.
- Look for skin or bone in front of the cloth in each close view of head and shoulders, waist and torso. It is the fault that is seen first.
- **Do not show a preview whose attachments are guessed.** A nail sits on the measured surface at the end of its finger, a cuff follows the axis of the real wrist; a bounding box gives neither. An inventory, a hash or an unchanged mesh proves that nothing was altered, not that it is attached. A picture of a failed state is
  called failed.
- Teeth behind closed lips are proved with a see-through render. Eyes sit in their sockets at the same depth.

## 8. The assembled-high checkpoint

Before any low, UV, bake or paint of a character with separate pieces the whole assembly of the original highs is accepted once:

- sizes in metres; every matrix a translation, a rotation and a positive uniform scale; the sources untouched and separate; a list of sources, sizes, sides, slots and attachments;
- `python Pipeline/assembly/assembled_high.py --manifest manifest.json --output NEW_DIRECTORY` draws the six fixed views from the manifest and refuses a matrix that is not a similarity;
- per piece and per view: complete, silhouette, proportion, shape kept, coverage, fit. A fault of a source still blocks.

Then the high is no longer adjusted: retopology and UV per piece (skill [professional-uv](../professional-uv/SKILL.md)), the bake, the comparison of low with normal map against the high, the paint (skill [pbr-painting](../pbr-painting/SKILL.md)), and each finished piece goes back into a new
version of the assembly one at a time. **Check where each low came from:** a low made from the original source does not carry what was changed in the assembly.

## 9. What is delivered

- **A monster is one combined skinned mesh** with the visible anatomy and the fixed equipment, one material where possible, a few when the shader needs them. Combined means joined, not a boolean union or a remesh; loose parts inside the mesh are fine. Joining objects does not reduce the materials: a common sheet is a step of its own, on
  a derived copy, checked again in the export (look, weights, normals, coverage in motion).
- The editable sources (equipment, eyes, teeth, nails, hair, paint projects) are kept apart.
- **A player character** keeps its equipment separate, on one common body: [the equipment](../../../Docs/Equipment-Guide.md), [the bodies](../../../Docs/Player-Character-Guide.md).

## 10. Capes

A cape is never generated or fitted as one straight piece laid over the body. It is two:

1. a **shoulder piece**, like a pauldron: sits on the shoulders, carries the clasp, projects to the back;
2. a **panel** that starts at its rear edge and hangs in the slope in which it is worn.

Each has its own views, cut from the A-pose views as worn. A straight bell took seven attempts and the tunic still came through.

## 11. Eyeballs

On a generated head the eyes are two separate spheres set right after the high: `Pipeline/creature/eyes.py`. When they are placed by hand:

- the eye line of a picture is the visible iris, **not the centre of the sphere**;
- measure the underside of the brow, the edge of the cheek and the corners of the socket on the mesh; keep the radius of the source;
- the centre lies higher than the line of the picture (about +15 mm on a large human-sized head) and the cornea behind the overhang of the brow (about 20 mm behind the skin of the forehead);
- judge it only in close views from the front, three quarters and the side. Placed by numbers alone it always failed in the same way: too far forward, too low, too big. Card [fit-eyeball-deep-under-the-brow](../../../Docs/Lessons/fit-eyeball-deep-under-the-brow.md).

## 12. Exchanging one bad part of a fused mesh

A generator fuses everything into one surface. When one part is bad (a skull like a doll's) and the rest is good:

1. **Generate only that part** from a crop of its isolated picture, with the clothes masked to the grey ground. Output read-only.
2. **Fit it:** `Pipeline/archive/blender/assembly/swap_fused_part.py dump` writes both meshes, then `Pipeline/assembly/fit_part_icp.py --base --part --out --params`: a sphere through the vault gives the first scale and place, then a trimmed ICP over the points above `icp_zmin`. Jaw and neck have another design and would pull the fit. RMS of
   3 to 5 mm is good.
3. **Exchange it:** `swap_fused_part.py swap` cuts the old part away with rounded, slightly noisy cutters, keeps the overlap (the old spine up to the new skull), closes and relaxes the cut, throws loose fragments away.
4. **Look at it in clay** from the front, three quarters, side, back, back three quarters and below. Low, UV, bake and paint are made again: a change of shape invalidates them.

What failed: deleting with boxes (holes into a hollow head: jaw, membrane and neck are one closed volume); keeping the stump of the new neck (a block with a flat bottom over the old spine); using parts of the old skull as a lid (they pass through the new one); carving the tongue out (through the chin); cutting the
spine at one depth (rags and a flat plate: close and relax the ring); taking the membrane of the cheek out (a window through the head). High points far from the low may simply lie **inside** its volume; test that before calling it a fault.

## 13. Mistakes that already cost time

- Euler angles ignored on a quaternion object.
- The mesh without its shape keys measured instead of the evaluated one.
- A wrong scale treated with fine adjustment.
- A pass over several pieces that undid earlier corrections.
- A gap closed that was drawn open: before closing one, crop the picture at its own resolution and name the part.
- A "protected" boundary taken as original: check which step moved it before fitting against it.
- A repair that keeps the positions of an edge but not its tangent: compare the angle of each pair of faces with the shape before it, not only the largest one.
- A correction the owner asked for that stayed in scratch and was missing in the next version: register it. Card [assembly-owner-correction-must-be-registered](../../../Docs/Lessons/assembly-owner-correction-must-be-registered.md).
- A fit checked against a support that changed afterwards. Card [fit-invalid-when-support-changes](../../../Docs/Lessons/fit-invalid-when-support-changes.md).
