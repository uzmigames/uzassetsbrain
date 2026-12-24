<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "skeleton-regional-generation-and-articulation",
 "title": "An articulated skeleton needs constructed bones; labels and weights do not rebuild them",
 "stages": [
  "generation",
  "geometry",
  "rig"
 ],
 "archetypes": [
  "humanoid"
 ],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "visual",
   "cost": "medium",
   "scope": "isolated hands, feet and skull against the references, and their movement, before UV and painting"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "real mesh islands, anatomical labels and weight groups counted apart"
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
# An articulated skeleton needs constructed bones; labels and weights do not rebuild them

**Symptom.** After several rounds of repairs the hands, feet and skull of a skeleton generated as one body were still not good enough.

**Cause.** The low was one component with 12,650 of its 12,668 vertices: no individual bones at all. The work had gone on to low, paint and pose, with fidelity to its own high, contact numbers and rig labels in place of anatomy. Changing weights does not make the heads of joints; grooves added to a block do not make a foot.

**Fix.** For an exposed skeleton that moves, the body generated in one piece is a study. Before a region goes on, name its visible elements, look at their complete surfaces and show them moving without bending bone and without accidental bridges. Generation units, authoring pieces and rig controls are three different divisions. How to divide the generation: [generation-split-by-rig-unit](generation-split-by-rig-unit.md).

**Check.** The proof includes a hand, a foot and the jaw, and is repeated on the low.

**Limit.** Not every bone needs its own generation or controller, and some bones are fused by nature. Cuts under clothing are intentional when hidden: do not take their edges for flaws. A count of components alone does not identify anatomy.
