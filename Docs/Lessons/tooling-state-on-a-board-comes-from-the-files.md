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
 "recurrences": 3,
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

**Again, for a set of pieces.** A suit of armour stood at "high, in progress" while each of its nine pieces was painted and rigged. Two causes: the row of the whole had three steps written by hand and never looked at its pieces; and a mark "in progress",
right on the day it was set, was never taken away. Cure: the whole counts its pieces ("7 of 9; missing: ..."), and a mark ends by itself when a later step was made out of that one. A step called done has to be of use: masks for a change of colour existed, the step
was green, and the viewer could not use them because one file was missing. Done is what the last user of the step can open.

**Check.** A script goes through the published list: no step is open while one made out of it is done, no whole is behind all of its pieces; it runs at the end of every turn. Compare the whole list before and after such a change: states may only move up, and nothing accepted may move. Here 769 steps were the same.

**Limit.** A file does not accept anything: paint and animation stay at work until a person says so. The files of worn pieces and the copies a painting tool makes of its input lie beside those of the body and have to be left out, or the body seems to have a new low.
