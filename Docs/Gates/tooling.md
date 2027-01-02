# Checks: tooling

For those who change the scripts: run the tests that lie beside them.

What went wrong here before, and how to see it in time. The cheap checks come first; an expensive one is run only when what it depends on has changed. The card holds the cause and the cure. A new card adds its line here.

| Cost | How | What to look at | Card |
|---|---|---|---|
| cheap | measure | a pair of copies must count twice the parts of one copy | [bmesh-merged-objects-need-index-update](../Lessons/bmesh-merged-objects-need-index-update.md) |
| cheap | measure | the recording ends by itself and its file exists; the report runs in the system Python | [engine-python-has-no-numpy](../Lessons/engine-python-has-no-numpy.md) |
| cheap | measure | a marker printed and flushed after export, after import and after the check, so that a later render is not mistaken for a stuck importer | [fbx-geometry-probe-disable-texture-search](../Lessons/fbx-geometry-probe-disable-texture-search.md) |
| cheap | measure | non-manifold edges and components of the simplified mesh against the source (geometry.simplify report) | [low-simplify-thin-layer-glue](../Lessons/low-simplify-thin-layer-glue.md) |
| cheap | measure | in the transcript of one agent: size of the context right after a compaction, calls between two compactions | [process-early-compaction-costs-tokens](../Lessons/process-early-compaction-costs-tokens.md) |
| cheap | measure | after patching a file from a heredoc, search it for control bytes (python: any(ord(c) < 32 and c not in '\n\t' for c in text)) and run its tests | [process-shell-heredoc-mangles-backslashes](../Lessons/process-shell-heredoc-mangles-backslashes.md) |
| cheap | measure | milliseconds of a frame in the real window with a clip playing, whole figure and close | [render-time-of-a-frame-before-a-release](../Lessons/render-time-of-a-frame-before-a-release.md) |
| cheap | measure | the test asserts that no window is visible and that the foreground window is not its own | [toolbox-headless-tests](../Lessons/toolbox-headless-tests.md) |
| cheap | measure | time of one job on a grid of 32,768 triangles, through the service and direct | [tooling-json-depth-bound-linear-scan](../Lessons/tooling-json-depth-bound-linear-scan.md) |
| cheap | measure | the tests that send an entry of every kind through the same function | [tooling-one-function-for-every-tab](../Lessons/tooling-one-function-for-every-tab.md) |
| cheap | by eye | a new function of the viewer: one entry of every tab opened, and a file changed under each while the window is open | [tooling-one-function-for-every-tab](../Lessons/tooling-one-function-for-every-tab.md) |
| cheap | measure | the right lesson among the first five for the queries an agent wrote (`knowledge.py measure`), then a small model in an empty folder | [tooling-search-for-agents-is-tried-by-an-agent](../Lessons/tooling-search-for-agents-is-tried-by-an-agent.md) |
| cheap | measure | pixels of skin or underside that show through, per piece and level, after the clearing and beside the count before it; a piece that got worse anywhere keeps its older level | [low-clearing-a-level-is-measured-after-it](../Lessons/low-clearing-a-level-is-measured-after-it.md) |
| cheap | measure | the build stops when the clearing of any piece ended with an error or wrote no file newer than its input | [low-clearing-a-level-is-measured-after-it](../Lessons/low-clearing-a-level-is-measured-after-it.md) |
| cheap | measure | a copy that is called old: form, maps and the turn of the bones against its source, piece by piece, before it is made again | [tooling-the-age-of-a-file-does-not-show-a-change](../Lessons/tooling-the-age-of-a-file-does-not-show-a-change.md) |
| cheap | measure | points of hair lines inside the body by place along the line (root, second point, farther along) after every clearing, with the deepest in millimetres | [tooling-hair-tools-import-order-and-order-of-answers](../Lessons/tooling-hair-tools-import-order-and-order-of-answers.md) |
| cheap | measure | the measured value of every file of the batch, sorted, before the limit is decided and before the first file is replaced | [export-a-limit-is-set-after-the-whole-list-was-run](../Lessons/export-a-limit-is-set-after-the-whole-list-was-run.md) |
| cheap | measure | before a build is tried: no source is newer than the start of the build; if one is, build again | [tooling-a-header-saved-while-a-build-runs-breaks-the-program](../Lessons/tooling-a-header-saved-while-a-build-runs-breaks-the-program.md) |
| cheap | measure | after a push the result of the hosting service to its end; the longest suite under two thirds of its limit | [test-a-suite-grows-into-its-time-limit](../Lessons/test-a-suite-grows-into-its-time-limit.md) |
| cheap | measure | picture, strip and photo asked while a clip plays, in every kind of light: each answers within seconds | [tooling-drawn-until-finished-never-ends-while-something-moves](../Lessons/tooling-drawn-until-finished-never-ends-while-something-moves.md) |
| medium | measure | the full test suite on the main branch after every merge; git status --ignored in the worker's folder before it hands back | [process-parallel-worker-integration](../Lessons/process-parallel-worker-integration.md) |
| medium | measure | other models drawn by the old and the new program, compared pixel by pixel | [render-time-of-a-frame-before-a-release](../Lessons/render-time-of-a-frame-before-a-release.md) |
| medium | measure | the test suite run in parallel with other builds | [test-deadline-races-under-load](../Lessons/test-deadline-races-under-load.md) |
