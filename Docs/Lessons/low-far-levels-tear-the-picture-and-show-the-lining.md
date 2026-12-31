<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "low-far-levels-tear-the-picture-and-show-the-lining",
 "title": "Far levels of a merged set: corners take the UV of another island, and the lining comes through",
 "stages": [
  "geometry",
  "uv",
  "engine"
 ],
 "archetypes": [
  "humanoid"
 ],
 "cause": "confirmed",
 "fix": "in-validation",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "share of the area whose UV is stretched against the first level, for each level: under 1 % (it was 10.7 %)"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "share of the area that faces against its normals, for each level"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "each level at its own distance and once near"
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
# Far levels of a merged set: corners take the UV of another island, and the lining comes through

**Symptom.** The farthest level of a merged armour was torn: pieces of other parts stood in the plates. After the cure, dark specks stayed on hip plates and shins in the last two levels.

**Cause.** After the collapse each corner took the UV of the nearest point, which can lie on another island. The specks are the lining, which comes through the plate when both are collapsed to a few triangles.

**Fix.** A corner takes its UV only from the island of its own face: stretched area from 10.7 % to 0.4 %. For the specks, not done yet: the lining and the lapped undersides go before the collapse.

**Also learned.** One engine reads an alpha in the colour picture as holes when it cooks; the glow then has to be a picture of its own. A glow map of 1024 is enough for that and keeps the set inside its memory.
