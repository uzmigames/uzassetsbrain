<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "export-with-an-old-build-of-the-tool-drops-the-new-map",
 "title": "An export with an old build of the tool leaves the new map out, without a word",
 "stages": [
  "export",
  "tooling"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "the build that the export used is named in its report and is not older than the last change of the tool that the model needs"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "every map and field the model has is found again in the exported files, by name and count"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2027-01-02"
}
LESSON_JSON_END -->
# An export with an old build of the tool leaves the new map out, without a word

**Symptom.** The height map was in the model and the tool had learned to export it. The delivered files for the engine had no relief, and a fault of the tangents that had been cured days before was back.

**Cause.** The export script looks for the newest finished build in a folder. Nobody had made one since the feature was written, so the newest was eight days old. It knows nothing of the new map, and what a tool does not know it leaves out in silence.

**Fix.** A new build is put beside the others in the same step that finishes a feature of the export. The export script states the build it used, and stops when a model carries a map that this build does not write.

**Check.** Open the exported files and look for the thing that is new. A run without an error says only that the old tool was content.

**Limit.** The new build was made and used. That the script stops by itself is a recommendation; it was not built yet.
