# Reference: seating pieces, measuring, pitfalls

Metres; Blender axes with Z up, the front of the character at -Y, its left side at +X. The numbers are of one assembly of a human-sized character (1.80 m) and are a starting point, not a standard. The method is in [SKILL.md](SKILL.md).

## Seating rigid pieces

**Helpers worth writing once:** world coordinates of the vertices of the evaluated mesh (numpy); bounding box; the body points inside a box; and a `drop`: a KD-tree of the piece (or of the part of it that rests), moved against the direction until nothing is nearer than `clear`, then back in steps of 2 mm until
the first contact. When it is not free within 30 cm, return nothing instead of a bad place.

**Shoulder pad (dome, harness, strap under the arm)**
- Orientation: the outer face outward, the plates running down the slope of the arm. Compose the rotation on the world axes (`Ry @ Rx @ Rz`), with no doubt about the Euler order.
- Contact: only the dome (the upper 45 % of the piece) against the top of the shoulder, going down with `clear` 4 mm. **A strap that goes round the arm never becomes free when the piece is lifted**, so a test with the whole piece fails for ever.
- The harness rests on the collarbone. When the two pads are meant to differ, give both the same factor of scale.
- `python Pipeline/assembly/fit_rigid_clearance.py --body body.npz[,tunic.npz] --piece piece.npz --out fit.json --params '{"clearance": 0.0035, "gravity": [0,0,-1], "max_rot_deg": 12}'` finds the seat with a small turn.
- The strap itself is cleared afterwards by turning it about its rivets, as a real one: `Pipeline/assembly/pivot_strap_clearance.py`. The plates do not move.

**Bracer or greave (a tube)**
- Axis of the limb: PCA of the centres of slices of 1 cm from the **middle** of the bone, without the joints.
- Axis of the piece: PCA of its vertices, the narrow end at the wrist. Rotation: from one axis to the other.
- Length: 55 to 65 % of the forearm, limited by the inner opening.
- Centre: search 25 mm to each side in steps of 2.5 mm, across the axis, for the place where the 2nd percentile of the distance between the limb and the wall is largest (one went from 1.6 to 6.7 mm). The centre of the inner wall is a bad guess: it falls onto the wall.
- The seam or the opening is turned toward the body.

**Belt**
- It hugs the layer directly under it (the sash), not the tunic.
- 36 sectors round the centre: the inner radius of the belt is at least the outer radius of the layer plus 2 mm in every sector; the mean gap is made as small as possible. Search the centre (3 cm, steps of 5 mm) and **one** scale. When only a scale that differs in x and y fits, the source has the wrong proportion: correct the
  source, because a belt that is narrower in one direction gets elliptic holes and a thin buckle.

**Hanging items (pouch, case, holder)**
- Turned outward at the angle of the hip, the top about 4 cm above the middle of the belt, then pushed toward the centre until they touch (2 mm).

**From the pictures.** `Pipeline/assembly/place_by_reference_views.py masks | orient | place | proportion | score` with a JSON of calibrated orthographic views: a mask of the piece by its material, 24 orientations, the place from the boxes, a score of silhouette and shading. Front and back together do not see the depth: fix it on the
body (`--fix-y`; card [fit-depth-measured-on-bone](../../../Docs/Lessons/fit-depth-measured-on-bone.md)). The right orientation can have a lower score than a wrong one: look.

**A placed file must be read with its scene.** An object linked without its scene reads as an identity matrix. Card [fit-placed-blend-outside-scene-reads-identity](../../../Docs/Lessons/fit-placed-blend-outside-scene-reads-identity.md).

## Clearance and crossings

- Measure on the **evaluated** mesh in world space. Signed distance along the normal of the body (BVH, about 14,000 samples a piece) is an indicator, not a proof of collision; the exact triangle crossing is the proof: `Pipeline/archive/blender/qa/assembly_overlap_audit.py`, and `Pipeline/qa/intersection_exact.py` for doubtful pairs.
- Name what the number covers. Penetration inside a covered region is not a fault of the fit. Card [fit-clearance-penetration-scope](../../../Docs/Lessons/fit-clearance-penetration-scope.md).
- A new candidate is guarded against the contacts of the present version, not of an older, worse one.
- Fixed regions in a proof have closed borders and do not overlap: an open mask of the hands once counted 1,448 moved vertices of the feet as hands. Give the counts per region and the total apart.

## What bending the clothes taught

Fields, smoothed clearances and shape keys were tried over five versions to bring generated clothes onto a body. They are **not** a method here any more. What they taught still holds:

- **Measure before you move anything.** Once "the bone goes through the cloth" was only the edge lying too low; pushing the cloth made a hump of 6 cm.
- Pushing point by point collapses or inflates the thickness of the cloth. A short transition makes a shelf.
- Slimming the waist opened the armhole that an earlier pass had closed.
- Pushing a garment outward from the axis of the body throws the collar and armholes over the arms.
- The good result came each time from the source (a garment generated on the right body in the right pose) and from the cut of the covered body. Card [fit-never-deform-cut-hidden](../../../Docs/Lessons/fit-never-deform-cut-hidden.md).

## Review protocol

- **Cameras:** orthographic, one scale for all versions, 1000 x 1200 px. For a figure of 1.8 m: `ortho_scale` 2.38, target in the middle of the body, distance 7 m; front (0, -7), back (0, 7), side (7, 0), three quarters (2.1, -7) and 0.85 m higher. Close views with `ortho_scale` 0.5 to 0.95.
- **A piece alone:** store camera, resolution and `hide_render`, draw only the piece and the body, put everything back.
- **Ruler:** the width of the head in pixels in the front view; every other width becomes a ratio of it.
- **Form of a critique:**

  ```
  P1 - <defect>. [<view> px x0-x1 / py y0-y1] <what is seen>. Correction: <piece, move in m, turn in degrees, scale>.
  ```

## Versions

- Each pass opens the last saved version and writes a new one. Never edit a version in place; keep the present one and the one before it.
- A small script opens the file again and compares, per mesh: vertices, topology, material indices and names, `matrix_world`. Only the pieces that were meant to move did.
- Scripts with `*=` on scale or position give another result on the second run. Write absolute values, or start from a frozen copy.
- Record the starting file and the method; what must last does not stay in `_tmp/`.

## Pitfalls

- `mesh.vertices` ignores shape keys; use `obj.evaluated_get(depsgraph).to_mesh()`.
- **Saving from the window** takes the unsaved changes of the old version along. Look at `is_dirty`.
- **Operators in the background** read the active object of the view layer.
- **A removed object** can leave `None` in `view_layer.objects`: update the view layer and guard the loop.
- **Objects in a hidden collection** may not be evaluated: before you believe a wrong size, check depsgraph, transform, evaluated mesh and units.
- **The Blender MCP** undoes `'\\'`; write paths with `/`. For work without a window use `-b --factory-startup` on a copy.
- **Backups with broken names:** `save_version = 0`, `file_preview_type = 'NONE'`.
