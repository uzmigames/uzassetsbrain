<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "geometry-parametric-shell-construction",
 "title": "Three construction traps in parametric shells and bands",
 "stages": [
  "geometry",
  "low_uv",
  "fit"
 ],
 "archetypes": [
  "plate-armour",
  "shoulder-accessory"
 ],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "medium",
   "scope": "exact intersections against the whole support, including large triangles cut by the radius and parts outside the selection"
  },
  {
   "check": "visual",
   "cost": "medium",
   "scope": "caps, plates, lines of the bands and rim in clay and close-ups against the reference and the approved support"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-09"
}
LESSON_JSON_END -->
# Three construction traps in parametric shells and bands

**Symptom.** A shoulder pad built by script had caps cutting into the body under it, bands crossing each other and a rim that went into parts it had not been tested against.

**Cause.** Three traps: a fan from the centroid leaves the surface of a curved cap; interpolating parameters between two curves crosses families of lines; a convex hull only pushes away the support that was selected.

**Fix.**
- **Cap:** zip the two borders by their normalized length instead of a centroid fan.
- **Bands:** use a field H = A/(A−B) with the normalized borders at A = 0 and B = 0; the lines are levels of H, and the next border is (1−t)·Aₙ + t·Bₙ = 0.
- **Rim:** take its floor from the whole support, the unselected parts included.

**Check.** Exact intersections against the whole support, then caps, plates, lines and rim in close-ups.

**Limit.** Proven on candidates of one piece. The construction makes a new piece; it never deforms an accepted one.
