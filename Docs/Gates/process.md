# Checks: process

The runner is `Pipeline/production/run.py`; the route is `Docs/Production-Spec.md`.

What went wrong here before, and how to see it in time. The cheap checks come first; an expensive one is run only when what it depends on has changed. The card holds the cause and the cure. A new card adds its line here.

| Cost | How | What to look at | Card |
|---|---|---|---|
| cheap | by eye | a picture of the entry as the open window draws it, with the same program, light and camera, before the question is sent | [owner-verdict-needs-a-fair-view](../Lessons/owner-verdict-needs-a-fair-view.md) |
| cheap | by eye | the time in the name of the entry is read before a fault is named or cured | [owner-verdict-needs-a-fair-view](../Lessons/owner-verdict-needs-a-fair-view.md) |
| cheap | measure | run.py status before and after the change of the recipe | [process-adoption-slice-reopen-flat-order](../Lessons/process-adoption-slice-reopen-flat-order.md) |
| cheap | measure | the request shows adopted_recipe.file_sha256 and candidate_recipe.file_sha256 beside the canonical digests, and the context quotes the file hash | [process-decision-evidence-hash-basis](../Lessons/process-decision-evidence-hash-basis.md) |
| cheap | measure | in the transcript of one agent: size of the context right after a compaction, calls between two compactions | [process-early-compaction-costs-tokens](../Lessons/process-early-compaction-costs-tokens.md) |
| cheap | measure | the tail of the transcript of every agent after a change of model: a refusal that names the model that was sent | [process-agent-pinned-to-a-refused-model-never-runs-again](../Lessons/process-agent-pinned-to-a-refused-model-never-runs-again.md) |
| cheap | measure | before a long block of work: which single step do the others wait for, and is it seen running? | [process-no-work-ahead-on-a-stand-in](../Lessons/process-no-work-ahead-on-a-stand-in.md) |
| cheap | measure | the list of repairs of the old run against the entries of the new plan, before the new plan is used | [process-restart-carries-repairs](../Lessons/process-restart-carries-repairs.md) |
| cheap | `production-run` | python Pipeline/production/run.py status <Creature> at the start of every work block and before every report | [process-route-sheet-before-character](../Lessons/process-route-sheet-before-character.md) |
| cheap | `qa-gate-rigid-fit` | every placed garment or part against its source | [process-route-sheet-before-character](../Lessons/process-route-sheet-before-character.md) |
| cheap | `production-run` | run.py status: no open attempt whose outputs are complete; no two commands on the same piece | [process-runner-parallel-lanes](../Lessons/process-runner-parallel-lanes.md) |
| cheap | measure | run.py status --times: wall time and attempts per stage against the targets of Docs/Production-Spec.md | [process-stage-time-and-cycle-budget](../Lessons/process-stage-time-and-cycle-budget.md) |
| cheap | measure | python Pipeline/creature/paint_bar.py FOLDER on the maps; layers, photographic textures and grunge masks counted beside those of the approved piece | [process-start-from-the-approved-piece](../Lessons/process-start-from-the-approved-piece.md) |
| cheap | measure | run.py status: no stage shows a timeout count above 0 without a recorded cause | [process-timeouts-and-background-waits](../Lessons/process-timeouts-and-background-waits.md) |
| cheap | `production-run` | run.py references: the package of pictures and the contract are registered before the first 3D stage | [production-run-current-stage-before-prerequisite-expansion](../Lessons/production-run-current-stage-before-prerequisite-expansion.md) |
| cheap | measure | the list of the steps of today against every chapter, diagram and table: no passage tells the old route | [process-a-document-is-rewritten-from-the-route](../Lessons/process-a-document-is-rewritten-from-the-route.md) |
| cheap | by eye | one sample chapter, pages of text first, old layout beside new, before the whole book is built | [process-a-document-is-rewritten-from-the-route](../Lessons/process-a-document-is-rewritten-from-the-route.md) |
| cheap | measure | time of the live entry against the newest file of each of its pieces, at the start of a session and before the owner is told anything | [live-entry-stands-still-when-agents-must-remember](../Lessons/live-entry-stands-still-when-agents-must-remember.md) |
| cheap | measure | a command that shows a thing by name fails when the name matches nothing | [live-entry-stands-still-when-agents-must-remember](../Lessons/live-entry-stands-still-when-agents-must-remember.md) |
| cheap | measure | the record of the stage says that the owner decided to go on, keeps the review that failed, and the technical checks have passed | [owner-directed-stage-continuation](../Lessons/owner-directed-stage-continuation.md) |
| cheap | measure | before a script of more than a few minutes: every file it reads or copies, also in its last lines, exists and is newer than its mesh | [process-what-a-long-script-needs-at-its-end-is-made-before-its-start](../Lessons/process-what-a-long-script-needs-at-its-end-is-made-before-its-start.md) |
| cheap | measure | at each acceptance: a copy of exactly that state with a list of checksums; at the delivery the files are compared with that list | [process-an-accepted-state-is-frozen-as-a-copy-with-its-sums](../Lessons/process-an-accepted-state-is-frozen-as-a-copy-with-its-sums.md) |
| cheap | measure | holes and open edges on the shown file itself after every export and before every pause | [process-a-known-torn-model-is-taken-out-of-the-window-at-once](../Lessons/process-a-known-torn-model-is-taken-out-of-the-window-at-once.md) |
| cheap | measure | after listing a remake: its row read back from the index of the viewer, name, time, file and the state of each step | [tooling-a-remade-model-stays-hidden-behind-its-old-paint](../Lessons/tooling-a-remade-model-stays-hidden-behind-its-old-paint.md) |
| medium | measure | the full test suite on the main branch after every merge; git status --ignored in the worker's folder before it hands back | [process-parallel-worker-integration](../Lessons/process-parallel-worker-integration.md) |
| medium | by eye | one sheet with concept, new piece and approved piece, same height and light; for clips the same phase of the step in consecutive frames | [process-start-from-the-approved-piece](../Lessons/process-start-from-the-approved-piece.md) |
