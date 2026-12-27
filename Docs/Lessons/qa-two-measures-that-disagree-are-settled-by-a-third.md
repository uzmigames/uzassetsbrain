<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "qa-two-measures-that-disagree-are-settled-by-a-third",
 "title": "Two instruments that disagree are settled by a third before the next stage; a failing depth is read by where its points lie",
 "stages": [
  "qa",
  "fit"
 ],
 "archetypes": [
  "quadruped",
  "cloth-tunic"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "when two checks disagree: a third, independent one (a render of the low and of the high in the real renderer) before the next stage"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "for a depth that fails: where the deep points lie, seen or hidden, before the visible part is moved"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-27"
}
LESSON_JSON_END -->
# Two instruments that disagree are settled by a third before the next stage; a failing depth is read by where its points lie

**Symptom.** A quick painter showed specks of skin along the crest of a neck cloth; the depth measure named nothing there. In the same round a depth measure failed on a band whose deep points were all under hair.

**Cause.** Every instrument has a blind side. The quick painter draws the faces of the low without the care of a renderer; the depth measure samples points and says nothing of where they lie.

**Fix.** Do not choose the kinder instrument. A render of the low and of the high in the real renderer showed a clean crest: the specks were the quick painter's. For the band, the place of the deep points was asked before anything visible was moved.

**Check.** The third look is made before the next stage starts, and its picture is kept beside the two numbers.

**Limit.** A third instrument costs a render; it is for a disagreement, not for every measure.
