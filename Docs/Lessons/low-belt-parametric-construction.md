<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "low-belt-parametric-construction",
 "title": "The belt's low must reproduce the strap, holes and buckle",
 "stages": [
  "geometry",
  "low_uv",
  "bake"
 ],
 "archetypes": [
  "leather-strap-belt"
 ],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "visual",
   "cost": "medium",
   "scope": "strap, holes, buckle front and back, tip and underside against the high; the checker; the RAW bake with no repair on used surface"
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
# The belt's low must reproduce the strap, holes and buckle

**Symptom.** The low of a belt had a folded unwrap, the buckle's bar in front of the strap and black gaps in the bake.

**Cause.** The unwrap and the planes of the buckle did not follow the construction measured on the high.

**Fix.** A parametric low measured on the high (`Pipeline/archive/blender/retopology/belt_low_parametric.py`): the band's UV unrolled by construction; no section inside a hole cell; the buckle with fitted front and back planes (a generator tilts the buckle); strap edges measured per section; the tip from the high's surfaces (the outline of the outer face underestimated its height) with a raised underside.

**Check.** Strap, holes, buckle front and back, tip and underside against the high; checker; RAW bake with no repair on used surface.

**Limit.** A correct construction does not prove the normal map: see [bake-raw-and-coverage-stages](bake-raw-and-coverage-stages.md).
