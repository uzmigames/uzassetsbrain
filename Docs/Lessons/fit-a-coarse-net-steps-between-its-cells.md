<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "fit-a-coarse-net-steps-between-its-cells",
 "title": "A grid of small creases on a fitted garment: the coarse net that carried it stepped between its cells",
 "stages": [
  "fit"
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
   "scope": "per fitted piece, triangles whose normal turned over against the piece before the fit, printed by the fit itself, before and after the move is evened"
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
# A grid of small creases on a fitted garment: the coarse net that carried it stepped between its cells

**Symptom.** A quilted coat was put on a wider body by a coarse net of nodes (cells of 3 cm). Afterwards chest, back and lower sleeves carried a grid of small creases at the width of a cell, crumbs along the quilting and at the buttons, and dark specks at elbow and cuff in the viewer.

**Cause.** Each point of the garment moves with the cells round it. Where a point changes from one cell to the next the move is not continuous: two points 0.7 mm apart get moves that differ by a fraction of a millimetre to more than a millimetre, and a triangle that small turns over. Counted against the piece before the fit: 15,446 of 2,998,932 triangles turned over.

**Fix.** The move is evened out over the cloth, not the cloth itself: the difference between the fitted and the unfitted place of every point is averaged with its neighbours along the mesh (200 rounds, about 5 mm each way), then added to the unfitted piece again. The folds of the garment are in the unfitted piece and stay as they were. After it 1,965 turned triangles.

**Check.** The fit prints the turned triangles before and after. Then the piece near in raking light: the grid is seen there before any count is.

**Where it stops being true.** A garment that must change its shape within less than the evened width (a cuff drawn in over one centimetre) loses part of that move: do such a step after the evening. What is left turned after it belongs to the generated piece, not to the fit.
