<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "export-stops-at-a-piece-it-does-not-know",
 "title": "A model with things to choose from is delivered from its live build: a piece the export does not know stops it, and a number once given stays",
 "stages": [
  "export",
  "engine"
 ],
 "archetypes": [
  "quadruped",
  "humanoid"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "the list of pieces in the live build against the table of the export, both ways: nothing unknown, nothing missing, nothing still in clay"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "the numbers of the choices in the new list beside the list before: every old name has its old number"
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
# A model with things to choose from is delivered from its live build: a piece the export does not know stops it, and a number once given stays

**Symptom.** An animal had its export finished with one coat and one saddle. Later came more saddles, two full dresses, a mane of its own for each dress and four bridles. The export still ended without an error and would have delivered the old set.

**Cause.** The export asked the build for the pieces it knew. What it did not know, it did not miss. And the choice of the saddle in the engine is a number; a list made from sorted names moves every number when a name comes in between.

**Fix.**
- One table in the export: piece, its slot, its maps, its levels. A piece of the live build that is not in the table stops the export with the words "give it one, or write there why it stays behind". A missing one stops it as well.
- A piece that is still in clay stops it.
- What is worn together (this dress brings this mane and no bridle) is written once in the delivered list, and the engine scripts read it there.
- Numbers of choices are kept in that list. A new name gets the next free number.

**Check.** Run the whole export into a scratch place on a copy of the build, then read the files back and compare names, bones, triangles, UV and weights. Here 262 files in ten minutes, 70 read back in under two.

**Limit.** The live build is the source, so it must be newer than its last input. The table says nothing about whether a piece looks right in the engine.
