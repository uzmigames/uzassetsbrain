<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "fit-clearance-penetration-scope",
 "title": "Minimum distance does not classify contact, intentional coverage or an open shell",
 "stages": [
  "fit",
  "coverage"
 ],
 "archetypes": [
  "humanoid",
  "plate-armour",
  "cloth-tunic"
 ],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "render-ref-view-crops",
   "cost": "medium",
   "scope": "front, back, both sides and three-quarters, plus closes of the contact; no piece visibly passing through another"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "minimum distance and points inside the shell, only as a diagnostic with a written scope"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 2,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-09"
}
LESSON_JSON_END -->
# Minimum distance does not classify contact, intentional coverage or an open shell

**Symptom.** A bone passed through a tunic and a shoulder pad went into it. The automatic clearance measurement did not flag either of them in a useful way.

**Cause.** A single minimum-distance number mixes three different situations:
- correct contact;
- an inner layer that should have been cut;
- visible penetration.

An open shell also confuses the "point inside" test.

**Fix.**
- What stays covered is cut in the equipped variant: body under the tunic, tunic under the shoulder pad.
- What stays visible is fixed by placement.
- Each measurement records its scope: which pieces, which pose, which regions.

**Check.** Look at the reference views and at closes of the contact. The number only serves as a diagnostic.

**Limit.** A distance measured from low to high is one-sided: it does not replace a two-way surface distance or a look at the silhouette. Contacts that are right at rest have to be looked at again in poses.
