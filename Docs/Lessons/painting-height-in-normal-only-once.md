<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "painting-height-in-normal-only-once",
 "title": "Do not add Height to a normal that already contains it",
 "stages": [
  "painting",
  "render",
  "export"
 ],
 "archetypes": [
  "hand-accessory",
  "cloth-tunic"
 ],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "visual",
   "cost": "medium",
   "scope": "the normal input of the material traced back to its maps and round; clay with and without the fine relief under a fixed light"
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
# Do not add Height to a normal that already contains it

**Symptom.** Closes of a painted piece showed twice the relief.

**Cause.** The height of the paint was added in the material to a normal map that already contained it.

**Fix.** Either the normal of the high-to-low bake plus the current height, once, while studying; or, in the delivery, the combined normal alone.

**Check.** Trace the normal input back to its maps and their round; compare clay with and without the fine relief under a fixed light.

**Limit.** The opposite also happens: a layer's normal channel switched off, so that only colour carried the relief. Check the channel that really arrives, not the parameter of the layer.
