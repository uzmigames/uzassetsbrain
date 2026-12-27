<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "hair-four-joints-are-fitted-not-cut",
 "title": "Hair roots that were given the weights of the skin leave it when the mix is cut to the four heaviest joints: fit the four joints over poses, and ask first how much of the hole that distance explains",
 "stages": [
  "rig"
 ],
 "archetypes": [
  "quadruped"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {"check": "manual-measurement", "cost": "cheap", "scope": "in the deepest bend of the neck, the distance of every root corner of the hair from the place on the drawn skin it grew on (the skin with its own four joints a corner): the 95th of 100 no more than a millimetre or two over what the very weights of the skin would give"},
  {"check": "manual-measurement", "cost": "cheap", "scope": "before a cure of the binding is built: the length of the skin under the hair line in the bend against rest, part by part; where it is more than one and a half times as long, the hole is the stretch of the skin and the binding cannot close it"}
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-27"
}
LESSON_JSON_END -->
# Hair roots that were given the weights of the skin leave it when the mix is cut to the four heaviest joints: fit the four joints over poses, and ask first how much of the hole that distance explains

**Symptom.** A long mane on a quadruped with a neck of six joints. When the head goes down to graze, the mane opens near the withers and bare neck shows, although every root had been given "the weights of the skin below it". Measured in the deepest frame against the skin as the viewer draws it: the root corners lay 2.5 mm from the place they grew on in the middle, 33 mm at the 95th of 100 and 110 mm at worst, between 51 mm inside the skin and 17 mm above it; in the two eighths of the crest before the withers the 95th was 35 and 70 mm.

**Cause.** Two things, and only the first is a matter of the binding.
1. The weights of a root are a mix over the skin corners near it, and where the root passes into a hanging chain the chain joints come on top: five to ten joints a corner. The viewer and the engine draw four. The plain cut to the four heaviest dropped more than 2 % of the weight on a quarter of the corners and up to 31 % on the worst, always the joints that turn most in a deep bend. The skin itself is drawn with its own four joints, so the measure is taken against that skin, not against the full weights.
2. The skin under the hair line was 1.8 times as long in the bend as at rest, and 2.8 and 3.6 times in the two eighths before the withers, because the bend of the neck sits at its base. The same cards then cover a third of the skin. This was in the first table and was not read as the main cause.

**Fix.** For the distance: the uncut mix is kept as the goal (where it carries each corner in some twenty poses: the deep bends, the rear, the gaits, the turns, rest), and four joints with their weights are fitted to those places by least squares without negative weights, the lightest candidate dropped until four remain (`fit4` in `Pipeline/hair/skin_ride.py`; the place on the skin and the offset that turns with it: `on_skin`, `place`, `turned`). Root corners after it: 0.6 mm in the middle and 7.3 mm at the 95th, where the very weights of the skin give 6.7; thirteen poses that were not in the fit hold the same. Rest and gallop look the same as before.

**Check.** The two measures in the head of this card, in this order: the stretch of the skin first, then the distance of the roots. And the same frame before and after from both sides before the cure is called one: here the share of coat seen in the box of the hole went from 11.7 to 12.4 %, no change, with the roots on the skin.

**Limit.** The fit cures the distance, not the cover. Where the skin stretches three times, the hole stays until the skin stretches less there (its weights) or more cards lie in that place, hidden at rest. Hair on the far side of the neck that has no chain turns with the neck and does not fall by its weight in the bend; no binding to the skin changes that.
