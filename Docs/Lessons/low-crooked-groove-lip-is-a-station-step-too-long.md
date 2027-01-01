<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "low-crooked-groove-lip-is-a-station-step-too-long",
 "title": "A crooked lip at the end of a groove is cured by closer stations, not by single points set off the rows",
 "stages": [
  "low_uv"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "first triangulation, before any refinement: count the edges that leave the profile of the groove by more than the limit and say where they lie; a heap at one line end means stations too far apart there"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2027-01-01"
}
LESSON_JSON_END -->
# A crooked lip at the end of a groove is cured by closer stations, not by single points set off the rows

**Symptom.** The low of a body with seams was clean along its grooves, but where one line ran out beside another at a slant its lip was broken for 2 to 3 cm, with dark specks in low light.

**Cause.** The line, the surface and the rows of points beside the groove were all regular. The stations along the line stood 5 to 6 mm apart. In the sharp wedge between the two lines the triangulation then drew edges from one side across the bed of the groove to the other: 11 of the 14 edges of the foot that left the profile by more than 0.8 mm lay there. The loop that refines the mesh cured each of them with a single point in the middle, off the rows. About 8 such points made the lip crooked. The first guess, rows running together in the wedge, was wrong.

**Fix.** The short step of the stations (2.6 mm) is kept as far as the two lines run close beside each other (here 24 mm, then growing until 40 mm), not only at the tip (8 to 22 mm before). Half of the bad edges are then never made, the rest lie at the very tip, and the rows run through. Cost: 564 triangles for both feet.

**Check.** Draw the edges of the mesh at every line end, before and after the refinement. Rows that run side by side to the tip are right; a point that stands between two rows is a patch on a step that is too long.

**Limit.** Proven on one body, at the feet. A tiny dark corner at the very tip remains, seen only at 10 cm wide.
