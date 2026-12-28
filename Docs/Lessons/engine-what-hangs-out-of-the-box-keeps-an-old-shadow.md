<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "engine-what-hangs-out-of-the-box-keeps-an-old-shadow",
 "title": "A tail, a mane or a bag outside the component's box keeps the shadow of an earlier pose",
 "stages": [
  "engine"
 ],
 "archetypes": [
  "quadruped"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "over all clips, the skinned points of every piece against the box that the bodies of the physics asset give; the least bounds scale that holds them is set on the component"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "two different poses photographed one after the other in the running map, the second once more with the box of the component made larger; the two pictures are the same"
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
# A tail, a mane or a bag outside the component's box keeps the shadow of an earlier pose

**Symptom.** In Unreal, at some moments of a gallop, the tip of a black tail is pale grey in one block with a straight edge that follows the picture and not the hair. At other moments of the same clip it is black. Bones, clip, paint and material are sound.

**Cause.** The box of a skinned component comes from the bodies of its physics asset. The one that the import makes by itself has bodies for trunk, legs and head and none for a tail beyond its first bone, for reins, skirts or bags; pieces that follow a leader take the leader's box. Virtual shadow maps keep their pages between pictures and draw again only what the box covers. What hangs outside keeps the shadow of an earlier pose, so a rear lamp shines on it as if nothing stood before it.

**Fix.** The bounds scale of the component of that piece, computed and not guessed: export the physics asset as text (`ObjectExporterT3D`), carry its capsules through every clip, take the box, and measure how many times larger it has to be to hold the skinned points. On a horse: tail and mane 2.0, bags and skirts 1.3 to 1.4, the skin 1.15. The level of detail is chosen by the ball round the leader, so scale the pieces and leave the leader alone; otherwise every level begins farther away and its screen size has to be corrected by the same factor.

**The wrong turn.** Twenty-two trials (lamps, contact shadows, global illumination, hair settings) on a single picture of the bad moment showed nothing, the untouched one included: the first picture after a change draws all shadows anew. The fault needs the pose before it. Photograph the sequence, never the one bad frame.

**Proof.** The same four moments with `r.Shadow.Virtual.Cache 0`, and with the cache on and a larger box: at most 21 pixels of the tail differ. With the cache on and the box as imported: 3500 to 3870, five times out of five.
