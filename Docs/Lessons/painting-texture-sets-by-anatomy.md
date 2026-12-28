<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "painting-texture-sets-by-anatomy",
 "title": "Split texture density by the real need for detail",
 "stages": [
  "low_uv",
  "painting"
 ],
 "archetypes": [
  "humanoid"
 ],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "texels per centimetre of each region on the low"
  },
  {
   "check": "visual",
   "cost": "medium",
   "scope": "detail of the region that is looked at most, under the common render standard"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-09"
}
LESSON_JSON_END -->
# Split texture density by the real need for detail

**Symptom.** A skeleton painted on one 4K sheet looked blurred on the skull, whatever was changed in the paint.

**Cause.** One 4K for the whole body gave the skull 19 px/cm, the same as a shin.

**Fix.** Measure texels per centimetre of each region first, and give the region that is looked at most a larger share of the sheet. Where one sheet cannot do it, the UV can be split into sets without redoing the seams (`Pipeline/archive/blender/uv/uv_split_texture_sets.py`, `uv_join_texture_sets.py`): with three sets the skull had 80 px/cm, the torso 33 and the limbs 34.

**Check.** Density per region before the paint, and the detail under the common render standard, not only in the viewport of the paint tool.

**Limit.** The budget of a finished game model is one texture set (`AGENTS.override.md` section 3). A split is an exception to decide before the UV, not after the paint.
