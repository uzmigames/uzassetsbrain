# Cloth of a creature: how it is made

State: **tried** once, on the gathered wool kilt of a hoofed humanoid; it moves in all his clips in UzCatalog, and in Unreal 5.9 at the first two levels of detail, in clips and ragdoll. What a line owes to that work is marked "ours", the rest has a source at the end.
The format of the files that are handed over and its tools (`Pipeline/cloth/`) are not in this repository yet; a project that has them reads `FORMAT.md` there. The card behind it: [geometry-cloth-is-a-piece-of-its-own](Lessons/geometry-cloth-is-a-piece-of-its-own.md).

## 1. The rule in one paragraph

Cloth is its own piece from the start: never part of the generated body, never a slab. It is cut from a flat pattern, draped by a solver over the finished body so that its folds are real, drawn as a thin sheet whose
tears are a cut-out in the picture, and carried twice: by the bones of the rig (always), and by a coarse simulated sheet (where the engine can pay for it). One description feeds every engine.

**The way.** The scripts of these steps were made for that one garment: write them for your first cloth, and make them a tool with the second.

| Step | Out |
|---|---|
| Room between the body and what lies over it | distances from the axis by direction and height |
| Pattern, drape | the hanging cloth, a point a centimetre |
| Yarn, torn | height, which thread, how much of a texel is thread |
| Meshes, limits, configuration | four levels, the simulated sheet, `cloth.json` |
| Clay, looked at beside the concept | the form, before any paint |
| Paint | BaseColor with the cut-out, Normal, ORM |
| Measure in the clips | the numbers of section 9 |
| In the place of the old cloth | `Final/`; the files before are kept, one command brings them back |

## 2. Decisions, and what each one costs

