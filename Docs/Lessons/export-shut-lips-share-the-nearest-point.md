<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "export-shut-lips-share-the-nearest-point",
 "title": "Weights carried over by the nearest point glue shut lips together: carry them corner by corner",
 "stages": [
  "export",
  "rig"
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
   "scope": "triangles of the exported file whose corners differ by more than .6 in their share of jaw and lower lip: as many as in the rigged low (none), or the lips are glued"
  },
  {
   "check": "manual-look",
   "cost": "cheap",
   "scope": "the exported model in the clip and frame with the widest mouth, up close from the side and the front quarter: lips apart, teeth and gums seen, no skin drawn between the lips"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-26"
}
LESSON_JSON_END -->
# Weights carried over by the nearest point glue shut lips together: carry them corner by corner

**Symptom.** In the death and in the rear a horse opened its jaw and a curtain of stretched skin hung between the lips. It looked as if the mouth had never been cut. The low had cut lips, a lining, teeth, gums and a tongue, and the bend test of the rig had shown the mouth right.

**Cause.** The preview was put together from the painted low and the weights of the rig, each corner taking the weights of the nearest point. At rest the mouth is shut: the points of both lips lie on each other, so a corner of the lower lip took the weights of the upper one. 619 of 105,060 triangles bridged jaw and skull; in the rigged low none did. The same holds for shut lids, fingers that touch and any other two surfaces that meet at rest.

**Fix.** Both files list the same triangles in the same order, so every corner takes the weights of its own corner. The nearest point stays only as a way out when the order differs, and then says so aloud. After it no triangle bridged, and lips, gums and teeth were seen.

**Check.** Count the bridging triangles in the exported file, not in the rig. Before a mesh is blamed for a missing cut, look at its list of parts: the first idea here was that the mouth had been left out, and it was wrong.
