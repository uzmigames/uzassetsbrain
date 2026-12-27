<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "tooling-one-name-stands-once-in-a-list",
 "title": "Two rows of one name brought the viewer down: the list is made unique where it is written, and the program must bear it anyway",
 "stages": [
  "tooling"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "test_an_entry_has_every_piece_once: a variant on trial and its half-made final folder give one row, the one that has a mesh"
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
# Two rows of one name brought the viewer down: the list is made unique where it is written, and the program must bear it anyway

**Symptom.** The open viewer fell twice within a minute with an access violation, on one creature only, without anybody having changed the program.

**Cause.** A new coat stood in the list twice under one name: once as a variant on trial, once from its final folder, which had just been begun. The viewer keeps its small pictures by name. For the second row it threw away the picture of the first one while the same frame still drew it.

**Fix.** The function that writes the list keeps every name once, and of two it keeps the row that has a mesh. A window that reads a list written by running jobs also has to bear a double name: that is cured in the program, with a test of its own.

**Check.** The test named above. To find such a case: open the creature that falls without a window, then others, and compare the names in their entries before reading the code of the renderer.

**Limit.** Only the cure of the list was seen working when this was written; the one in the program was still being built.
