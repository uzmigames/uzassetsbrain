<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "fit-depth-measured-on-bone",
 "title": "The piece's depth is measured on the bone, not on the 2D mask",
 "stages": [
  "fit"
 ],
 "archetypes": [
  "plate-armour",
  "shoulder-accessory"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "render-ref-view-crops",
   "cost": "cheap",
   "scope": "calibrated side view: the piece covers the humeral head as in the reference"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "piece centre over the humeral head (y measured on the body); left/right difference of the seat"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 2,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-09"
}
LESSON_JSON_END -->
# The piece's depth is measured on the bone, not on the 2D mask

**Symptom.** A shoulder pad ended up 3-5 cm behind the shoulder in the side view. From the front and back it looked right.

**Cause.** The front and back views say nothing about depth (y axis). The y was taken from the box of the side view's mask, which is a projection, and not from the body.

**Fix.** Centre the piece over the humeral head, with y measured on the body itself. Then check the symmetry of the seat between left and right. `Pipeline/assembly/place_by_reference_views.py` adjusts only the silhouette in the views; the depth comes from the bone.

**Check.** Render the calibrated side view and measure the distance from the piece's centre to the humeral head.
