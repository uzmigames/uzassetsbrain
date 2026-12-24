<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "painting-one-tone-per-sculpted-scale",
 "title": "Sculpted scales or plates look like one grey sheet until each one has its own tone; divide them on the high from seeds",
 "stages": [
  "painting"
 ],
 "archetypes": [
  "winged_biped"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "the mask of the darker scales on the high: whole scales are lit, with their border on the lips and valleys of the sculpture"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "the number of pieces and the vertices per piece; a few pieces that hold a whole limb mean that the division has failed"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-23"
}
LESSON_JSON_END -->
# Sculpted scales or plates look like one grey sheet until each one has its own tone; divide them on the high from seeds

**Symptom.** Layered scales had cracks, facets and worn lips, and still read as one flat grey with a thin net over it. In the concept every scale has its own value: some nearly black, some warm brown, a few paler, and it is dark between the layers.

**Cause.** All masks were noise or came from the curvature. None of them knew where one scale ends and the next one begins.

**What did not work.** Taking the lips and valleys away and calling every connected rest a scale: the leaves hang together at their roots, so 23 pieces came out and the largest held 28 % of the surface.

**Fix.** Divide from the middle outwards (about 3 s of script):
1. Mark lips and valleys by the bend of the surface ([painting-relief-by-real-size](painting-relief-by-real-size.md)).
2. Seeds: the points farthest from every mark, never closer to each other than about the size of a small scale.
3. Shortest way along the edges of the mesh from the seeds, where a step over a mark counts 30 times its length. Every vertex belongs to the seed that reaches it first, so the borders fall on the marks.
4. Three random numbers per piece, blended over about 1 cm at the border: they give the masks for darker, warmer and paler scales. The distance to the nearest valley gives the dark between the layers.

Result: 499 pieces, half of them with more than 523 vertices.

**Check.** The mask on the high from the back and the sides, before it is painted with.

**Limit.** On a large smooth plate without a lip the border between two seeds is an invented line. It is soft, and facets and cracks lie over it; on a clean material it would be seen.
