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
# A step that every worker has to remember is done by nobody: a watcher puts the live view together

**Symptom.** The live entry of a creature showed a painted body without bones, while rig, 13 clips, relief, coat, mane and saddle lay ready in six folders. The rule to keep it up to date existed.

**Cause.**
1. Nobody owned the whole. Each worker made one piece, and putting them together was a step that each had to remember. A brief that said "no entry before my look" stopped even those who did.
2. One export published its maps only while it was running, not when it was done.
3. The command that shows an entry matched no name in the list, and said "shown".

**Fix.**
1. One file per creature names its pieces, where the newest state of each lies and the command that puts them together. A script watches the files and does the rest, and the label says what is new, what is still old and what is a trial.
2. An export publishes what it has exported.
3. A command that is given a name looks it up, and refuses one that is not there.

**Limit.** A watcher ends with the session that started it: the next one starts it again. Not proved yet over many days.