| Question | Choice | Why, and the price |
|---|---|---|
| Thick shell or thin sheet | **Thin sheet.** Thickness is painted at the edge and stands in the normal map | A shell whose hem is cut out shows a gap between its two skins, like two garments [1]; soft cloth for simulation is built one-sided [2]; a solver takes the two skins for two cloths [3]. Price: seen exactly along the edge it is thin, so loose threads and scraps stand on the hem |
| Inner side | **A second set of triangles with its own part of the sheet,** both drawn one-sided, same points, weights and bindings (ours) | A two-sided material shows the outside pattern inside, equally bright; an engine's switch for the back does not travel. Price: twice the triangles, a quarter of the sheet; no more pixels drawn |
| Tears, holes, hem | **Cut-out in the alpha,** cells of the mesh without cloth left out | Any form of tear for no triangles. Price: a second material section, no early depth rejection |
| Blend or test | **Alpha test with alpha to coverage** (or the engine's dither) | No sorting, casts a shadow, goes into deferred rendering. It needs mips whose coverage is kept (section 4) |
| Folds | **Draped by a solver from a pattern that is wider than the body;** the lines of the low follow them | Sculpted folds repeat and never hang |
| Knit or weave | **Real yarn, drawn in the flat pattern,** 16.8 pixels a cm outside, 10.1 inside | The edge of a tear is then made of broken threads instead of a noise line (ours). Price: its own 4K set |
| Loose threads, scraps | Long threads in the picture beyond the hem, cards standing off it | They break the flat outline |
| Sheen | None: wool by a roughness of .84 to .98 and a normal map a little steeper than true, 1.15 (ours) | The metal and roughness material of glTF, UzEngine and Unity's default has none; Unreal's Cloth shading model costs a G-buffer slot |

## 3. Form

1. **Room first.** Measure the farthest skin and the nearest thing that lies over the cloth, by direction and height. The cloth must pass between them with its thickness on both sides.
2. **Pattern.** A gathered skirt: the cloth is 1.5 to 2.5 times as wide as the belt it hangs from. More makes deeper folds and needs more room. The flat pattern is also the UV: no stretch, the knit runs with the thread,
   dense and even; the seam where a tailor puts it (back). The hem is a line read from the concept, with 5 cm more for the loose threads.
3. **Drape.** Start gathered with folds of uneven width, not smooth: a smooth start buckles into one even ripple. The waist is held. Stop when it hangs still.
   - **Our own solver, not Blender's** (ours): Blender's took 6.5 s a picture and threw the cloth up where two faces are 2 to 3 cm apart. Ours reads body and straps as distances from the axis, so the cloth can be neither inside the one
     nor through the other; half a minute.
   - A thread hardly stretches and folds more easily down than round, as a knit does.
4. **Low.** Whole columns and rows of the pattern, chosen where the folds need them: the column that is missed least goes first. It is read from the drape at the same place of the pattern, so the bake needs no rays.
   Kilt: 16,216 / 4,868 / 1,532 / 544 triangles at the four levels, both sides and cards counted.
5. **Clay beside the concept,** same camera, before any paint.
6. **What lies over it lies over it at rest too.** The drawn cloth stands 1.6 cm behind the inner face of the straps; without it red spots came through them in the run (ours).

## 4. The picture

- **Order:** yarn (height, normal, which thread) → holes, runs and hem by taking **stitches** away → shadow between them → colour. The normal of the folds that the low does not have is added.
- **A tear in a knit** is a patch without stitches: the rows end in it, the loops round it are pulled apart, above it some columns have run and left a ladder of bare cross threads. From the hem hang threads that keep the kinks of
  the loops they were. Worn thin: the thread narrower, the holes of the knit open.
- **The alpha is the yarn itself:** how much of a texel is thread, softened by a third of a texel. No noise mask anywhere.
- **Colour from masks that the cloth gives:** which yarn and where on it, how far from a torn edge, where a strap lies on it, back or bottom of a fold, how much light gets there. Base colours from the accepted paint of the creature.
- **The inside comes into the light when the cloth swings:** its shadow is told for the wool at rest, so it never goes under three quarters (ours).
- **Colour under the cut-out** goes on beyond the edge, or the mips bring in a dark or white rim.
- **Mips lose cut-outs:** averaged alpha drops, thin threads vanish with distance. Per mip, find the threshold that keeps the share of drawn pixels of the first picture and scale the alpha by it [4]. Unity has it as "Preserve
  Coverage", Unreal as `bDoScaleMipsForAlphaCoverage` with `AlphaCoverageThresholds` in the texture. Alpha to coverage needs it too [5].
- **Block compression moves the cut** of a few texels: those that lie between two of its four levels are brought nearer to the cut on their own side.
- **Thinnest thread:** 2 pixels in the picture, or it is gone in the first mip.

## 5. Two meshes and their limits

- **Simulated sheet:** one layer, even triangles, no holes, no folds of its own: 300 to 800 points for a kilt (ours 748, 0.42 to 0.57 ms a step in the solver of the catalogue). The drawn mesh rides on it with its folds. Points decide the
  price: under 300 points, one iteration, one substep and capsules only cost about 0.35 ms a character in one reported project [6].
- **It stands outside every capsule at rest.** Otherwise the solver pushes it out in the first step.
- **Pinned** at the belt: `max distance` 0. It grows with the length of cloth between the belt and the point, because that is how far a hanging thread can swing. It is the farthest a point may leave its place in the animation, so good
  clips and good weights under the simulation stay the base of everything.
- **Weights:** smoothed from row to row and round him, 60 rounds for the simulated sheet, 4 for the drawn mesh. Two neighbours with different bones are pulled apart by the pose before any solver starts.
- **Backstop:** a ball behind each point that it may not enter [7]. Cheaper than capsules, exact on uneven limbs, moves with the skin. Capsules are kept for what comes from elsewhere: the other leg, a thigh that lifts; two for a bone.
- **Things that lie over the cloth are colliders** (ours): a capsule along every strap on its own bone, lying outside with its belly 2.8 cm inside the strap's face. First the air under the strap alone was the limit; then the wool was held to each
  strap within 2 cm and the run pulled it to three times its width between them.
- **A hem that rides up in a run** is not cured by weight or gravity. `max_distance` at most 0.20 m, `damping` .99, `bend` .6 and `friction` .2 cured it: 81 cm of cloth in front in place of 63, 95 at rest.
- **The ground is solid.** Clips lay him down, and the pose itself carries the hem up to 16 cm under the floor. UzCatalog knows this; in an engine it is a setting (`FORMAT.md`).
- **Self-collision** off: dear, and a known source of trembling [8]; folds that belong to the drawn mesh do not need it.
- **Levels:** simulation on level 0 and 1, bones alone from level 2.

## 6. Unreal 5.9

Run once: the kilt was looked at in idle, walk, run, one attack, the death and the ragdoll. Before the editor is touched, a dry run holds every node, property and function that the script names against the installed source of the engine.

- **Two ways.** *Clothing data in the skeletal mesh* (the older one): made from a section in the Skeletal Mesh Editor, masks painted there. *Cloth Asset* (since 5.3): simulated and drawn mesh apart, built by a Dataflow graph, independent
  of a skeletal mesh; same solver, more kinds of springs, a slightly higher drawing cost as a component of its own [9]. Since 5.7 a Cloth Asset can also be set into a skeletal mesh as its clothing data [10], which keeps one component.
- **Choice: the Cloth Asset, set into the skeletal mesh.** It is the only one that takes our own simulated mesh, weights and maps without painting by hand, and the only one open to scripts from end to end.
- **What Python reaches in 5.9:** `DataflowScriptingSubsystem` for the graph, `ChaosClothAssetToolsBlueprintLibrary` and `SkeletalMeshEditorSubsystem` for the binding, `PhysicsAssetEditorSubsystem` for the capsules. Painted masks have no
  scripting call; the limits go in as pictures through the node `TextureToAttribute`, which is why `engine_files.py` writes them so.
- **Solver:** iterations are given for 60 frames a second and rise up to a maximum when the frame rate falls; set the maximum equal on characters that come in numbers [6][11].
- **Collision:** a physics asset of its own with the capsules; the ragdoll's stays as it is.
- **The ground needs a setting of its own:** `Collide with Environment`, off by default, on the mesh component of the character. Without it the cloth sinks into the floor in sleep and death. It meets only static things with simple
  collision (box, sphere, capsule, convex); a landscape or a floor with complex collision is not seen, there a flat box under the lying body is needed.
- **On another creature look first** that the backstop pushes outward (the normals of the imported sheet), that the limits arrive at the right points, and that the cloth does not meet the ragdoll's own asset.

## 7. Other engines

Unity: the Cloth component takes max distance and a surface penetration sphere (our backstop) a vertex, and capsules; it simulates the drawn mesh itself, so it gets level 1. UzEngine and UzCatalog read our file as it is. The files for all
of them are in `Final/Cloth/`. UzEngine's cooker wants pictures of 16 bits and no GLB over 256 MiB.

## 8. What breaks cloth

- A generated kilt: legs and cloth in one mass, a slab with teeth sawn into its hem.
- An even ripple all round, folds of one width. Real gathers come in groups of different depth and run out toward the hem.
- A hem cut by a noise line. It must follow threads: steps along rows, columns that run, strands that hang.
- Cloth that swings through a strap or a thigh: never cured with more iterations; cured with the limits and capsules of section 5.
- Paint before the form is right beside the concept.

## 9. How it is judged

- **Beside the concept,** same camera, clay first, then painted: front, quarter, side, back, and the kilt alone.
- **As films in the catalogue,** pictures one after the other, never one still: idle, walk, run from behind and from the side, one attack, sleep, death. At game distance too: thin threads must not flicker.
- **In numbers, by the solver that the catalogue has** (seconds for nine clips). What the kilt reached, mean of the nine clips and the worst: length of the threads, 99 of 100: 1.45 times (2.20 asleep); straps with wool in
  front of them 1.2 % (2.0); wool inside the legs 5.7 % (9.4 asleep; 4.8 at rest), nearly all of it behind straps.

## Sources

1. Polycount, cloth with alpha-cut hem and thickness: https://polycount.com/discussion/182194/help-cloth-solutions-for-games , https://polycount.com/discussion/238040/thickness-for-clothing-in-game-ready-models (read as search extracts)
2. Reallusion, clothing modelling guidelines: https://wiki.reallusion.com/Content_Dev:CC_Clothing_Modeling_Guidelines (search extract)
3. Epic forum, a garment with inner and outer layers: https://forums.unrealengine.com/t/cloth-simulations-with-chaos-cloth/2837177 , two-sided mesh: https://forums.unrealengine.com/t/chaos-cloth-asset-clipping-with-two-sided-mesh/2741809 (search extracts)
4. I. Castaño, Computing alpha mipmaps: https://ludicon.com/castano/blog/articles/computing-alpha-mipmaps/
5. Alpha to coverage: https://en.wikipedia.org/wiki/Alpha_to_coverage ; Unity, mipMapsPreserveCoverage: https://docs.unity3d.com/2017.1/Documentation/ScriptReference/TextureImporter-mipMapsPreserveCoverage.html (search extracts)
6. Epic forum, low budget Chaos Cloth: https://forums.unrealengine.com/t/how-to-setup-low-budget-chaos-cloth-sim/2701370
7. Epic, Clothing Tool: https://dev.epicgames.com/documentation/en-us/unreal-engine/clothing-tool-in-unreal-engine ; SimulationBackstopConfig: https://dev.epicgames.com/documentation/unreal-engine/node-reference/Dataflow/SimulationBackstopConfig
8. Epic forum, self-collision in 5.5: https://forums.unrealengine.com/t/simple-chaos-cloth-self-collision-causes-freak-out-on-skm-in-ue-5-5/2331953 (search extract)
9. Epic, Panel Cloth Editor: https://dev.epicgames.com/documentation/en-us/unreal-engine/panel-cloth-editor-overview
10. Epic, Chaos Cloth updates 5.7: https://forums.unrealengine.com/t/tutorial-chaos-cloth-updates-5-7/2674293
11. Epic, SimulationSolverConfig: https://dev.epicgames.com/documentation/unreal-engine/node-reference/Dataflow/SimulationSolverConfig
