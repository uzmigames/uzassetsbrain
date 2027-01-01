<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "engine-a-figure-is-judged-by-playing-it",
 "title": "A playable figure passed every still picture and was horrible to play",
 "stages": [
  "engine",
  "animation"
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
   "scope": "run the map with a file of key presses, write every frame and the bones of leader and follower; speed of the standing ball of the foot, turn of each bone from frame to frame beside the leader's, then strips of consecutive frames from the side and from behind"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-31"
}
LESSON_JSON_END -->
# A playable figure passed every still picture and was horrible to play

**Symptom.** A map to play an armoured figure passed dozens of single pictures (each pose, slot and colour). The first minute of play was refused: feet that slide, hard starts and stops, changes of gait that jump.

**Cause.** One picture per state shows the state, never the way into it. The figure ran a few loops with a plain blend and a fixed speed: no starts, no stops, no lean, no feet locked to the ground, and nothing measured it.

**Fix.** A complete locomotion system drives a hidden mannequin in its own proportions; the visible figure takes that pose in the same frame. Its own leg lengths are solved so that ankle and ball land where the leader's do, and the armour copies the result without a frame of lag. A handful of clips is no locomotion and is not tuned until it looks like one.

**Solving the leg.** Build the frame of the thigh on the hinge axis of the knee, never on the direction in which the knee points: in a long stride and at a landing the thigh lies nearly along that direction and flips by 160 to 175 degrees for one frame. The slide of the feet stays perfect while it happens; only the turn from frame to frame finds it.

**The same for a cape that is solved live.** Its bones took their twist anew from the neighbours in each frame; when a fold closed the twist jumped by half a turn (5000 degrees a second). Carry the twist down from the bone above, trust the neighbours less the closer they lie, and cap the turn per second.

**Check.** The leader is the ruler: the follower may not slide more than he does, nor turn a bone more in one frame. Then look at the strips, because the numbers do not see a camera that cuts the head or a cape that stands still. Limits used: standing foot under 2 cm/s in the middle of a walk and a run, no lag of the armour, no bone more than 30 degrees beyond the leader in one frame.

**The run itself.** Fixed time step, off screen, key presses from a file. Start the runs on open flat ground: a sprint over the stairs of the trial map looked like a fault of the figure. After a move to another place let him land before the next key.
