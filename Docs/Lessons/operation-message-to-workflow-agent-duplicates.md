<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "operation-message-to-workflow-agent-duplicates",
 "title": "Claude Code: a message to an agent of a running workflow starts a second copy of it",
 "stages": [
  "operation"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "before messaging a worker, check whether it runs inside a Workflow; if it does, change the workflow or stop it"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-11-03"
}
LESSON_JSON_END -->
# Claude Code: a message to an agent of a running workflow starts a second copy of it

**Symptom.** Three workers inside a running Workflow were sent a message with a changed instruction. From that moment each folder had two writers: one copy overwrote the manifest and receipt of the other, and the output ended with files from two executions.

**Cause.** SendMessage to an agent hosted by a workflow does not reach the running execution: it resumes the agent from its transcript as a separate one, while the workflow's own execution keeps running.

**Fix.** Instructions for workflow agents go into the workflow script (a new step, or stop and start again with the changed prompt), never through SendMessage. After an accidental resume, stop the resumed copy.

**Check.** Before messaging a worker, look at the list of agents: one that belongs to a workflow is not listed as your subagent until a message resumes it. After an accident, find out who wrote which file before using the outputs.
