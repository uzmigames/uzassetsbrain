<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "operation-background-paths-and-saving",
 "title": "Operation: absolute paths, paths edited in Python, a checked file after every export",
 "stages": [
  "operation",
  "export"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "after each export: the file exists, size > 0, the right object, new maps (hash different from the previous round when the paint changed)"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 6,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-09"
}
LESSON_JSON_END -->
# Operation: absolute paths, paths edited in Python, a checked file after every export

**Symptom.** Three small failures that each cost rework:

| Failure | Cause | Prevention |
|---|---|---|
| A background render of Blender written to `C:/` | a relative path resolved outside the folder of the job | always an absolute path in `--out` |
| The masks of one piece written into another | a path swapped with `sed` failed on the backslashes | edit paths with Python; check which project is the target before writing |
| An empty GLB | a hidden object with the same name was exported | select the visible object by prefix and check the file size |

**Cause.** In each case the command reported success, and nobody looked at the file.

**Fix.** The prevention column.

**Check.** After each export: the file exists, its size is not zero, the object is the right one, and the hashes of the maps changed if the paint changed.

**Limit.** An equivalent re-export can have the same hash as the one before, so an unchanged hash is a question, not a failure.
