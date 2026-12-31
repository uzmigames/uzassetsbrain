<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "tooling-read-only-flag-kills-the-agent",
 "title": "A read-only flag on a started agent kills it before the first file: start it without the flag and put the rule in the task",
 "stages": [
  "tooling"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "read the first report of a read-only agent at once; a report that says the model went to auto and was ended sends the same task to a new agent without the flag"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 2,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-31"
}
LESSON_JSON_END -->
# A read-only flag on a started agent kills it before the first file: start it without the flag and put the rule in the task

**Symptom.** Two analysis agents started in NextEditor with `read_only: true` failed seconds after the start. The editor reported: "Its model did not go to the mode that only reads, but to 'auto', so it was ended before it could change something." Both died the same way, before reading anything.

**Cause.** The `read_only` flag of the start tool depends on the agent process coming up in the read-only permission mode. The model came up in "auto" instead, and the editor ended the agent preemptively. Retrying with the same flag fails the same way.

**Fix.** Start the agent without the flag and write the read-only rule as the first lines of the task: what may not be created, modified, moved or deleted, and that violating it aborts the task. The two analysis agents restarted this way ran to the end and changed nothing.

**Check.** Read the first report of a read-only agent as soon as it arrives. If it says the model went to "auto" and was ended, restart the same task without the flag instead of retrying with it.

**Limit.** A read-only rule that lives only in the task text is enforced by instruction, not by the tool; it is for cooperative analysis agents, not for a task that must be protected from its own model.
