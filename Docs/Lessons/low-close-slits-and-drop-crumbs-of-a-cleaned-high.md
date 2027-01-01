<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "low-close-slits-and-drop-crumbs-of-a-cleaned-high",
 "title": "A cleaned high still has open slits and loose crumbs: close the slits and drop the crumbs before its low is built",
 "stages": [
  "high",
  "low",
  "uv"
 ],
 "archetypes": [
  "equipment",
  "prop"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "open edges of the cleaned high, without the border that is open on purpose: must be zero before the low"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "loose components of high and low with their share of the area: none under 0.2 per cent"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-31"
}
LESSON_JSON_END -->
# A cleaned high still has open slits and loose crumbs: close the slits and drop the crumbs before its low is built

**Symptom.** The low of an ornate head, built through a voxel grid, came out with an inner wall and torn places although the high looked whole. After that was cured, the unwrapping stopped at tiny closed bodies of a few faces.

**Cause.** Two leftovers of the cleaning of a generated mesh, both too small to be seen in a picture of the high. Slits with open borders: the grid takes the inside for outside through them and leaks. Crumbs: closed components of a few faces that float beside the surface and get an island each.

**Fix.** Between the cleaning and the low, in this order: close the open slits (not the border that is open on purpose, where the piece sits on another one), then remove every loose component under 0.2 per cent of the whole area. The cleaned and closed high is the one that is baked from, so that low and bake see the same surface.

**Check.** Count the open edges and the loose components of the high before the low, and the components of the low before the UV.

**Where it stops.** A rivet, a tooth or a chain link is also a small loose component. Where a piece has such parts, look at what falls under the limit before it is removed.
