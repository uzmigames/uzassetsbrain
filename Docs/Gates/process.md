# Checks: process

The runner is `Pipeline/production/run.py`; the route is `Docs/Production-Spec.md`.

What went wrong here before, and how to see it in time. The cheap checks come first; an expensive one is run only when what it depends on has changed. The card holds the cause and the cure. A new card adds its line here.

| Cost | How | What to look at | Card |
|---|---|---|---|
| cheap | measure | run.py status before and after the change of the recipe | [process-adoption-slice-reopen-flat-order](../Lessons/process-adoption-slice-reopen-flat-order.md) |
| cheap | measure | the request shows adopted_recipe.file_sha256 and candidate_recipe.file_sha256 beside the canonical digests, and the context quotes the file hash | [process-decision-evidence-hash-basis](../Lessons/process-decision-evidence-hash-basis.md) |
| cheap | measure | the list of repairs of the old run against the entries of the new plan, before the new plan is used | [process-restart-carries-repairs](../Lessons/process-restart-carries-repairs.md) |
| cheap | `production-run` | python Pipeline/production/run.py status <Creature> at the start of every work block and before every report | [process-route-sheet-before-character](../Lessons/process-route-sheet-before-character.md) |
| cheap | `qa-gate-rigid-fit` | every placed garment or part against its source | [process-route-sheet-before-character](../Lessons/process-route-sheet-before-character.md) |
| cheap | `production-run` | run.py status: no open attempt whose outputs are complete; no two commands on the same piece | [process-runner-parallel-lanes](../Lessons/process-runner-parallel-lanes.md) |
| cheap | measure | run.py status --times: wall time and attempts per stage against the targets of Docs/Production-Spec.md | [process-stage-time-and-cycle-budget](../Lessons/process-stage-time-and-cycle-budget.md) |
| cheap | measure | run.py status: no stage shows a timeout count above 0 without a recorded cause | [process-timeouts-and-background-waits](../Lessons/process-timeouts-and-background-waits.md) |
| cheap | `production-run` | run.py references: the package of pictures and the contract are registered before the first 3D stage | [production-run-current-stage-before-prerequisite-expansion](../Lessons/production-run-current-stage-before-prerequisite-expansion.md) |
| medium | measure | the full test suite on the main branch after every merge; git status --ignored in the worker's folder before it hands back | [process-parallel-worker-integration](../Lessons/process-parallel-worker-integration.md) |
