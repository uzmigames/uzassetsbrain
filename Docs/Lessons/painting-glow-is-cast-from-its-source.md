<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "painting-glow-is-cast-from-its-source",
 "title": "A painted glow asks what sees the fire, not what is near it; and a thin rib takes its ID from its shape",
 "stages": [
  "regions",
  "bake",
  "painting"
 ],
 "archetypes": [
  "quadruped"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "the Emissive map on the model alone, from outside: no light on skin that does not see the source"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "texels of each region on the left against the right half"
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
# A painted glow asks what sees the fire, not what is near it; and a thin rib takes its ID from its shape

**Symptom.** The paint of a creature with a fire inside its ribs had passed its gate. In Unreal there was orange light on the neck and the flank, outside the rib cage, and bands of fire and grey along the ribs. One half of the fire was a dark brown hole.

**Cause, three of them.**
- The glow mask fell off with the distance to the core, so it lit skin on the other side of the wall.
- The ID bake from the face of a thin rib hits what lies behind it: the fire, a plate, the flank.
- The regions had labelled one half of the cavity as skin: 274,309 texels of fire on one side, 144,282 on the other. Nobody had compared the sides.

**Fix.** Glow: from each texel to the visible core, with the walls in between blocking it. ID: cavity and ribs labelled from their 3D shape, not from the ray.

**Check.** Before the first layer: left against right for each region, and the ID on the model from the side. After it: the Emissive alone.

**Limit.** Correct the ID first and paint once. A repair made on the exported maps leaves a paint project that no longer gives the delivered maps.
