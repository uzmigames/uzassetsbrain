<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "process-an-accepted-state-is-frozen-as-a-copy-with-its-sums",
 "title": "An accepted state is frozen as a copy with its checksums before anybody goes on",
 "stages": [
  "process",
  "painting",
  "export"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "the delivered files have the checksums of the frozen copy"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2027-01-02"
}
LESSON_JSON_END -->
# An accepted state is frozen as a copy with its checksums before anybody goes on

**Symptom.** The accepted weights of a model were overwritten by one wrong run of their own script. Two colour variants nearly went out with a fault that had been mended in the base: they had been painted before the mend, and the delivery only asked whether the files were the same as their source.

**Cause.** A work folder holds the newest state, not the accepted one. The two are the same only in the minute of the acceptance.

**Fix.** In that minute the files are copied to a folder of their own with a list of checksums, and the delivery reads only from there. A script that writes an accepted file refuses without an extra word. Whoever mends a base makes its variants again in the same block, and the delivery stops when a variant is older than its base.

**Check.** The checksums of the delivered files against the list. A date or a file name does not prove which state it is.
