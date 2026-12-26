<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "rig-feathered-wing-exists-twice",
 "title": "A feathered wing that is folded most of the time exists twice: a shut one and an open one",
 "stages": [
  "geometry",
  "rig"
 ],
 "archetypes": [
  "winged_biped"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "the creature in the pose it has most of the time, before the low is accepted; count, distance and UV say nothing about a pose"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-26"
}
LESSON_JSON_END -->
# A feathered wing that is folded most of the time exists twice: a shut one and an open one

**Symptom.** The wings were generated straight and open, as the rest pose wants. Folded for the standing bird they gave a square, torn patch on the flank. The low had passed every automatic check.

**Cause.** A real wing folds over itself in three layers. A surface with one skin cannot do that, and no weights repair it.

**Fix.** Two wings on each side. The shut one is a closed shell of its own (rows of coverts, long feathers, tips) and is what one sees when the bird stands, walks and lies. The open one is a closed piece cut off at the shoulder; while the wing is shut it lies inside the body, and for flapping the two change places. The body is closed where the wing was cut away. 54 minutes of work.

**Limit.** For wings of feathers. A wing of skin folds: [geometry-wing-is-one-sheet-per-gap](geometry-wing-is-one-sheet-per-gap.md), [rig-lay-the-wing-fold-out-as-angles-first](rig-lay-the-wing-fold-out-as-angles-first.md).
