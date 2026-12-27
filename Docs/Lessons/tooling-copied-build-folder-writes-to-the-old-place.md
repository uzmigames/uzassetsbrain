<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "tooling-copied-build-folder-writes-to-the-old-place",
 "title": "A copied project keeps build folders that point to the old place, so a build there reads and writes the old copy; read CMAKE_HOME_DIRECTORY before the first build",
 "stages": [
  "tooling",
  "process"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "the line CMAKE_HOME_DIRECTORY of every CMakeCache.txt names the project folder in use, before the first build after a copy or a move"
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
# A copied project keeps build folders that point to the old place, so a build there reads and writes the old copy; read CMAKE_HOME_DIRECTORY before the first build

**Symptom.** After the project had moved to another drive, a build in the new folder ended without an error, but the program there did not change. The new files lay in the copy on the old drive.

**Cause.** CMake writes the full path of the sources and of the build folder into `CMakeCache.txt` and into every project file it makes. Copied with the project, they still name the old place. As long as
that place exists, `cmake --build` works there and says nothing; only when it is gone does the build fail.

**Fix.** Read the line `CMAKE_HOME_DIRECTORY` of every `CMakeCache.txt` below the project. Where it names another place, give the cache file another name, so that no build can use it, and set the folder up
again with `cmake -S <sources> -B <build folder>`. Keep one build folder for one program, and name the same one in the read-me, in the manual, in the message of the script that looks for the program,
and in the path where the script looks.

**Check.** `CMAKE_HOME_DIRECTORY` names the folder in use, and the time of the built program is later than the start of the build.

**Limit.** Other build systems and virtual environments of Python also keep full paths; they were not looked at here.
