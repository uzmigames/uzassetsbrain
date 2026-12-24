<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "uv-variable-profile-slim",
 "title": "A UV by column length shears where the profile changes between columns",
 "stages": [
  "low_uv"
 ],
 "archetypes": [
  "wrapped-cloth-sash"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "validate_uv_mesh.py: anisotropy p90 <= 1.3 and the fraction above 2; the worst faces located by angle and height before accepting"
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
# A UV by column length shears where the profile changes between columns

**Symptom.** A wrapped sash with a UV written by construction (u per column, v by the accumulated length of the profile) had a stretch of 1.31 at p90 and 4.3 at most, at a notch and at the back seam.

**Cause.** The length of the profile changes abruptly between neighbouring columns (rolls, notch, seam). The surface has double curvature and cannot be unfolded without distortion by construction.

**Fix.** Unfold it with ABF + SLIM along hidden cuts (the columns of the seam and the end of the edge, which separates the inner face). Keep the UV by construction only where the section is constant. Result: p90 1.15 and 0 % above 2.

**Check.** Anisotropy weighted by area; faces above 1.6 located by angle and height; a checker at the front, back and top.

**Limit.** A constant section (belt, strap) is still better by construction: SLIM folded a belt with holes.
