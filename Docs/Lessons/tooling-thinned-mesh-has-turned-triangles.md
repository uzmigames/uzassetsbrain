<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "tooling-thinned-mesh-has-turned-triangles",
 "title": "Black dots on a thinned high: the thinning turned small triangles over in the narrow folds",
 "stages": [
  "high",
  "tooling"
 ],
 "archetypes": [
  "all"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "test_live.Live.test_a_thinned_fold_has_no_triangle_turned_over",
   "cost": "cheap",
   "scope": "python -m unittest discover -s Pipeline/production/tests -p test_live.py; at most 2 % of the triangles of a finely folded sheet may look against their surface"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 2,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-28"
}
LESSON_JSON_END -->
# Black dots on a thinned high: the thinning turned small triangles over in the narrow folds

**Symptom.** A high of many millions of triangles is made lighter for the viewer. On the grey clay stand small black dots, most of them in folds and at the edges of plates. They look like holes or dirt in the sculpture.

**Cause.** The quick thinning joins all corners that lie in one small cube. In a fold narrower than the cube a triangle can come out with its corners in the opposite order. It then looks inwards, and the viewer draws it black. On one head it was 12,336 of 611,962 triangles.

**Fix.** Keep, for each new corner, the sum of the directions of the old triangles round it. A new triangle that looks against that sum gets two corners exchanged. 118 were left on the same head, not seen by eye.

**The same black from another side.** Tubes made by script, such as the clay mass of hair, can be wound inside out as a whole: they are drawn as dark strips that look like cracks or bald gaps. The sign of the volume of one closed tube tells it; negative means that every triangle is turned.

**Check.** Before a high is repaired for dots, look at the same place on the mesh that was not thinned. Dots only on the light copy belong to the thinning, and the sculpture is left alone. Dots on both are turned triangles or pin holes of the high itself, and they are closed in its cleaning.

**Second time, 2026-12-31.** A set of armour was laid on its figure on copies thinned for measuring, and the same copies went into the viewer: 3.0 % of the inner edges had two triangles facing against each other, against 0.3 % in the high itself, and the owner took the torn helmet for a bad low. What somebody looks at is made by collapsing edges by their quadrics (0.02 to 0.3 %, about a minute for three million triangles, kept under the checksum of the mesh); the quick thinning is for measuring only. The program that writes the viewing copies now counts the torn edges and names every piece over 1 %. One near picture of one piece before the entry is shown. Collapsing by quadrics alone was not enough: 0.14 % torn edges on a smooth breastplate were still some hundred black specks. The fix above, two corners exchanged in every triangle that looks against the surface round it, is run on every viewing copy as the last step (0.14 to 0.01 %); only then the near picture was clean.
