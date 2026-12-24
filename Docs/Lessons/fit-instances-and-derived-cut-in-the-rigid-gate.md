<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "fit-instances-and-derived-cut-in-the-rigid-gate",
 "title": "Pairs get one rigid transform per instance, a single disc is placed twice, and a covered cut is proved through a source-index map",
 "stages": [
  "fit"
 ],
 "archetypes": [
  "humanoid"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "qa-gate-rigid-fit",
   "cost": "cheap",
   "scope": "fit/instances.json for a pair; fit/source-index-map.npz for a derived cut copy; a second gate run for an identical rigid copy"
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
# Pairs get one rigid transform per instance, a single disc is placed twice, and a covered cut is proved through a source-index map

**Symptom.**
- Two hands came from one generation as a pair. Each needs its own wrist angle, so the pair was moved by two different rigid transforms, and the gate, which fits one similarity to the whole source, failed it by 56 mm.
- The generator returned one brooch, not the pair the views showed.
- The pants had to lose the faces inside the boot shaft, and a cut copy has fewer vertices than its source.
- Swapping the gate script while a fit attempt is open fails that attempt's submit: the runner pins the gate's hash when the attempt opens.

**Cause.** The gate proves "the same shape, only placed". It has to be told what is a pair, a copy or a cut.

**Fix.**
- **Pair:** `fit/instances.json` beside `fit/placed.blend` (schema `rigid-fit-instances-v1`) splits the source's connected components by a plane on one axis, e.g. `hand_l` x >= 0 and `hand_r` x < 0. Each instance gets its own uniform scale, rotation and translation; every component falls in exactly one instance; a mirror still fails. The same pair passes at 0.00003 mm.
- **Repeated item:** the single piece is placed twice as identical rigid copies, and the unchanged gate runs once more on the second object. Two cast pieces, not a mirror.
- **Covered cut:** the cut copy is the placed object, and `fit/source-index-map.npz` (array `source_index`, placed vertex to source vertex) proves it is the same rigid placement minus faces. The runner appends `--index-map` to the gate, pins the map's hash and fails if it changes during the run.
- **Gate swap:** only when no fit attempt is open; finished fits keep their status.

**Check.** The gate verdict lists `instances` (or `transform`) and the hashes of `instances.json` and the index map.
