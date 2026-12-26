<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "hair-cards-after-the-high",
 "title": "Hair is never part of the generation: hair-free views for the high, then guide curves, cards and a strand atlas",
 "stages": [
  "generation",
  "low_uv"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "triangle-level contacts between every hair card and the body: 0"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "hair lengths and root positions against the reference with hair (height of the tail tip, mane, forelock, tufts)"
  },
  {
   "check": "visual",
   "cost": "medium",
   "scope": "the cards rendered with their atlas alpha from front, back, side and three-quarter plus root closes, beside the reference with hair: hidden roots, varied tips, no hard strips or abrupt bends"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-19"
}
LESSON_JSON_END -->
# Hair is never part of the generation: hair-free views for the high, then guide curves, cards and a strand atlas

**Symptom.** The high of a saddled quadruped made from views with hair: mane, forelock, tail and fetlock feathering came back as melted, perforated sheets; the tail dripped between the legs and through the chest; most "melted" findings sat on or next to hair.

**Cause.** The generator cannot build hair; it fuses strands into a shell and the defect spreads to the anatomy around it. Only fixed, stylized, sculpted hair may come with the generation.

**Fix.**
1. The reference package carries hair-free views of the same pose; they are the input of the high. With them the hair findings disappeared.
2. Guide curves on the approved high from landmarks read on the dorsal profile (poll, withers, tail dock, fetlocks), seeded: mane falling to one side of the neck, forelock over the forehead, tail from the first part of the chain, feathering behind each fetlock. The curves are the one source of the hair, for cards and for a groom.
3. Cards: ribbons tapering from root to tip, UV in the columns of the strand atlas, joined into the low as their own material with their own texture set. Not baked: there is no high; their maps come from the atlas.
4. Strand atlas rendered from real strands: 8 columns x 160 strands at 4K; BaseColor, Opacity, RootTip.

Tools: `Pipeline/generation/quadruped_hair.py`, `hair_cards_blender.py`, `hair_atlas_blender.py`.

**What the reviews caught, in order.**
- Counts and placement: a sparse tail starting late on the chain, a thin short mane, the forelock behind the ears. Counts x1.7, the tail from the end of the croup narrowing to the fetlocks, the forelock between the ears, tufts of 11-17 cm.
- Cards through the body: pushing card vertices 12 mm off the skin leaves quads crossing thin parts. Test every card triangle against the body, cut the card before its first touching segment, drop a card that touches at the root.
- The read of the hair: with 0 contacts the mane still had repeated straight ends and the root of the tail looked like stacked strips with an abrupt bend. The number of contacts and the length are necessary; they are not the look.

**Check.** 0 triangle contacts; lengths against the reference; the alpha render in four views plus root closes beside the reference with hair.

**Head hair of a near-human** needs narrower cards in bundles: [Near-Human-Guide, section 5](../Near-Human-Guide.md#5-head-hair).

**Limit.** The numbers are for one quadruped 1.88 m high.
