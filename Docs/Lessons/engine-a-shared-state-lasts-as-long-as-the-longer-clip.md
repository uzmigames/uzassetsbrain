<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "engine-a-shared-state-lasts-as-long-as-the-longer-clip",
 "title": "Two characters in one state: the state lasts as long as the longer of their clips",
 "stages": [
  "engine"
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
   "scope": "a strip of frames over the end of the state, one picture after the end of the shorter clip; a unit test of the state logic with two different lengths"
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
# Two characters in one state: the state lasts as long as the longer of their clips

**Symptom.** After a fall of mount and rider the rider was still on one knee when he was suddenly blended into standing. No measure complained: no joint jumped, every state was passed in order.

**Cause.** One clock drives both characters, and the length of the state was read from the clip of the mount (2.4 s). The rider's clip of the same state is longer (3.5 s) and was cut.

**Fix.** The state takes the longer length. The one whose clip is shorter goes over to its idle meanwhile, blended a little before its own end; at the end of the state that idle is not started again.

**Check.** Compare the lengths of the two clips of every shared state when the tables are filled. Look at a strip of frames over the end of the state, not only at the numbers.
