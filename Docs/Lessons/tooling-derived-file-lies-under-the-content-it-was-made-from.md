<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "tooling-derived-file-lies-under-the-content-it-was-made-from",
 "title": "A derived file lies under a name made from the content it was made from, not under the name of the piece",
 "stages": [
  "process",
  "operation",
  "low"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "two runs of the maker at the same time, over two states of the same piece: both end with the levels of their own state"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "after a change of the maker that should only make it faster: the finished file has the same hash as before"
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
# A derived file lies under a name made from the content it was made from, not under the name of the piece

**Symptom.** A build of a mount with 14 pieces ended without levels of detail: "not the level that is worn". Each build took 40 minutes, and the step that puts the same pieces on four colour variants ran into its limit of 45.

**Cause.**
1. The build wore copies of the pieces; the maker of the levels read the originals. One of them was written again while the build ran, so the levels belonged to a state that was not worn.
2. Every run wrote into one folder per piece. Two runs at the same time wrote over each other.
3. Every variant did everything again, also what is the same on all of them: the levels, the maps made smaller, the bare animal under its tack.
4. A picture that waited for the graphics card made the whole step fail, and all of it was done again.
5. When a step ran into its limit only the step itself was ended. The programs that it had started went on for half an hour beside the next try.

**Fix.**
1. The result lies in a store under the hash of what it was made from (mesh, weights, settings, and for a clearing also the body under it). A run reads a copy of its inputs, makes the result in a folder of its own and moves it into the
   store in one step. What is already there is taken. A folder with the plain name of the piece is only a copy for people.
2. The maker checks that the mesh it reads is the one that is worn, and looks for the levels of the worn one in the store when it is not.
3. The part that is the same for every change (the bare animal, small maps) is kept under its hash too. The finished file had the same hash as that of the slow way.
4. Two runs that want the same result: a lock of the system on its name; the second waits and takes it. The system gives such a lock back when a program dies.
5. "All is in, only a picture waits" has an exit code of its own; it is asked again and is not a failure.
6. At its limit a step is ended with everything that it started.
7. The file that readers take changes only by one move, when the next one is whole.
