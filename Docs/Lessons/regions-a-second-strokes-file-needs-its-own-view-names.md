<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "regions-a-second-strokes-file-needs-its-own-view-names",
 "title": "A second file of region strokes needs view names of its own",
 "stages": [
  "regions"
 ],
 "archetypes": [
  "quadruped"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "before the strokes are laid: the names of the views in all strokes files together; a name that stands twice with another camera is an error"
  },
  {
   "check": "manual-visual",
   "cost": "cheap",
   "scope": "after the strokes: the regions of the whole creature, not only of the part that was drawn anew"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-29"
}
LESSON_JSON_END -->
# A second file of region strokes needs view names of its own

**Symptom.** The strokes that mark the materials of a new head were written into a file of their own, beside the one of the body. The regions of the head came out right, those of the body had moved, far from anything that had been drawn.

**Cause.** A stroke is a line in the picture of a named view and is thrown on the mesh through the camera of that name. The files are read into one list. Both had a view "P": the camera of the later file replaced the first, and the strokes of the body were thrown through the camera of the head.

**Fix.** Every file of strokes names its views after its part ("mouth P", not "P"). Better still, the reader refuses a name that comes twice with another camera.

**Check.** The names of all files side by side before the run; the regions of the whole creature after it, not only of the new part.
