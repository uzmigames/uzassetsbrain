<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "rig-lower-layer-takes-the-weights-of-the-layer-above",
 "title": "Cloth comes through the armour over it although both were weighted from the same body: the lower layer takes the weights of the layer above it",
 "stages": [
  "rig"
 ],
 "archetypes": [
  "plate-armour",
  "cloth-tunic"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "depth of the lower layer through the upper one in every clip, worst frame, with the number of points"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "hem and hip in the most bent pose"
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

# Cloth comes through the armour over it although both were weighted from the same body: the lower layer takes the weights of the layer above it

**Symptom.** Trousers under a coat skirt are clear of it at rest. With weights by two rules of their own, the thigh that lifts takes one through the other.

**Cause.** Two layers a few millimetres apart, weighted apart, move apart by more than the gap between them.

**Fix.** The upper layer is weighted first. Where the lower one lies under it, it takes the weights of the upper one at the nearest points, left only from left and right only from right, and fades into its own weights over about 12 cm at the hem.

**Check.** Depth of layer against layer in each clip. Here 0 in idle and riding, 57 mm at two points in the walk, 58 mm at 58 points in the largest strike; none of it was seen at game framing.

**Limit.** For soft layers. A sleeve under a stiff cuirass still went in by 43 to 53 mm in the strikes.
