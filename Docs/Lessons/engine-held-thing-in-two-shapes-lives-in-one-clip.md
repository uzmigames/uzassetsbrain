<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "engine-held-thing-in-two-shapes-lives-in-one-clip",
 "title": "A rein is held or it lies on the neck: both shapes in one clip through twin bones and one weight, not two sets of clips",
 "stages": [
  "engine",
  "export"
 ],
 "archetypes": [
  "quadruped",
  "hand-accessory"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "the delivered clips read back: every twin bone is there with a track in every clip, and no vertex has weight on one"
  },
  {
   "check": "manual-measurement",
   "cost": "medium",
   "scope": "in the running map with the weight at 0, .5 and 1: distance of the real, skinned rein bones to their twins, 0 at weight 1, never of the twins alone; then the hand on the rein by eye"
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
# A rein is held or it lies on the neck: both shapes in one clip through twin bones and one weight, not two sets of clips

**Symptom.** The rein of a mount hangs otherwise when a rider holds it than when the animal walks alone. Every clip exists once, so one of the two was always wrong: a rein that stood in the air above the crest without a rider, or one that ran through the rider's hands.

**Cause.** The tracks of a rein are baked for one case. Doubling the clips would double the set, its notifies, its events and its transitions, for a few bones.

**Fix.** The rein has its bones as before; their tracks hold the free shape. Behind them stand twin bones, one for each, whose tracks in the same clip hold the shape in the hand. Nothing is skinned to the twins.
For the ridden animal the twins are read out of each clip once, one whole pose a frame, and written as tracks of the **real** rein bones into an overlay clip. The animation graph lays that overlay over the gait with a layered blend for those bones, at one weight.
The game sets one switch when the rider sits; the weight goes from 0 to 1 by itself, so that the hand takes the rein up softly. The same weight, turned round, lets the stirrups swing when no foot is in them.

**The way that failed, and why.** First a copy node for each pair, at the end of the graph, was to lay the twin over the real bone. Wiring, names and bindings read back right, the twins were right to 0.0 cm and the weight was 1, and still the real bones stayed 18 to 25 cm from the fist in the running map.
The switches of the node (copy translation, copy rotation) are pins of the node, and the value on a pin wins over the value written into the node when the graph is compiled. Written into the node only, they went back to their default, off, and the node copied nothing.
Set on the pins, the copy nodes work: 0.00 cm between rein and twin in every gait, start and stop of the play test. So both ways are good, the overlay and the copy nodes.
A graph that reads back right is no proof that it moves a bone; read back the pins as well, not only the node.

**State.** With the overlay the rein was 0.01 cm from its place in the fist in idle, walk and gallop, and it was looked at from both sides in the running map. Not seen yet: turns, a jump, the taking up of the rein at the mount.

**Check.** Read the bones back out of the delivered files first; it is cheap and shows a twin that was cut as "bone without weight" on export. Then the running map.

**Limit.** For a few dozen bones and two shapes. With three shapes, or a cord that has to answer to the hand of the player, solve it in the engine.
