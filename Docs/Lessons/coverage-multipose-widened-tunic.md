<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "coverage-multipose-widened-tunic",
 "title": "Before deforming the clothing, check the stack's fit; test the coverage cut in several poses; place a shoulder pad by the silhouette of the reference",
 "stages": [
  "coverage",
  "fit",
  "rig"
 ],
 "archetypes": [
  "humanoid",
  "cloth-tunic"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "visual",
   "cost": "medium",
   "scope": "body in pure green and clothing in grey, with red markers on visible cut edges, at rest and in each test pose: front, back, sides, three-quarters, top, and closes of the chest and armpits"
  },
  {
   "check": "render-board-ref-vs-render",
   "cost": "medium",
   "scope": "textured ref_match render from the reference camera of each pose and in the four rest views next to the reference"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "body piercing the cloth and still visible after the shoulder pads, straps, belt and sash; new cut edges visible per pose"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-10"
}
LESSON_JSON_END -->
# Before deforming the clothing, check the stack's fit; test the coverage cut in several poses; place a shoulder pad by the silhouette of the reference

**Symptom.** In the first posed render of an equipped skeleton the chest and shoulder bones were cut in the wrong places, the tunic's chest looked smaller than in the reference and the shoulder pads sat badly.

**Cause (measured).**
- **Lost fit.** The rig scene used the tunic, belt, straps and sash at the position of their exported files; the rigid fit of the assembly (+1.78 cm in x, +2.22 cm in z, −1.9°) had not reached it. The tunic sat 2.2 cm low and 1.5 cm crooked, and the body, cut for the fitted position, showed its cuts in the wrong place.
- **Shoulder pads.** They were 2-5 cm high and outward; one was 7-14 % small.
- **Items in the pose.** They were placed by the world matrix of the original pose. When the pose changed, a wand ended up 109 mm outside the hand.
- **Torso.** Leaning 9.4° backward, with the neck 19 cm behind the feet.

**Wrong path.** A smooth field widened, deepened, raised and shifted the upper part of the tunic to compensate. The lateral shift, which grew with height, sheared the tunic; widening the shoulder 20 % put it outside the shoulder pads. That was deforming an approved piece to hide a lost fit.

**Fix.**
1. **Stack.** Apply the rigid fit of the assembly to the whole stack. The centre line stays within ±5 mm of the body at every height and the tunic is untouched.
2. **Shoulder pads.** Make the mask of the pad's material in the reference (front, back, side) and optimize position, rotation and uniform scale of each pad by the overlap (IoU) of the projected silhouette from the reference cameras: 0.83 → 0.86 on one side, 0.69 → 0.83 with scale 1.075 on the other. A pad that a view does not show takes its depth and tilt from its twin.
3. **Equipped body.** Start from the complete body. Cut only what lies beyond the first wall of the stack, flush with its inner wall (1.5 mm), and remove what no camera sees in any of the test poses (six here). One pose revealed 647 faces that a cut judged at rest alone would have deleted. Cutting 6 mm inward left rib tips in view in the lapel gap.
4. **Items.** Place each item by its grip relative to the hand bone (`Pipeline/archive/blender/rig/pose_to_controls.py`, `matrix_local_in_bone`).
5. **Torso.** Zero the flexion of spine_01-03 (−10.5°) and keep the world orientation of head and clavicles. The lean became −1.7° and hands and items read the same in the reference view.

**Check.** Rest views and the posed views beside the reference, three-quarter, side and back; exact intersection of hands against items and items against clothing 0.

**Limit.** Six poses are a sample. Every new extreme pose can open a cut again: look at it before the piece is called done.
