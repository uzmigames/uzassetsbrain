<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "geometry-wing-is-one-sheet-per-gap",
 "title": "A wing that folds: one open sheet per gap, cut by a mask, with bones for its pleats and light through it",
 "stages": [
  "low_uv",
  "bake",
  "rig",
  "engine"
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
   "scope": "the range-of-motion pose with folded wings, looked at before any other pose; the wing seen from below in flight in the engine"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "bake miss on the sheets under 0.5 %, none further than 4 cm from the border"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-22"
}
LESSON_JSON_END -->
# A wing that folds: one open sheet per gap, cut by a mask, with bones for its pleats and light through it

**Symptom.** A generated wing is a closed, uneven skin between struts. Simplified as it is, it crumples when it folds, its holes cost triangles, and in the engine it is a black silhouette from below.

**Cause.** The skin has no direction to fold along, its thickness is noise, and a closed shell lets no light through.

**Fix, stage by stage.**
1. **High:** no holes and no ragged edge; the reference shows them closed too.
2. **Low:** each gap between two struts becomes one open sheet through the middle of the high's skin, an even grid with rows along the struts, welded to the struts and the flank. Holes and torn edge are an Opacity map.
3. **Bake:** the rim of an open sheet passes the sculpted edge, where the ray finds no high. The derived high is carried on there, only within 4 cm of the border and only where the bake's own ray misses. A test with another ray hides real misses.
4. **Rig:** the middle line of every gap has its own bones, placed from the two struts beside it. The folding wing then gathers its skin; without them linear blending shrinks it. Weights are evened only where a pose turns a triangle over or doubles an edge.
5. **Engine:** masked, two-sided, with the two-sided foliage shading model and a blood-red tint of the colour. The closed body shades itself, so only the single sheet lights up against the sun.

**Check.** The folded wing first: it is the pose that shows every mistake of the low and the weights. Then the flight seen from below, the view a player has of a flyer.
