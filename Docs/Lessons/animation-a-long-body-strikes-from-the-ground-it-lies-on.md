<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "animation-a-long-body-strikes-from-the-ground-it-lies-on",
 "title": "A serpent's blow is measured at the place of the player, and its lying part carries it",
 "stages": [
  "rig"
 ],
 "archetypes": [
  "serpent"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "on each hit frame the distance of the striking part to the player's place, way of the lying part, top speed of the blow against the speed of its return and of its wind-up, lowest point of body and tail"
  },
  {
   "check": "manual-review",
   "cost": "cheap",
   "scope": "strips of every attack from the side and from above, by somebody who did not make them"
  }
 ],
 "author": "UzAssetsBrain",
 "date": "2027-01-01"
}
LESSON_JSON_END -->
# A serpent's blow is measured at the place of the player, and its lying part carries it

**Symptom.** Six attacks and a leap of a long serpent looked lively in the first strips. A second pair of eyes found bites that fell more than 2 m beside the player, a lying tail that slid about 1 m along the ground with every bite, a tail that came
back as fast as it had struck, tail lobes folded almost into a ring, and a leap that gained height with nothing touching the ground.

**Cause.** The keys were set on the head and the tip of the tail alone. Nothing asked where the player stands on the hit frame, nor what holds the rest of the body. The lobes of the tail were bent by drag in proportion to speed, without a limit.

**Fix.**
- The hit frame is set where the striking part passes the player's place, and the blow is aimed at that place.
- The part that lies on the ground stays there: about 0.2 m of way in a bite is enough. The raised part does the reaching.
- The return is clearly slower than the blow, about a third of its speed or less.
- Drag on thin ends has a limit in degrees.
- In a leap the rear stays on the ground for as long as the body gains upward speed; after that it is free flight, and the tail trails flat so that it does not go under the ground.
- In the death the neck is carried until the chest lies on the ground; the head lands last. Let go at once, the head strikes before the chest and the fall looks light.
- Where she lands or lifts off, the shape changes in the water or the air and only then touches the ground straight from above; changed while it touched, the body went 1 m into the ground and dragged 2.6 m.

**Check.** The numbers above for every attack, then strips from the side and from above. A wind-up as fast as the blow is good only when a hold stands between the two.

See also [animation-strike-goes-where-the-clip-looks](animation-strike-goes-where-the-clip-looks.md) and [animation-variety-comes-from-the-blow](animation-variety-comes-from-the-blow.md).
