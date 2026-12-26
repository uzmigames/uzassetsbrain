<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "live-scene-put-together-once-keeps-old-pieces",
 "title": "A scene that a script puts together once keeps the pieces of that day: it names what it is made of, and the watcher makes it again",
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
   "scope": "live.py status: every scene of a map says up to date; test_a_scene_of_a_map_is_made_again_when_a_piece_is_newer"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "after a batch of props: one picture of each scene that shows them, looked at for grey stand-ins"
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
# A scene that a script puts together once keeps the pieces of that day: it names what it is made of, and the watcher makes it again

**Symptom.** In the meadow the windmill had grey sails and a grey stone foot, while both props had been painted for two days. The scenes that the viewer lays out itself showed them painted.

**Cause.** The viewer rebuilds what it lays out itself, because it knows the files. A scene that a script of the map had written was only a finished file to it: it noticed a new file, never that the file was older than its pieces. The script had last run before the paint.

**Fix.** Beside the finished file the note of the map names what the scene is made of and the command that makes it. The watcher compares the times and runs the command when the pieces have rested. A failure is kept with its reason and shown by the status.

**Check.** The status of the watcher and the test named above. A new scene of this kind without that note is not done.
