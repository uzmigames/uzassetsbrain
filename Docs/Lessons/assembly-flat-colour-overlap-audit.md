<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "assembly-flat-colour-overlap-audit",
 "title": "Every fit passed alone, the combined scene did not: audit the whole assembly with one flat colour per part",
 "stages": [
  "fit",
  "assembled_high"
 ],
 "archetypes": [
  "humanoid"
 ],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "medium",
   "scope": "Pipeline/archive/blender/qa/assembly_overlap_audit.py on the one scene holding every placed piece: exact triangle intersections per neighbouring pair (overlaps.json)"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "flat-colour full views and the coloured hotspot closes (outside, front, back) of every pair before the assembled-high review"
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
# Every fit passed alone, the combined scene did not: audit the whole assembly with one flat colour per part

**Symptom.** Eleven pieces of a clothed character had each passed the rigid gate and the review. In the first scene that held them all, the pants came through the tunic, the tunic through the cape at the shoulders, the sleeves had a stale cut and the neck base was bare at the back. The first audit counted 53,304 exact triangle-pair intersections between cape and tunic, 13,306 cape/pants, 13,190 tunic/pants and 7,688 cape/boots. The counts include ends that sit inside another layer by design (wrists in cuffs, pins in cloth), so they locate problems; the closes judge them.

**Cause.** Each fit was judged in its own scene against whatever support existed when it was made: the pants against the tunic without the cape, the tunic's covered cut against an earlier cape, the cape against a tunic that a later correction changed. No scene ever held all the final placements, and the review boards showed every piece in the same grey clay, so a crossing between two layers did not read.

**Fix.** Before the review of the assembled high, and after any fit that changes a layer others touch: one scene with every placed piece, one flat solid colour per part (Workbench), `Pipeline/archive/blender/qa/assembly_overlap_audit.py` per neighbouring pair, hotspot closes from outside, front and back, then correct every visible crossing, poke-through, stale cut and exposed boundary. An inner layer loses only the faces that poke out of the layer above it, recomputed from the original sources against the final placements on derived copies. Nothing is deformed. The coloured views and closes are the review evidence.

**Check.** `blender -b --factory-startup --python Pipeline/archive/blender/qa/assembly_overlap_audit.py -- --blend SCENE --out DIR`, then the coloured closes.

**Limit.** The audit is evidence, not a verdict; it reads a saved scene and changes nothing.
