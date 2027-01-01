<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "engine-hidden-skin-is-asked-limb-by-limb",
 "title": "Which skin a garment hides is asked limb by limb",
 "stages": [
  "engine"
 ],
 "archetypes": [
  "humanoid"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "two tubes side by side as legs, each in a wider tube as a boot: every point of the middle of both legs counts as covered"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 2,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-31"
}
LESSON_JSON_END -->
# Which skin a garment hides is asked limb by limb

**Symptom.** On a dressed figure in the engine the skin came through the armour in ragged patches: inner calves, ankles, the ribs under one arm. It looked like a bad fit.

**Cause.** The picture of hidden skin was made by looking at the garment from many sides and asking if it lies close to the skin. A depth picture knows only the first surface on each way. From the inner side of a calf the first surface is the other boot, from the ribs it is the sleeve, so the plate that really covers the skin was never seen and the skin counted as open.

**Fix.** The garment is divided by limb (each leg, each arm, the trunk), each has its own depth picture, and the skin is covered on a way when any of them lies close by. On the first set the hidden share of a whole dressed body went from 86 to 100 percent.

**Two smaller ones of the same kind.** The engine reads the picture at the corners of a face, which lie on the border of a UV island: let the hidden part run some pixels into empty space. Teeth and eyes are loose small pieces that share the UV place of the scalp: a rule that hides small islands must take only those that hang on hidden skin, or it cuts holes in the head.

**Check.** The one above, as a unit test: it fails on the old way and passes on the new one.

**Came back in the preview program** (2027-01-01). It took the open skin from the cut of the fitting, which had kept both knees and the soles for the same reason: 4584 of 4621 triangles at the knee had cloth over them, and in a low stance the body came through the trousers and the toe of the boot as pale patches. The set now names the heights at which its clothes are closed all round, and the body is left out there. Check: look at the bent knee and the toe of the back foot in the lowest stance, and at the soles in a run for holes.
