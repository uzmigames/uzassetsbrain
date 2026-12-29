<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "process-agent-pinned-to-a-refused-model-never-runs-again",
 "title": "An agent whose conversation is pinned to a refused model never runs again",
 "stages": ["process"],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {"check": "transcript-tail", "cost": "cheap", "scope": "the last calls of every agent of the session after a change of model: a refusal of the account names the model that was sent"}
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "claude",
 "date": "2026-12-29"
}
LESSON_JSON_END -->
# An agent whose conversation is pinned to a refused model never runs again

**Symptom.** After the owner changed the model of the project, a running agent stopped without a report. The editor listed it as idle, its token counters stood exactly where they were before the change, and the tail of its transcript ended with "API Error: 403 This conversation uses only the model X (model sent to the API: Y)".

**Cause.** An agent keeps the model of the conversation it was started in. The account accepts only the model in use now, so every call of that agent is refused before it does any work. Resuming it (a message to its id) answers that the agent resumed, and nothing else: the counters do not move.

**Fix.** Start a new agent for the same step, with a brief that names the state on disk and what is out of scope. The new agent runs on the model in use now. What the old agent wrote to the disk before it stopped is not lost and is read again by the new one.

**Check.** After any change of model: read the tail of the transcript of every agent that was running, and watch the token counters of the agents in the editor. A refusal that names the model that was sent names the cause.

**Limit.** Holds for a conversation that keeps the model of its start. An agent of the same conversation started after the change runs on the new model.
