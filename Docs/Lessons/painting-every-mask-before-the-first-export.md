<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "painting-every-mask-before-the-first-export",
 "title": "The paint was exported with three regions missing, and no tool said so: check that every mask is there before and after",
 "stages": [
  "painting"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "before the paint: every mask file named by the layers exists; after it: every region has its layers in the export"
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
# The paint was exported with three regions missing, and no tool said so: check that every mask is there before and after

**Symptom.** The maps came out complete in number and size. Two people who looked at them found three regions that had never been painted.

**Cause.** The paint had been started while the last masks were still being computed. It stopped at the first missing file, and the export ran all the same.

**Fix.** A small script compares the list of layers with the files on the disk before the run, and the regions with the export after it. It stops the run; it does not warn.

**For a correction.** Do not compute all masks again. Creases and plates are found again over the texels of a region, and when the ID has changed by only 1,800 texels they fall elsewhere, relief included. Run the groups that change and keep the accepted masks for the rest. Correct all regions, then export once.
