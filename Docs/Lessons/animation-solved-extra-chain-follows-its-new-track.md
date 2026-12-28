<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "animation-solved-extra-chain-follows-its-new-track",
 "title": "A chain solved against a track is solved again when that track is laid anew for another use",
 "stages": [
  "rig"
 ],
 "archetypes": [
  "quadruped"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "every costume of the piece in the fastest clip, with and without the figure that holds it: the cord ends where its bone ends"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-28"
}
LESSON_JSON_END -->
# A chain solved against a track is solved again when that track is laid anew for another use

**Symptom.** For a showing without its rider the reins of a mount were laid on the neck, bone by bone, in every clip. On one costume the cord still stood a hand above the crest in the gallop. The new tracks were right, and so was the strap.

**Cause.** The cord of that costume hung on extra bones of its own. Their tracks lay in the costume's weights file and had been solved, frame by frame, against the old tracks. They did not know that the others had moved.

**Fix.** The same solve once more, over the new tracks, into a file of its own. The costume then has two weights files, one for each use; both names say which. Nothing else in the file differs (compare key by key).

**Before a track is changed.** Ask which files hold a motion that was solved from it: extra bones of clothes, straps, cords, tails of cloth. Each of them is part of the change.

**A second trap of the same day.** The depth of a strap under a cloth was first measured against all faces of the cloth, and its lining counted as "under" although the strap lay well on top. Only faces that look away from the body are the outside.
