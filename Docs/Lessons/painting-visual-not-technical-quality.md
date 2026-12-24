<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "painting-visual-not-technical-quality",
 "title": "Technically complete painting is not visual quality: detail at three scales and recessed relief",
 "stages": [
  "painting"
 ],
 "archetypes": [
  "plate-armour",
  "leather-strap-belt",
  "cloth-tunic",
  "hand-accessory"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "render-board-ref-vs-render",
   "cost": "medium",
   "scope": "the exact export on the low under ref_match, at the framing of the reference and of the game and in close-ups, next to the reference"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "unlit BaseColor and relief channels (Normal, Height, Roughness): broad, intermediate and fine detail with recessed cavities"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 3,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-09"
}
LESSON_JSON_END -->
# Technically complete painting is not visual quality: detail at three scales and recessed relief

**Symptom.** Shoulder pads were rejected for lack of cavities and detail after passing every technical check. A bracer hit the target of a grain metric and still came out speckled and orange.

**Cause.** A valid UV, bake, stack and set of maps were treated as if the material were ready. It had not been built at the scales of the reference, and the exact export had not been judged against it.

**Fix.**
- Build the material at three scales: broad structure of wear and tone; intermediate corrosion, cavities and abrasion; fine grain.
- Cavities have to read as recessed relief: coherent Normal and Height, a darkened recess and a change of roughness. Coloured dots are not enough.
- Judge the exact export under `ref_match`, at the framing of the reference and in close-ups, and also the unlit BaseColor and the relief channels.

**What to look for, per material.**
- **Iron:** no uniform noise, no even outline, no equal halo on every rivet; keep domes, short shadows, hammering, pits and ridges.
- **Paper:** no brown streaks, jagged edges or straw; cream sheets, few deep gaps, local dirt.
- **Stone and rim:** no milky blotch, no glowing rim; variation at several scales, few veins, dirt at the junction.
- **Cloth:** continuous grain without repetition, and a lining. **Leather:** wear of varying width that goes on across the thickness.

**Check.** A board of reference and render, and the channels one by one. A metric goes with the look and never releases a material: high-contrast stippling raises the energy of the grain without looking like grain. A noise tiled many times repeats its dimples; project it broadly and break it with independent masks.
