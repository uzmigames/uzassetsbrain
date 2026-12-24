<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "geometry-filtered-loop-order",
 "title": "Filtering points out of a closed loop requires restarting the loop at the gap",
 "stages": [
  "geometry",
  "bake"
 ],
 "archetypes": [
  "leather-strap-belt"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "the swept piece from below and from above; the points of the section listed, each segment connecting real neighbours"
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
# Filtering points out of a closed loop requires restarting the loop at the gap

**Symptom.** The loop of a belt had no bottom leg and a vertical strap crossed the inside of the belt; 2.4 % of the loop had no hit in the bake, even with a cage.

**Cause.** A function returned the closed section in a fixed corner order; the filter that removed its back part kept that order, so the end of one side connected straight to the start of another through the inside of the belt.

**Fix.** Roll the loop to start right after the removed gap (`np.roll` to the first kept point after a discarded one) before sweeping. Turn fan caps to the same orientation as the grid.

**Check.** Print the points of the section after the filter; a render from below; a crossing test between the loop and what lies under it.

**Limit.** It holds for every sweep of a part of a loop: U shapes, handles, keepers.
