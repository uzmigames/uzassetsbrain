<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "fit-a-cut-by-a-plane-takes-the-crest-of-a-fold-beside-it",
 "title": "A cut by a plane or a ball takes the crest of a fold beside its place",
 "stages": [
  "fit",
  "high"
 ],
 "archetypes": [
  "humanoid"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "per cut of a worn garment: the connected patches of what the cut marks (only the ones meant are taken); open loops after the cut against the model, with length and place"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2027-01-01"
}
LESSON_JSON_END -->
# A cut by a plane or a ball takes the crest of a fold beside its place

**Symptom.** Two tears at one elbow of a robe, of 7 and 2 cm round, seen close up in the viewer; the generated model has no hole there.

**Cause.** The end of the sleeve is taken off by a rule on the points (beyond a plane, inside a ball round the wrist), so that a made cuff can be set in. A deep fold at the elbow reached into that rule with its crest, and the crest was taken too. The same happens to a hem cut by a height where a fold hangs lower than the cut, and to any mask by a box.

**Fix.** Of the points the rule marks, only the connected patches of a size worth the name are taken (here: at least 5,000 points of a mesh of 1.5 million; each sleeve end is one patch over that, the two crests had 119 points together; after it the two loops are gone and the cloth is one shell). In the same pass the loose shells of a few triangles that a generator leaves beside the cloth are taken away (nine with 268 triangles behind the collar, seen as dark dashes), and a hole of three edges gets its one triangle.

**Check.** After the cut: the number of patches marked and how many were taken, and the open loops with length and place against the model. A loop of a few centimetres that the model does not have is a tear made by the cut.

**Where it stops being true.** A fold that really reaches past the cut into the made part (a sleeve fold over the cuff) is left standing by this and has to be looked at: it may go through the part that is set in.
