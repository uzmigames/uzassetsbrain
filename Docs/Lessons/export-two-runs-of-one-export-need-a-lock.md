<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "export-two-runs-of-one-export-need-a-lock",
 "title": "Two sessions started the same export of one set minutes apart: without a lock both write the same files",
 "stages": [
  "export",
  "operation"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "the export itself: a lock file beside its output, with process number and start time; a second start ends at once with the holder named; a lock of a dead process is taken over"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-31"
}
LESSON_JSON_END -->
# Two sessions started the same export of one set minutes apart: without a lock both write the same files

**Symptom.** Three minutes after one session had started the export of a set for the viewer, a second session started the same script on the same set. Both reduced the same pieces and wrote the same files; which state lay in the viewer depended on who finished last. One run was stopped by hand, and only because the process list was looked at by chance.

**Cause.** The export knew nothing of other runs. Several sessions work on one project at a time, and a finished build is the moment at which each of them starts the export.

**Fix.** The export writes a lock file beside its output (process number, start time, who) before its first piece and removes it at its end. A second start reads it: when that process lives, it ends at once and names the holder; when it does not, the lock is taken over and that is said. The lock is removed on every way out of the script.

**Check.** Start the export twice: the second ends within a second with the first one's process number.

**Where it stops being true.** The lock guards one output folder. Two sets, or one set exported to two places, run side by side as before; whether the machine carries both is another question.
