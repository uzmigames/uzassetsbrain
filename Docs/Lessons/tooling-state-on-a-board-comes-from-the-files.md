<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "tooling-state-on-a-board-comes-from-the-files",
 "title": "The state of a step on a board is read from the files it made, not from a note somebody has to keep",
 "stages": [
  "tooling",
  "process"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "a test creature whose note stands still while labels, UV, levels, bake maps, bones and clips are written: every step has to move with its files"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "no step is open while a step that stands on it has a result"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 2,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-29"
}
LESSON_JSON_END -->
# The state of a step on a board is read from the files it made, not from a note somebody has to keep

**Symptom.** A creature had bones, 89 clips, levels of detail and a paint in the window, and the list beside it said that its regions, UV and levels had been open for almost twenty hours. The owner had asked for a current list several times.

**Cause.** The list came from a small note that each worker had to change at the start and the end of a step. Workers changed the files and forgot the note. A reminder in the rules, and a repair for two steps only, did not cure it.

**Fix.** The program looks for what each step leaves behind (label files, UV files, levels, baked maps, painted maps, bones and clips of the shown build) and closes every earlier step that a real result stands on. The note only adds what no file tells: accepted, sent back, chosen pictures.
Start and end are the times of the files of the last round, without the pauses. What only a person can settle is asked for by the hook at the end of a turn.

**Check.** Compare the whole list before and after such a change: states may only move up, and nothing accepted may move. Here 769 steps were the same.

**Limit.** A file does not accept anything: paint and animation stay at work until a person says so. The files of worn pieces and the copies a painting tool makes of its input lie beside those of the body and have to be left out, or the body seems to have a new low.
