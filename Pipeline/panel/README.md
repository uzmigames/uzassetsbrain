# Results viewer

**UzCatalog** is the results viewer: a native Windows program (`Toolbox/catalog`, C++ and Direct3D 11), part of
our open-source [UzToolbox](https://github.com/uzmigames/uztoolbox).

**Start:** double-click `Toolbox/out/catalog/Release/UzCatalog.exe`. It needs no server and shows no console; a second start
brings the open window to the front. `--model "Demons/Chain Quadruped"` opens that model.

**Build** (Visual Studio 2022 C++ tools and the Windows SDK; the program may stay open: the new one is there at its next start):

```bash
cmake -S Toolbox/catalog -B Toolbox/out/catalog
cmake --build Toolbox/out/catalog --config Release --parallel 4
ctest --test-dir Toolbox/out/catalog -C Release --output-on-failure
```

- **What it shows:** four tabs at the top (see "Tabs" below); on the left the list of the open tab with pictures, by biome (see "Biomes"
  below); filter by words, order by newest, name, animations or triangles. The model in the middle; its numbers, textures and animations on the right.
- **Finished:** a creature whose steps are all done (a complete `Final/`) has a green `finished` sign beside its name.
- **While something is being made:** see "What is being made now", "The process of a model" and "Steps of a map" below.
- **Over the model, top right:** triangles, vertices, pictures a second ("idle" when nothing is being drawn), the time the
  video card needs for one picture, and a button for each level of detail. LOD0 is the preview; LOD1 to LOD3 are the delivered
  `SKM_<Name>_LOD<n>.glb` of `Final/` (else of the newest engine attempt), on the bones, clips and maps of the open model. A creature with a
  hand item is delivered without it, so its levels are shown from a copy in `cache/glb/` that has the item in the hand: the newest
  `SM_*_LOD<n>.glb` of the item that fits, else the item of LOD0 (`portal.build_held_view`). LOD0 counts the triangles of the body only, the levels those of both. The
  frame rate is held at 60 at most, so compare levels by the time of the card.
- **Sound**: a creature with `Audios/sounds.json` is heard while its clips play; the file says which sound begins at which second
  and is written by `Pipeline/audio/level.py`. Under the model: `sound` / `muted`, the volume (kept in `cache/view.json`), and a mark on the time bar where each sound begins. A note in the list of
  animations shows which have sounds; hold the mouse over the animation to read them. Files of one sound take turns from round to round. At another speed the sounds go slower and deeper, or faster, with the
  movement. Paused, covered or minimised, it is silent. Sounds that are made again are taken when a clip is opened. Code: `catalog/src/sound.cpp` (XAudio2, part of Windows).
- **Middle:** left drag turns, right or middle drag moves, the wheel zooms. Textured, clay, wire, UV layout and render; front, ¾,
  side, back; skeleton and grid; clips with play, scrub and speed. The switches on the right turn one map off each; a texture
  opens at its source resolution, whole or one channel (wheel, drag, a click for real pixels, Escape closes).
- **The look** changes only on the owner's order. Our own shaders, `Toolbox/catalog/src/shaders.hlsl`: metal and
  roughness material (GGX, Smith, Fresnel) from the colour, normal, ORM, AO and glow maps; variance shadow map of 2048 for the
  key light and a contact shadow on the floor; 4x multisampling, anisotropic filtering; skinning on the graphics card.
- **Light:** the `ref_match` studio of `Pipeline/render/Render-Comparison-Standard.json`, orthographic camera, no post
  effects. Clay, unpainted models and a colour map that is switched off are the same mid grey (.32 linear).
- **Render**: a mode beside the studio, for what has textures; never the default, not used for the pictures of the list, and not what maps
  are judged by. The model stands out of doors, seen in perspective: a sun whose shadow gets softer with the distance (map of 4096), a sky that is shut off by what stands in its way (32 shadow maps of 1024
  round the upper half), light thrown back by the ground, the curve of AgX. `sun`, `evening`, `overcast` and a slider that turns the sun, counted from the side the model opens with. A view at rest is drawn 32
  times and brought together, then nothing is drawn any more; what moves is one drawing. Its memory is freed when it is left. Code: `catalog/src/renderer_day.cpp`, `render.hlsl`. Without a window:
  `UzCatalog.exe --model "Demons/Tailed Biped" --mode render [--light evening] [--sun -70] [--eye yaw,pitch,zoom[,x,y,z]] --screenshot out.png`; a piece of a map: `--object "Bridge" --look Render`.
  - **What stands round the model**: a sky
    worked out as real air (sun, evening, closed sky) with clouds, wooded hills and mist; light thrown back from wall to wall and fine shade in the corners, both found in the picture itself; a ground of our
    own photographs, `Environments/<Map>/Concept/Swatches/ground_{grass,soil,road}_*.png`, without a visible repetition, worn where something stands on it. They are not in git: without them the ground is plain earth.
  - **Grass** grows, blade by blade up close, where the biome has `"ground": "grass"` in `Environments/biomes.json`. A map with a ground of its own keeps it; seen from near it gets the grain of the photographs.
  - **What a GLB can say of itself, in its `extras`;** without them nothing changes:
    - `materials[i].extras.skin = 1`, bare skin: Render holds its light near the one in which skin looks best, whatever the weather and the sun are, with a soft edge to the shade and less shine (`skin.hlsli`). `portal.py` writes it from `"skin"` of `Races/races.json`. The studio does not use it.
    - `materials[i].extras.tiling`, a stone that repeats over a big piece, laid from three sides in the place where the piece stands, in both modes (`tiling.hlsli`): `colour`, `normal`, `orm` (indices into `textures`),
      `repeat` in metres, `fine`, `normalStrength`, `fineStrength`. It adds only what the texels of the sheet are too coarse for, so from far away nothing is added. Written by `props_scene.py` and `level_scene.py`.
    - `asset.extras.ground`, the height of the ground in metres; without it the lowest point of the model is the ground.
- **Pictures of the list:** the `preview.png` of the model's folder; without one, the program draws a picture itself into
  `cache/tiles/` (git-ignored) and never writes into the creature's folder.
- **What runs beside it**, hidden, below normal priority, and ended with it: `portal.py --index` writes the list
  (`cache/catalog.json`) at the start and after a change below `Creatures/` or `Environments/` (at most every 20 s);
  `portal.py --build MODEL` builds a missing or outdated preview GLB with Blender, one at a time: the open model first, then
  those without a preview, then the outdated ones, opened or not. By hand, `--build` also writes the list. A new version of
  the open model replaces the old one with the camera and the clip kept. Logs: `cache/catalog.log`,
  `cache/build.log`, `cache/tile.log`, `cache/glb/<key>.log`.
- **Load on the PC**: it draws only when something changes, 60 pictures
  a second at most, nothing while the window cannot be seen, and one model at a time is on the card. The pace follows the screen the
  window is on: a whole number of refreshes where that comes near 60 (120 Hz: two), else 60 by the clock (144 Hz).
- **FSR**, at the right end of the bar over the model: while something moves, the model is drawn smaller and enlarged by AMD FSR 1.
  `quality` (each side divided by 1.5, the normal setting), `balanced` (1.7), `performance` (2) or `off`; kept in `cache/view.json`.
  **What stands still is always drawn once more in full**, without FSR and its sharpening: judge a model on that picture. Clay and
  textured only; wire and UV stay in full. DLSS and the newer FSR need the motion of every pixel, which this renderer does not
  have, and DLSS runs on NVIDIA cards only.
- **Without a window**, for checks: `--screenshot out.png` (one picture of a model, or of the whole interface with `--ui`),
  `--check` (opens every model of the list and its levels of detail), `--switches N --report out.json` (video memory and time per switch),
  `--hidden-run S --report out.json` (frames and processor use while playing, idle and minimised), `--upscale quality` (a picture as it
  looks in motion). All options are at the top
  of `Toolbox/catalog/src/main.cpp`.

## Tabs

- **Creatures, Players, Maps, VFX**, always all four. The number beside each is how many entries its list has; a filter counts in all of
  them, so the numbers tell where the matches are.
- Each tab goes back to what was last open in it. A model opened by name brings its tab. A tab without entries says so, and nothing is
  drawn behind it.
- **Which tab:** `area` of an entry in `cache/catalog.json`, one of the four names. An entry without it is a creature, or a map when its
  `section` is `scenery`. `portal.py` writes `area` only for the playable races; VFX is still empty.
- **Players, the races**: `Races/races.json` names the pictures shown, the hero first, one
  model per sex, at most 8 pictures each. **Only a concept the owner has accepted goes in**; older studies stay in the race's folder. The
  open window does not watch `Races/`: a change there is seen at the next refresh of the list, or when the program is opened again.
- For a check without a window: `UzCatalog.exe --ui --area Maps --screenshot out.png`.
- **Players, the animations**: the switch `characters | animations` above the list. `clip` shows one animation on a stage, in place or with root
  motion, with the feet and the speed over time; `game` is played with keys, mouse or pad, led by `Races/Animations/Play/player.lua`, which is read again when it is
  saved. It has a renderer of its own (`arena.cpp`), so the approved light of the models is not touched. It reads `Races/Animations/Pack`. Without that folder the tab is empty. Straight to it: `UzCatalog.exe --moves game`.

## Biomes

- **In the list:** the title of a biome says how many entries it has in this tab; a click closes or opens it, in each tab by itself. The
  closed ones are kept in `cache/view.json`. The order chosen above applies inside each biome. The filter also knows the names of the biomes and looks into
  the closed ones; a model opened from there opens its biome.
- **Which biome:** `Environments/biomes.json`, the only place that says it; no folder is moved. The biomes are shown in its order, and
  `members` are project folders, with `*` and `?`:

  ```json
  {"name": "Demon", "members": ["Creatures/*/Demon *", "Environments/Demon *"]}
  ```

- **A new biome** is one more line there; the open window shows it within about 20 seconds. A creature or map named after its biome
  ("Demon ...") needs nothing. Something that belongs to two is in the first one that names it.
- **What no biome names** is listed last, under `No biome yet`: whoever starts such a creature or map adds it to its biome.
- A file that cannot be read is named under `problems` in `cache/catalog.json`, and the list is shown without groups.

## What is being made now

- **At the top, over all creatures and maps:** how many jobs are at work and how many pieces are in the queue, then each job with its time; a click goes to its piece, else to its step.
  At the right end the last thing that was finished; the mouse over it shows the last twelve. Without a job: `nothing at work now`.
- **The signs:** a ring with a light that goes round is at work; a still, dim one waits. They are on the row of the creature or map, on the title of a closed group, on the row of the scene
  that has the piece, on the name of the piece in the scene and on the right, and on the step in the bar and in the tab `process`. A piece in the queue has only a small dim mark.
- **A thin bar** is the time that has passed of the usual time, and stops at 95% until the job ends. A job without a known usual time has no bar.
- **A piece that passes a step** while the window is open has a green name for eight seconds ("Beam A: high ready"). The tab `process` lists the last changes of its creature or map.
- **Where it comes from:** `now.py` leaves one small file for each job in `cache/now/`; its docstring says how a script or a hand writes one. The window reads them once a second, without
  `portal.py`. A note counts while its program runs and its time is not over. The paint of a creature comes from the notes of `uz_paint.py progress`, and what the window builds itself
  counts too ("the scene Building pieces is being rebuilt").
- **Creatures too**:
  pictures by GPT, highs from Meshy and from this computer, regions, low, UV and bake leave their note by themselves, with one line `now.sign(...)` at the start of the script. Rig, clips, fur and
  engine are made with scripts of each creature: whoever writes one puts that line in it, and an agent that works without a script writes its note by hand.
- **Load:** the signs move five times a second and only while something is at work; the picture of the model is kept and only the interface is drawn again. Code:
  `Toolbox/catalog/src/now.cpp`.

## The process of a model

A model is followed from its concept on, not only when it is painted and animated.

- **In the list from the concept on.** A creature folder with pictures in `Concept/` and no production yet is listed when it was
  touched in the last 30 days and is not in `Archives/`. A bar with one piece per step stays until the delivery; orange is a step
  that is being redone, late or stopped.
- **Tab `process`:** the pictures worth seeing of one step (at most 8, a click opens one at full size) and, on the right, every
  step with its date. It opens on the current step and goes along with it. A model that is not painted opens here; once it is
  painted the tab `model` comes first. A model without anything in 3D has only this tab.
- **The paint is seen while it is made**. While the paint is the current step, the tab `process` shows the low itself in 3D
  instead of pictures, and the right column names every material: painted, painting now, or still to come. After each material, `uz_paint.py progress` leaves
  light maps in `Temp/.../progress/<n>/`; the model takes the newest by itself, with the camera kept, and is grey where nothing is painted yet. The exported
  maps of the attempt replace them when they are newer; when the paint is done, the tab `model` comes to the front.
- **The steps are those of the runner** (`portal.process`): Concept, High, ID regions, Low and UV, Bake, Paint, Rig, Animation and
  engine, Final. A complete `Final/` (`final-manifest.json`) makes all of them done.
- **Pre-high**: the step stands between Concept and High when the creature has `Docs/sketch/sketch.glb`, or `sketch.npz` with the arrays of a
  stand-in of a map (`sketch_scene.py` makes the GLB); a `preview.png` beside it is its picture. The sketch is shown in 3D, called `pre-high: a sketch in temporary paint`, until the high
  can be shown in its place. Without the file there is no such step.
- **Fur has a step of its own**, between Paint and Rig, for a creature that gets cards or groom: `Docs/hair.json` of the
  creature = `{"kind": "groom", "state": "working", "pictures": "Temp/groom/look", "started": "<time, ISO 8601>"}`; kind `groom`, `cards` or `groom and
  cards`, state `waiting`, `working` or `done` (then with `ended`). It runs beside paint and rig. A complete `Final/` does not close it: the sign `finished`
  waits for the hair. Without the file there is no such step.
- **Audio has a step of its own**, between Animation and Final, for a creature that has `Audios/plan.json`: `Audio: 57 of 57 clips`. It runs beside the
  animations. It is done when every clip has a sound and `Final/Audios` holds the same sounds as `Audios/`; a complete `Final/` does not close it, and sounds made again open it again
  until `level.py PLAN.json --final`.
- **The fur is on the model itself**: `hair.json` names it as
  `"strands": "Docs/sources/groom/lod0.npz"` with `"tint": {"forelock": 0.62, ...}` (and `share`, `wide` for fewer and wider hairs). `hair_mesh.py` puts every strand into
  the model as a thin ribbon with the painted colour of its root; it moves with the clips. A new file or tint makes a new model; hair that does not lie on the skin is left out
  and named in the build log. Measured: 46,524 strands, 484,000 triangles, 0.6 s to open and 2.2 ms a picture. Levels 1 to 3 show the body without hair.
- **Cards are shown as they are delivered** (for example feathers): `hair.json` then has `"cards": "Docs/sources/feathers/lod0.npz"`, `"maps": "Docs/sources/feathers/T_<Name>_Feathers_{}.png"`
  (BaseColor with the cut-out in its alpha, Normal, ORM) and `"name": "Feathers"`, which is the name of the step, of the material and of the set in the list of textures. `card_mesh.py` adds them as a skinned mesh, cut out and
  seen from both sides; they count in triangles, vertices and materials. The levels come from `Final/` with the cards they have there.
- **The pictures** come from the attempt (`STEPS` in `portal.py` says which names). For a step that is being worked on, the newest
  matching pictures of the creature's `Temp/` are shown, marked as work still going on: a stage that renders its checks there is
  visible before it is registered.

## Screenshots of a finished creature

A finished creature whose biome has a map gets a small set of its own, for advertising and the stores.

- **Tab `screenshots`,** beside `model` and `process`: the 3D set of a photograph, live, with the model in it; the photographs on the right. A click on one flies the camera to where it was
  taken; a double click opens it at full size.
- **The camera is free:** drag turns, the right button moves, the wheel comes nearer, a double click sets the focus; lens, aperture and light are above the picture.
- **`take a picture`** keeps the view at once; the final one in 4K, with all rounds of light, is made by UzCatalog itself in the background (`portal.py --photograph`, one at a time, in its turn of the card).
- **Which creatures have it:** those whose steps are all done, whose biome has a map (`Environments/biomes.json`) and whose scene is set up: a `Screenshots/scene.json` with at least
  one set or picture made. Where the 3D sets are not on this machine it shows the pictures alone.
- **What it reads:** `Creatures/<Family>/<Name>/Screenshots/scene.json` (the set, and the pictures with their titles) and `views.json` (those the owner took), and the sets in `cache/sets/`.
- **`change the scene`** moves, turns, adds and takes away pieces, poses the creature and sets every lamp, live; `keep the changes` writes `scene.json` and has the set laid out again
  (`Pipeline/screenshots/compose.py`, log `cache/scene.log`). Scenes are put together here, never in Blender.
- **It renews itself:** when the pictures in `Screenshots/` are written again, the open window reads them and the open set anew, with the camera where it was.
- **Its picture is not that of the model view:** the light is the one of the photograph, with a lens, a colour curve and glow. It has its own shader (`stage.hlsl`); the studio light of the model
  tab is untouched. The set is on the card only while the tab is open.
- How they are made: [Docs/Screenshots-Guide.md](../../Docs/Screenshots-Guide.md).
- For a check without a window: `UzCatalog.exe --model "Demons/Hexapod" --shot 03-threat --ui --screenshot out.png`; without `--ui` the set alone; `--edit PIECE` with the controls.

## Environments: the level and everything it is made of, in 3D scenes

- **Each row of an environment is one scene.** A dungeon has `The level` (all rooms, with their stones and props in place),
  `Masonry`, `Rocks`, `Terrain and lava`, `Cave and lava lake` and `Props`: every piece side by side at its real size, tall ones at the back.
- **A click on a room or a piece**, in the scene or in the list on the right, shows it alone with its own numbers, and a room with the
  picture taken of it in the game below its name; Escape, a click beside it or the button `all rooms` goes back to the same view. The mouse over a
  name shows where it stands.
- **The rows are written in `Environments/<Name>/catalog.json`**, in their order. New vegetation, items or terrain are one more line:

  ```json
  {"format": "uz.environment/1", "textures": "Project/arena/textures", "scenes": [
    {"piece": "Level", "name": "The level", "unit": "rooms", "view": [-45, 52], "level": "Project/dungeon.json",
     "kit": ["Project/kit", "Project/arena/kit"], "photos": {"gate": "Media/01-Ash-Gate.png"}},
    {"piece": "Plants", "name": "Vegetation", "unit": "pieces", "files": ["Project/plants/SM_*.npz"]}]}
  ```

  `level` is the plan the level is built from in the engine, `photos` the picture of each of its rooms, `view` the angles the scene
  opens with (degrees round, degrees up). A row without files is not listed. Without `catalog.json` there is one scene, of the
  painted props `Project/kit/SM_Prop_*.npz`, and the picture of the level; without those too, one row per folder of `Props/`: its GLB,
  else its `preview.png`.
- **The meshes of the game, not the sculptures**. Two lines of `catalog.json` say where they lie: `"low": ["Project/low/npz"]`, folders with
  `<piece>_LOD0.npz`, and `"props": "Props"`, the folder with `<Name>/Final/SM_<Name>.glb`. `game_mesh.py` then takes for each piece of the kit: the finished prop with its own
  maps; else its low `Props/<Name>/Project/packed.npz` with the paint of the sculpture, while its own is not made; else LOD0 of a stone with its own mask; else the
  sculpture. A prop that is finished changes both scenes by itself. A level counts these meshes and draws lighter copies of them ("on screen").
- **A scene is made again whenever one of its files changes**, in `Tools/mesh-venv`, no Blender. `props_scene.py`: a sculpture without a low gets a light copy of at
  most 9,000 triangles, its colour, relief, roughness, metal, openness and glow baked from the source mesh into its square of
  one 4096 sheet. `level_scene.py`: the same with fewer triangles the more often a piece is used, each piece in the file once and
  repeated by the card. These are viewing copies with an automatic layout, so the UV view is not offered; the numbers shown are those
  of the meshes above.
- **The light copy of a delivered prop** (`finished()` and `dressed()` in `props_scene.py`) has to keep three things, or black triangles appear on floors and board walls:
  - `lightest()`: it takes the lightest level of detail that still has the shape, not always the last one: with 86 triangles a board 5 cm thick lay up to 8 cm off its place;
  - `creased()`: its normals keep the hard edges. The mode Render asks along them whether the sun is seen, and a normal that leaned over the edge of a board left whole triangles in the shade;
  - `refit()`: the relief is written anew over those normals, because the normal map was baked over the ones of the full low. Light more than 20 degrees off: 67 % of a floor board and 33 % of a
    board wall without it, 0.0 % of both with it.
- **Stones have no colours of their own**, only a mask; the engine dresses them with tiling textures. `stone_look.py` is that material
  for these scenes, without what moves. It follows the stone material of the engine: a change there is to be made here too.
- **Sheets and shells:** the engine sees lava, ash and the cave from one side only. Here the sheets are drawn on both sides, and the
  cave, whose faces look inward, gets an outside of the same rock. Only the viewing copy has it; the mesh of the level is not touched.
- **Not shown:** what exists only in motion (flames, embers, falling ash: effects, for the VFX tab) and, in the level, the loose gravel,
  too fine for a light copy; it is in `Rocks`.
- By hand: `python Pipeline/panel/portal.py --build "Environments/<Name>/<piece>"`, then
  `UzCatalog.exe --model "Environments/<Name>/<piece>" [--object "Ash Gate"] --ui --screenshot out.png`.

## Steps of a map

- **The steps:** Concept, Pre-high, High, Low and UV, Bake, Paint, Final, Level in engine. A step that the pieces go through one by one says how many have passed it ("High: 2 of 50"), and its
  part of the bar is filled that far. They belong to the whole map and lie with its first scene.
- **What proves a step** is the file its script writes last (`map_steps.py`); from High on it must be newer than the last generation of the piece:

  | Step | File |
  |---|---|
  | Concept | `Concept/Props/<Piece>.png` |
  | Pre-high | `<sketches>/SM_Prop_<Piece>.npz`, for a map whose `catalog.json` has the line `"sketches": "Project/level/standins"` |
  | High | `Props/<Piece>/Project/high.npz` |
  | Low and UV | `Props/<Piece>/Project/packed.npz` |
  | Bake | `Props/<Piece>/Project/maps/bake.json` |
  | Paint | `Props/<Piece>/Project/paint/out/<Piece>_BaseColor.png` |
  | Final | `Props/<Piece>/Final/SM_<Piece>.glb` and `Props/<Piece>/preview.png` |
  | Level in engine | a `.umap` in `Unreal/Content/<Map>/Scenes/`; done with the `preview.png` of the map |

- **A piece has passed every step before its newest one,** also one it never had: a piece built by script has only its `Final/`. Once a map has its `preview.png`, only the pieces that its level
  places are counted; what was added later for something else keeps its own state in the lists.
- **Each piece has its state** in the list on the right and a mark before its name in the scene that fills up to the green one of `Finished`. A click on it shows its pictures: concept, substances,
  high (`Project/look-high.jpg`) and the finished one.
- **A scene replaces the pieces by itself,** in a map with `sketches`: the stand-in, the high in clay, the low, the low with the relief of the high, the low with its paint, the delivered GLB.
  Stand-ins are shown with hard edges and their own flat colours.
- **A piece alone is shown whole,** from a file of its own and not from the light copy of the scene. The buttons beside `all pieces` choose its look; only those that
  exist are there. It begins with the state its scene shows (the high until its relief is on the low) and goes on with the work, unless another look was picked:

  | Look | What it is |
  |---|---|
  | High | `Project/high.npz` with every triangle, seen from both sides: a sculpture without its inside is open between its stones |
  | Low | `Project/packed.npz`, plain; once it is baked, with the relief of the high |
  | Painted | the low with the maps of `Project/paint/out` at their own size; once delivered, `Final/SM_<Piece>.glb` itself |
  | Render | the file of Painted in the mode `render`, once there is one |

  `piece_look.py <folder of the piece> <look>` makes the file in `cache/pieces/` the first time it is looked at (a sign turns meanwhile, and the copy of the scene stays on screen); it is
  named by what it is made of and its time, the ones before it go, and so does what is older than three days. The numbers are those of the file on screen. One model is on the card: the piece
  takes the place of the scene, and the scene is read again when the piece is left. Log: `cache/piece.log`. A picture without a window: `--object "Terrace Wall A" --look High`, after
  `piece_look.py` has made the file.
- **While files are written for hours,** a scene is built again 60 seconds after its last build at the earliest (`REST` in `portal.py`; `--build` then ends with code 2, not now, and the list
  says `after`). The old scene stays meanwhile. The light copies of sculptures are kept in `cache/glb/pieces/`, so only what changed is made again. A change to `props_scene.py`, `level_scene.py`,
  `stone_look.py` or `game_mesh.py` makes every scene of every map again.

## Which model is shown

- **Runner creatures** (`Project/production.json`): `portal.model_source`. The painted creature as it is now when low and
  paint come from the runner (`painted_model`): the newest painted maps on the newest mesh with that low
  (`animations.blend` of the runner, `Temp/` or, in a closed project, `Docs/sources/`, else the rig, else the low); maps, rigs and clips older than the low
  belong to another UV and are left out. Clips win over a rig that was registered after them. A hand item (piece kind `hand_item`) always shows its own low: the clips move the creature that
  holds it. A creature that is not painted yet is shown the same way in grey: the runner's
  low and bake with its newest rig or clips. Else the baked low of the piece's current correction (a toolbox `bake.maps` report
  before a Blender bake), that correction's low, the runner's low (with the runner's bake when it is newer), the fit
  placement or the source high. A `Temp/` bake
  counts only when a current correction cites it. The Assembly shows its newest saved scene.
- A creature started while the viewer is open is listed by itself, and its first preview is built then.
- **Archived projects** (`Archives/`) are not listed.
- An open runner model follows the work: the last finished version shows at once (`cache/glb/last.json`), and a newer one
  replaces it by itself with the camera and the clip kept. The open model is built before the others.

## Preview GLBs

`glb_preview.py` builds one GLB per runner model out of its scene document (a `.blend` is read by `import.blend` of UzToolbox, `Pipeline/scene/blend.py`) in `cache/glb/` (git-ignored), rebuilt when the
blend, its maps or the exporter change. Highs are decimated for viewing (300k triangles, assembly 600k); the right column
gives the source model's numbers and says when the model on screen is reduced. Maps are previewed at 2048, resized with
PIL: the normal map stays a lossless PNG, 16-bit greys are scaled to 8 bits, opacity
becomes the alpha of the base colour. Unpainted models are shown in neutral grey.

## Variants

Another look of a creature on the same mesh, UV, rig and clips.

- **Folder:** `Creatures/<Family>/<Name>/Variants/<Variant>/` with `variant.json`, `maps/<set>_<Map>.png` (BaseColor, Normal, ORM,
  AO, Emissive, Opacity), `preview.png` (its final render) and `paint/` (project, stack, swatches, recipe). Only the text goes to git.
- **`variant.json`:** `{"format": "uz.variant/1", "piece": "00-Body", "name": "Green"}` is what the list needs; other keys are notes.
- **Shown** below its creature, after the original, as the model `00-Body@Green`: the mesh is the one the piece shows now, and a map
  the variant does not have is the piece's. Going from one to the other keeps the camera, the clip and the moment.
- **Cards have their own maps too:** `maps/<name of the cards>_BaseColor.png` (the `name` in `Docs/hair.json`: `Feathers_BaseColor.png` for feathers, cut-out in its alpha) dresses
  the cards of the variant. Without it they keep the colours of the original. Hair made of strands takes the painted colour at its root; where the tint of
  the original is wrong on another coat, `variant.json` names its own: `"hair_tint": {"crest": 0.95}`.
- **Left out, with the reason under `problems` in `cache/catalog.json`:** a bad `variant.json`, no maps, or maps older than the low
  (another UV: paint the variant again).
- `python Pipeline/panel/portal.py --build "Creatures/<Family>/<Name>/<piece>@<Variant>"`, then
  `UzCatalog.exe --model "<Family>/<Name>/<Variant>" --ui --screenshot out.png`.
