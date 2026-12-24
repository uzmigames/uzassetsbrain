<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "geometry-intersections-explicit-coverage",
 "title": "Manifold and preserved points do not rule out intersections",
 "stages": [
  "geometry",
  "low_uv",
  "qa"
 ],
 "archetypes": [
  "cloth-tunic",
  "hand-accessory",
  "plate-armour"
 ],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "medium",
   "scope": "explicit test on the saved file: non-adjacent, adjacent and coplanar crossings and multi-fan vertices, with its coverage declared"
  },
  {
   "check": "visual",
   "cost": "medium",
   "scope": "clay and two-way distance in the same views after the local repair"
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
# Manifold and preserved points do not rule out intersections

**Symptom.** A closed, manifold low without zero-area faces had 20 crossing pairs of faces; another kept all its protected points and had 27.

**Cause.** Checks of topology and of equal vertices do not look at the faces after they are connected again; most crossing detectors leave out neighbouring pairs, coplanar pairs and vertices with several fans.

**Fix.** Test all changed geometry against the complete mesh, and compare clay and distances. Keep legitimate connections of folds and cloth; do not retriangulate over them. `Pipeline/qa/intersection_exact.py` has the exact test.

**Check.** Run it on the saved file, not on the mesh in memory: the crossings were there in the saved float32 coordinates. Trace where they first appear; here it was the reduction to 3,500 triangles, not the last repair.

**Limit.** A clean count does not prove that the shape is right.
