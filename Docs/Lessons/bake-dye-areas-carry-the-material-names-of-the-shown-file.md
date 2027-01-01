<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "bake-dye-areas-carry-the-material-names-of-the-shown-file",
 "title": "The list of dye areas carries the material names of the file that is shown, letter for letter",
 "stages": [
  "bake",
  "engine"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "every material of the shown file is a key of the area list and the other way round; then one area is dyed in the viewer and the change is seen on the piece"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2027-01-01"
}
LESSON_JSON_END -->

# The list of dye areas carries the material names of the file that is shown, letter for letter

**Symptom.** The masks of the dye areas were written and right, and the viewer offered no colours for the piece. No error was given.

**Cause.** The viewer finds the areas of a material by its name. The list had been written with the names of the paint project, the shown file had others. A name that is not found counts as a material without areas.

**Fix.** The names are read from the shown file and written into the list, one entry for each sheet when a piece has more than one.

**Check.** Compare the two sets of names, then dye one area in the viewer. Masks that exist on the disk are no proof that the piece can be dyed.

**Limit.** A later export that renames a material breaks it again without a word, so the comparison is repeated after every export.
