<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "render-common-conditions",
 "title": "Compare materials under the same light and configuration",
 "stages": [
  "render",
  "painting"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "visual",
   "cost": "medium",
   "scope": "BaseColor and PBR of the pieces under the same version of the common standard, with camera and display recorded"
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
# Compare materials under the same light and configuration

**Symptom.** One piece of a set looked darker than the others, and nobody could say whether it was the paint or the light.

**Cause.** Each piece had its own preset, so the answer of the material could not be separated from the light.

**Fix.** Every piece under the **same** `Pipeline/render/Render-Comparison-Standard.json`, from the review of the shape to the delivery. Look at the unlit Base Color and at the PBR render.

**Check.** BaseColor and PBR of all pieces under the same version of the standard.

**Limit.** Equal conditions do not make leather, paper, cloth and iron equally bright. A change of the standard needs a version of its own and new control pictures.
