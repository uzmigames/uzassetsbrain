<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "rig-clip-arrays-carry-their-bone-names",
 "title": "Match the bones of a clip file by name: two files of one rig can hold them in different orders",
 "stages": [
  "rig"
 ],
 "archetypes": [
  "tailed_biped",
  "winged_biped",
  "quadruped",
  "hexapod",
  "serpent"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "the list of names of the clip file against the list of the rig, before the first picture; then the turn of the head bone in the file against the way the head points in the picture"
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
# Match the bones of a clip file by name: two files of one rig can hold them in different orders

**Symptom.** In a new viewer an accepted walk threw the head from down to up within a tenth of a second. The feet and the hips looked right, and a single frame passed for a pose, so it read as a bad clip and not as a bad reader.

**Cause.** The baked clips were arrays without names, `(frames, bones, 4)`. They had been written in the order in which the armature lists its bones (trunk first), and the reader took the order of the skeleton file (legs after the pelvis). The number of bones was the same, so nothing failed. The first bones agreed, and from the fourth on each bone wore the turn of another.

**Fix.** Take the order from the list of names that belongs to that clip file and map it onto the rig by name. Do it for each file: a second file made on the same rig may have been written in the other order.

**Check.**
- Compare the two lists of names, not their lengths, and stop when the sets differ.
- Before a clip that was accepted is called bad, look at its numbers. Here the head turned 8 to 14 degrees on its own bone while the picture showed far more: the fault was in the reader.

**Limit.** Seen on one rig. A file format that stores the name with every track does not have this fault.
