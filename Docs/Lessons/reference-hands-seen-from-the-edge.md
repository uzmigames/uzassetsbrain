<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "reference-hands-seen-from-the-edge",
 "title": "Hands drawn like a fan in the front and back views come out turned: with lowered arms the front shows the thumb side",
 "stages": [
  "references",
  "generation"
 ],
 "archetypes": [
  "humanoid"
 ],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "before any picture is sent: a script reads the text; it refuses a front or back view without its block of the hands, or one that asks for finger tips apart, gaps or a fan"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "front view: thumb nearest, the other fingers behind it; back view: little finger nearest; side views: the whole back of the hand, a gap between every two fingers"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 2,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-26"
}
LESSON_JSON_END -->
# Hands drawn like a fan in the front and back views come out turned: with lowered arms the front shows the thumb side

**Symptom.** The front and back views showed the whole back of the hand, opened like a fan. The generated hands were turned out of the A-pose by about 60 degrees.

**Cause.** Our own text. "A gap between every finger", asked of the front view, makes the picture model turn the palm to the camera, because only so the gaps can be seen.

**Fix.** With lowered arms the palm faces the thigh in every view. Front: the thumb side. Back: the little-finger side. Left and right: the whole back of the hand with gaps; the fingers are counted there. The generator has to get the side views too, or it merges fingers it only sees from their edge.

**If the high is already made.** Cut both hands under a wrap or cuff and turn them as rigid pieces (59.75 and 63.5 degrees there); the cuff hides the cut. No second generation needed.

**It came back.** The rule and the text to copy were written down, and the next figure was asked for again with "all finger tips apart", from an input picture whose hands were already open. The front and the back then showed the same hand: the whole back of it, thumb toward the body, which no real hand can do. The look counted five fingers and passed it. Two things cure it: the program that sends pictures refuses such a text, and a render of a real body in the rest pose, both hands enlarged, goes along as the guide. In the look, lay front and back side by side: they must show opposite edges.
