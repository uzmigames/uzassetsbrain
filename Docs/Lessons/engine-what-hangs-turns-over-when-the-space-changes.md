<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "engine-what-hangs-turns-over-when-the-space-changes",
 "title": "What hangs on a mount turns over or becomes no number: simulate in the space of the component, damp by share, push little",
 "stages": [
  "engine"
 ],
 "archetypes": [
  "quadruped",
  "hand-accessory"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "the settings read back from the compiled graph: space of the component, damping between 0 and 1, boxes not thinner than a tenth of the arm, more than the default iterations, a clamp on the push"
  },
  {
   "check": "manual-measurement",
   "cost": "medium",
   "scope": "a course in the running map without pictures, every section one line: largest turn of each hanging bone against its carrier, with and without a rider, and a failure at 120 degrees; places that are no number are a failure of their own"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 2,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-28"
}
LESSON_JSON_END -->
# What hangs on a mount turns over or becomes no number: simulate in the space of the component, damp by share, push little

**Symptom.** Stirrups, their irons and a bottle hang on a saddle and move by small physics bodies inside the animation graph. First the bones got places that are no number, and nothing else could be judged. After that they stood on their heads, a half turn, when the rider left or the animal braked.

**Cause.** Three, one behind the other.
1. The damping of such a body is a share of the speed, between 0 and 1. A rate written there, as in other physics tools, makes it swing up until the numbers break.
2. Bodies simulated in the space of the world keep their place there while the node has no weight, because the foot holds the stirrup. When the weight comes back, they are flung across the whole way the animal has gone.
3. A small box on a long arm has almost no inertia; the limits of the joint are then too weak to hold it.

**Fix.** Simulate in the space of the component. Damping as a share. Larger boxes, and more solver iterations (16 before and 4 after the contact worked). What the movement of the animal gives as a push goes in through a clamp: 500 cm/s2 was too much, 150 was calm and still alive.

**First ask who carries the swing.** When the clips already hold a solved swing, do not simulate it again. The graph then throws the good one away, and every braking kicks the new one. In the second round the iron stood on its head at the braking (179 degrees) although the settings above were right. The nodes of the stirrups were taken out: 37 degrees at most, through changes of gait, stops, turns, jumps and the fall. Simulate only what no clip moves.

**State.** The settings: worked in one course of 200 seconds with gaits, turns, jumps, stops, attacks and a fall. Without a rider the strap turned 18 degrees at most, the bottle 39, the iron 57 in the gallop and 112 for a moment when the animal braked from it. That last one stayed under the limit of 120 and still was wrong to the eye: a number under a limit does not replace the film.

**Check.** Read the settings back first. Then the course without pictures. Its best place to look is the change, not the gait: the rider leaves, the animal brakes, the animal lies down. Write one line per section while it runs; a test that writes only at its end is lost when somebody needs the machine. For a film, stop the clock of the animal wholly while a picture is written; strong slow motion instead kicks what is simulated. Count the steps of the running map, not those of the editor.

**Limit.** For a few hanging things that nobody touches. What the player takes into the hand, or what has to collide with the ground, needs bodies of the physics asset.
