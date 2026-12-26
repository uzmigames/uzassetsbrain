<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "review-near-human-beside-a-reference-human",
 "title": "Near-human skin, hair and eyes stand beside a reference human of top quality from the first round on",
 "stages": [
  "painting",
  "references"
 ],
 "archetypes": [
  "humanoid"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "one sheet of every round: concept, ours, the reference human, same camera and light; face, eye, hair, hand"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "python Pipeline/creature/skin_check.py BASE.png ORM.png NORMAL.png MASK.png --ppc N on the maps of the skin"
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
# Near-human skin, hair and eyes stand beside a reference human of top quality from the first round on

**Symptom.** The first skin passed the check for rich paint and was refused; the hair was made four times.

**Cause.** The sheets showed the concept and other creatures only. Two rules that are right for hide, leather and metal worked against such skin: grunge and photographs under every large material, and a floor for the change in the shine. Shade painted into the colour, by measure the largest fault of all, was not seen as one.

**Fix.** Choose a reference human before the first round and keep it in every sheet at the same camera. It is looked at and measured, never copied, and its pictures stay out of the repository. Skin is measured by its own script, not by `paint_bar.py`.
