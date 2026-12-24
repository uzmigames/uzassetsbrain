<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "rig-pose-landmark-semantics",
 "title": "Pose landmarks: read the structure at 6× before naming it; joint, surface and hidden points are not interchangeable",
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
   "scope": "a 6× close-up with a grid of each hand and each end of an item; the same structure marked on the rest render and attached to the bone by a ray; hidden landmarks with a large uncertainty"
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
# Pose landmarks: read the structure at 6× before naming it; joint, surface and hidden points are not interchangeable

**Symptom.** Three wrong readings of the reference pushed a pose fit toward bad shapes: a row of knuckles marked as the PIP was the DIP, and the handle went to the fingertips; the marked "wrist" was the edge of the bracer; the marked "foot of the wand" was the bracer too, and made the wand look 16 % larger than it is.

**Cause.** The points were read at 2× without naming the anatomical structure, and the centre of a joint, a point on the surface and a hidden point were treated as the same thing.

**Fix.**
- A 6× close-up with a grid on hands and items.
- Each landmark gets a definition, a type (joint, surface, region, item) and an uncertainty by visibility: 4 px when sharp, up to 20 px when hidden.
- Points on the surface are read on the rest render at the same scale and attached to the dominant bone by a ray.

**Check.** A second, independent reading finds differences of identity. The distance between two readings is not a tolerance.
