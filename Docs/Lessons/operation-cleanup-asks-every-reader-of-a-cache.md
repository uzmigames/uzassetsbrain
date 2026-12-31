<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "operation-cleanup-asks-every-reader-of-a-cache",
 "title": "Before a cached file is deleted, ask everything that names it, not only the list you know",
 "stages": [
  "operation"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "every model and texture that a saved photo set names exists after a cleanup; Pipeline/production/tests/test_temp_cleanup.py holds the rule for the tool"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 2,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-28"
}
LESSON_JSON_END -->
# Before a cached file is deleted, ask everything that names it, not only the list you know

**Symptom.** The live photo sets of a finished creature stopped opening: "cannot open the file". Its pictures, its model page and its delivered files were all fine, and nobody had changed the creature.

**Cause.** The cache keeps one prepared model for each exact state of the sources. The cleanup kept a prepared model as long as the list of the catalogue named it. A saved photo set also names prepared models, by the key they had on the day it was made. When the list moved on to newer keys, the cleanup took the old files away from under the sets.

**Fix.**
- The cleanup reads the header of every saved set too: `in_sets` in `Pipeline/production/temp_cleanup.py`. If one set cannot be read, nothing of the cache is deleted.
- The broken sets are laid out again from their scene file; the pictures that were already taken stay as they are: `Pipeline/screenshots/compose.py "<creature>" <picture ...> --sets`.

**Check.** After a cleanup, go through all saved sets and test that every model and texture they name exists. That takes seconds and also finds the sets nobody has opened. Then open one set in the viewer.

**Second time, 2026-12-31.** A hand made list of trials to delete was checked against every JSON of the project, and still took the small pictures of the saddles: their paths stand only in the extras of the nodes inside the GLB files. The note that protects the folder from cleanups stood on the list too. So, before anything is deleted, also read the head of every GLB that stays and look for paths in it, never delete a protecting note with the rest, and afterwards open the creature in the viewer and look at its panels, not only at the body.

**Limit.** This holds for files that are named by their key. A new kind of saved scene has to be added to the readers the cleanup asks.
