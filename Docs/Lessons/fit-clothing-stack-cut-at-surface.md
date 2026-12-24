<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "fit-clothing-stack-cut-at-surface",
 "title": "Align the clothing stack on the body before cutting; cut the body at the cloth surface",
 "stages": [
  "fit",
  "geometry"
 ],
 "archetypes": [
  "cloth-tunic",
  "humanoid"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "before the cut: lateral and depth clearance between the rib cage and the inner wall of the clothing, per height (both sides should be similar), and a piercing map (red = body beyond the cloth) on the complete body"
  },
  {
   "check": "visual",
   "cost": "medium",
   "scope": "after the cut: body in pure green with the clothing in grey, front, back, side, 3/4 and closes of shoulder and chest; green only in the openings the reference shows; then the same closes in ref_match with texture"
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
# Align the clothing stack on the body before cutting; cut the body at the cloth surface

**Symptom.** On a skeleton under a tunic, ribs appeared sliced at the edge of the lapels, bone appeared inside the shoulder pads, only the left ribs pierced the cloth, and scapulae and sacrum pierced the back.

**Cause.**
- *Position:* the torso of the tunic was tilted about 1° and shifted 1.2 to 1.9 cm to one side, with no deviation at the hem. It also sat 2.2 cm low and pressed against the scapulae.
- *The cut:* it was made by a radial field at the projected coverage line. At the lapel edge that line is in view.
- *Shoulders:* the cut was made before the final shoulder pads.

**Fix.**
1. **Fit:** move together, by a rigid move, the pieces worn over the tunic (tunic, belt, straps, sash), minimizing how deep the body pierces the cloth.
2. **Cut:** start from the complete body and cut only what lies beyond the first wall of cloth, with the cut edge 1.5 mm inside the cloth. Torso: radial test from the body's axis. Shoulders: vertical test, in which the shoulder cloth counts and the shoulder pad does not. Arms: protected.
3. **Cleanup:** remove what no camera sees, with a one-ring margin.

**Check.** Body in pure green with the clothing in grey, in every view and close: green only at the neckline, armholes, arms and legs. Then `ref_match` with texture.

**Limit.** A tunic is a closed shell with thickness. Tests by signed distance (face normal) or "covered by any layer within 12 cm" fail: the inner face points inward, and a lapel, strap or shoulder pad further out hides a hole in the first layer. For poses see [coverage-multipose-widened-tunic](coverage-multipose-widened-tunic.md).
