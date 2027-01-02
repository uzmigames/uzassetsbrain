<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "geometry-shells-over-a-body-get-their-gaps-from-one-line",
 "title": "Shells over a body: one view judges the form, and the second edge of a gap is made from the first",
 "stages": ["geometry", "fit"],
 "archetypes": ["humanoid", "plate-armour"],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {"check": "manual-measurement", "cost": "cheap", "scope": "no open edge, no edge with three faces, no flat triangle, mirror exact, no point of one shell inside another, smallest distance between shells printed"},
  {"check": "visual", "cost": "cheap", "scope": "front, side, back and 32 degrees beside the concept: even strips, round caps, no horn at the armpit"}
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2027-01-02"
}
LESSON_JSON_END -->
# Shells over a body: one view judges the form, and the second edge of a gap is made from the first

**Symptom.** Hard shells cut out of the skin of a mannequin had uneven strips of fabric between them, peaks at the caps, a horn at the armpit and a collar of uneven width.

**Cause.**
- The front and side views of the concept contradicted each other, and their lines were mixed by depth, point by point.
- The two edges of a strip were drawn as two lines, each read by itself.
- A shell climbed into the fold between arm and trunk.
- The collar was cut out of the skin, which has no even distance to the neck.

**Fix.**
- Choose one view as the judge of each form (cap of the shoulder, seam of the thigh: the side) and give way by a few pixels in the other. First ask the skin where a line of one view lies in the other.
- A round cap: few points that read as one calm arc from front, side and back, closed and soft. The view from 32 degrees decides.
- The second edge of a strip is a band of the first: so many millimetres over the skin, from near one point to near another.
- The collar gets a skin of its own (a cone): upper edge a set gap off the neck, lower edge a set width away on the shoulder, for each angle.
- Keep the rim on the side of the limb, outside the fold; rims of arm and flank 15 mm apart under the arm.
- A seam that winds round a limb is two curves, one ending on the other on the hidden side. One closed line gives a V.
- A shell: points at the cut are moved onto the level, the rim is swept in rings, then wall, chamfer and an inner sheet. The cut stays over a third of a cell outside the rim, or it turns ragged and holes appear.
- Look before cutting: a plan picture of the regions on the skin takes seconds, then a coarse trial, then the full build.

Scripts: `lines.py` (rims), `shell.py [torso arms legs fabric] [cell mm] [try]`, `collar.py`, `plan.py`, `shell_check.py`, `beside.py`, `finish.py`.

**Check.** The two above. Measured on one man: shell to shell nearest 1.46 mm, none inside another.

**Limit.** The owner has not accepted the shells. Still open: side view of the deltoid and thigh, cloth of the neck up to .28 mm into the collar at 48 hidden points. Inner sheets as fine as the outer ones cost almost half the triangles for nothing.
