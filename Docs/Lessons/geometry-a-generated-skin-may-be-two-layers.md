<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "geometry-a-generated-skin-may-be-two-layers",
 "title": "A generated part with an open mouth or neck may be a shell of two layers a fraction of a millimetre apart: count the crossings before joining",
 "stages": [
  "geometry",
  "assembly"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "straight lines through the cleaned part, away from ears and mouth: two crossings each, not four"
  },
  {
   "check": "automated-test",
   "cost": "cheap",
   "scope": "share of the surface whose corner normals look against their own triangle: over 30 % the model is refused by the viewer list (sixteen good models 15 % and less, a speckled one 87 %)"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 2,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-31"
}
LESSON_JSON_END -->
# A generated part with an open mouth or neck may be a shell of two layers a fraction of a millimetre apart: count the crossings before joining

**Symptom.** A generated head looked whole in clay. In the viewer, simplified, it was covered with black and white speckles, and the join of the neck stopped at folds that no smoothing removed.

**Cause.** The skin was a closed shell: an outer layer and an inner one 0.3 mm behind it. Every topological count was in order (one part, closed, all faces turned the same way), because such a shell is a proper solid. A simplification with larger cubes puts both layers into one, and their normals cancel out.

**Fix.** Keep the outer layer before anything else: fill the space with 1 mm cubes, shut the neck and small holes, let the outside flood in, and keep the faces that look at it. About 26 seconds for 2.9 million faces.

**Check.** Send a few straight lines through the skull: two crossings are one skin, four are two layers. The join of the outer layer alone had not been run when this was written.

**Second time.** A set of thin garments was simplified in cubes for a quick look, and hood, mask and book came out black and white: the front and the back of a wall thinner than a cube became one point. It was published before anybody looked at it.
Two cures: the simplification keeps points whose normals look opposite ways apart, also inside one cube (seen smooth), and the list of the viewer measures the share of grainy surface and refuses the model, so that the state before stays.
