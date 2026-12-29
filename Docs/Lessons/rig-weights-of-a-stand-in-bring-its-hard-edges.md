<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "rig-weights-of-a-stand-in-bring-its-hard-edges",
 "title": "Weights copied from the nearest point of a stand-in bring its hard plate edges and its bones into the new part: one row of weights a scale, an even passage between, and the inside of the mouth on the bone of its floor",
 "stages": [
  "rig"
 ],
 "archetypes": [
  "quadruped"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {"check": "manual-measurement", "cost": "cheap", "scope": "in the clips with the neck lowest and highest: the growth of every edge against rest, sorted by kind (inside one scale, between scales, skin), with the bones of both ends of the worst ones printed; inside one scale no more than 2 to 3 mm"},
  {"check": "manual-measurement", "cost": "cheap", "scope": "in all clips: how far tongue, gum and palate come out through the skin of jaw and throat; over nothing but the lip it is zero"}
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-29"
}
LESSON_JSON_END -->
# Weights copied from the nearest point of a stand-in bring its hard plate edges and its bones into the new part: one row of weights a scale, an even passage between, and the inside of the mouth on the bone of its floor

**Symptom.** A quadruped got a new head after its body was rigged. With the neck low the scales of the nape grew by 10 to 16 cm, and in a charge the tongue came out under the jaw by 3 cm. At rest and in the walk both looked right.

**Cause.** The new head had taken the weights of the nearest point of the old stand-in. The stand-in had stiff plates, each on its own bone, with hard borders. The borders ran through the middle of the new scales: neighbours 3 to 23 mm apart hung one on the skull and one on the plate of the nape. In the same way the skin under the tongue hung to a half on a bone at the withers, while the tongue hung on the skull.

**Fix.**
1. Find the scales on the new mesh, and give every scale one row of weights, the mean of a smooth solution at its middle. The skin between is solved as the smoothest passage between the fixed points (a Laplace equation over the edges). A scale at the root of a horn goes with the skull, but only within some millimetres; a pin of 3 cm brought the stretch back.
2. The floor of the mouth and the cheeks beside the gum go with the skull as the gum does, all of them; when only the lower part was set, the gum came out through the cheek above it. The throat behind changes evenly. The far back of gum and tongue goes with the skin round it.

**Check.** The two measures in the head of this card, then clay before and after from the side and from three quarter below. The measure of the tongue alone missed the gum that came out behind the jaw; the picture showed it.

**Limit.** The even passage ends at the seam with the body. Where the body hangs on a far bone right behind the seam, the passage is short and single edges of the throat grow more than before.

**Trap.** Part ids that are stored as numbers and compared with names as text give an empty set without a word; print how many points every part has.
