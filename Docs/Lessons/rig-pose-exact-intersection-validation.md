<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "rig-pose-exact-intersection-validation",
 "title": "Pose: validate with exact triangle crossings on the deformed mesh, not with the clearance of proxies or samples",
 "stages": [
  "rig"
 ],
 "archetypes": [
  "humanoid"
 ],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "BVHTree.overlap on the evaluated mesh: hands against items, fingers among themselves including the metacarpals, body against bracers, items against clothing; a count per bone where possible"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 0,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-10"
}
LESSON_JSON_END -->
# Pose: validate with exact triangle crossings on the deformed mesh, not with the clearance of proxies or samples

**Symptom.** A pose solver reported contacts of 0-2 mm and no penetration. On the saved mesh there were 210 pairs of crossing triangles between hand and book, 86 between thumb and index, 36 between ring and little finger and 318 and 123 between body and bracers.

**Cause.** The solver measured distances to proxies: the cylinder of the handle, the box of the book without its metal corners, the plane of its cover. It used every second vertex and left the metacarpals out of the pairs.

**Fix.**
- During the fit: the real surface of the item (signed distance along the normal) and the clearance between all vertices of neighbouring fingers, metacarpals included.
- At the end: the exact test in Blender on the evaluated mesh (`Pipeline/rig/mesh_crossings.py`).
- At a bent wrist, each vertex of the wrist stays at most as close to the wall of the bracer as at rest.

**Check.** The exact count on the saved file, not on the solver's own model.
