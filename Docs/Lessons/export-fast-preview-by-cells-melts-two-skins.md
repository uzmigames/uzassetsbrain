<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "export-fast-preview-by-cells-melts-two-skins",
 "title": "Black patches and crumbs on a garment in the viewer: the fast preview had gathered its two skins into one sheet",
 "stages": [
  "export"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "per piece, edges that carry more than two triangles in the preview against the model, counted by the script that writes the preview; a piece where the fast reduction adds any takes the slow one"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 2,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-31"
}
LESSON_JSON_END -->
# Black patches and crumbs on a garment in the viewer: the fast preview had gathered its two skins into one sheet

**Symptom.** The chest of a closed coat showed black holes along its closing and at both sides, and dark crumbs over the quilting. It read as a broken model or as a missing bake. The model was whole; a clay preview needs no bake.

**Cause.** The preview for the viewer was made the fast way: all points that fall into one cell (2.6 mm) become one point. A garment has an outer and an inner skin, nearer to each other than one cell. Points of both skins fall into the same cell, the two skins become one sheet, and the triangles of the inner skin lie in it with their back to the viewer. Measured on the coat: 63,284 edges that carry more than two triangles in the preview against 1 in the model, and a fifth of what is nearest from the front shows its back. On a hood 30,463. Small solid things suffer too (a buckle, a hanging pouch), only less visibly.

**Fix.** The script that writes the preview counts the edges with more than two triangles before and after the fast reduction. A piece on which the reduction adds even one goes through the slow reduction (edge collapse), which keeps the skins apart: on two pieces it left 7 and 1 such edges where the fast one had made 1,216 and 2,261. The fast way stays for the pieces where it adds none. Showing only the outer skin is the other cure, for a piece that is never seen from inside.

**The slow reduction needs the topology kept.** Quadric edge collapse with its defaults may join points of the two skins where they lie close: fewer such edges than by cells, but dark crumbs up close all the same. Measured on the hood, reduced to 200,000 triangles: 1,151 edges with more than two triangles without the option, 14 with it (the model's own 14), 86 against 94 seconds. On the coat 2,388 without it against 1 in the model. In pymeshlab the option is `preservetopology=True` of `meshing_decimation_quadric_edge_collapse`.

**Check.** The count above, per piece, printed by the export itself. Then the piece near, from four sides, in the viewer.

**Thin plates suffer the same.** A high of some twenty million triangles whose scales are closed plates a few millimetres thick was cut to 900,000 for the viewer: the plates tore and the body looked chewed, while the model was whole. Such a high is shown uncut; a viewer of today carries twenty to forty million triangles. The triangle count that the viewer states is compared with the export before anybody judges the surface.

**Seen again with feathers (2027-01-02).** Thinning a sculpted flying mount to 900,000 triangles for the catalogue tore thin shells and feathers into holes. Show every triangle of such a high, and compare the count in the viewer with the export.

**Where it stops being true.** The share of triangles whose corner normals look away from the triangle is no measure for this by itself: a generated high can carry some before anything is done to it (5 % on the chest and back of the coat here, in tight quilting). Compare with the model the preview was made from, never with nought.
