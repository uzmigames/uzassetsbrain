<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "geometry-borrowed-relief-is-limited-and-crosses-no-step",
 "title": "Regrown patch on a high: borrowed relief is limited and its patch crosses no step",
 "stages": [
  "geometry"
 ],
 "archetypes": [
  "creature"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "render-ref-view-crops",
   "cost": "cheap",
   "scope": "clay close-ups of the patch from the side, three quarters and the front, before and after, on both sides of the body"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-28"
}
LESSON_JSON_END -->
# Regrown patch on a high: borrowed relief is limited and its patch crosses no step

**Symptom.** A false opening or lump of a generated high was cut out and the gap grown again, with the relief of the skin beside it. One border of the patch showed a ragged ledge of several millimetres. A wider loop and a stiffer or looser surface did not cure it in three trials.

**Cause.** The relief was the donor skin less its own smoothed form. Where the donor patch crossed a step (the edge of a plate, a silhouette), that difference is the height of the step and not relief, and it was laid on the new skin. The surface under it was clean.

**Fix.** Take the donor patch from open skin without a step, and limit the relief softly (`limit * tanh(relief / limit)`, about 1 mm on a head of half a metre). The other half of a symmetric body can use the same patch mirrored. The loop itself runs in the outer crease of the opening, so that no ring stays around the filled spot.

**Check.** Before anything else is changed, build the patch once without relief and cut both through the bad border: if the plain surface is clean, the relief is at fault. Points outside the loops stay bit for bit the same, counted by a check that does not use the tool's own list.
