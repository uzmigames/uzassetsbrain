<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "animation-file-holds-fewer-bones-than-the-solver",
 "title": "A clip is judged with eight bones a point and shipped with four: compare the file with the solved clip",
 "stages": [
  "rig"
 ],
 "archetypes": [
  "quadruped"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "distance of every skin point between the written file and the solved clip, in several frames of every clip; stop when more than 0.1 % of the points of one clip lie over 10 mm apart on an animal of the size of a horse"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "studio",
 "date": "2026-12-29"
}
LESSON_JSON_END -->
# A clip is judged with eight bones a point and shipped with four: compare the file with the solved clip

**Symptom.** Clips passed every measure of the rig. In the written file single points of the skin lay up to 2 cm beside the place where the rig had put them, most of all in the clip with the hardest poses.

**Cause.** The solver keeps up to eight bones for each point of the skin. The file format, as we write it, keeps the four strongest and shares out the rest. In a calm pose nobody sees that. Where many bones meet and all of them turn far, the four are not enough.

**Fix.** The program that writes the file reads it back, poses it, and compares it with the solved clip; it refuses a clip that goes over the limit and says which one. The cure is in the clip and not in the weights: take a little out of the hardest pose.

**Check.** The list of the worst distance of each clip, printed with every export. Then a picture of the worst frame from the file, never from the solver.

**Limit.** The limit of 10 mm is for an animal of the size of a horse at game framing. A target that takes eight bones a point does not need the cure, but it needs the comparison.
