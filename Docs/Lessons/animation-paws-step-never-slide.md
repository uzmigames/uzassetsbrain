<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "animation-paws-step-never-slide",
 "title": "A paw on the ground stays until its own step, and the step is made in the joints",
 "stages": [
  "rig"
 ],
 "archetypes": [
  "quadruped"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "measure()/judge(): worst_drag_cm <= 2.5 % of the height, on every paw near the ground whether declared planted or not"
  },
  {
   "check": "visual",
   "cost": "medium",
   "scope": "watch only the paws from the first to the last frame of every clip"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-21"
}
LESSON_JSON_END -->
# A paw on the ground stays until its own step, and the step is made in the joints

**Symptom.** After a knockdown the paws slid into place instead of stepping there. Measured: they were dragged 31 to 117 cm along the ground.

**Cause.** The fallen and the standing pose were blended, so the paws travelled on the ground. The slip check looked only at paws the clip declared as planted, and these were not declared.

**Fix.** Every paw waits where it lies until its own step: lifted, carried, set down (`stand_up`). The step is interpolated in the joints, from the fallen bend to the standing one. Carrying the paw on a straight line runs through the hip, the leg folds to nothing and the knee flips (up to 0.695 m in one frame). The paw is over its place at 80 % of the step and then comes down; where the folding leg would pass through the ground the body rises, in one push that starts ahead of the leg.

**Check.** `worst_drag_cm` measures what the paw does, not what the clip declares.

**Limit.** The allowance of 2.5 % of the height covers the roll of a paw over its toes; one attack of the measured quadruped uses 3.2 cm of its 6.2.
