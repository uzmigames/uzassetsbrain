<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "uv-handles-one-island-per-component",
 "title": "A low with handles never opens flat: one island per physical component, cut along a graph on its hidden side",
 "stages": [
  "low_uv"
 ],
 "archetypes": [
  "quadruped",
  "serpent"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "genus (handles) of every component of the low, before the first UV"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "the layout: each object is one readable piece, not a soup that passes its numbers"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 2,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-23"
}
LESSON_JSON_END -->
# A low with handles never opens flat: one island per physical component, cut along a graph on its hidden side

**Symptom.** Eleven sessions of UV on a quadruped with chains and plates. The eleventh passed every number with 785 islands and was refused at first sight.

**Cause.** A generated high fuses parts that touch, and the low keeps those bridges as handles: 7 to 13 on each chain, 2 to 7 on the plates, 3 on the skull. A surface with a handle cannot open to one flat piece. A partition that only forbids overlap, with strict limits for each chart, then shatters every object (40 to 51 charts each).

**Fix.** One island per connected component of each construction part:
1. cut graph: the complement of a dual spanning tree that starts at the most visible face, so that the seam lands on the hidden side;
2. a dart from every spike, hook and claw down to the border;
3. open with LSCM, or Tutte where it overlaps, then `Pipeline/uv/uv_bijective_relax.py`, which cannot create an overlap;
4. only a piece that still fails is halved.

Result: 216 islands, no overlap, 9.0 px/cm.

**Second case, a roof of stacked slabs.** Thin sheets joined by small bridges of the generation: 81 handles on a low of 50,000 triangles. The handles were cut on the low itself, before the UV, which left one island per part. One sheet still opened with a stretch of 59.82 at p90: it was two sheets hanging together by one narrow bridge, which is no handle and is not found by counting them. Split at its narrowest neck and given darts, it opened at 1.71. Final: 163 islands, 1.22 at p90, no overlap.

**Check.** Count the handles first. The number of islands has to be near the number of physical pieces.

**Limit.** The roots, where all handles of a chain sit, still took 7 to 19 pieces, and spikes stretch more than the rest (ceiling 2.0 at p90).
