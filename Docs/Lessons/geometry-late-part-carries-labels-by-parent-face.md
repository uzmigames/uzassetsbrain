<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "geometry-late-part-carries-labels-by-parent-face",
 "title": "A part ordered after the high was accepted is added as shells, and labels, low and UV are carried over by the parent face",
 "stages": [
  "geometry",
  "regions",
  "low_uv"
 ],
 "archetypes": [
  "hexapod"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "face order and positions of the registered high against the high the labels and the low were made from; bounding box unchanged; connected parts counted"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "clay close-ups of the new part from the front and from both sides: no gap between the shells and the surface that was raised round them"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-23"
}
LESSON_JSON_END -->
# A part ordered after the high was accepted is added as shells, and labels, low and UV are carried over by the parent face

**Symptom.** A creature had been designed without eyes. During the first paint the owner missed them. High, regions, low, UV and bake had all passed.

**Cause.** The contract said "eyeless", and nobody had asked about the face.

**Fix.** No new generation and no new start:
- **High.** Only the faces round each eye are subdivided and raised into a lid; each new face keeps the number of its parent. The eyeball and its flesh rim are closed shells of their own.
- **Regions.** Every face takes the label of its parent. Only the head is worked on again, and the shells get their label by construction.
- **Low.** The old simplifier runs again with a weight that protects the raised lids. The low eyes are rings taken out of the high shells.
- **UV.** The eyes are new round islands at 2.5 times the density of the body, added before the pack.

Four stages, from the high to the bake, were registered again in under 6 minutes, from work prepared in 14 minutes.

**Check.** The bounding box stayed the same and the parts were counted. Two versions were refused on the clay close-ups: lids like loose petals, and an eyeball whose back stood out.

**Limit.** It works for a small part that sits on the surface. A part that changes the silhouette or the joints needs the high and the rig again. The cheaper way is to settle eyes, mouth and teeth before the generation.
