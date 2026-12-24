<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "generation-meshy-plain-cloth-detail-in-paint",
 "title": "Feed the generator plain cloth: lace, openwork and frayed hems come back as bumps, holes and drips",
 "stages": [
  "generation"
 ],
 "archetypes": [
  "humanoid"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "the part views before generation: plain surfaces, closed hem, one layer outside everything it should not wrap"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "boards of the generated high against its views: holes, slits, drips and bumps on full views"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-26"
}
LESSON_JSON_END -->
# Feed the generator plain cloth: lace, openwork and frayed hems come back as bumps, holes and drips

**Symptom.** Three generations of one cape:
1. views that showed it worn: a bulky collar that wrapped the sleeves and covered the tunic's sides. A rigid fit could only hide it;
2. a clean outer layer with a lace pattern and a frayed hem: dark specks, slits in the folds, black blocks along the hem and bumps over the whole surface;
3. the same silhouette and folds in plain wool with a clean rolled hem: no holes, bumps or hem drips; two or three thin lines between the upper pleats remained, cosmetic.

**Cause.** The generator turns surface pattern and open edges into geometry. A garment that wraps other layers in its views comes back wrapping them.

**Fix.** Views for the generation show the piece as one clean layer, outside everything it must not wrap, with plain surfaces and closed edges. Pattern, fray, stitching and wear are painted later. A garment whose source overlaps other parts is generated again from corrected views; it is not hidden by placement or deformed. Small separate items that the views merge (brooches) become a piece of their own.

**Check.** Read the views before the generation; read the boards of the high on full views after it.
