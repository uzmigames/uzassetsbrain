<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "bake-loose-plate-in-front-is-a-miss",
 "title": "A loose plate hanging in front of another piece catches the bake ray: count it as a miss, by the material of the piece",
 "stages": [
  "bake"
 ],
 "archetypes": [
  "serpent"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "texels whose baked material ID differs from the material of their own low part, in patches wider than the slip of a border (4 px at 4096)"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "close picture of every soft piece under a hard edge (gum, skin under a roof) with the first paint or the ID map on it"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-23"
}
LESSON_JSON_END -->
# A loose plate hanging in front of another piece catches the bake ray: count it as a miss, by the material of the piece

**Symptom.** The bake of a serpent with stone-like plates passed its gate with 99.93 % of the rays on target. The first paint showed a grey patch of plate in the middle of the wet gum.

**Cause.** The plates hang less than 3 mm in front of the gum and the skin, closer than the shortest ray distance. The ray of the gum hit the plate first and brought back its colour ID, its relief and its shadow. It is a hit, so the hit rate cannot show it: 27.8 cm2 on the skin and 4.7 cm2 on the gums.

**Fix.** The low knows the material of each of its parts. A patch wider than 4 px that brings the plate ID to a part of another material counts as a miss. It is filled from the next pass, or from the nearest texel of its own piece (`Pipeline/creature/uz_compose.py`). The gum came out clean and the hit rate stayed at 99.90 %.

**Check.** Compare the baked ID with the material of the part before the first layer of paint. Narrow lines at the borders are normal slip; patches are not.

**Limit.** One creature. The nearest texel can come from the next island, so three patches of plate (up to 2.5 cm2) stayed on the skin under the edge of the roof.
