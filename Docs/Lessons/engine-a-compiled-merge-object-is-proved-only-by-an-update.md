<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "engine-a-compiled-merge-object-is-proved-only-by-an-update",
 "title": "An object that merges worn parts compiles and still hangs or brings other levels: prove it by an update",
 "stages": [
  "engine"
 ],
 "archetypes": [
  "humanoid"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "after each compile one instance is updated and baked: triangles of each level, size and format of the maps and number of bones against the kit"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-31"
}
LESSON_JSON_END -->
# An object that merges worn parts compiles and still hangs or brings other levels: prove it by an update

**Symptom.** The object that joins body and armour at run time compiled without an error. The first real update never came back. After that was cured, the result had the engine's own reduced levels in place of ours, maps of half the size without compression, and more bones than the kit.

**Cause.** "Compiled" says only that the graph is legal. The hang came from a graph with one pin for the levels where the meshes had five. The other three are defaults of the engine that no message names.

**Fix.** One pin for each level of the kit. The hang is gone; the levels, maps and bones are the next work and are found only by the comparison below.

**Check.** The one above, inside the command that builds the object, not by hand.
