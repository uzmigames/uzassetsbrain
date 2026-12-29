<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "export-a-set-is-what-the-piece-adds-not-every-bone-of-its-skin",
 "title": "The bones of a worn set are not every bone of its meshes' skin lists: a piece bound to another set's list takes over its tracks",
 "stages": [
  "export"
 ],
 "archetypes": [
  "quadruped"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "medium",
   "scope": "after a pack of several worn sets: the angle of each hanging part from its rest pose under the rider, per set, against the set solved alone"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-29"
}
LESSON_JSON_END -->
# The bones of a worn set are not every bone of its meshes' skin lists: a piece bound to another set's list takes over its tracks

**Symptom.** After the pack of a ridden mount was built again, the feet were beside the stirrups in three of its five saddle sets. Their irons hung 1.4 degrees from rest under the rider; in the two good sets they were turned 84 degrees, as solved. It looked like a fault of the physics, which was not the main cause.

**Cause.** Some new pieces (hair and ribbons of a skin) were bound with the bone list of another saddle. The packer took every bone of a mesh's skin list for a bone of that mesh's set. The two skins so got the stirrups of the other saddle, found no tread of their own, wrote the empty hanging irons of the mount's clips, and in the merge those lay over the rider's irons of that saddle too.

**Fix.** The packer stops on an iron without a tread, and the merge stops on a node that two saddles move. The rider's solve writes the place of each iron and the packer hangs it there.

**Check.** Play every seated pair on every set after a pack and measure the foot against the iron; with the physics off the numbers tell a pack fault from a physics fault.

**Limit.** Seen on stirrups. Reins and other worn chains go through the same lists, and the same two stops do not cover them.
