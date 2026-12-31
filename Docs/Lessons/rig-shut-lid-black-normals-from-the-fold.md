<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "rig-shut-lid-black-normals-from-the-fold",
 "title": "A shut lid is black although its form is right: its skin lay folded in at rest and kept the normals of the fold",
 "stages": [
  "rig"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {"check": "manual-measurement", "cost": "cheap", "scope": "every lid at full shut: the normal turned by the bones against the normal of the shut surface, under 30 degrees apart where the skin is seen; then the shut eye on the painted model in the viewer"}
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-31"
}
LESSON_JSON_END -->
# A shut lid is black although its form is right: its skin lay folded in at rest and kept the normals of the fold

**Symptom.** The large eye of a creature shuts, and the upper half of the lid is a black hole with a ragged edge, like an empty socket. A section through the shut lid shows one smooth curve; clay pictures from our own renderer show nothing.

**Cause.** At rest the skin of the lid is folded into a pocket, and its normals point down and inward. The engine does not work normals out again, it turns them with the bones. When the fold is pulled flat, the turn of the bones is not the turn of the surface: the normals were up to about 125 degrees off. The clay renderer works them out from the moved surface, so it hid the fault.

**Fix.** For the points held by the lid bones, take the normal of the shut surface, turn it back through the bones and store it as the normal at rest, begun softly from 10 degrees of difference on; turn the tangent with it. While the eye is open that skin is hidden in the fold. The weights, the form and the clips stay as they are.

**Check.** The number in the head of this card. The same goes for every skin that is folded at rest and drawn out by a pose: armpits, wing skin, a mouth that was modelled shut.
