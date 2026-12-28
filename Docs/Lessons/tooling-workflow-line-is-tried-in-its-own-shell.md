<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "tooling-workflow-line-is-tried-in-its-own-shell",
 "title": "A command of an online workflow passed on our computer and failed on the runner: it was tried in another shell",
 "stages": [
  "tooling"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "every changed run line of a workflow goes through the parser of the shell the runner uses, and its arguments are printed one by one"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-28"
}
LESSON_JSON_END -->
# A command of an online workflow passed on our computer and failed on the runner: it was tried in another shell

**Symptom.** The configure step of the online check ends after a second with "Missing argument in parameter list". The same line had run on our computer for a quarter of an hour without a fault.

**Cause.** The line was tried in Bash. A Windows runner starts PowerShell when the workflow names no shell, and there a comma outside quotes makes a list: `-DNAME=a,b,c` is no longer one argument.

**Fix.** Put the whole argument in quotes: `"-DNAME=a,b,c"`.

**Check.** Give the line to PowerShell's own parser (`[System.Management.Automation.Language.Parser]::ParseInput`) and run it once with a function of the program's name that only prints its arguments. This takes a second; a push and its answer take a quarter of an hour.

**Limit.** The parser and the printed arguments show that the line reaches the program whole. They do not show that the build and the tests pass on the runner.
