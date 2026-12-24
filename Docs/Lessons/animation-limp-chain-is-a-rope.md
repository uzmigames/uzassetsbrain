<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "animation-limp-chain-is-a-rope",
 "title": "A limp chain is a rope lying on the skin, not a row of pendulums",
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
   "cost": "medium",
   "scope": "sleep, death and knockdowns from above: no chain stands as an arch on its tip, no two lie alike"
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
# A limp chain is a rope lying on the skin, not a row of pendulums

**Symptom.** On a sleeping creature the chains on its back did not lie: they stood as arches on their tips and looked rigid.

**Cause.** Every bone fell as a pendulum of its own and never felt the weight of the bones after it. That model is right for a chain held up by muscle (`follow_through`), wrong for a limp one.

**Fix.** `Pipeline/rig/limp_rope.py`: points with length and bend constraints that pull both ways, on the outer skin of the posed body, the ground and the other chains. What mattered, in order:
1. two-way constraints;
2. low friction (0.3; at 0.7 the tips stuck and the arch came back);
3. contacts that do not push back (a chain had popped 23.5 cm in one frame);
4. a bend limit (42 degrees) and a cone at the root (34 degrees);
5. a loose curl of its own for every chain;
6. the muscles lead the chain down first and let go afterwards.

**Sleep.** The loop is the simulation itself, carried by the breathing ribs; the sleeping pose is its first sample and `sleep_enter` ends on it.

**Check.** The tests of `limp_rope.py`, and in the sleep loop the outer half of every chain under 35 % of the creature's height.

**Limit.** The chains now cross the back while the creature sleeps; a saddle on top of them is not tested.
