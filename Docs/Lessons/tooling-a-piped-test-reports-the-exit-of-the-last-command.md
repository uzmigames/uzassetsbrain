<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "tooling-a-piped-test-reports-the-exit-of-the-last-command",
 "title": "A test piped into tail reports exit 0 even when it fails: read the test's own exit code",
 "stages": ["tooling", "qa"],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {"check": "manual-measurement", "cost": "cheap", "scope": "the exit code that decides is the one of the test program: set -o pipefail, or a log file and $? right after the test"}
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-28"
}
LESSON_JSON_END -->
# A test piped into tail reports exit 0 even when it fails: read the test's own exit code

**Symptom.** A test run was cut short with `tail` to read little; the exit code was 0 although the test had failed.

**Cause.** In a shell the exit code of a pipe is that of its last command.

**Fix.** `set -o pipefail` before the pipe, or write the output to a log file, read `$?` of the test itself and then the end of the log.

**Check.** Never say that tests pass from the exit code of a pipe.
