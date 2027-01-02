# Checks: operation

How to run jobs, wait for them and clean up after them.

What went wrong here before, and how to see it in time. The cheap checks come first; an expensive one is run only when what it depends on has changed. The card holds the cause and the cure. A new card adds its line here.

| Cost | How | What to look at | Card |
|---|---|---|---|
| cheap | measure | after each export: the file exists, size > 0, the right object, new maps (hash different from the previous round when the paint changed) | [operation-background-paths-and-saving](../Lessons/operation-background-paths-and-saving.md) |
| cheap | measure | before messaging a worker, check whether it runs inside a Workflow; if it does, change the workflow or stop it | [operation-message-to-workflow-agent-duplicates](../Lessons/operation-message-to-workflow-agent-duplicates.md) |
| cheap | by eye | a picture of the entry as the open window draws it, with the same program, light and camera, before the question is sent | [owner-verdict-needs-a-fair-view](../Lessons/owner-verdict-needs-a-fair-view.md) |
| cheap | by eye | the time in the name of the entry is read before a fault is named or cured | [owner-verdict-needs-a-fair-view](../Lessons/owner-verdict-needs-a-fair-view.md) |
| cheap | `production-run` | run.py status: no open attempt whose outputs are complete; no two commands on the same piece | [process-runner-parallel-lanes](../Lessons/process-runner-parallel-lanes.md) |
| cheap | measure | after patching a file from a heredoc, search it for control bytes (python: any(ord(c) < 32 and c not in '\n\t' for c in text)) and run its tests | [process-shell-heredoc-mangles-backslashes](../Lessons/process-shell-heredoc-mangles-backslashes.md) |
| cheap | measure | run.py status: no stage shows a timeout count above 0 without a recorded cause | [process-timeouts-and-background-waits](../Lessons/process-timeouts-and-background-waits.md) |
| cheap | measure | time of the live entry against the newest file of each of its pieces, at the start of a session and before the owner is told anything | [live-entry-stands-still-when-agents-must-remember](../Lessons/live-entry-stands-still-when-agents-must-remember.md) |
| cheap | measure | a command that shows a thing by name fails when the name matches nothing | [live-entry-stands-still-when-agents-must-remember](../Lessons/live-entry-stands-still-when-agents-must-remember.md) |
| cheap | measure | every picture that a gallery lists for a model: seen beside the first picture of the best earlier set, in the program that the owner has open | [render-test-of-the-tool-is-not-shown-as-the-work](../Lessons/render-test-of-the-tool-is-not-shown-as-the-work.md) |
| cheap | measure | every file that the list of the catalogue names for a step that is done: it exists, and a named step of the build writes it | [live-entry-stands-still-when-agents-must-remember](../Lessons/live-entry-stands-still-when-agents-must-remember.md) |
| cheap | measure | hash of the exported maps against the round before: it has to change when the stack changed | [operation-substance-painter-by-script](../Lessons/operation-substance-painter-by-script.md) |
| cheap | by eye | path of the open project, unsaved state, and a picture taken now, before save, export or render | [operation-substance-painter-by-script](../Lessons/operation-substance-painter-by-script.md) |
| cheap | measure | a script that writes results, started without a name where finished ones exist, stops and names the option that allows it | [operation-run-without-a-name-redraws-what-is-finished](../Lessons/operation-run-without-a-name-redraws-what-is-finished.md) |
| cheap | measure | every file that a saved scene or set names exists, after each cleanup of a cache | [operation-cleanup-asks-every-reader-of-a-cache](../Lessons/operation-cleanup-asks-every-reader-of-a-cache.md) |
| cheap | measure | every hold on cleaning names one folder with its reason, and none belongs to delivered work | [operation-a-hold-on-all-scratch-stops-every-cleanup](../Lessons/operation-a-hold-on-all-scratch-stops-every-cleanup.md) |
| cheap | measure | a step that shows nothing new for three minutes: who holds the graphics card, who waits, and whether it waits for a program in front | [process-a-job-that-waits-for-the-owner-is-told-at-once](../Lessons/process-a-job-that-waits-for-the-owner-is-told-at-once.md) |
| medium | by eye | every input of the piece has a durable copy before any cleanup; nothing in a record points into a scratch folder | [operation-recovery-before-cleanup](../Lessons/operation-recovery-before-cleanup.md) |
| medium | measure | regenerate the whole chain only from durable files and compare byte by byte with the outputs in use before deleting the caches | [operation-recovery-before-cleanup](../Lessons/operation-recovery-before-cleanup.md) |
| medium | by eye | the real camera, floor, background, environment and light read back from the scene and compared with the saved snapshot | [render-actual-preset-snapshot](../Lessons/render-actual-preset-snapshot.md) |
