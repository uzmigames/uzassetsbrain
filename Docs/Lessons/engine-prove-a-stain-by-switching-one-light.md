<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "engine-prove-a-stain-by-switching-one-light",
 "title": "A strange colour in the engine: switch one light off before touching the paint or the mesh",
 "stages": [
  "engine"
 ],
 "archetypes": [
  "tailed_biped"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "the same Movie Render Queue frame rendered twice, with one console variable changed, compared side by side"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 2,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-22"
}
LESSON_JSON_END -->
# A strange colour in the engine: switch one light off before touching the paint or the mesh

**Symptom.** Blue-violet stains inside the closed mouth of a creature in Unreal, absent from the paint. The review could not tell a hole that shows the sky from a reflection of it.

**Cause.** The sky light of the outdoor test level on a mouth lining painted like a mirror: median roughness 0.16. The sky reaches the inside of the mouth as if the head were not there (a reading, not proven: Lumen has no distance field for a skeletal mesh, so nothing blocks that light), and a mirror shows it.

**Fix.** In the paint, roughness only. One layer (0.62 at 60 %) over the lining and the gum towards the back brought the median roughness of the lining to 0.43; the blue is gone in the same frames with the sky light on, and the palate still reads. Try it first with a changed ORM on the imported mesh, before a paint attempt is spent. What did not work: specular multiplied by the baked occlusion, plain and squared (the occlusion was baked with the mouth open), and a darker occlusion (the open mouth lost its palate).

**The wrong turn.** "It belongs to the test level, not to the asset." The same frame with `r.SkylightIntensityMultiplier 0` is dark red, which proves the light and does not clear the paint: a game has a sky too.

**Check.** A Movie Render Queue job with one console variable changed takes about 20 s. Change one at a time: reflections off lowered the blue and did not remove it, which alone would have pointed at the wrong cause.

**Again, on wings.** Dark angular spots looked like broken normals. The normals were turned right and nothing changed. The same place as finished picture, paint alone, occlusion alone and suspected faces in one colour, side by side, left two real tears of the design and one shadow. It saves the repair of something that is whole.

**For the review.** A head that fills the front view hides the rest of the body. Such a creature needs, from the start, one close frame of the mouth (open and closed) and side or rear three-quarter frames of the poses that move hips and tail.
