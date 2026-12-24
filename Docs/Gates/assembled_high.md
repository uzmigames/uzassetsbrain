# Checks: assembled high

`Pipeline/assembly/assembled_high_blender.py` puts the pieces together, `Pipeline/qa/assembly_overlap_audit.py` compares neighbours.

What went wrong here before, and how to see it in time. The cheap checks come first; an expensive one is run only when what it depends on has changed. The card holds the cause and the cure. A new card adds its line here.

| Cost | How | What to look at | Card |
|---|---|---|---|
| cheap | by eye | flat-colour full views and the coloured hotspot closes (outside, front, back) of every pair before the assembled-high review | [assembly-flat-colour-overlap-audit](../Lessons/assembly-flat-colour-overlap-audit.md) |
| cheap | measure | before opening an assembly attempt: for each correction ordered since the last accepted assembly, the piece, the registered fit attempt that carries it and its hash in assembly-manifest.json | [assembly-owner-correction-must-be-registered](../Lessons/assembly-owner-correction-must-be-registered.md) |
| cheap | by eye | the state report lists the registered source of every piece and which ordered corrections are in and which are not | [assembly-owner-correction-must-be-registered](../Lessons/assembly-owner-correction-must-be-registered.md) |
| cheap | measure | open each fit/placed.blend headless: the object must be in a scene, or matrix_world must equal matrix_basis for an unparented object | [fit-placed-blend-outside-scene-reads-identity](../Lessons/fit-placed-blend-outside-scene-reads-identity.md) |
| medium | measure | Pipeline/qa/assembly_overlap_audit.py on the one scene holding every placed piece: exact triangle intersections per neighbouring pair (overlaps.json) | [assembly-flat-colour-overlap-audit](../Lessons/assembly-flat-colour-overlap-audit.md) |
