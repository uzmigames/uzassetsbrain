<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "generation-commit-memory-is-not-free-ram",
 "title": "A generation ended for memory while half of the RAM was free: the limit is what Windows can promise",
 "stages": [
  "generation"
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
   "scope": "python Pipeline/generation/local3d/card_guard.py before a run: 'Windows can promise' well over 45 GiB, or the page file is too small"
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
# A generation ended for memory while half of the RAM was free: the limit is what Windows can promise

**Symptom.** A local generation waited for memory, started, and was ended by its guard after 11.5 minutes of work. Free memory was down to 9 GiB, said the guard; the task manager showed more than 60 GiB of RAM free.

**Cause.** The guard looks at the commit memory: what Windows has promised to all programs together, used or not. Its limit is the RAM plus the page file. With 127 GiB of RAM and a page file of 10.5 GiB it was 138 GiB. Compilers, a virtual machine of Linux and other tools reserve much more than they use, so the promises ran out long before the RAM.

**Fix.** A larger page file. 64 GiB more on a disk with room took the limit to 202 GiB, and it counted at once, without a restart: `Pipeline/generation/local3d/pagefile.ps1` (as administrator; `-Undo` takes it back). It changes a setting of Windows, so the person who owns the computer decides. The limits of the guard stay as they are: at zero, programs fall.

**Check.** Compare the free commit with the free RAM before anything is stopped or made smaller: when only the first is short, the page file is the cause. A run ended for memory goes on at a smaller size by itself; for a piece that needs the full size give `--full-size-only`, wait and start it again.
