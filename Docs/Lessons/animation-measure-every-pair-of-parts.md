<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "animation-measure-every-pair-of-parts",
 "title": "Accept a clip from large pictures and with every pair of parts measured, surface against surface",
 "stages": [
  "rig",
  "engine"
 ],
 "archetypes": [
  "humanoid",
  "winged_biped"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "visual",
   "cost": "medium",
   "scope": "half a figure fills the picture, front, back and both sides, consecutive frames, every clip"
  },
  {
   "check": "manual-measurement",
   "cost": "expensive",
   "scope": "triangle against triangle for all pairs of parts on the whole dressed figure, with the solved cloth"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-26"
}
LESSON_JSON_END -->
# Accept a clip from large pictures and with every pair of parts measured, surface against surface

**Symptom.** Clips were reported without an arm or leg through a wing and accepted from films. On the finished figure the wings cut hair, back, skirt and one another.

**Cause.** The check tested the middle line of an arm and a leg against the wing. Everything with a width, and every pair that nobody had listed, was outside it, and its PASS was read as "nothing overlaps". The films showed whole figures of a few hundred pixels, where such a cut is not seen.

**Fix.** Exact crossing of triangles for all pairs, with a word on how much of each cut is seen at game framing; then arms and wings are turned a few degrees out of each other. 49 clips went through it. The report names the pairs that were not measured.

**Limit.** It does not feel a snap between two frames: [animation-joint-snaps-in-one-frame](animation-joint-snaps-in-one-frame.md). New hair or new clothes mean that the clips are looked at again.
