<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "live-entry-stands-still-when-agents-must-remember",
 "title": "A step that every worker has to remember is done by nobody: a watcher puts the live view together",
 "stages": [
  "process",
  "operation"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "time of the live entry against the newest file of each of its pieces, at the start of a session and before the owner is told anything"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "a command that shows a thing by name fails when the name matches nothing"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "every file that the list of the catalogue names for a step that is done: it exists, and a named step of the build writes it"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 2,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-27"
}
LESSON_JSON_END -->
# A step that every worker has to remember is done by nobody: a watcher puts the live view together

**Symptom.** The live entry of a creature showed a painted body without bones, while rig, 13 clips, relief, coat, mane and saddle lay ready in six folders. The rule to keep it up to date existed.

**Cause.**
1. Nobody owned the whole. Each worker made one piece, and putting them together was a step that each had to remember. A brief that said "no entry before my look" stopped even those who did.
2. One export published its maps only while it was running, not when it was done.
3. The command that shows an entry matched no name in the list, and said "shown".
4. Seen again a day later on two pieces of horse armour: the list named a clay model for each, low and UV were done, and the owner still saw only the drawing. No step of the build wrote the clay
   model; making it was a command of its own that nobody ran. The list did not say that the file was missing, it quietly showed the step before.

**Fix.**
1. One file per creature names its pieces, where the newest state of each lies and the command that puts them together. A script watches the files and does the rest, and the label says what is new, what is still old and what is a trial.
2. An export publishes what it has exported.
3. A command that is given a name looks it up, and refuses one that is not there.
4. The build of a piece writes, as its last step, the file that the list shows, and fails when it cannot.

**Limit.** A watcher ends with the session that started it: the next one starts it again. Not proved yet over many days.
