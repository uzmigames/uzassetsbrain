<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "geometry-band-offset-straight-down-from-a-steep-edge-is-squeezed",
 "title": "A band drawn at a fixed drop under a curved edge is squeezed where the edge is steep; measure it square to the edge",
 "stages": [
  "geometry",
  "bake"
 ],
 "archetypes": [
  "leather-strap-belt",
  "quadruped"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "width of every band that follows a curved edge, measured square to the band at the steepest place of the edge: at least four texels"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "the baked ambient occlusion of the ends of an arched panel, enlarged: specks on a line that follows the edge"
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
# A band drawn at a fixed drop under a curved edge is squeezed where the edge is steep; measure it square to the edge

**Symptom.** Black specks on the two sides of the high back of a saddle, in the baked ambient occlusion and as dots in the material map. They were no missed texels: the island had ten.

**Cause.** The inner field of the panel was drawn as the height under the top edge minus 30 mm, straight down. The top edge is an arch; towards its ends it falls steeply, and a distance measured straight down is there several times the distance measured square to the edge. The braid on the border of the field, 9 mm wide by that measure, was about 1.5 mm wide in space: its plait and the groove beside it changed within one or two texels. Located in space, 134 of the dark spots lay on that thin line 30 mm from each end; the rest lay under nails and along a cord, where they belong.

**Fix.** The field keeps its distance square to the edge: the edge is sampled as points, and the distance of a pattern point is the distance to the nearest of them. The band then has one width all the way round. In the bake after it the specks are gone.

**Check.** Measure the width of a band square to itself at the steepest place of the edge it follows. In the bake, enlarge the ends of every arched panel.

**Limit.** A second panel of the same saddle, with a flatter arch, keeps the old measure. The same bake shows four dark dashes of about 3 cm on a braid of that saddle; whether they come from this was not looked for.
