<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "bake-low-under-half-the-thickness-meets-the-underside",
 "title": "The low of a thin sheet must lie nearer to its face than to its underside, or the bake misses",
 "stages": [
  "bake",
  "low_uv"
 ],
 "archetypes": [
  "quadruped",
  "cloth-tunic",
  "leather-strap-belt"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "medium",
   "scope": "before the bake: rays from samples of the low along its normals at the high; the share whose nearest crossing shows its back, by part"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "after a failed hit check: missed texels by part, then rays from missed texels of the worst part: what lies nearest, how far, face or back"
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
# The low of a thin sheet must lie nearer to its face than to its underside, or the bake misses

**Symptom.** A set of horse cloths failed the hit check of its bake: 98.72 % against a floor of 99.5 %, 119,902 texels without a hit. Nine tenths of them lay on four hanging cloths 3.4 mm thick, a neck cloth, a silk ribbon and a strap; in the maps they were dark smudges where the cloth folds over the croup and a blot of 2 cm on a leather flap.

**Cause.** The baker takes the crossing of the high that lies nearest to the face of the low within its span, and a crossing that shows its back is a miss. A face of the low is a chord: over the ridge of a fold it sinks into the cloth. With faces of 4 cm over ridges of about 2 cm radius the chord sinks by millimetres, more than half the thickness, and then the underside is the nearer skin. Rays cast from the missed texels of one cloth said so: nearest crossing the cloth's own underside in 87 %, 0.4 mm inward in the middle, its own face 5.3 mm outward. On the flap two large faces spanned a local bulge of the surface it lies on, 5 to 10 mm under the high.

**Fix.** Three steps, in this order of cost. The grid of the low follows the folds: fine across them (2 cm), long along them (6 cm). The face of the low is lifted off the cloth by half its thickness, falling to nothing over the last 12 mm before the border, so a chord may sink that much more and no triangle is spent. Only then an edge whose middle still sinks by more than a third of the thickness plus the lift gets a point, measured with its sign: a ridge counts for the face, a valley only where the underside is seen as well. The first attempt, splitting every edge that left the cloth by a third of its thickness, cured it on paper and doubled the low (39,622 to 79,212 triangles; a bow went from 1,789 to 11,495). With these three steps the same set went from 39,622 to 48,956 triangles and its low lies 1.9 mm from the high at the 95th percentile. The bake of this low passed with 99.66 % (floor 99.5 %; the low before it 98.72 %), and the smudges over the croup and the blot on the flap are gone.

**Check.** Before the bake, cast rays from the low at the high and count by part how often the nearest crossing shows its back. After a failed hit check, the count of missed texels by part comes first, then rays from the missed texels of the worst part. The distance from the low to the nearest point of the high does not see this fault: it was 1.7 mm at p95.

**Limit.** The underside of a cloth that is baked at a third of the density keeps its misses in the valleys; they were not looked at. After the cure one dark streaky patch of 2 to 3 cm was left on a leather flap, under a plate; its cause was not looked for. A relief that stands 3 mm over a cloth of 3.4 mm has the same fault without any fold, and the lift cures that too.
