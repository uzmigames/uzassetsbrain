<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "low-distance-only-over-points-a-face-uses",
 "title": "Measure the low against the high only over points that a face uses, and by part before the low is changed",
 "stages": [
  "low_uv",
  "bake"
 ],
 "archetypes": [
  "quadruped",
  "cloth-tunic"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "p95 of the distance low to high over all points beside the same p95 over the points that a baked face uses; a difference means loose points, not a far low"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "distance low to high by part (p95, largest, share of area over 5 mm) before any change to the low"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-27"
}
LESSON_JSON_END -->
# Measure the low against the high only over points that a face uses, and by part before the low is changed

**Symptom.** A set of horse cloths and tack failed the hit check of its bake (98.72 % against a floor of 99.5 %). The summary line of its low said: distance low to high p95 64.7 mm, largest 358.6 mm, where the sister sets had 1.3 to 4.0 mm. It was read as "the low lies far from the high" and as the cause of the failed bake.

**Cause.** The number was a fault of the measure. The feathers of a plume are cards: they are left out of the high and of the baked low, but their 1,485 points stayed in the point list, and the measure took every point of the list. Those points have no high to be near. Over the 22,626 points that a baked face uses the p95 was 1.72 mm and the largest 7.4 mm. The failed bake had another cause, which a distance to the nearest point cannot see (`bake-low-under-half-the-thickness-meets-the-underside`).

**Fix.** The measure takes only the points that a triangle uses (`Pipeline/creature/finalize.py`, `against`). Before the low was touched the distance was taken by part: no part lay far, so nothing in the low was moved for this number.

**Check.** When one figure of a summary is ten times that of its sisters, split it by part and by kind of point before believing it. A p95 near the size of a whole piece (here the length of a feather) is a group of points without a partner, not a surface that drifted.

**Limit.** The distance to the nearest point of the high does not say on which side of a thin sheet the low lies; a low inside or under a cloth passes this measure and fails the bake.
