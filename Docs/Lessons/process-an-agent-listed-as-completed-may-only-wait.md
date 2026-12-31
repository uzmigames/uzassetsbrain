<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "process-an-agent-listed-as-completed-may-only-wait",
 "title": "An agent listed as completed may only be waiting for its own background job: without its report and its state on the disk nothing is called finished",
 "stages": ["process"],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "confirmed",
 "checks": [
  {"check": "manual", "cost": "cheap", "scope": "before an agent's work is called finished: its report is there, its state file names no next step, its commits are in the log"}
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-30"
}
LESSON_JSON_END -->

# An agent listed as completed may only wait

**Seen.** Two agents were listed as "completed". The owner was told that both works had ended. Their result files were empty: both had ended a turn while a background job of theirs waited for the graphics card, and the pictures they had to look at did not exist yet. It had to be taken back in the next message.

**Cause.** The status speaks of the turn, not of the work. An agent that starts a long job in the background and stops talking is listed in the same way as one that has handed back. The notice that says "waiting on its own background work" can come later than the list.

**Fix.** The state file of each agent was read: it named what was running and what came next. The owner got the correction at once, and no second agent was started for the same work.

**Check.** Finished means three things together: the report is there, the state file names no next step, and the commits are in the log. An empty result means waiting. Such an agent goes on by itself when its job ends; a second one on the same files would do the work twice.
