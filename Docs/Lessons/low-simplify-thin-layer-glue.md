<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "low-simplify-thin-layer-glue",
 "title": "meshoptimizer 0.21 glues the two sheets of a thin layer onto one edge; lock the glued edge's region and rerun",
 "stages": [
  "low_uv",
  "tooling"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "non-manifold edges and components of the simplified mesh against the source (geometry.simplify report)"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-24"
}
LESSON_JSON_END -->
# meshoptimizer 0.21 glues the two sheets of a thin layer onto one edge; lock the glued edge's region and rerun

**Symptom.** After simplification 2 to 9 edges had four triangles, on a body, a garment and a bracer; the simplifier's check for new defects failed.

**Cause.** meshoptimizer 0.21 does not test the link condition of a collapse: between the front and back of a thin layer it glued both sheets onto one edge (four triangles with four distinct opposite vertices).

**Fix.** Detect each created edge with more than two distinct opposite vertices (a duplicated source triangle carried along is the source's defect, not this one), lock the source positions in that edge's bounds (doubling the bounds until an unlocked one is inside) and run again. Start from the edge itself: locking the bounds of its large triangles spent the triangle budget and pushed the error elsewhere (0.13 m to 0.84 m on a test slab). Result: 0 non-manifold edges at every ratio, maximum distance unchanged (1-2 mm). `geometry.simplify` of UzToolbox does this.

**Check.** Non-manifold edges and components of the result against the source.

**Limit.** A blob of 14 triangles (about 2 mm) pinched off a thin neck is still lost at 25 % and 10 %.
