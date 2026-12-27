<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "animation-seated-figure-against-the-seat-surface",
 "title": "Seat a rider by the surfaces of leg and saddle, in every clip, and time getting on and off for the game",
 "stages": [
  "rig",
  "engine"
 ],
 "archetypes": [
  "humanoid",
  "quadruped"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "medium",
   "scope": "thigh, calf and foot under the outside of saddle and coat, strap and stirrup in the leg, in the frame of the saddle, every fifth frame of every clip; above 3 mm is looked at"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "film of the game from the side: from the key to the seat and from the key to the ground"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-27"
}
LESSON_JSON_END -->
# Seat a rider by the surfaces of leg and saddle, in every clip, and time getting on and off for the game

**Symptom.** The saddle went through the leg of the rider, although the seat had passed its check. Getting on and off took 2.4 seconds and felt bad.

**Cause.** The seat was judged by bones: hip, knee and ankle lay right, and the surfaces showed 5 cm of saddle and strap inside the calf. A seat that is right on the standing animal cuts again when the leg gets longer (jump) or the saddle leans (turn). Getting off was getting on played backwards.

**Fix.**
- Measure surface against surface, seen from the saddle, in every clip. The numbers of the seat belong to the saddle, one row for each.
- In every frame the knee opens only as far as the calf needs. With hip and foot fixed it can only turn about their line, which gives nothing near the ankle; there the foot pushes strap and stirrup out.
- Getting off has keys of its own. In the game control comes back at the mark where the rider sits or lands, not at the end of the clip, and the clip starts on the key: the way from his real place to that of the clip is taken inside its first quarter of a second.
- An arm that flips in one frame passes close to the shoulder with its hand: move the path of the hand, not the elbow.

**Before it goes live.** Count the tracks of every clip against the bones of the straps: a clip that was solved again lacked the two things that hang free, because they have a step of their own, and the whole animal refused that saddle.

**Limit.** Animal, rider and straps are one set: a new clip of one with the old of another looks broken, so they go live together, and no program may be reading the live files during the exchange. A setting that is looked up by the name of a folder is lost without a word when the folder is copied under another name; print the setting in use at the start of a run.
