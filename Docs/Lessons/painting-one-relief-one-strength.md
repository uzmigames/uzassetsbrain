<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "painting-one-relief-one-strength",
 "title": "The small relief of all materials lies in one map with one strength: two that do not agree draw a step at their border",
 "stages": [
  "painting"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "a grazing view over every border between two materials of one surface: no step and no line that the high does not have"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "the relief in millimetres at 5, 50 and 95 % for each material; the middle lies near zero in all of them"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-29"
}
LESSON_JSON_END -->
# The small relief of all materials lies in one map with one strength: two that do not agree draw a step at their border

**Symptom.** Along the border of two materials on one closed skin (hide and bark plates, hide and hoof) ran a thin hard step that was not in the high.

**Cause.** Every material had its own height map and its own strength. At the border the two heights did not agree, and the painter turned the difference into a wall.

**Fix.** Compute one height field in millimetres for the whole sheet, with the middle of every material at zero, and write it once as a 16-bit picture with a known range (8 mm from black to white). Every material takes the same picture with the same strength; what differs is the height inside the picture. The strength follows from the range, the texels per centimetre and the scale of the painter, so it is computed and not tried.

**Check.** The three figures per material, then the border in grazing light.

**Limit.** A border where one material really lies on top of the other keeps its step, but that step belongs to the high and comes with the bake.
