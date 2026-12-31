<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "high-remesh-leaves-steps-like-contour-lines-on-thin-sheets",
 "title": "The remesh after the generator leaves steps like contour lines; each point goes back to the raw surface",
 "stages": [
  "geometry"
 ],
 "archetypes": [
  "humanoid"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "smooth leather or plate of the cleaned high, near, in grazing light, beside the raw mesh of the generator: no lines like those of a map"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "share of points on a false inner skin and the distance moved, both printed; over two cells nothing is moved"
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
# The remesh after the generator leaves steps like contour lines; each point goes back to the raw surface

**Symptom.** A cleaned high of a boot showed fine parallel steps on its smooth leather. The raw mesh of the generator was smooth there.

**Cause.** The cleaning step builds the mesh again from cells. Where the raw mesh is a single sheet, not a closed wall, the new surface wraps it on both sides and snaps to the cells; smoothing does not reach the steps without melting the detail.

**Fix.** The triangles stay. Every point goes along the normal to the raw surface, weighted over its eight nearest raw points, those of a wall round the corner left out. Points of the false inner skin go inward by one and a half cells. It takes about 12 seconds.

**Not the cure.** More smoothing, or more cells: the first eats stitches and edges, the second only makes the steps finer.
