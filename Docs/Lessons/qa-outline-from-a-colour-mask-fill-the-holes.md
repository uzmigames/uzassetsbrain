<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "qa-outline-from-a-colour-mask-fill-the-holes",
 "title": "An outline taken from a colour mask counts the holes inside the figure: fill them before measuring",
 "stages": [
  "qa",
  "render"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "before a missed outline limit is believed: the share of pixels in which the two masks differ, and the offset again with the holes of the figure filled"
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
# An outline taken from a colour mask counts the holes inside the figure: fill them before measuring

**Symptom.** Two pictures of the same model, drawn by two programs, were compared by their outlines. The mean offset read 5.23 px and failed the limit, although nothing could be seen.

**Cause.** The figure was found by its difference from the ground colour. Grey skin and iron inside the body have the colour of the ground, so a few hundred pixels made borders of their own in the middle of the figure, and the measure took them for outline.

**Fix.** Flood the ground from a corner of the picture; what the flood does not reach is figure. Take the border of that. The same pair then measured 0.09 px.

**Check.** Compare the masks as well as the borders: two outlines that seem far apart while the masks hardly differ mean that the measure is wrong, not the model.
