<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "geometry-a-second-skin-inside-a-boot-flickers-black",
 "title": "A black patch that flickers is a second skin that looks the other way: keep the lining only at the rim",
 "stages": [
  "geometry",
  "low_uv",
  "export"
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
   "scope": "per piece of a worn set: share of the faces with a face of the opposite direction nearer than 2 mm, and number of faces that look against their own normals"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "the piece drawn with the backs of its faces in one loud colour, near its buckles and straps: no patch of that colour on the outside"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2027-01-02"
}
LESSON_JSON_END -->
# A black patch that flickers is a second skin that looks the other way: keep the lining only at the rim

**Symptom.** Dark patches on the leather of a pair of boots came and went with the camera. The map had no dark place there.

**Cause.** The generated boot had two skins 0 to 1 mm apart that looked opposite ways and went through each other. Where the lining lay in front, or as near as the depth of the picture can tell, its unlit back was drawn.

**Fix.**
1. Tell the two skins apart by the leg inside: a face that looks away from it is leather. Even the answer over the neighbours, and give patches of a few square centimetres to what surrounds them.
2. Take the lining out, and keep 3 cm of it below the rim, 2 mm inside the leather.
3. Points that stay keep their UV, so the paint stays. Faces lit from behind get corners and a normal of their own.
4. Do it where the model is put together, before the game piece is reduced from it, and count again after the reduction: it makes new faces against their normals.

**Check.** The two checks above on the shown model and on the game piece. Draw every material of the piece: a copper buckle left out of the picture looks like a hole in the leather. Taking the lining out leaves pinholes in the creases (here 35 in a boot, up to 6 mm): count the open loops afterwards and close every one below the rim.

**Limit.** Thin leaves and straps are two skins by design and are counted high. A garment whose inside is seen (open coat, hood) needs its lining at a true distance instead.
