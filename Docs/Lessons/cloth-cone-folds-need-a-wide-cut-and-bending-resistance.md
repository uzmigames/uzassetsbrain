<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "cloth-cone-folds-need-a-wide-cut-and-bending-resistance",
 "title": "Cone folds need a wide cut at the hem, few starting folds and bending resistance; then look at every free edge",
 "stages": [
  "geometry"
 ],
 "archetypes": [
  "cloth-tunic",
  "quadruped"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "folds counted and their depth measured by height: the depth 45 cm over the hem is at least half the depth at the hem"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "after a change of the cut: every free edge (the gap between two cloths, a slit, the hem against the legs), not only the folds"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-27"
}
LESSON_JSON_END -->
# Cone folds need a wide cut at the hem, few starting folds and bending resistance; then look at every free edge

**Symptom.** Two hanging cloths of a horse read as boards beside the picture, which had few cones that open toward the hem. Measured: three folds 9.6 cm deep at the hem that fell to 3.5 cm at 45 cm over it.

**Cause.** The cut was narrow (a third more than the body at the hem) and the cloth had almost no bending resistance, so the solver gave many shallow waves that died out upward.

**Fix.** Cut 60 to 70 % wider than the body at the hem, begin with four or five folds, and give the cloth body (a bending resistance seven times the default here). Result: 11.8 cm at the hem and 6.5 cm at 45 cm. Twice that resistance changed nothing more.

**Check.** Count the folds and measure their depth at the hem and 45 cm over it. More fullness moves every free edge: here the gap between the two cloths at the belly got narrower (43 cm to about 30) and a slit for the tail wider (8 cm to 17 to 20), so each free edge is looked at after a change of the cut.

**Limit.** One solver and one weight of cloth; a lighter cloth will want other numbers.
