<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "painting-material-mask-from-geometry",
 "title": "The material mask comes from the current version's geometry, checked on a lit ID, never from inherited height bands",
 "stages": [
  "painting"
 ],
 "archetypes": [
  "hand-accessory"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "ID render (one flat colour per material) WITH light, front and back, close-up of each fitting: the borders follow the real edge of the part; no teeth, islands or misplaced bands"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "bands measured on the profile of the current low (mean radius per height) and, for one-sided parts, how far they stand out along a fixed axis; the values recorded in the script"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 0,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-10"
}
LESSON_JSON_END -->
# The material mask comes from the current version's geometry, checked on a lit ID, never from inherited height bands

**Symptom.** On a wooden staff with iron fittings, the lower tip of an iron plate was painted as wood, a band of the shaft as hammered iron and the top of a collar as wood.

**Cause.** The masks cut the material at fixed heights inherited from the version before, multiplied by its change of length. The change was not a uniform stretch, and the bands drifted up to 1.5 cm from the real collars. Two more traps:
- What looked like one collar of 9 cm was a leather fringe, an iron ring and the first turn of leather. Only the stretch with the larger radius was iron.
- A plate that exists only on the front moves the measured centre of each section 5-11 mm toward itself and hides in the comparison of radii. Measured along a fixed axis, fitted on the wood just below, it stands out 2.5-3.8 mm and the rest at most 1.8 mm.

**Fix.**
- Bands measured on the profile of the current low, with the values in the code.
- A slanted collar or a riveted plate: the closed outline of the high in the baked normal works as a wall. Regions connected to the wood outside the wall are wood; the rest, outline included, is iron.
- Where wood runs up between metal arms: cut, per 5° sector, at the lowest strong outline of the high, then clean the triangle teeth with a 2.5 mm majority in 3D.

What failed: "it stands out from the wood" as a test for the whole shaft (knots and leather stand out too), and flooding from the outline where plates touch the shaft at less than 1 mm.

**Check.** The lit ID shows the high's outline as a dark line of the normal, and whether the colour stops at it. The flat unlit ID hid a wrong tip.

**Limit.** The bands hold for one geometry. After any change of the low, measure again. Better still, label the high and bake the ID ([painting-material-mask-from-high-thickness](painting-material-mask-from-high-thickness.md)).
