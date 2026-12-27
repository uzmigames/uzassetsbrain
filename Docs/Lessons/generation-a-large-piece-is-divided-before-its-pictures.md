<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "generation-a-large-piece-is-divided-before-its-pictures",
 "title": "A large piece is divided before its pictures: count the centimetres a pixel of the generator has to carry",
 "stages": [
  "references",
  "generation"
 ],
 "archetypes": [
  "environment"
 ],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "longest side in metres x 100 / 930 = centimetres a pixel; at most 1.0 where a player can stand beside the piece, 1.5 where it is only seen from afar"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-26"
}
LESSON_JSON_END -->
# A large piece is divided before its pictures: count the centimetres a pixel of the generator has to carry

**Symptom.** A tower top of 42 m came from one picture and one generation. The outline was right and it had two million triangles, but mouldings, tracery and slates were soft waves. The owner sent it back: from such a high no normal map can be made.

**Cause.** The generator fits the longest side of the object into about 930 pixels, however large the file is. In a tower of 42 m a pixel is 4.6 cm of stone, in a wall of 8 m 0.9 cm. The number of triangles says nothing about it. The rule that splits a
complex creature ([lesson](generation-complexity-analysis-splits-the-high.md)) was known and had not been applied to masonry, because each piece looked simple.

**Fix, on trial.** In the list of pieces, before the first picture is ordered, compute the centimetres a pixel of every piece. What is above the limit gets its parts there and then:
- cut at a joint the thing has itself: string course, plinth, capital, middle axis;
- what repeats round an axis or along a wall is made once, as one side;
- every part has a picture of its own, made from the picture of the whole, so that style and scale stay the same;
- the parts are joined and looked at as a whole beside the first picture.

**Check.** The number, before the pictures; then the part in clay beside its picture at the size the player sees it.
