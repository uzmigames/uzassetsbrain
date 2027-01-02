<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "geometry-smoothing-a-finished-mesh-needs-points-that-move-freely",
 "title": "To iron a finished game mesh, points move freely, not only along the normal, and a second pass gives the volume back",
 "stages": ["geometry", "low_uv"],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {"check": "manual-measurement", "cost": "cheap", "scope": "triangles turned over and folds against the input, mean turn between neighbours, volume before and after, largest move of a border"},
  {"check": "visual", "cost": "cheap", "scope": "near, side light: wrinkles gone, large folds and outline kept, straps and buckles not sunk"}
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2027-01-02"
}
LESSON_JSON_END -->
# To iron a finished game mesh, points move freely, not only along the normal, and a second pass gives the volume back

**Symptom.** Smoothing the wrinkles of finished trousers (13 pieces, uneven triangles) tore the surface: 644 triangles turned over and 613 folds at 80 rounds, from 102 folds before.

**Cause.** A point that may move only along its normal cannot get out of the way of its neighbours where triangles are small and uneven; they cross.

**Fix.** The points move freely. Two passes of the filter (smooth, then give the volume back), with a stop before a move would turn a triangle over.

| 80 of... | Mean turn | Turned over | Folds |
|---|---|---|---|
| input | 20.4 | | 102 |
| along the normal | | 644 | 613 |
| free | 11.2 | 0 | 80 |
| free, 100 rounds | 9.0 | 0 | 34 |
| another ironing tool | 9.6 | 145 | 86 |

Command: `form.even --whole --along free` (`--along normal` stays the default). Proof script: `proof.py`, picture `sheet.py`.

**Check.** The two above.

**Limit.** At 40 the wrinkles are still there; at 80 straps sink in and buckles get thin, so they stay out of the region. Borders are not held: up to 3.8 mm. Judged by the maker only; writing the result back into the game file is not built yet.
