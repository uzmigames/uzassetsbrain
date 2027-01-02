<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "fit-a-strap-on-feathers-presses-them-in-its-own-coordinates",
 "title": "A saddle on a soft coat is two things, its parts and the coat twice; straps press the coat in their own coordinates, over a long way",
 "stages": ["fit"],
 "archetypes": ["quadruped", "leather-strap-belt"],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {"check": "manual-measurement", "cost": "medium", "scope": "points of the coat above the underside of the leather inside its outline: none; then near views above the strap, at the rings and under the brisket"}
 ],
 "rule": null,
 "sources": [],
 "recurrences": 2,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2027-01-02"
}
LESSON_JSON_END -->
# A saddle on a soft coat is two things, its parts and the coat twice; straps press the coat in their own coordinates, over a long way

**Symptom.** A breast strap was laid on the feathered breast of a mount. It lay in a trough, the feathers above it stopped too short, and the pressed ones were crumpled.

**Cause.** Each point of the coat was moved by the nearest point of the skin. Neighbouring points of one feather found different places on the skin and went different ways. The strap itself had been laid at the height of the skin, not of the coat, which stood 47 to 78 mm higher.

**Fix.**
- Lay the strap on the smoothed height of the coat, a part of the way down (.84 of it at the upper strap, .55 at the lower one), as a taut line.
- For each leather use its own coordinates: along the strap, across it, height over its underside. A point of the coat keeps its place along and across; only its height is pressed, and softly, so the order of the layers stays.
- Let the press fade over a long way beside the strap. All leathers press the unpressed coat, the strongest counts; a last pass clips what is left.
- The leather stays a part of its own and the unpressed coat is kept, because the coat is pressed again after every change of the leather.

**Check.** Count the points of the coat above the leather, then look near, where feathers are longest and where two straps meet.

**Limit.** Not finished: feathers 110 to 200 mm high still bend steeply above a ring and beside the pommel, and a few that hung free are folded flat. Cloth under a belt is another case: [fit-a-garment-pressed-under-another-is-pressed-as-one-cloth](fit-a-garment-pressed-under-another-is-pressed-as-one-cloth.md).

**A saddle is delivered as two things.** Its parts (seat, flaps, pad, tree, girth, straps, irons, thread: 14 nodes, 10.7 million triangles) and the coat twice: pressed as it lies with the saddle on (5 nodes, 14.2 million), and full, as it is without it. The pressed part stands in the place of the part of the same name only while the saddle is on. Feathers are bent, not cut; those covered over 90 % are left out. Each pose of the animal wants its own pressed coat: after the wings were spread, the coat of the standing pose no longer fitted. Scripts: `saddle.py` (writes both files), `saddle_coat.py` (pressed coat of another pose), `saddle_gap.py [mm]` (what stands near the saddle). Check: both files listed in the handover, and one picture with and one without the saddle.
