<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "process-order-loses-a-sentence-on-the-way-to-the-agent",
 "title": "An order with several wishes loses one on the way to the agent: every sentence of the owner goes into the brief or into the visible queue",
 "stages": [
  "process"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "before the brief is sent: count the wishes in the owner's words and point to each one in the brief or in the queue"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 2,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-26"
}
LESSON_JSON_END -->
# An order with several wishes loses one on the way to the agent: every sentence of the owner goes into the brief or into the visible queue

**Symptom.** The owner asked for several changes of one tool in a row. The agent delivered the large ones; one small wish (where the messages of the window stand) was missing, and nobody noticed until the owner asked again.

**Cause.** The coordinator wrote the brief in its own words and summed the wishes up. The small one was in no list: neither in the brief, nor in what the owner sees as waiting. An agent cannot miss what it was never told.

**Fix.** The owner's words go into the brief as they were said. What an agent does not take at once becomes a line of the queue that the owner sees beside the running work, and leaves it only when it is delivered.

**Check.** One wish, one place. A wish that is in neither place is sent on before the answer to the owner is written.

**Second form of the same fault: nobody is on it.** A piece whose agent was stopped (a change of account, a pause) stood in the list as open while other agents worked for forty minutes; the owner found it, not the coordinator. An open line looks like work and is none. So, at every return and whenever an agent ends: go through the open requests and name for each the agent that is on it, or the reason why nobody is; what has neither gets an agent before anything new starts. What comes back is held against the words of the order wish by wish, and the picture is looked at, before it is called done.
