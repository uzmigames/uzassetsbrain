<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "views-front-and-back-one-width",
 "title": "The back view was a quarter wider than the front, and every model that looked at the board passed it",
 "stages": [
  "references",
  "generation"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "confirmed",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "every set of four views, colour and clay, before the owner sees it and again before the generation: python Pipeline/generation/local3d/view_check.py --views FRONT BACK LEFT RIGHT"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 2,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-29"
}
LESSON_JSON_END -->
# The back view was a quarter wider than the front, and every model that looked at the board passed it

**Symptom.** The clay front and back of a long-legged pack animal were twice as wide as the approved colour views. After the correction the back was still 23 % wider than the front. The board was called undistorted, and the body generated from it had hind legs at 80 % of the width in the picture.

**Cause.** Each view is a picture of its own, and the picture model fills the frame: seen from behind, the same body comes out broader. On a board one reads each view by itself. The question "is it good?" got a yes; nobody asked for a number.

**Fix.** Seen from far away, the outline of the back is the outline of the front in a mirror, and the left is the mirror of the right. So the script measures width over height, lays one outline over the mirror of the other and counts the legs near the ground. A set outside the limits is not generated: correct the wrong view from the right one, never by squeezing the picture.

**Limits.**

| What | Limit |
|---|---|
| back against front, a whole body | 0.94 to 1.06 |
| back against front, one piece (ear, leg, saddle) | 0.88 to 1.13 |
| clay against its own colour view | 0.95 to 1.05 |
| one side over the mirror of the other | at least 0.80 |
| rows near the top where the front shows a pair apart and the side shows it apart too | under 0.25 |

**Tried on** six bodies whose highs were accepted: two horses 1.039 and 0.970, two humanoid demons 1.001 and 0.980, a pig 0.989, a goat 1.007; clay against colour 0.995 to 1.021. Refused: the pack animal 1.232, its load 0.929, and a two-legged riding bird 0.799. Some older bodies lie outside (0.850 to 0.939) and still became good models: the limit asks for a corrected picture, it does not say that a finished high is bad.

**One of each pair in the side view.** A long-eared animal was generated with four ears: its side view showed the far ear beside the near one, and the generator built both pairs. A side view is seen strictly level: one ear, one horn, one nostril, one half of the lip; the far one lies behind it. A far part in the picture is taken out by a script, no new picture is needed. The script refuses such a set since 2026-12-30; what really stands apart (horns turned forward, several tentacles a side) is named in the note of the board as `"pair_apart_in_the_side": "what and why"`.

**Not a fault:** a pose that differs on purpose (a turned head, a tail to one side). It is said in the note of the board as `"front_and_back_differ": "what differs and why"`, not by a wider limit.

**A look still counts, with the right question.** Two reviewers refused the same board without a hint when they were asked: "All views have to show the same body, seen straight from each side. Compare the views with each other and with a real animal of that kind. PASS, or FAIL with row, view, fault and what to change."
