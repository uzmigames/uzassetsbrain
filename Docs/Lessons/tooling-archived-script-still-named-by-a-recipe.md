<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "tooling-archived-script-still-named-by-a-recipe",
 "title": "A script goes to the archive, a frozen recipe still names it, and the next model would stop at that stage",
 "stages": [
  "tooling"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "every tool that a recipe in use lists is a file that exists"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-27"
}
LESSON_JSON_END -->
# A script goes to the archive, a frozen recipe still names it, and the next model would stop at that stage

**Symptom.** One test of the production suite fails with the name of a script that does not exist, long after the change that moved it was committed with "all tests pass".

**Cause.** The script was replaced by an operation of the toolbox and moved to the archive. Its callers in code were changed; the recipe that lists it as a tool of its stage is data, and nobody searched there. Only the tests of the changed folder were run before the commit.

**Fix.** Before a script moves, search its file name in everything that is under version control, recipes and instructions included, not only in code. The recipe gets a new version that names the replacement. The test is not loosened and the script is not brought back.

**Check.** For each recipe in use, every tool in its list is a file that exists. After moving a script run the whole production suite, not only the tests beside the script.

**Limit.** Finished models keep the old name in their own records; those say what was done then and are not changed. The new version of the recipe was still being made when this was written.
