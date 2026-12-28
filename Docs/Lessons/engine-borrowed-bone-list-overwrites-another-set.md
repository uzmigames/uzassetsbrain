<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "engine-borrowed-bone-list-overwrites-another-set",
 "title": "The foot left the stirrup after a new piece was added: a pack took the bones of a set from the skin of its meshes, and one piece had borrowed the skin of another set",
 "stages": [
  "export",
  "engine",
  "animation"
 ],
 "archetypes": [
  "quadruped",
  "hand-accessory"
 ],
 "cause": "confirmed",
 "fix": "confirmed",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "after packing: every set has its own holder under the foot or hand, turned as the figure was solved, and no node is moved by two sets"
  },
  {
   "check": "manual-measurement",
   "cost": "medium",
   "scope": "the running game or its program without a window, simulation on, every set, clip and side: height of the sole over the tread and whether it is beside; the two throws are left out"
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
# The foot left the stirrup after a new piece was added: a pack took the bones of a set from the skin of its meshes, and one piece had borrowed the skin of another set

**Symptom.** A rider's feet stood in the stirrups on every saddle. A day after the straps got physics they stood 7 to 20 cm beside them on three sets of five, and the iron hung as if nobody rode. The physics was blamed, because it was the last thing everybody had heard of.

**Cause.** Not the physics: the clip under it already held the iron as empty. Between the two days the mount had got new hair for two of its skins, and those meshes were bound with the bone list of the first saddle. The pack took "all bones of the skins of this set's meshes" for the bones of the set.
So the two skins claimed the first saddle's stirrups, did not find their own, wrote the clip of an empty stirrup over them, and in the merge that clip lay over the first saddle's good one too. Three sets broke by two borrowed lists, and nothing reported it.

A second fault lay under it on one skin and was older: its stirrup hung from another joint than the one the rider had been solved with, and its tread had been measured too high, so the sole hovered 7 cm over it. It had passed because nobody measured a distance; the picture looked roughly right.

**Fix.** A set moves only the bones on which its own meshes have weight, not the whole list of their skin. The pack stops when a set that is ridden has no holder of its own, and the merge stops when two sets move the same node.
The place where the figure was solved (joint and tread of each set) is written beside the clip, and the pack hangs the holder there, instead of working it out a second time by another road.

**Check.** Measure sole to tread, in centimetres, for every set, clip and side, with the simulation on; good was -3 to +2.5 cm and never beside. Measure once with it off, before a line of the physics is touched. Leave out the clips in which the figure is thrown, and the first blended picture after them. Then look at one sheet close on the foot, all sets.

**Limit.** Holds for whatever a figure stands in or holds on a carrier with several sets: stirrup, grip, seat. The tolerance is for a boot; a hand on a grip needs a smaller one.
