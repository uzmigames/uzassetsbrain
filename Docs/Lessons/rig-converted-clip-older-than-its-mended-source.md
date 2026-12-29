<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "rig-converted-clip-older-than-its-mended-source",
 "title": "A jerk in the engine that the viewer no longer shows: the clip was converted before its source was mended",
 "stages": [
  "rig",
  "engine"
 ],
 "archetypes": [
  "all"
 ],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "before an import convert every clip again into a folder of its own and compare it byte by byte (cmp) with the one that was imported last"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-28"
}
LESSON_JSON_END -->
# A jerk in the engine that the viewer no longer shows: the clip was converted before its source was mended

**Symptom.** An elbow jerks in a fall in the engine. In the viewer the same clip is calm, because the fault was cured there some hours before.

**Cause.** The engine takes clips that a script converts from the pack of the viewer. The pack was mended, the converted copy was not made again, and nothing compared the two. The engine showed the old fault, and it was looked for in the engine.

**Fix.** Convert again, then import. A fault that is seen in one place only is first held against the age of the files of both places, before a bone or a blend is changed.

**Check.** Before an import, convert all clips again and compare them with the imported ones byte by byte. Only what differs is imported.
