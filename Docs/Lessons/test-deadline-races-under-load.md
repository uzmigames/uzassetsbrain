<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "test-deadline-races-under-load",
 "title": "Timing tests measure deadlines from an observed event, not from the test thread's start; unrelated tight timeouts fail under load",
 "stages": [
  "tooling"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "medium",
   "scope": "the test suite run in parallel with other builds"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-24"
}
LESSON_JSON_END -->
# Timing tests measure deadlines from an observed event, not from the test thread's start; unrelated tight timeouts fail under load

**Symptom.** Two test programs failed only while other builds were running; alone they passed.

**Cause.** One test slept 1600 ms from its own start while the 1500 ms deadline of the client began when its thread ran; a late thread let the download succeed, and the folder it wrote broke the next case. In the other, a write timeout of 300 ms that had nothing to do with the test ended the connection on a saturated processor.

**Fix.** Take the reference time after the event was observed, and give checks that do not test a timeout a generous one. Find the exact race before touching the product.

**Check.** The full suite (`ctest -j4`) while other builds run.
