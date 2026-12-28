<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "rig-a-written-clip-freezes-fingers-toes-and-eyes",
 "title": "In a clip written by script the small bones freeze or move as one: measure standstill bone by bone",
 "stages": [
  "rig"
 ],
 "archetypes": [
  "tailed_biped",
  "winged_biped",
  "quadruped",
  "hexapod"
 ],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "for every bone of every clip: the longest stretch with less than 1.5 degrees a second, and for each hand how alike the speeds of its fingers are"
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
# In a clip written by script the small bones freeze or move as one: measure standstill bone by bone

**Symptom.** Four clips of a clawed creature, written from the guide alone, were called good on the whole by the owner, with two faults: the hands are not well controlled, and some bones stand still while the rest moves. Both showed most in the idle.

**Cause.** The script gave time to the big masses (hips, trunk, head, tail) and one value to the rest. Measured:
- **Idle:** fingers without motion for up to 2.8 seconds in one stretch, upper arm, forearm and hand for up to 1.0 second, the toes for the whole clip.
- **Fingers as one:** the speeds of the fingers of one hand were alike by .80 to .98 in the blow and by about .9 in walk and run (1 means that all move as one).
- **Eyes:** no motion at all in the blow and in the run.
- **One wrist** swung 29 degrees from its mean in the idle, where the accepted clip of the same creature needs 4: motion was put into the hand as a whole in place of its fingers.

The value of the whole body for stillness had already lain outside its band, and was explained away in the report. It was the fault the owner saw.

**Fix: works by measure and by the look of its maker in eight clips; the owner has not judged it yet, so it stays open.**
- Every finger gets its own delay and its own size, from the thumb outwards; the wrist follows the forearm late and little.
- What holds still for a pose still breathes: a small drift instead of a stop, never the same on two bones side by side.
- Eyes lead the head; toes answer the weight that comes onto the foot.

- One shared helper per part (fingers, wrist, toes, eyes), called at the end of every clip, so that no clip is written without them.

| Clip | Longest standstill before | after | Likeness of the fingers before | after |
|---|---|---|---|---|
| Idle | fingers 3.40 s, toes 4.00 s, arm 1.03 s | 1.00 s (a claw with weight on it), .37 s, .23 s | .70 / .18 | .28 / .48 |
| Blow | toes and eyes 1.33 s | .07 s, 0 | .98 / .80 | .92 / .49 |
| Walk | fingers .60 s, eyes .50 s | .07 s, 0 | .89 / .92 | .21 / .33 |
| Run | eyes .93 s | .03 s | .92 / .92 | .56 / .59 |

The hand that swings beside the blow still moves as one (.92): its fingers all follow the same fast wrist.

**Check.** The two measures in the head of this card, beside an accepted clip of the same kind: a mean over the body hides it. A value outside the band is a fault until a look at that bone in motion says otherwise.

**Limit.** One creature, one set of four clips. A stop can be right: a hand that carries weight on the ground, a blow that is held. Accepted clips written by the same tools also hold fingers still for long, so the measure finds the place to look at, it does not judge.
