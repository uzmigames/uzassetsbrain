# Checks: regions

The regions are made on the high (`Pipeline/creature/map_labels.py`) and looked at with `Pipeline/creature/region_views.py`.

What went wrong here before, and how to see it in time. The cheap checks come first; an expensive one is run only when what it depends on has changed. The card holds the cause and the cure. A new card adds its line here.

| Cost | How | What to look at | Card |
|---|---|---|---|
| cheap | measure | the names of the views in all strokes files together: none stands twice with another camera | [regions-a-second-strokes-file-needs-its-own-view-names](../Lessons/regions-a-second-strokes-file-needs-its-own-view-names.md) |
| cheap | measure | face order and positions of the registered high against the high the labels and the low were made from; bounding box unchanged; connected parts counted | [geometry-late-part-carries-labels-by-parent-face](../Lessons/geometry-late-part-carries-labels-by-parent-face.md) |
| cheap | by eye | clay close-ups of the new part from the front and from both sides: no gap between the shells and the surface that was raised round them | [geometry-late-part-carries-labels-by-parent-face](../Lessons/geometry-late-part-carries-labels-by-parent-face.md) |
| cheap | by eye | the Emissive map on the model alone, from outside: no light on skin that does not see the source | [painting-glow-is-cast-from-its-source](../Lessons/painting-glow-is-cast-from-its-source.md) |
| cheap | measure | texels of each region on the left against the right half | [painting-glow-is-cast-from-its-source](../Lessons/painting-glow-is-cast-from-its-source.md) |
| cheap | by eye | a high that came in named parts: the region colours from outside, no colour of the mouth or of a lining on the skin | [regions-a-part-name-is-not-a-material](../Lessons/regions-a-part-name-is-not-a-material.md) |
