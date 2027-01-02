<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "rig-a-covered-layer-is-drawn-beneath-the-one-that-covers-it",
 "title": "A layer that shows through the one above it is drawn beneath it after the fall, not pushed harder in the solver",
 "stages": [
  "rig",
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
   "scope": "share of the skirt's pixels where the lower layer lies in front of the upper one, from eight sides, in walk, run, crouch, standing crouched and in the saddle"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "the same frames old above new, and the frames with the most colour of the lower layer enlarged: is it open to sight, or does it come through"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2027-01-02"
}
LESSON_JSON_END -->
# A layer that shows through the one above it is drawn beneath it after the fall, not pushed harder in the solver

**Symptom.** Streaks of the red under-skirt on the dark coat: over the thigh in the saddle, thin stripes at the side in the crouch. 0.35 % of the skirt's pixels in the walk, 2.9 % in the saddle.

**Cause, two halves.**
- The rule of the solver that keeps the layers apart lets go when a flap has slid more than 2.5 cm aside or across a slit. In the run and in the saddle more than half of the red came from nets that had really crossed.
- The seen folds stand off their net by more than the 6 mm the solver keeps between the layers. In walk and crouch more than half of the red came from nets that lay right.

**Fix.** After the fall, before the seen mesh is moved, each point of the lower net looks for the triangle that covers it now and is only *drawn* 15 mm beneath it. The search starts from its last triangle and from those of its two neighbours in the net, which carries it across slits. The shift fades out 2 to 5 cm past the rim of the upper layer and when the point is more than 7 to 11 cm outside of it, so that a fold that is truly open stays open. The solver never sees the shift: the accepted fall is the same to the last digit, and the time is the same within the noise. Walk 0.05 %, saddle about 0.4 %.

**What did not help.** A second search from the points of the upper layer, a wider rim, searching all triangles: no gain.

**Check.** Before a zero is believed, make sure that the measuring camera looks at the cloth: aimed by the movement of the hips instead of their place, it looked a metre too low and its first numbers were worth nothing. Aim at the middle of the cloth's own points and write down how many pixels of cloth each picture holds.

**Limit.** Where the upper layer curls over on itself, a small spot can remain. It holds for a lower layer that is meant to be hidden; two layers of equal rank need contact in the solver.
