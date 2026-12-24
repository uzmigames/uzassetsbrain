<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "animation-variety-comes-from-the-blow",
 "title": "What repeats in front of the player needs versions: a new attack is a new reach, a new fall is a new blow",
 "stages": [
  "rig",
  "engine"
 ],
 "archetypes": [
  "quadruped"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "the set holds four idle breaks, one death with its death_start and five attacks; judge() passes on all of them"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "distance between a striking paw and the skull and jaw on every frame of a claw attack"
  },
  {
   "check": "manual-measurement",
   "cost": "medium",
   "scope": "Pipeline/engine/ue_animbp_live.py: a pawn standing in a simulation plays every idle break and the death"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-21"
}
LESSON_JSON_END -->
# What repeats in front of the player needs versions: a new attack is a new reach, a new fall is a new blow

**Symptom.** With one idle and one attack a creature looks mechanical after a minute. Walk, run and the rest of the locomotion may be one standard clip each.

**Cause.** One clip per action: the player stands in front of the idle and of the blow, and sees the same one every few seconds.

**Fix.**
- **Attack.** Each one has its own reach, height and rhythm: hook, overhead chop, quick stab, wide sweep, leap.
- **Idle.** A break leaves from the first pose of the idle and ends on it, so any of them can follow any other.
- **Knockdown and death.** Only what comes before `let_go` changes: where the blow lands, the kick given to the body and the order in which the legs give. The physics makes the rest different by itself. `death_start` is the cut of the first 18 or 24 frames of the full clip, still moving, so both always agree. One well-made death per creature is enough; the variety belongs to the idles and attacks.
- **Engine.** The Animation Blueprint draws an idle break every 8 to 14 s, never the same twice in a row.

**Check.** A paw that crosses in front of the body is measured against the head. A claw hook passed 0.3 cm from the open jaw and no band of the judge saw it; raising the head, closing the jaw during the pass and lowering the paw's path gave 2.6 cm.

**Limit.** A slow collapse has no `death_start`: its point is the time it takes. A pounce uses nearly all of the drag allowance (6.0 of 6.2 cm on the measured quadruped) in the single frame of the landing.
