<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "animation-joint-snaps-in-one-frame",
 "title": "Pictures hide elbows that open 30 to 46 degrees in one frame: measure the turn of every bone from frame to frame",
 "stages": [
  "rig"
 ],
 "archetypes": [
  "humanoid",
  "winged_biped"
 ],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "a bone whose turn in one frame is 12 degrees more than in both frames beside it; the free end of every loose chain, seen from the pelvis"
  },
  {
   "check": "visual",
   "cost": "medium",
   "scope": "strip of consecutive frames, half a figure large, round the blow"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 3,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-26"
}
LESSON_JSON_END -->
# Pictures hide elbows that open 30 to 46 degrees in one frame: measure the turn of every bone from frame to frame

**Symptom.** Hits passed the check for overlaps and looked right on chosen pictures. In motion both elbows snapped, and the item in the hand jumped with them.

**Cause.** An arm had been fitted with a reach beyond its length. Past the straight arm the fit no longer feels a difference, so the elbow stayed straight for most of the way and opened at once at the key.

**Fix.** Hold the reach just under the straight arm and draw it between keys by the bend of the elbow, not by the length. An elbow takes about 15 frames to change sides. A fast blow is no fault: the frames beside it are fast too.

**The same with a loose strap.** It went 25 to 45 cm from one frame to the next in ten accepted clips, because every check had looked at single frames. A shin that points backward lay almost in the direction in which the strap goes out, so the push of the leg turned round with one degree of the leg. No push where it has no direction, and 3 cm at most at once.

**The same with a hard cut in code.** The direction of a loose rein end was chosen from points that either count or do not, so it turned within one frame and the end jumped 10 cm in one clip. Cut softly and smooth the direction over time; a test that compares with the version before finds new jumps.
