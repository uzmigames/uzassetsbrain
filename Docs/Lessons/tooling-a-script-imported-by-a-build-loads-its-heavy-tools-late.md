<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "tooling-a-script-imported-by-a-build-loads-its-heavy-tools-late",
 "title": "A script that a build imports loads its heavy tools inside the function that needs them",
 "stages": ["tooling"],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {"check": "manual-measurement", "cost": "cheap", "scope": "import the script with the module path of the build and see that it loads none of the heavy libraries"}
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-28"
}
LESSON_JSON_END -->
# A script that a build imports loads its heavy tools inside the function that needs them

**Symptom.** The build imports a script for one small part of it, and the hair tools come along at import.

**Cause.** The extra library folder those tools put on the module path brings a compiled library (numba) that refuses the numpy of the build.

**Fix.** A function loads the tools, and only the step that needs them calls it.

**Check.** Import the script with the module path of the build: none of the heavy libraries may be loaded.
