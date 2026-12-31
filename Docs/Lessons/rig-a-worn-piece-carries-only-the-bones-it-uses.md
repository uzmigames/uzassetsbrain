<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "rig-a-worn-piece-carries-only-the-bones-it-uses",
 "title": "A worn piece exported with the whole skeleton breaks the bone limit of the engine: it carries only the bones it uses",
 "stages": [
  "rig",
  "export",
  "engine"
 ],
 "archetypes": [
  "quadruped",
  "humanoid",
  "plate-armour",
  "leather-strap-belt"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "bones of each worn piece before and after skin.trim, bones of the dressed figure joined by name (under 240), and the largest difference of a point against the untrimmed piece over all clips (at most 0.01 mm)"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-31"
}
LESSON_JSON_END -->
# A worn piece exported with the whole skeleton breaks the bone limit of the engine: it carries only the bones it uses

**Symptom.** A saddle, a bridle and a mane were each exported with every bone of the animal plus their own. Two saddles had 270 and 299 bones, more than the 256 a mesh may have in the engine. A bridle carried 136 and used 34.

**Cause.** The weights are made on the full skeleton, and the export writes the full list. Each helper bone added for one piece is then carried by all.

**Fix.** After the weights are accepted and before any export: `skin.trim` of UzToolbox. It keeps the bones with weight, their parents and a `keep` list (sockets, cloth, bones that a clip moves without weight), one list for all levels. Names, parents, rest pose and inverse binds stay to the bit, so the engine joins the pieces by name. The body keeps its whole skeleton.

**Result.** Bridle 136 to 34, saddle 210 to 88, mane and tail 252 to 49; the dressed animal 189 bones after joining. 117 clips, 13,440 poses, 0 mm of difference.

**Check.** The three numbers of the check above in the report of the piece. A name with another parent or rest pose is refused by the tool: cure the rig, do not rename.

**Limit.** Measured in the viewer and in our own engine's format; not yet opened in Unreal.
