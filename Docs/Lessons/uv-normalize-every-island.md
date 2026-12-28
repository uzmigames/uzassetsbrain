<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "uv-normalize-every-island",
 "title": "A UV with no overlap still requires density and a checker",
 "stages": [
  "low_uv"
 ],
 "archetypes": [
  "cloth-tunic"
 ],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "visual",
   "cost": "medium",
   "scope": "density before and after the pack, isolated triangles included; checker, direction of the grain and fragmentation on the saved mesh"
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
# A UV with no overlap still requires density and a checker

**Symptom.** An automatic UV without overlaps was taken as good enough, and the checker was of a different size on every island.

**Cause.** Unwrap and pack had not normalized all islands; isolated triangles kept their own scale.

**Fix.** Normalize every island explicitly (`Pipeline/archive/blender/uv/normalize_uv_islands.py`), measure before and after the pack, and look at checker, direction of the grain and fragmentation. This also holds for a mid or high that is painted; a high used only as the source of a bake needs no UV.

**Check.** Density per island, isolated triangles included, and the checker on the saved mesh.
