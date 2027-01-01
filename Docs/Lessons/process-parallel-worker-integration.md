<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "process-parallel-worker-integration",
 "title": "Parallel workers: each owns its files, one of them merges the shared ones, ignored test files are added by force, one commit per unit",
 "stages": [
  "process",
  "tooling"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "medium",
   "scope": "the full test suite on the main branch after every merge; git status --ignored in the worker's folder before it hands back"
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
# Parallel workers: each owns its files, one of them merges the shared ones, ignored test files are added by force, one commit per unit

**Symptom.** With eight workers on one code base: the tests of a worker passed in its own copy and failed on the main branch, shared files collided, and about fifteen tiny integration commits piled up.

**Cause.** 22 test files (`.blend`, `.png`) matched `.gitignore` and had never been committed. Several workers had edited the same build file and the same registry.

**Fix.** Each worker owns the files of its module and hands back the exact lines for the shared ones; the coordinator applies them, runs the affected tests and one full suite, and commits code, shared lines and documents as one unit. Before it hands back, a worker runs `git status --ignored` on the folders of its tests and adds by force the files they read. No worker gets a prompt that allows destructive git.

**Several sessions in one folder.** A commit built with an index of its own had read its tree before another session's commit came in, and undid that commit in the history. Commit with `git commit -m "..." -- <paths>` and look at `git show --stat HEAD` afterwards.

**Check.** The full suite on the main branch after each merge.

**Another case.** Two agents in one checkout: one had 16 files staged, the other ran `git add` on its own files and then a plain `git commit`. The commit took all of them, under a message that named only its own work. Cure: the paths stand in the commit itself, `git commit -m "..." -- <paths>`. Check: `git diff --cached --name-only` before, `git show --stat` after; the count is yours.
