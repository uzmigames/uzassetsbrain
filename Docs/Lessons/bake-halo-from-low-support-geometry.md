<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "bake-halo-from-low-support-geometry",
 "title": "A persistent halo in the bake may come from the low's support geometry",
 "stages": [
  "geometry",
  "bake"
 ],
 "archetypes": [
  "hand-accessory"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "visual",
   "cost": "medium",
   "scope": "Compare the low's rim/stone step with the high and the reference; compare the bake after the geometry/cage fix in the same views."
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
# A persistent halo in the bake may come from the low's support geometry

**Symptom.** A line or halo in the bake that does not go away when the cage changes.

**Cause.** The low no longer supports a step of the high. On a book cover with a set stone, the voxel smoothing of the low had rounded off the step between rim and stone.

**Fix.** First check whether the low still has the high's step. A local geometry patch and a localized cage adjustment cured it. Supersampling treats aliasing; it does not recover that step.

**Check.** Compare the low's step with the high and the reference; compare the bake after the fix in the same views.
