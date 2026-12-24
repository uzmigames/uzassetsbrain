<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "geometry-regional-skull-swap",
 "title": "A regional swap of a high requires a coherent junction and cavity",
 "stages": [
  "generation",
  "geometry"
 ],
 "archetypes": [
  "humanoid"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "visual",
   "cost": "medium",
   "scope": "the junction, the cavity and the see-through of the cut in every reference view, with no old caps crossing the new piece"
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
# A regional swap of a high requires a coherent junction and cavity

**Symptom.** A fused high had one bad part: a doll-like skull on a good body.

**Cause.** The generation of the whole body gave the head too few pixels. Earlier repairs with cutters and caps had made boxes, holes and crossings.

**Fix.** Generate only that part again from an isolated crop of the reference, fit it by a similarity ICP on the region that both share (above the teeth), and swap it with a boolean: rounded, noisy cutters, Manifold solver. Deleting with boxes left box-shaped edges and holes into the hollow skull; keeping the fused stump made a block; using old parts as a cap made the old go through the new. Keep a dark back where the cut would open a window through the head.

**Check.** The junction, the cavity and the see-through of the cut in every reference view.

**Limit.** A repair of one region. The size of the cutters belongs to the piece.
