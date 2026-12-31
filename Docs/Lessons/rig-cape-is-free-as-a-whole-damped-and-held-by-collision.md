<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "rig-cape-is-free-as-a-whole-damped-and-held-by-collision",
 "title": "A cape is free cloth from the collar to the hem; it is kept calm by damping and kept in place by collision, never by making its upper part stiff",
 "stages": [
  "rig"
 ],
 "archetypes": [
  "cloth-tunic",
  "plate-armour"
 ],
 "cause": "confirmed",
 "fix": "in-validation",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "in a film of the played figure, per clip: how fast every bone of the cape turns against the bone that carries it (degrees a second, mean and most), and how deep cloth points stand in the capsules of upper arm, forearm and hand; before and after a change, on foot and seated on every mount"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "frames of the running game itself, not of the viewer alone, from the side and three quarter: idle, walk, run, jump, strafe, strike, and seated on every mount; first the arms, then the cloth before what is carried on the back"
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

# A cape is free cloth from the collar to the hem; it is kept calm by damping and kept in place by collision, never by making its upper part stiff

**Symptom.** Seated on a mount a free cape stood up in two rolls in front of the shield on the back. The cure tried first made the cape stiff from the collar to a hand's breadth under the shield and left only three bones a chain free below. The roll on the mount was gone, and on foot the cape was dead: a board on the back with a hem that wagged. In the engine it looked as if it had no physics at all, and the arms went through it.

**Why the first cure failed.** It cured one picture. The fault had been seen on the mount, so only the mount was looked at afterwards; nobody looked at the walk on foot beside the walk before, and nobody looked at the arms in the running engine. Three things were mixed up:
- the roll came from cloth with too little damping and no limit to how far it may leave the back, not from the freedom of the cloth;
- in the engine nothing simulated the cape: its bones played tracks that were solved once for one clip and reused for clips of the same gait, so an arm of another clip passed through it, and no body collided with it;
- a stiff upper part cannot give way to an arm that swings back, so the arm goes through exactly where the cloth is most seen.

**Fix.** The whole panel is free again, chains from the collar to the hem, and what was done by stiffness is done by three other means:
- **damping**: the speed of the cloth dies about three times as fast as for a light cloth (here 4 a second in place of 1.3), and it takes about two thirds of the movement of the body with it, so it lags and settles like heavy wool and does not flutter;
- **a limit to the back**: the upper half of the rows may not come nearer to the back than at rest, and what is carried there (shield, quiver) is a collision body on its own bone;
- **collision with the whole arm**: capsules for upper arm, forearm and hand, besides thighs, calves, hips, saddle and croup; on a triangle of cloth too, not only on its points.
The engine runs the same solve live on the bones of the merged mesh, with the same numbers as the viewer; tracks baked in clips are only the fall-back.

**Check.** The two measures above, per clip, before and after: here the mean turn of the bones fell from 6 to 2 degrees a second in idle, 498 to 417 in the walk, 86 to 65 in the stop, 359 to 284 in the turn. Then the frames of the running game, arms first. A cure of a fault seen in one situation is looked at in every other situation before it is kept.

**Limit.** Measured and seen on foot in the viewer. Points next to the seam at the shoulder stay inside the capsule of the upper arm when it swings back (they are held by the seam, up to 4.6 cm by the number, not seen at game framing), and bones of the outer columns can flip half a turn within a tick while he moves. Seated on the mounts and in the running engine the new numbers were not yet measured when this was written.
