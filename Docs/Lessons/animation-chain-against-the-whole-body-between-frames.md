<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "animation-chain-against-the-whole-body-between-frames",
 "title": "Check a whip, rope or tail against the whole skinned body, in the finished build, and between the frames too",
 "stages": [
  "rig",
  "engine"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "every clip of the finished file, four moments a frame: how deep the surface of the chain lies in the skinned body"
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
# Check a whip, rope or tail against the whole skinned body, in the finished build, and between the frames too

**Symptom.** Now and then a whip passed through the body that carried it, although the clips had passed their checks. In the finished build 12 of 61 clips had it deeper than 3 mm, the worst 53 mm, straight through the thigh.

**Causes, four, each enough by itself.**
- The rope was solved against capsules of thighs, calves and trunk. Forearms, boots, wings, tail and belt were not there.
- The checks left pairs out (whip against the right arm) and looked at every third frame.
- Nobody looked between the frames. Sixteen bones that each turn by up to 73 degrees in a frame are drawn by turning every bone half way, and that is not where a rope would be: it cut through the arm with both frames beside it clean.
- The check ran on the clips as they were made; the build then moved grip and arms.

**Fix.** Work on the finished file. The rope keeps its way of the clip, the skinned mesh pushes it out through its thickness, and the chain gets four keys a frame. Nothing else changes, first and last frame stay. The worst place went from 53 to about 10 mm.

**What did not work.** Letting the rope run through the whole clip as free physics with the clip as its goal: it caught on a leg or a wing and was dragged up to a metre away. In a solver of your own a push must not give speed, and the smallest way out is searched for each place by itself.

**Check.** Whatever a check leaves out (a pair, frames, a part) is written beside its result. "Clean" without that was read as "clean everywhere".
