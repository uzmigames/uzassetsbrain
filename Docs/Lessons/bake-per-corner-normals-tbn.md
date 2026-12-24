<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "bake-per-corner-normals-tbn",
 "title": "Per-corner normals and tangents must be finite and non-degenerate",
 "stages": [
  "low_uv",
  "bake",
  "export"
 ],
 "archetypes": [
  "cloth-tunic"
 ],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "medium",
   "scope": "every corner normal/tangent/bitangent is finite and non-zero; the TBN rank and handedness; no coincident faces with opposite winding"
  },
  {
   "check": "manual-measurement",
   "cost": "medium",
   "scope": "compare UV per corner with (u,v) pairs, cyclic rotation and the same winding; do not use np.sort(axis=0)"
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
# Per-corner normals and tangents must be finite and non-degenerate

**Symptom.** A re-exported normal map had 2,641 texels of RGB(0,0,0) in 16 bit that the first delivery did not have.

**Cause.** The low had two coincident, opposite faces on the same three vertices, with zero corner normals and bitangents. An earlier GLB export had silently dropped one of them, so the delivery had looked right.

**Fix.** Repair the geometry or the normal basis on a derived copy; do not patch texels or blame a paint layer. Changing six corner normals, with all 16,000 faces, positions and UV per corner kept, gave 0 black texels.

**Check.** Before the bake: every corner normal, tangent and bitangent finite and non-zero, the TBN rank and handedness, and coincident faces with opposite winding. Compare UV per corner as (u,v) pairs with cyclic rotation and the same winding; `np.sort(axis=0)` mixes the pairs.

**Limit.** The repaired map differed from the first delivery by up to 1,472 of 65,535 (1.5 % of the texels above 2 levels): the repair supports the diagnosis, it does not reproduce the old file.
