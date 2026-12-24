# Checks: references

The package is checked by `run.py references` (`Pipeline/production/run.py`). The order of the views is in `.claude/skills/reference-package/SKILL.md`.

What went wrong here before, and how to see it in time. The cheap checks come first; an expensive one is run only when what it depends on has changed. The card holds the cause and the cure. A new card adds its line here.

| Cost | How | What to look at | Card |
|---|---|---|---|
| cheap | `production-run` | run.py references: the package of pictures and the contract are registered before the first 3D stage | [production-run-current-stage-before-prerequisite-expansion](../Lessons/production-run-current-stage-before-prerequisite-expansion.md) |
| cheap | by eye | the picture before it is sent; the clay model beside it | [props-from-photographs-of-real-objects](../Lessons/props-from-photographs-of-real-objects.md) |
| cheap | by eye | each A-pose view overlaid on its base render at one scale (sole and eye lines): arm axis, cuff at the base wrist, equal sides, palm direction, head and foot size, before run.py references | [reference-apose-from-metahuman-base-renders](../Lessons/reference-apose-from-metahuman-base-renders.md) |
| cheap | measure | shoulder-to-cuff length and arm angle of each sleeve against the base arm, on the overlay or on the generated garment | [reference-apose-from-metahuman-base-renders](../Lessons/reference-apose-from-metahuman-base-renders.md) |
| cheap | by eye | each saved reference view beside an accepted reference of another project: background, light, pose | [reference-outside-image-normalize-first](../Lessons/reference-outside-image-normalize-first.md) |
