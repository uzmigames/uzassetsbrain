<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "low-bilateral-distance-regressions",
 "title": "Distance in both directions and the tail of the distribution protect the shape",
 "stages": [
  "geometry",
  "low_uv",
  "qa"
 ],
 "archetypes": [
  "cloth-tunic",
  "plate-armour",
  "hand-accessory"
 ],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "medium",
   "scope": "high→low and low→high in the same region, including face interiors, thickness, voids and profile, p99 and maximum, and the points that got worse"
  },
  {
   "check": "visual",
   "cost": "medium",
   "scope": "support, opening and construction against the reference and the version before, neighbouring regions included"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-09"
}
LESSON_JSON_END -->
# Distance in both directions and the tail of the distribution protect the shape

**Symptom.** A reduced region improved its median and p95 and got worse next to itself. Another reached its triangle budget by deleting a support, while the low→high distance improved.

**Cause.** One direction of the distance, sampled at vertices only, does not see what has disappeared, what lies inside a face, a lost void or a lost thickness.

**Fix.** Measure both directions on the same region with the same samples, and always read p99, maximum and the count of points that got worse. In the first case p95 fell from 1.42 to 1.13 mm while p99 rose from 1.26 to 2.06 mm, the maximum from 1.57 to 2.96 mm and 1,838 samples got worse by more than 0.1 mm. In the second a single collapse raised one point from 0.15 to 5.26 mm.

**Check.** Test the controls that really ran, not the ones that were asked for: a tag "protect this" without a constraint behind it protects nothing. Then the shape beside the reference.

**Limit.** No universal tolerance follows from these numbers.
