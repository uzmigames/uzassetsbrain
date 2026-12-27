<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "low-level-close-up-slits-and-black-patches",
 "title": "A level of detail with light slits or black patches: steep slivers and undersides that came through",
 "stages": [
  "low_uv",
  "engine"
 ],
 "archetypes": [
  "tailed_biped",
  "winged_biped",
  "quadruped",
  "hexapod",
  "serpent"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "every level against LOD0: area of triangles thinner than a tenth of their length that stand more than 30 degrees off the surface, and area seen from behind where LOD0 shows a front; both near zero"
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
# A level of detail with light slits or black patches: steep slivers and undersides that came through

**Symptom.** Two faults that every measure of distance let pass, both seen only when a level is looked at from near: a thin bright line in a shadow (under the jaw, at the corner of the mouth), and black holes in cloth and leather flaps, worst at the last level.

**Causes.** They look alike and are not the same.
- **Slit:** one triangle a few millimetres high and some centimetres long that stands steeply between good neighbours. It lies within the limit of distance, but it is lit by its own direction and shines.
- **Black patch:** no hole. A slab (cloth, flap, blanket) has a painted top and a dark underside a few millimetres apart. The collapse moves the two sides independently, and a step that lifts a piece off the body lifts the underside more than the top, so the underside comes through.

**Fix.**
- The collapse refuses a step that leaves a thin triangle steeper to the surface it came from than before: `Pipeline/engine/lod_collapse.py`, `slit`. The triangle counts stay the same.
- A piece is lifted off the body by what its outer side needs, and an underside that lies over its top afterwards goes back under it: `Pipeline/creature/level_clear.py`, `tucked`. The two sides are paired on LOD0 and by the direction they look to; by place alone a strap is paired with the slab it lies on and is pushed out of shape.
- A lift is taken from the level as it was made, never on top of an older lift.

**Not solved yet.** The refusal of slits is proved. The lift by the need of the outer side is not: it cured the undersides, but a cloth was lifted and the flap that lies on it was not, so the cloth covered the flap at the last level. What lies over another piece on LOD0 has to be lifted at least as much as that piece.

**Check.** Look at every level from near and not only at the size where it takes over: whoever opens the list of levels does so too. Then count both areas against LOD0, and count where one piece shows in the place of another: the count of undersides does not see that.
