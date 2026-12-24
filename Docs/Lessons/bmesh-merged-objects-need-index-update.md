<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "bmesh-merged-objects-need-index-update",
 "title": "Several meshes in one bmesh: update the vertex indices before counting parts",
 "stages": [
  "tooling",
  "qa"
 ],
 "archetypes": [
  "humanoid"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "a pair of copies must count twice the parts of one copy"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-11-02"
}
LESSON_JSON_END -->
# Several meshes in one bmesh: update the vertex indices before counting parts

**Symptom.** A mirrored pair of gloves was counted as one connected part, while the slices found ten fingers.

**Cause.** The counter built one bmesh from several objects with `from_mesh`. The second object reused the vertex indices of the first, so the walk over connected vertices, keyed on `v.index`, merged them.

**Fix.** After merging meshes into one bmesh, and after `bisect_plane`, call `bm.verts.index_update()` before any walk keyed on `v.index` (`Pipeline/qa/construction_counts_blender.py`).

**Check.** A count that contradicts itself (ten fingers in one part) is a defect of the tool, not a finding: repair the counter, add a test in which two copies count twice the parts of one, and count again before anything is reported.
