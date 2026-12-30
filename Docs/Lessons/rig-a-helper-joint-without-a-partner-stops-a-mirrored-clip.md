<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "rig-a-helper-joint-without-a-partner-stops-a-mirrored-clip",
 "title": "A mirrored clip failed when numbered helper joints came in: not every joint with a side in its name has a partner",
 "stages": ["rig"],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {"check": "automated-test", "cost": "cheap", "scope": "mirror a clip of a skeleton with lay_l_01..14 and lay_r_15..28: it goes through, and the joints without a partner that move are named"}
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-29"
}
LESSON_JSON_END -->
# A mirrored clip failed when numbered helper joints came in: not every joint with a side in its name has a partner

**Symptom.** A pack that makes the left turn out of the right one had worked for days and failed twice by itself after a build that brought new helper joints for the blanket of a lying mount.

**Cause.** The mirror took every joint with `_l` or `_r` in its name and looked for the same name on the other side. The helpers were numbered through (`lay_l_01` to `14`, then `lay_r_15` to `28`), so none had a partner.

**Fix.** A joint without a partner keeps its own track in the mirrored clip, and the command names those that move in it, so that somebody looks at them.

**How to catch it earlier.** Number the helpers of each side from 1, so that the pairs exist. Where that is too late, run the pack once in the same work block in which new joints come in.
