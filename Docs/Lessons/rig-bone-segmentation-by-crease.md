<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "rig-bone-segmentation-by-crease",
 "title": "Fused skeleton: segment the bones by geodesic distance with a cost on the concave crease, with seeds in the contested regions",
 "stages": [
  "rig"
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
   "scope": "the high with one colour per bone: front, back, side and closes of hip, shoulder, jaw, hand and foot; the border sits at the joint, with no islands"
  },
  {
   "check": "visual",
   "cost": "medium",
   "scope": "range-of-motion poses with the weighted low: no bone dragged by another, no piece of pelvis going with the thigh, no jaw opening by itself"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 0,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-10"
}
LESSON_JSON_END -->
# Fused skeleton: segment the bones by geodesic distance with a cost on the concave crease, with seeds in the contested regions

**Symptom.** On a skeleton that is one fused mesh, weights by the nearest bone fail wherever bones of different chains are close: a side rib is closer to the humerus than to the spine, the ischium closer to the femur than to the pelvis, the scapula almost equally far from clavicle, humerus and spine.

**Cause.** Straight distance ignores where the surface runs. Pure geodesic distance splits halfway between the seeds and not at the joint.

**Fix** (`Pipeline/rig/geodesic_labels.py`, `--crease` sets the weight of the fold, 6 by default; 25 was used here):
- On the high, the geodesic starts from seeds on each bone, with edge cost = length × (1 + 25 × concavity of the fold). The labels meet at the creases where two bones touch.
- Seeds in the middle of each bone, plus in the regions that a neighbouring chain reaches first: iliac crest and pubic rami → pelvis; lower outer quarter of the femoral head → thigh; skull above the line of the teeth, jaw below it and up to its joint; clavicle and scapular plate → `clavicle`.
- The low gets its label by a vote of the 8 nearest vertices of the high: 100 % on the bone, smoothing only at the border, up to 4 influences.

**Check.** Boards with a colour per bone, then the range-of-motion boards. On the measured body 70.3 % of the vertices of the low ended up rigid.

**Limit.** The boxes of the seeds are measures of one body. On another skeleton, look at the colour board before weighting.
