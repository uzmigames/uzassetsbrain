<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "low-one-lod-maker-per-level",
 "title": "No LOD maker wins on every level: name one per level instead of loosening the limit",
 "stages": [
  "engine",
  "export"
 ],
 "archetypes": [
  "tailed_biped",
  "winged_biped",
  "quadruped",
  "hexapod",
  "serpent"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "engine_export_stage.py lods: triangles under the target and largest distance under the limit of each level"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 5,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-22"
}
LESSON_JSON_END -->
# No LOD maker wins on every level: name one per level instead of loosening the limit

**Symptom.** The export of a creature failed on LOD1 alone: 8.6 mm away from the LOD0 where 7.2 mm is the limit. Every other check of the stage passed.

**Cause.** The two makers fail at opposite ends. `simplify` (UzToolbox) follows the surface closely and gets stuck when many triangles have to go, because the locked seam corners add up. `collapse` always reaches its target, but its vertices are a subset of the LOD0's, so on the gentle first level it is the less exact of the two.

| Level (LOD0 57,680 triangles) | `simplify` | `collapse` |
|---|---|---|
| LOD1 | pass, 28,828, 6.4 mm | fail, 8.6 mm |
| LOD2 | fail, stuck at 23,908 | pass, 14,420, 12.1 mm |
| LOD3 | fail, stuck at 23,024 | pass, 7,210, 15.9 mm |

**Fix.** `Pipeline/engine/engine_export_stage.py --lod-route simplify,collapse,collapse`: one maker per level. No limit and no target is loosened.

**Other cases.**
- **`simplify` never works:** one UV island per physical part, 49 in all; it stopped at the seams on all three levels, `collapse` passed on all three.
- **The target is what fails:** a last level failed at 12.5 % and at 13 % by a single extra pair of overlapping UV triangles; 14 % passed. When a level fails by one or two pairs, try the ratio in steps of one point first.
- **The limit is what is wrong:** it is a share of the height. A worm 0.25 m high and 1.17 m long got 2.5 mm at 1 %, only 0.21 % of its length; for a standing creature the same 1 % is about 0.46 % of its longest side. With 2.5, 5 and 7.5 % of the height and `collapse` on every level it passed. Compare the limits as a share of the longest side before the stage opens.

**Check.** Run both makers on the frozen low before the stage opens, so that no attempt of the stage is spent on it.
