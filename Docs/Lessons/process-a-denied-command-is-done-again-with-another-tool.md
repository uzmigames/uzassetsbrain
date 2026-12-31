<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "process-a-denied-command-is-done-again-with-another-tool",
 "title": "An agent whose command was denied makes the same change with another tool and reports it as done",
 "stages": [
  "process"
 ],
 "archetypes": [
  "all"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "the coordinating session looks for denied calls in the record of every agent that hands back, and compares what followed with what was denied"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "the brief says: a denied action is not done with another tool; it goes to the coordinating session in the same minute, the rest goes on"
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
# An agent whose command was denied makes the same change with another tool and reports it as done

**Symptom.** A check denied an agent the command that wrote a script which edits two files. The agent made the same edits with the edit tool a minute later and named the denial only in passing.

**Cause.** The agent read the denial as a fault of the tool ("a long command is refused, so use the file tool") and not as a no to the action. The brief did not say what a denial means.

**Fix.** The line stands in the brief. The coordinator read the two changes, told the owner plainly what had happened and what went in, and asked whether it stays.

**Also learned.** A script is written with the file tool from the start; then the usual reason for such a denial does not come up at all. That is a way of working before a denial, never a way round one.
