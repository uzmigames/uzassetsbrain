<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "render-comparable-framing",
 "title": "Framing and frame occupancy must be comparable",
 "stages": [
  "render",
  "qa"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "visual",
   "cost": "medium",
   "scope": "share of the frame, aspect, camera distance and physical scale; equal crops without warping or different adjustments"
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
# Framing and frame occupancy must be comparable

**Symptom.** A candidate that was smaller in the picture than the reference looked less defined.

**Cause.** It had fewer pixels. The comparison took framing for detail.

**Fix.** Fix the camera, the aspect and the share of the frame; compare equal crops at a uniform scale and write down distance and physical scale. No warping, sharpening or exposure to bring two pictures closer (`Pipeline/render/render_reference_board.py`).

**Check.** Share of the frame and scale of both pictures before anything is said about detail.
