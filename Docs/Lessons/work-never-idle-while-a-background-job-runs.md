<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "work-never-idle-while-a-background-job-runs",
 "title": "Never idle while a background job runs",
 "stages": [],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "proposed",
 "checks": [
  {
   "check": "manual-visual",
   "cost": "cheap",
   "scope": "while a background job runs: its progress was checked on disk or by its status, the next independent step is moving, and the owner was told what is running and what comes next"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-30"
}
LESSON_JSON_END -->

# Never idle while a background job runs

Cause: on the Ostard high (2026-12-30) the producing session launched the head
generation agent and then sat waiting for its completion notice. The GPU guard
had refused the start (22.2 of 24 GiB in use) and the agent worked through it
alone while the owner saw a stopped session. He corrected it: why are you
stopped.

Fix: while a background job runs, the producing session (1) checks its real
progress — its work folder, its logs, its status snapshot, not just the
notice; (2) keeps the next INDEPENDENT step moving (another agent, another
kind of resource: pictures need no GPU); (3) ends every reply with what is
running and what comes next. A block is named at once with its cause (GPU
busy, a guard, a service) and the way around it.
Repeated the same day: the session still looked dead between replies. The
enforcement is stronger: when the next step depends on an agent's result, WAIT
ON THAT AGENT IN THE FOREGROUND (or block on its task) and report as it lands
— the session that talks with the owner never goes idle while the critical
work runs. Background is only for work nothing waits on.

Check: at any moment the owner asks, the session can say what is running,
what it already produced on disk, and what is moving beside it.
