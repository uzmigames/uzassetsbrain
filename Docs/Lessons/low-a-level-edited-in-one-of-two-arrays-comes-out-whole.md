<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "low-a-level-edited-in-one-of-two-arrays-comes-out-whole",
 "title": "A level of detail edited in one of two arrays comes out as the whole mesh",
 "stages": [
  "low"
 ],
 "archetypes": [
  "serpent"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "triangles of every level in the built file against the number the maker of the levels wrote, as a check that stops the delivery"
  }
 ],
 "author": "UzAssetsBrain",
 "date": "2027-01-02"
}
LESSON_JSON_END -->
# A level of detail edited in one of two arrays comes out as the whole mesh

**Symptom.** Three levels of detail in the viewer each held all 160,000 triangles, although the maker had written 80,000, 40,000 and 24,000.

**Cause.** The file of a level keeps its points twice: where they are, and where they were on the low. A late correction of the gum moved only the first. The build finds the triangles of a level by the second, found nothing that fitted, and put the whole mesh in without a word.

**Fix.** A correction of the low moves both arrays, or the levels are made again.

**Check.** Count the triangles of every level in the finished file. Level names and file names prove nothing.
