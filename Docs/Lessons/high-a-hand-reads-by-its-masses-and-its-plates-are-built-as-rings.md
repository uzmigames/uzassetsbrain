<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "high-a-hand-reads-by-its-masses-and-its-plates-are-built-as-rings",
 "title": "A sculpted hand reads by its masses, calm knuckles and plates built as rings; cloth comes last",
 "stages": ["geometry"],
 "archetypes": ["humanoid", "hand-accessory"],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {"check": "visual", "cost": "cheap", "scope": "beside the concept: six views, then back, palm, one fingertip and one whole plate near"},
  {"check": "manual-measurement", "cost": "cheap", "scope": "closed, no flat triangle, mirror exact, no cloth point inside a plate and no plate inside cloth, none through the forearm, length along the bones"}
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2027-01-02"
}
LESSON_JSON_END -->
# A sculpted hand reads by its masses, calm knuckles and plates built as rings; cloth comes last

**Symptom.** The first hands of a sculpted mannequin read as sticks and were refused: tubes set on a slab, the thumb from the side of the palm, webs too near the tips, tips cut square, plates cut out of a grid with teeth in their rims, no cloth.

**Cause.** Fingers, palm and thumb were made as separate shapes with no masses between them, and plates and relief were cut from whatever grid lay there.

**Fix,** in this order:
1. One table of numbers first: length of each bone, splay, bend, roll and breadth of each finger. Hand with glove .1136 of the height. Another body changes the table only.
2. Join the fingers with one another, then with the palm (blend 5 mm). The ball of the thumb starts at the wrist, blended over 18 mm. Two masses in the palm with a hollow between.
3. Finger sections full to the end, the cap an ellipse 1.38 half breadths long; a joint only 5 to 8 % broader (20 % looks sick).
4. Knuckles calm: heads at .2 of full height, valleys of 2.2 mm between them, webs raised.
5. The skin under a plate is calmed up to its rim (soften 5 mm, fade over 10 mm outside it), or the rim rises and falls with the knuckles.
6. Plates by rings, never by a grid: a smooth outline on a flat chart of the skin, swept as top, chamfer, edge radius, wall, underside. 2.4 mm thick, .35 mm over the skin, 3.6 mm apart at every joint.
7. A dark line round a plate: press the cloth in .5 mm along the rim.
8. Two folds at a joint on the palm side; main lines of the palm 1.9 to 2.5 mm deep before the cloth, or they drown in its pebbles.
9. Spread the points evenly in the skin (12 rounds, each put back on the surface) before the cloth: slivers caused 71 to 150 folds a hand, after it 0.
10. Cloth last, by a height brush, along the fingers, none under the plates (longest edge .27 mm).

Scripts: `hands_form.py` (table and masses), `hands_volume.py` (field and even points), `hands_glove.py` (folds), `hands_plates.py` (plates), `hands_weave.py` (cloth), `hands.py <cell>`.

**Check.** The two above, then the pictures.

**Limit.** One man's hand of 1.80 m, judged by its maker only; the owner has not accepted it yet. Left: knuckles still readable between the plates, the cloth reads as smooth from afar. About 7 million triangles for the pair. The game mesh is another matter: [low-hand-by-script-fingers-first-then-palm](low-hand-by-script-fingers-first-then-palm.md).
