<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "rig-a-flyer-is-delivered-spread-with-its-joints-in-a-file",
 "title": "A flying animal is delivered with wings spread flat and tail straight, joints and axes in a file, and the points are fixed before the mesh",
 "stages": ["references", "geometry", "rig"],
 "archetypes": ["quadruped", "winged_biped"],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {"check": "visual", "cost": "cheap", "scope": "before the high is handed over: wings open, tail straight, and a fold tried to half and full from the joint file"},
  {"check": "manual-measurement", "cost": "medium", "scope": "what the change of pose left untouched is the same to the bit; crossings of the flight feathers counted beside the folded source"}
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2027-01-02"
}
LESSON_JSON_END -->
# A flying animal is delivered with wings spread flat and tail straight, joints and axes in a file, and the points are fixed before the mesh

**Symptom.** The high of a flying mount was sculpted standing with folded wings and a hanging tail. The rig could not be built on it, and wings and rear had to be made again. The owner: "flying animals are normally made with the wing open, to make the rigging easier later".

**Cause.** The pose of the concept was taken as the pose of the model. A rest pose for a rig is another thing.

**Fix.**
- Plan the rest pose before the high: wings spread nearly flat (5 degrees over the level, joints in one plane, elbow 17 and wrist 18 degrees of bend), tail straight to the back.
- Fix shoulder, elbow, wrist, end of hand, wing tip, tail line and one axis per joint **before** the mesh. The rig is then built while the feathers are still being made.
- Hand them over as a file (`joints.json`), in the coordinates of both programs, both sides. Axes of the right side are mirrored and turned round, so one positive angle folds both wings.
- Put into it how far each flight feather turns round its root when the wing shuts, and the order child before parent (hand, forearm, arm).
- Name the border of the change, so that low, UV and bake before it stay valid.
- A coat pressed under a saddle belongs to one pose; press it again for the new one.

Scripts: `pose.py`, `wing_build.py`, `root.py`, `coat.py`, `joints.py` (writes the file and the fold picture), `checks.py`.

**Check.** The two above. Here: span from 4.41 to 6.77 m, trunk before the border unchanged in 451,600 points, fold tried at shoulder 55, elbow 140, wrist 150 degrees.

**Limit.** The fold was tried with plain blades for the flight feathers, not with coverts, body or saddle. No clip has been played on it. For the two shapes of a wing in the game: [rig-feathered-wing-exists-twice](rig-feathered-wing-exists-twice.md).
