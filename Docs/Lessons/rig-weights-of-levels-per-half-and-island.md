<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "rig-weights-of-levels-per-half-and-island",
 "title": "A level of detail welds what only touches in the low: its weights are taken over per half and per island, not from the nearest point",
 "stages": [
  "rig"
 ],
 "archetypes": [
  "plate-armour",
  "cloth-tunic"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "largest stretch of an edge of every stiff piece over all clips, in every level: zero"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "seam between the halves and overlapping plates of each level in the widest stride"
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

# A level of detail welds what only touches in the low: its weights are taken over per half and per island, not from the nearest point

**Symptom.** The weights of the low were right. Carried over by the nearest point, a level could give points of one half the weights of the other, and a stiff plate two bones.

**Cause.** The reduction welds what only touches in the low: the two halves of a skirt at their seam, or two plates that lie on each other. One connected piece of the level is then made from several pieces of the low.

**Fix.** Each connected piece of the level votes from which piece of the low it comes, by place and by normal (a normal that points the other way counts as some millimetres). A stiff piece stays on the one bone of its source. If it was made from two stiff pieces, each island of its UV map votes alone. In cloth each point keeps the half it comes from.

**Check.** The edges of stiff pieces stretch by zero in every clip, in every level; here below 0.00001 mm.

**Limit.** It does not mend the form of a level: small patches of the lower layer can still show close up in the coarsest one.
