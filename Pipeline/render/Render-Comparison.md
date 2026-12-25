# The common light

[Render-Comparison-Standard.json](Render-Comparison-Standard.json) is the light under which every piece is judged, at every stage. With one light for all, a change that is seen is a change of the piece and not of the lamp. A picture for a store or a
set may be lit in any way; it is never used to judge colour.

## Conditions

| Control | Value |
|---|---|
| Colour space | linear Rec.709 while rendering, sRGB out, view transform Standard; no AgX, no Filmic, no curves, no compositor |
| Exposure | 0 EV, strength of the world 1 |
| Light | the preset `ref_match`: a soft key from the left of the camera (6 degrees to the side, 45 above, 20 degrees wide), a dim even fill (a tenth of the key), no rim |
| Bound to the camera | front, side and back get the same light, as in the reference pictures |
| Background | a plain grey gradient that only the camera sees and that lights nothing |
| Picture | 1200 x 1200, Cycles, 256 samples, seed 0, no denoising |

The light is a picture that is not in git. It is made at the first use, in under a second, with the arguments that stand in the preset (`make_studio_hdri.py`).

**The reference is the target.** Calibrate the light once per character from its pictures, never per piece. If a piece still looks different under it, the paint or the form is wrong, not the light.

## Use

```python
import runpy, bpy                                              # in a copy of the scene, without other lamps, floor or glowing objects
api = runpy.run_path('Pipeline/render/blender_render_standard.py')
api['apply']('Pipeline/render/Render-Comparison-Standard.json', preset='ref_match')
bpy.ops.render.render(write_still=True)
with api['base_color_diagnostic']():                           # the colour alone, without light
    bpy.ops.render.render(write_still=True)
```

The standard renders on the processor. A script that switches the graphics card on (`use_gpu()`) waits for its turn: `gpu_turn.py`.

UzCatalog draws with the same light in its studio mode; for a quick look it is enough and takes a second.

## At every stage

| Stage | What is compared |
|---|---|
| High, assembly | the form in one grey material, whole and from the sides; equipment also alone |
| Low | the same views of high and low; a lost form is not hidden by colour, by the angle or by another light |
| UV | checker and stripes along one direction, insides included |
| Bake | the low with its baked normal against the high, same camera (`render_fidelity_pairs.py`, `render_fidelity_sets.py`) |
| Paint | first the colour without light, then the material under the common light: the whole piece, its back, and closer views (`painted_board_blender.py`) |
| The set | the pieces of one character side by side, exposure never corrected per piece |
| Delivery | what was exported, loaded again: maps or UV of another round prove nothing |

## Reading a difference

1. **Look at the colour without light first.** If it is right and the lit picture is not, look at normal, roughness and occlusion before touching the colour.
2. **Is the relief there twice?** A normal map exported with the painted height already holds it; the same height in a Bump node doubles it.
3. **Is the map really connected?** In a scene that was baked before, the first normal map found may be loose or belong to another UV: follow the link into `Principled.Normal`.
4. Colour is sRGB; normal, roughness, metallic and height are Non-Color. Normals are OpenGL.
5. A photograph has a light and a camera of its own that nobody knows. The common light makes pieces comparable; it does not bring back the studio of the picture.

Same camera, proportion and frame in both pictures of a pair; for pieces of different size a comparable frame, not the same distance. A quick picture may have fewer samples, and says so.

`render_reference_board.py --reference REF.png --render RENDER.png --regions REGIONS.json --output BOARD.png` puts details side by side without changing colour or perspective. `REGIONS.json` holds `regions`, each with `key`, `label`, `reference` and
`render` (boxes from 0 to 1, `[x0, y0, x1, y1]`, origin at the top left, both boxes of a pair of equal size).

## Record

With the pictures of a passed stage: date, stage, state (`pending`, `pass`, `fail`), the file and maps that were rendered with their hashes, version of the standard, camera and frame, samples, what changed and what still differs. When mesh, UV or bake
change, the pictures that depend on them are made again.
