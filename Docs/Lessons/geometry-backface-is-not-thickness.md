<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "geometry-backface-is-not-thickness",
 "title": "Two Sided does not create thickness or construction",
 "stages": [
  "geometry",
  "painting"
 ],
 "archetypes": [
  "cloth-tunic",
  "plate-armour"
 ],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "visual",
   "cost": "medium",
   "scope": "openings, thickness and the materials on both sides of the saved low"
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
# Two Sided does not create thickness or construction

**Symptom.** Back faces visible in the display were mistaken for real layers of a garment.

**Cause.** Two Sided changes the display; it does not make lining, thickness or geometry.

**Fix.** Give the garment the layers it needs in the mesh, and look at the inside in views of its own, with both materials.

**Check.** Openings, thickness and the materials on both sides of the saved low, with backface culling on.

**Limit.** The back that a generator invents from several views is a proposal: compare the views and the geometry before it replaces an approved source.
