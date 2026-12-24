<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "bake-evaluated-triangulation-saved",
 "title": "Equal polygons do not prove an equal evaluated triangulation",
 "stages": [
  "bake",
  "low_uv",
  "qa"
 ],
 "archetypes": [
  "humanoid"
 ],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "medium",
   "scope": "identify the object, modifiers/keys, space and the oriented evaluated triangulation of the saved file; compare them before the bake or a lookup"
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
# Equal polygons do not prove an equal evaluated triangulation

**Symptom.** Two versions of a body high had equal corner lists and triangle counts, but different ngon splits where points had moved. Maps indexed by triangle then pointed at the wrong faces.

**Cause.** Blender triangulates ngons as a function of position; a map indexed by triangle cannot follow from the polygon count or list alone.

**Fix.** Tie masks, index maps, barycentric lookups and fidelity measures to the exact evaluated triangulation of the saved file. Freeze the triangulation only when the recipe says so.

**Check.** Identify the object, modifiers/keys, space and the oriented evaluated triangulation of the saved file, and compare these dependencies before the bake or lookup.

**Limit.** Seen on a mesh of 1,307,100 polygons with up to 18 sides (1,341,366 triangles in both files). Regions that did not move keep their proof; a map of the old version is not reused in a region that changed.
