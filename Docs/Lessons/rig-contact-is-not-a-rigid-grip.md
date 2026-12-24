<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "rig-contact-is-not-a-rigid-grip",
 "title": "Isolated contact does not prove a grip; uniform weights do not prove a rigid piece",
 "stages": [
  "rig",
  "qa"
 ],
 "archetypes": [
  "humanoid",
  "hand-accessory"
 ],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "the hand against the same crop of the reference, then from around and below: palm, phalanges, opposed thumb and direction of the handle"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "the evaluated mesh of a rigid piece against its rest shape after removing the best rotation and translation"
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
# Isolated contact does not prove a grip; uniform weights do not prove a rigid piece

**Symptom.** A posed skeleton held its wand between open fingertips and its book like a bridge, while the test for crossings gave zero for both hands. A shoulder pad lost its shape under the rig.

**Cause.**
- The search for the grip kept the first orientation of the hand and minimized the smallest distance per phalanx. Near tips and an open palm satisfy that.
- Constant weights on several bones blend their matrices with linear skinning, and that deforms a plate.
- A test for crossings does not say whether a hand supports something, nor whether a plate keeps its shape.

**Fix.**
1. Solve the hand by itself, with a fist as its model ([rig-pose-coupled-converging-fingers](rig-pose-coupled-converging-fingers.md)), then carry it to the pose with the controls of the arm.
2. If the optimization keeps giving claws, change what it optimizes; do not repeat the round.
3. Contact at one vertex is no support, and no crossing is no grip.
4. Rigid equipment hangs on one bone or one control. Constant weights on several bones are not rigid.
5. A search without a valid solution fails before it saves anything; it does not keep the last sample.
6. Diagnose on the saved scene: its real weights, controls and sources may differ from the recipe.

**Check.** The two checks above. The deformation of a plate shows only after the best rigid transform is taken away.
