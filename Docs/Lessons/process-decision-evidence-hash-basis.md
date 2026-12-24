<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "process-decision-evidence-hash-basis",
 "title": "Two hashes of the same file look like a conflict: always name what was hashed",
 "stages": [
  "process"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "the request shows adopted_recipe.file_sha256 and candidate_recipe.file_sha256 beside the canonical digests, and the context quotes the file hash"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 2,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-30"
}
LESSON_JSON_END -->
# Two hashes of the same file look like a conflict: always name what was hashed

**Symptom.** Independent reviewers refused the same recipe change twice because "the recipe hashes do not match".

**Cause.** One part of the evidence showed the sha256 of the file's bytes, another the digest of the canonical JSON (sorted keys, compact separators). Both described the same bytes, but nothing said so, and a reviewer told not to assume reads two different recipes.

**Fix.** The runner's `recipe_delta` states its `hash_basis` and carries the file hash beside the canonical digest.

**Check.** The text for the reviewer quotes the file hash that the request shows. Never call a canonical digest "the hash of the recipe".
