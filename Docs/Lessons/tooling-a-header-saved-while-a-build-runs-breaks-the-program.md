<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "tooling-a-header-saved-while-a-build-runs-breaks-the-program",
 "title": "A header saved while a build runs gives a program that crashes at its start",
 "stages": [
  "tooling",
  "operation"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "no source file was saved between start and end of the build: newest time of the sources before the start of the build"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 3,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2027-01-02"
}
LESSON_JSON_END -->
# A header saved while a build runs gives a program that crashes at its start

**Symptom.** A program that had just been built without an error crashed at every start. The change looked harmless and was read over several times.

**Cause.** A header was saved while the compiler was at work. Some files saw the class as it was before, the rest as it was after, and the two halves disagree about where its members lie. The build system takes the files that are already done as up to date.

**Fix.** Touch the header that was changed, so that everything that reads it is compiled again. The one who holds the turn to build is the only one who saves sources until it ends; everybody else waits with the save, not only with the build.

**Check.** The newest time of a source is older than the start of the build. A crash right at the start after a clean build is answered with this check before the code is searched.
