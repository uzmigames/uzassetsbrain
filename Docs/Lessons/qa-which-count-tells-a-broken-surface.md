<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "qa-which-count-tells-a-broken-surface",
 "title": "Which count tells a broken surface: not the share of triangles with one corner normal looking away",
 "stages": [
  "qa",
  "export"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "per piece against its own model: edges with more than two triangles (none added), open loops (none that the model has not), triangles with all three corner normals away under 0.5 %; then the piece near from four sides"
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
# Which count tells a broken surface: not the share of triangles with one corner normal looking away

**Symptom.** Black patches on a garment in the viewer were to be proved gone by a number: under 1 % of the triangles with a corner normal that looks away from the triangle. The patches were gone and the number stood at 12.9 %.

**Cause.** That share measures how tightly the surface is folded, not whether it is broken. The generated garment carried 4.95 % of it before anything was done to it (10 % on the tightly quilted back, 0.5 % on the smooth arms), 7.1 % after the fit, and the share grows with every reduction because larger triangles meet at sharper angles in the same folds. One corner away is drawn as a slightly darker corner and is not seen.

**What does tell.** Three counts, each against the model the file was made from, never against nought:
- edges that carry more than two triangles: two skins were melted into one sheet (1 in the sound file, 63,284 in the broken one);
- open loops with their length and place: a tear is a loop the model does not have (two loops of 7 and 2 cm at one elbow here);
- triangles with all three corner normals away: a triangle drawn from its back (0.48 % in the sound file; under 0.5 % was kept as the pass).

**Check.** The three counts per piece, then the piece near from four sides: what a count calls sound and the eye calls torn is torn.

**Where it stops being true.** Two skins laid exactly on one another add no edge and open no loop, and flicker all the same: that is seen near, or by the distance between the skins.
