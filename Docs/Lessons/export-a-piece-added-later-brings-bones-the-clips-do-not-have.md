<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "export-a-piece-added-later-brings-bones-the-clips-do-not-have",
 "title": "A tack added after the delivery hangs still in the engine, because skeleton and clips of the delivery do not know its bones",
 "stages": ["export", "engine"],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {"check": "manual-measurement", "cost": "cheap", "scope": "the bone names of the build against those of the delivered skeleton, before the export of the added piece is planned"}
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-30"
}
LESSON_JSON_END -->
# A tack added after the delivery hangs still in the engine, because skeleton and clips of the delivery do not know its bones

**Symptom.** A second saddle and bridle were made for a mount that was already delivered. The plan was to export only the two new pieces. In the viewer their straps, tassels and fringe moved, because the viewer reads one file with everything in it.

**Cause.** The new pieces brought 90 bones of their own, and every clip had tracks for them. The delivered skeleton and its clip files were from before. A piece bound to bones that the skeleton does not have is refused by the engine or stands still.

**Fix.** Export the skeleton and all clips again together with the added pieces, and nothing else: body, coat and hair stay the delivered files. Before anything is replaced, measure every old bone in every clip, old file against new one: rest and motion have to be the same. Keep the replaced files beside until the engine has shown the result.

**Check.** Compare the bone names of the build with those of the delivered skeleton before the work is planned; a difference puts skeleton and clips on the list. The table of the old bones over all clips shows no difference.

**Limit.** Measured on files (117 clips, old bones the same). Playing the added pieces in the engine was still running when this was written.
