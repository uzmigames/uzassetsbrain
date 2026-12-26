<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "painting-variant-is-a-recoloured-stack",
 "title": "A colour variant of a creature is its own paint stack with other colours, not a tint of the finished map",
 "stages": [
  "painting"
 ],
 "archetypes": [
  "hexapod",
  "quadruped"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "every layer that has a colour got a new one, and no new colour is left without its layer (an assert in the script)"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "original and variant in UzCatalog with the same camera and clip"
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
# A colour variant of a creature is its own paint stack with other colours, not a tint of the finished map

**Symptom.** A second look of a painted creature, on the same mesh, UV, rig and clips, made by a tint over the finished BaseColor: skin, blood, bone and light all moved together, and the Emissive stayed as it was.

**Cause.** The finished map no longer knows its materials. In the paint stack each material has its own colours.

**Fix.**
- **Keep** the bake maps, the colour ID, the masks and the relief of the accepted paint. They are read from its folder, not copied.
- **Swatches:** recolour the creature's own in Lab, and keep their height and roughness files. Bright hairlines are found by their colour first and get a colour ramp of their own.
- **Stack:** a small script reads the original stack and writes the new one. It stops if a layer with a colour has no new colour: a forgotten red layer shows as a stain on a green skin.
- **Light:** change the glow layers too, colour and strength.
- **Folder:** `Variants/<Name>/` with `variant.json`, `maps/`, `preview.png` and `paint/`. UzCatalog shows it below the original.

**When the colour of the first coat was projected from pictures** (a furred animal, five coats on one body):
- **Take over the single hairs, the relief and the roughness, never the colour.** The ground of a new coat is counted anew in 3D, from distances to landmarks. A tint of the first ground lets its hue through at every fold.
- **A white animal is white hair over dark skin.** Map at Lab L 80, b 4, with the skin (L 33) showing where the hair is thin: muzzle, round the eye, inside of the ear, groin, knees and hocks. Without these places it is plaster. L 83 burnt out under a studio lamp, and b 6 read as beige under a warm one:
  judge it in both lights before the full size.
- **Black hair is a matter of shine, not of colour:** matt black sends back a grey veil as strong as its own colour. Lower the roughness and raise the metal a little; the colour alone does nothing.
- **Dapples have no edge.** A cell mask used as it is reads as plates; blur it by about a centimetre on the body and let single hairs break it.
- **Long hair is dyed by a rule, not by a painted sheet:** tone by the number of the hair, root and ends by its way from root to tip. Any later state of the hair is dyed by the same command. White hair wants its red a little higher than the coat, or it reads as green beside it.
- **Colours that a groom brings along from the first coat** (lashes, feelers) are dropped, so that they take the colour of the skin below.
- **The stack of the first coat is compared byte for byte** before and after the scripts learn the new ones.

**Check.** Look at both with the same camera and light. The variant's maps are older than the low after any change of the UV: paint it again.

**Limit.** In the engine the variant needs a second material instance with its own maps; it is not part of `Final/`. When a creature needs many colours for a game, a dye mask on one BaseColor (`Pipeline/engine/ue_variants.py`) costs less memory and gives a simpler look.
