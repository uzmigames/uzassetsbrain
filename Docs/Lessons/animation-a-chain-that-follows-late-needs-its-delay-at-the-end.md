<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "animation-a-chain-that-follows-late-needs-its-delay-at-the-end",
 "title": "A chain that follows late needs its delay at the end of the clip",
 "stages": [
  "rig"
 ],
 "archetypes": [
  "serpent"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "speed in m/s of every body bone in the last step of the clip against the first step of the idle; under 1.0 m/s, here .03 after the cure"
  }
 ],
 "author": "UzAssetsBrain",
 "date": "2027-01-02"
}
LESSON_JSON_END -->
# A chain that follows late needs its delay at the end of the clip

**Symptom.** Two idle breaks of a serpent ended with a hop of 3 to 4 cm in one frame. The last frame was exactly the idle pose, and the check in degrees passed.

**Cause.** The body repeats the movement of the head up to .4 s later. The keys of the head came home on the last frame, so the middle of the body was still on its way and was then set onto the idle pose.

**Fix.** The clip goes on past the last key for as long as the longest delay. Nothing else changes.

**Check.** Measure the join in metres a second at every bone, not only in degrees and not only as the distance of the last frame.

See also [animation-passages-are-clips-not-blends](animation-passages-are-clips-not-blends.md).
