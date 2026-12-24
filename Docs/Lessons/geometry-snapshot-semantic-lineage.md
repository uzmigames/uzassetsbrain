<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "geometry-snapshot-semantic-lineage",
 "title": "A frozen snapshot does not make the shape correct",
 "stages": [
  "geometry",
  "qa"
 ],
 "archetypes": [
  "hand-accessory"
 ],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "medium",
   "scope": "the origin of each protected region or point, traced to an identified source and to its meaning in the reference"
  },
  {
   "check": "visual",
   "cost": "medium",
   "scope": "intentional openings and the volume of the region named in the native reference before a snapshot becomes the target"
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
# A frozen snapshot does not make the shape correct

**Symptom.** Every rebuild of a staff head kept the same box-shaped shelf, although the reference shows none.

**Cause.** 89 border points were protected as if they were the truth. Traced back, 37 of them had already been moved, by up to 2.2 mm, by an earlier deformation step, and two of the protected faces belonged to another part.

**Fix.** Before freezing a border, trace at which step each point got its place, to which region it belongs and what the reference shows there. If the frozen part is itself what has to be repaired, say so and open its border.

**Check.** The origin of each protected region or point, and its meaning in the reference.

**Limit.** A mask, a generated origin and a frozen version are evidence of history, not of truth.
