<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "painting-isolate-layer-contribution",
 "title": "Diagnose stains by exporting each layer's contribution",
 "stages": [
  "painting",
  "qa"
 ],
 "archetypes": [
  "humanoid"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "visual",
   "cost": "medium",
   "scope": "BaseColor exports at 1K with one layer hidden at a time, unlit"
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
# Diagnose stains by exporting each layer's contribution

**Symptom.** Painted bone had leopard spots on the skull and white blocks on the shins. Lowering the opacity of the suspected layer changed nothing.

**Cause.** The suspected layer was innocent. Two cavity layers together made the spots, and the holes of a dirt layer made the blocks. The picture used for the diagnosis was called unlit and was a copy of the lit render.

**Fix.** Measure instead of guessing: export the BaseColor at 1K once per layer with that layer hidden, and look at which export loses the stain.

**Check.** First prove that the unlit picture is unlit: `base_color_diagnostic` of the render standard is a context manager and needs `with`.
