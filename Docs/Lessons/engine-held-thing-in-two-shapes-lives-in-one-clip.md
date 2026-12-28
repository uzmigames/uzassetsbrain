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
 "fix": "pending",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "the delivered clips read back: every twin bone is there with a track in every clip, and no vertex has weight on one"
  },
  {
   "check": "manual-measurement",
   "cost": "medium",
   "scope": "in the running map with the weight at 0, .5 and 1: distance of the free bones to their twins, 0 at weight 1; then the hand on the rein by eye"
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

**Fix, built and not proven.** The rein has its bones as before; their tracks hold the free shape. Behind them stand twin bones, one for each, whose tracks in the same clip hold the shape in the hand. Nothing is skinned to the twins. At the end of the animation graph a copy node for each pair lays the twin over the free bone, with one weight for all.
The game sets one switch when the rider sits; the weight goes from 0 to 1 by itself, so that the hand takes the rein up softly. The same weight, turned round, lets the stirrups swing when no foot is in them.

**State.** The clips with the twins were written and read back. The graph was generated in a dry run. That it plays right in the engine had not been seen when this card was written.

**Check.** Read the bones back out of the delivered files first; it is cheap and shows a twin that was cut as "bone without weight" on export. Then the running map.

**Limit.** For a few dozen bones and two shapes. With three shapes, or a cord that has to answer to the hand of the player, solve it in the engine.
