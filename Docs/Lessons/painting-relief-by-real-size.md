<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "painting-relief-by-real-size",
 "title": "Lips and furrows of a high are measured in metres, not in smoothing steps: its triangles are of very different sizes",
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
   "scope": "the mask of the worn lips on the high: thin lines on the free edges, and flat plates stay empty"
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
# Lips and furrows of a high are measured in metres, not in smoothing steps: its triangles are of very different sizes

**Symptom.** A relief mask made from smoothing (how far a vertex moves in so many steps) lit whole flat plates of a crust and missed the thin lips.

**Cause.** The triangles of a generated high are large on flat plates and small at the lips. A smoothing step reaches as far as the neighbouring vertex, so the same number of steps means a large distance on a plate and a small one at a lip.

**Fix.**
- **Bend:** the step from a vertex to the mean of its neighbours, divided by the square of their distance. The result is a curvature in 1 per metre and means the same at every size of triangle: 100 is a bend of 1 cm radius, positive on a lip, negative in a furrow.
- **Broader relief:** the distance of the vertex from the mean of the surface within about 4 and 11 cm, on points spread evenly over it, and only on those that face the same way. Without that last condition the other side of a wing counts as its neighbour.

**Check.** The mask on the high before it is used in a layer.
