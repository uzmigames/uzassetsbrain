# Plants with leaves and flowers: trees, bushes, ivy, grass

A generated tree (TRELLIS.2) brings a good trunk and no leaf that can be used. So the trunk stays as it is and everything thin is grown here by script. Nothing is painted per plant: all plants of a biome
share two sheets, and a new species is one entry in the recipe book.

## The way, in three commands

```
python Environments/<Place>/Concept/Plants/pictures.py                      # 1. photographs of leaves and flowers, by GPT (9Router), once per biome
python Pipeline/environment/foliage/sheet.py <recipes.py> [summer autumn]   # 2. the sheets: twigs put together from the leaves, laid flat; half a minute
python Pipeline/environment/foliage/make.py  <recipes.py> [Name ...]        # 3. the plants, with all levels: .npz, .glb, .fbx; about a second each
```

**Start a place:** copy [`examples/pictures.py`](examples/pictures.py) to `Environments/<Place>/Concept/Plants/` and [`examples/recipes.py`](examples/recipes.py) to `Environments/<Place>/Project/foliage/`; that second file is `<recipes.py>`
above. The example names two sheets and 35 plants: trees, bushes, ivy, grass, flowers, fern. The bark wants a seamless tile with its relief and roughness, `Concept/Swatches/bark_oak_tile.png`, `_height.png`, `_rough.png`, all three by `Pipeline/environment/props/swatches.py`. Oak and apple tree
stand on the trunk of a finished prop of yours (`Props/OakTree`, `Props/AppleTree`) and are left out until it exists; linden, spruce and the bushes grow whole and need none.

1. **Pictures.** One picture per kind: eight single leaves (or blades, or flower heads seen from the front) in a grid, flat, evenly lit, on a plain ground of a colour that no leaf has. `parts.py` cuts them
   out, takes the light shape out of them and finds the stalk. They are used as a photograph of a substance, like our swatches, not as a picture of the finished plant.
2. **Sheets.** `sheet.py` grows small twigs (`tufted`, `spray`, `flat`, `mat`), lays their leaves in space and looks at them from straight above. Per biome: `T_<Biome>_Twigs` (4096) and `T_<Biome>_Meadow`
   (4096 x 2048), each with `BaseColor` (cut-out in alpha), `Normal`, `ORM`, `Translucency`. **A season is the same sheet in other colours** (`_Autumn`): same places, same meshes. `cells.json` says where
   every twig lies and how many metres it measures.
3. **Plants.** `tree.crowned`: thin branches and leaves on the trunk of a finished prop (oak, apple). `tree.grown`: a whole tree or bush without a generated trunk (linden, hazel, hawthorn). `tree.spruce`.
   `climber.wall`, `climber.hanging`: ivy. `ground.grass`, `ground.flower`, `ground.rosette`, `ground.fallen`. The same seed always grows the same plant.
4. **Levels of detail** are grown, not thinned out: fewer and larger twigs, thicker branches only. Trees have four, the rest three.

## To make them look like a photograph

A plant alone on grey tells little; put it into a country. The scripts of our own scenes and of the Unreal side are not in this repository, because they are our maps. What made the picture, in the order of what it brought:

1. **The sun stands behind the leaves** and low, with damp air between the trees. In light from the front the same meadow is a flat green sheet.
2. **No edge of the turf:** the fine grass ends 25 m from the middle, larger tufts thin out behind it, and rises, hedges and wood hide the rest.
3. **Something near, at half distance and far,** seen at the height of the eyes, with a path that leads in.
4. **Closed turf at the feet** of the camera (20 tufts a square metre) and the first level of the plants there; the level of each tuft is chosen by how far it is from the camera.
5. **Sheets whose colour goes on beyond the leaves:** the outermost pixel of a leaf is the grey of the paper it lay on, and from some metres away a blade is mostly such pixels: the grass is grey and dull. Fill each gap with
   the mean of the leaves near it. The sheets that `sheet.py` writes do not have this yet.

About 60,000 plants in a scene, 8 to 11 million triangles on the card. In Unreal: two-sided foliage material, Foliage Types and PCG, never single actors.

## What lies where

| Folder | What |
|---|---|
| `Plants/Final/Textures/` | the sheets, once for all plants |
| `Plants/Final/SM_<Name>.fbx` | all levels under one LOD group, for Unreal, Unity, Blender; names no texture path |
| `Plants/Final/SM_<Name>.glb`, `Autumn/` | the first level with its pictures inside, for looking and for UzEngine |
| `Plants/Final/UzEngine/` | `SM_<Name>.uzmesh` with all levels in one file, every material once (`.uzmat`, `.uztexture`); made by `python Pipeline/environment/foliage/uzengine.py <recipes.py>`, under a minute; only for who has UzEngine beside this repository |
| `Plants/Project/<Name>.npz` | the levels as grown, for scripts |

Metres, foot at the origin, Z up in the FBX. Every vertex carries the same everywhere:

| Channel | Meaning |
|---|---|
| UV0 | place on the sheet |
| UV1 | free, for baked light |
| UV2 | wind: how far this point goes (0 at the root, 1 at the tip); the phase of its branch |
| UV3 | how much the leaf flutters by itself; at which point of autumn its twig drops its leaves (0-1) |
| vertex colour | shade of the crown, 1 outside, darker inside |

The weight of the wind is 0 at the root, so an effect that bends plants round the player can use the same channel.

**UzEngine holds less** (read in its own headers): a vertex there has position, normal, one UV and a tangent. So the wind, the flutter and the shade of the crown stay out of the `.uzmesh`,
and its material has no light through the leaf. The leaves are there with faces for both sides, as in the GLB, which doubles their triangles. No load in the engine has been tried.

## Things that went wrong, and why it is as it is now

- **Half of the grass black in the viewer:** glTF turns the normal round on the back of a two-sided material. The GLB therefore holds the back of every leaf as faces of its own with the normal of the front.
  In an engine: two-sided foliage material, and **the normal is not turned on the back side**.
- **Hairlines in the sky round a crown:** the edge of a card touched the neighbouring cell of the sheet, or the opposite end of it. Cells keep a margin and cards stay clear of their border.
- **One yellow leaf in the set showed on every twig of the tree:** a leaf that stands out is left out of the choice of the twigs.
- **A thin stem in the shape of a V:** the root was treated like a branch. `Wood` takes the thickness of the foot (`base`) and works out the rest from the number of tips.
- **Blades through the ground:** what bends down is laid on the ground (`grounded`), only the feet stand in it.
- **Poppies floating without stalks from far:** the smaller pictures of a sheet thin out what is narrow. The catalogue lays the edge further out there; an engine has to keep the coverage of the alpha in its mips
  (threshold about .4). For grass that is not enough: the coverage is kept for the whole sheet, not for each cell, so the material in Unreal also widens the cut-out with the copy that is seen.

## Numbers to keep to

- Grass: 360-660 triangles a tuft near, 160-200 at half distance, 32-40 far. Closed turf takes about 9 tufts of short grass a square metre, 20 at the feet of the camera.
- Trees: 20,000-50,000 near for a grown one, about 150,000 for the great oak (49,000 of them its generated trunk), 7,000-50,000 for the second level.
- The sheet gives about 17 pixels a centimetre on a twig of 60 cm.

Tests: `python -m unittest discover -s Pipeline/environment/foliage/tests` (a few seconds, no pictures needed).
