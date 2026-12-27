<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "animation-straight-leg-of-the-actor-bends-backward",
 "title": "The actor holds his leg straight, ours bends a little: the knee may flip to the back for some frames",
 "stages": [
  "rig"
 ],
 "archetypes": [
  "humanoid",
  "winged_biped"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "hardest change of speed of the knee over every clip and every stretch used for matching, at most 400 m/s2; compared with the state before the change"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "side of the knee: in front of the line from hip to ankle on every frame"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-27"
}
LESSON_JSON_END -->
# The actor holds his leg straight, ours bends a little: the knee may flip to the back for some frames

**Symptom.** After the hips were let down a little so that no leg is pulled quite straight, all clips passed. The long stretches that a game searches for its next step had jolts of 1000 m/s2 at the knee, where the state before had 255.

**Cause.** The side to which our knee bends was taken from the knee of the actor. Where he holds his leg straight, his knee lies some millimetres before or behind the line from hip to ankle, by chance. While our leg was as straight as his, nobody saw it. With a bend of ten centimetres the knee jumped from front to back and back again.

**Fix.** The knee of the actor counts, but its share to the front of the thigh never falls under about 3 cm, with a soft minimum in place of a hard one. The bend then comes from the anatomy where the actor says nothing, and from the actor where he says something. The jolts fell to 114 m/s2 at most in the stretches measured.

**Check.** A change to the maker of the clips is measured on everything that it makes, also on what no list of clips shows, and against the number from before the change. The set that one looks at was clean here.

See also [animation-knee-looks-where-the-foot-looks](animation-knee-looks-where-the-foot-looks.md), [animation-joint-snaps-in-one-frame](animation-joint-snaps-in-one-frame.md).
