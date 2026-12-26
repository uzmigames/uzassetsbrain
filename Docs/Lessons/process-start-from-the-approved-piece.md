<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "process-start-from-the-approved-piece",
 "title": "Start a stage from the approved piece of the same kind, not from the nearest script",
 "stages": [
  "process",
  "painting",
  "rig"
 ],
 "archetypes": [
  "quadruped",
  "humanoid"
 ],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "python Pipeline/creature/paint_bar.py FOLDER on the maps; layers, photographic textures and grunge masks counted beside those of the approved piece"
  },
  {
   "check": "visual",
   "cost": "medium",
   "scope": "one sheet with concept, new piece and approved piece, same height and light; for clips the same phase of the step in consecutive frames"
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
# Start a stage from the approved piece of the same kind, not from the nearest script

**Symptom.** Two paints and three clips were refused on one day. All had passed their numeric checks.

**Cause.** The paint of a horse started from the script of some simple farm animals: 122 layers, no photographic texture, no grunge mask. The approved creatures had 244 to 290 layers, 15 to 20 textures and 15 to 52 masks. The clips of a slim woman started from those of a heavy monster: elbows out, a wrist turned by 130 degrees. The checks measured what they knew (colour at chosen spots, slide of the feet, closure of the loop); none compared the piece with an approved one.

**Fix.** The brief names the approved piece of the same kind. Its structure is kept, one is made before many, and the result lies beside it before anybody calls it ready. A walk starts from a body of the same kind: human from captured human motion, a heavy biped from a heavy biped.
