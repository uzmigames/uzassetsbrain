<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "low-seam-strips-share-one-edge-field",
 "title": "Seams of an armoured low are measured from the edge of the strip, and all strips share that one measure",
 "stages": [
  "geometry",
  "low_uv"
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
   "scope": "every place where a seam ends in another or turns a corner, by itself, 26 cm wide, in clay with a low lamp from the left and again from the right, before the low is called good"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "turn of the drawn seam lines over 4 mm: nowhere more than about 20 degrees outside a corner that was drawn; depth asked for against depth of the mesh at the middle of every edge: under 1.5 mm"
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
# Seams of an armoured low are measured from the edge of the strip, and all strips share that one measure

**Symptom.** A new low with plates and even seams looked clean from two metres. Up close, where seams met: plate corners as sharp as a knife, small notches in the rim opposite, and a pinched knot where a fine seam ran into a wide one.

**Cause.** Each seam pressed its own strip into the body, measured from its middle line, and the deepest won. Strips of one width then meet as sharp T-junctions, the end of a seam pokes through the far rim of the one it ends in, and a fine strip reaches a wide one with its own, shallower bed. Three smaller causes looked the same: a kink of 20 to 70 degrees in a drawn line where its end had been led into the next one; an edge between bare cloth and plates, which has no width and so cut the strip off right at its mouth; and a depth spread "along the skin" that leaked across a strip to the plate behind it.

**Fix.** One function for the whole body gives the distance to the nearest EDGE of a strip, and depth, rows of points and mesh all follow from it:
1. Where two edges make the corner of a plate, their distances are joined by a round corner (8 mm between wide seams, 4 mm where a fine one takes part).
2. A seam that ends in another has no say beyond the middle of that one. Where it ends at a mere edge, it runs on 3 mm.
3. A fine strip takes the depth of the wide one within 6 mm of its rim, so it ends on the rim.
4. The drawn lines are smoothed once more after their ends are led into each other.
5. Where the flat triangle misses the asked depth, a point is added at the kink of the profile, not at the middle of the edge.
6. The left half is the right half copied, points and triangles, not computed again.

**Check.** Every junction by itself in clay, 26 cm wide, a low lamp from the left and then from the right: a fault that one lamp hides the other shows. Beside it two numbers: the turn of the lines over 4 mm, and the depth of the mesh against the depth asked for at the middle of each edge.

**Limit.** The sizes are those of a figure of 1.83 m with main seams of 9 mm and fine ones of 3.2 mm. Corners rounder than the plate is wide eat the plate. Widening the mouth of the fine strips as well made small lumps where three seams meet close together, and was taken out again.
