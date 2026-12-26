<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "operation-delivered-folder-hides-paused-remake",
 "title": "A delivered model can have a paused remake in its scratch folder: read the handoff before the cleanup, and let paused work hold itself",
 "stages": [
  "operation"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "visual",
   "scope": "before a scratch folder is cleaned: read the newest handoff of the model and compare the date of the newest file in Temp/ with the date of Final/; work newer than the delivery is not rubbish",
   "cost": "cheap"
  },
  {
   "check": "manual-measurement",
   "scope": "the dry run of temp_cleanup.py lists the folder as held, with 0 files of it in the plan, before anything is applied",
   "cost": "cheap"
  }
 ],
 "rule": null,
 "sources": [
  "Pipeline/production/temp_cleanup.py",
  "Pipeline/production/tests/test_temp_cleanup.py"
 ],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-26"
}
LESSON_JSON_END -->
# A delivered model can have a paused remake in its scratch folder

**Symptom.** A cleanup of tens of gigabytes was planned over the scratch folders of several models, because each of them had a finished delivery folder and a file of learnings. It was stopped before the first deletion.

**Cause.** The delivery was the old version. A remake of them had been started later and then paused. Its generated meshes, paint projects and maps lay only in scratch, and a trial shown in the catalogue read its maps from there.
The handoffs said "do not clean", but the tool judges by the age of a file, and after a day of pause everything looked expired.

**Fix.**
- Paused work gets a file `HOLD.md` in its `Temp/` in the same block in which it is paused. First line: why and since when. The cleanup leaves the whole folder out, and every session sees it listed as held, with its size.
- The file is taken away only when the owner says to go on or to give the version up.
- A cleanup limited to one model no longer plans the shared scratch folder and the preview cache as well.

**Check.** Newest handoff first, then the dates: is anything in `Temp/` newer than the delivery? Then the dry run. "It is delivered" is a statement about the delivery folder, never about scratch.

**Limit.** The file protects only the `Temp/` of a model. The shared `_tmp/` still needs `--protect-root`. The preview cache has no such protection: notes and scripts of open sessions named previews that the catalogue no longer listed, so search for the keys before applying.
