<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "rig-short-cloth-that-flips-every-tick-is-moved-outside-the-small-steps",
 "title": "The hem of a short cloth flips every other tick at a walk and a run: whatever moves its points has to do so inside the small steps",
 "stages": [
  "rig"
 ],
 "archetypes": [
  "cloth-tunic",
  "plate-armour"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "leaps over 30 degrees in one tick, old beside new, each sheet apart, at walk, run, stop, guard and in the saddle: `Pipeline/rig/cloth_leaps.py`"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "every tick of two cycles of the run and of the stop, one picture after the other; not every second one"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2027-01-01"
}
LESSON_JSON_END -->

# The hem of a short cloth flips every other tick at a walk and a run: whatever moves its points has to do so inside the small steps

**Symptom.** A shoulder mantle, cloth held at the neck and lying on the shoulder plates, looked right in every still. Played, its hem turned over and back every other tick, about 300 leaps in 90 ticks of a run.

**Cause.** Its points went along with the plate under them, and were moved the whole way of a tick at once, at its start. The places they are held to and the plates they collide with go that way in the parts of the small steps.
For the first small steps the points were up to 10 cm ahead of both, were pushed out on the wrong side of the plate and pulled back in the next tick. Turning off the lean, the limits or the pull one at a time cured nothing: each of them only answers to the same error.

**Fix.** The way is handed to the solver, which gives an equal part of it in every small step, before the points are held and pushed out. Nothing was damped; the count of the mantle fell to 0 in all five motions.

**Check.** A still and a mean both hide it: what flips every other tick is seen only when every tick is shown, and a sum over all the cloth hides which sheet leaps, so count each sheet apart. Look at one picture of the motion that was counted:
a count "in the saddle" was of a man walking beside the horse, until the picture was looked at. Ticks before the motion (getting up, starting) are not part of it.

**What made the mantle work as cloth at all.** It is held at the chest, not at the arm; it lies only on the plate and the lames of its own side; its place and its points go along with that plate by a share that grows toward the hem. Without that share a quick arm goes straight through it.

Related: [the share that carries a cape](rig-cape-in-fast-clips-is-carried-by-the-body.md), the same trap in another place.
