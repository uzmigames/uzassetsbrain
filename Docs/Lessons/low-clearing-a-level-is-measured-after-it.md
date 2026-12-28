<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "low-clearing-a-level-is-measured-after-it",
 "title": "The step that clears a level of detail makes faults of its own, or fails without a word: count again after it, before the level goes live",
 "stages": [
  "low_uv",
  "tooling"
 ],
 "archetypes": [
  "quadruped",
  "plate-armour",
  "cloth-tunic"
 ],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "pixels of skin or underside that show through, per piece and level, after the clearing and beside the count before it; a piece that got worse anywhere keeps its older level"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "the build stops when the clearing of any piece ended with an error or wrote no file newer than its input"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-28"
}
LESSON_JSON_END -->
# The step that clears a level of detail makes faults of its own, or fails without a word: count again after it, before the level goes live

**Symptom.** Three on one mount.
- Neck mail, clean before the step, showed a patch of 84 px of skin at LOD1 after it.
- The pommel of a saddle got worse in a place that the count of undersides does not see (27.5 px).
- For half a night the lining of a skirt showed at LOD2 as if no clearing existed. None did: every run had failed.

**Causes.**
- A lift moves points that also hold a neighbour's border. What lies on the lifted piece is not told.
- The check ran after the levels had gone live.
- A function had been split in two and the import stayed in the first half. The error went to a log, and the build took the uncleared level.

**Done by hand, piece by piece.** A rule for the piece names the parts that keep the place they had before the clearing, or takes another level as its start. The pommel went from 27.5 to 6.5 px; the neck mail from 84 to under 2.5 px, measured in a trial and not yet looked at in a picture.

**Fix, proposed and not built.** The count runs in the build, after each clearing and before anything goes live, on the same views as before it. A piece that is worse anywhere is refused and keeps the level it had. An error in the clearing ends the build; here it still prints one line, and the build takes the uncleared level.

**Check.** Two numbers for each piece and level, before and after. And the date: a cleared file has to be newer than what it was made from.

**Limit.** Pixels are counted from a few views and poses. The eye still goes over each level once, near and in a gait.
