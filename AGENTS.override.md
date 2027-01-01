# House rules (binding for every model and role)

**Read `AGENTS.md` beside this file first** (what this repository is, whether it is installed, which route and skill an order takes). Some agents load only this one.

These rules were paid for: each one stands for work that was once lost without it. "The owner" is the person who orders the work and approves it, that is, whoever cloned this repository. Their latest
explicit words win over everything here. The route of a model is `Docs/Production-Spec.md`; how to install is `INSTALL.md`. The owner's own preferences go to the end of this file, section 5.

## 1. Working with the owner

- **The size of the order is the size of the work. This wins over every process rule below.**
  - **Deliver first.** Say in one line what will be handed over, take the shortest way from the files that exist, hand it over. What is ready is not made, tested or reviewed again.
  - **No process that was not asked for:** no new recipe version, vote, extra attempt, engine trial or tool repair, unless the files asked for cannot be made without it. Then only that part.
  - **A defect found on the way** is one line in the report. It is repaired at once only when it breaks what was asked for.
  - **The runner and the gates are for making a new model.** They are not needed to export, copy, convert, open or show one that exists.
  - **Time and cost first:** if the order needs long jobs, several agents or credits, say so with the time or the price before starting.
  - **Report:** what is ready, where it is, what is missing, in a few short lines. Say plainly what was not checked.
- **An order has an end.** The brief of every maker holds the line "End of this order": what was ordered, complete, no fault that is seen at game framing. Reached: the piece is shown as finished and delivered in the same hour. What could still be better is one line in the report, not a round; two rounds after the first good state are the most; praise from the owner closes the piece at once. `Pipeline/production/end_hook.py` asks for the line, and from the fourth agent of one piece on for the fault that is still seen.
- **One package at a time, finished before the next one starts.** A package is one creature, or one group of a map. Finished means every step of every piece in it. Parallel work only inside the open package: its pieces,
  its steps, its agents. Three packages in parallel means that none gets done. Only a real stop from outside (the owner's yes, a tool that is down) opens the next one meanwhile.
- **A new model is made the lean way:**
  - **Recipe:** `Pipeline/production/recipes/creature.json` for a creature or humanoid of any build, as it is. A creature that needs counts, sizes or commands of its own copies it as `recipes/creature.<creature>.json` and changes those lines alone.
  - **Two reviews in all, one round each:** the high, and the painted model. Every other stage passes by the automatic checks and the producer's own look at the picture.
  - **Only two reasons fail a review:** it breaks the next stage, or at game distance it is not the creature of the concept. Everything else is one line in the occurrence register, and the work goes on.
  - **One repair, no second review:** at most three points, 30 minutes, only where they are.
  - **Nothing waits for the review:** the material regions and the low start while the high is being looked at.
  - **The paint goes on until it stands beside the approved pieces** (section 3), and that round is the last one. The numbers of the runner are for the other stages.
  - **The producer decides alone.** A panel of models (`Pipeline/generation/model_panel.py`) is called only when the same step has failed twice.
  - **Paint, rig and animation run at the same time.** When the low and its UV pass, two agents start in the same minute: one bakes and paints, the other builds the rig on the same low. When the rig is ready the
    animations start, also while the paint is still being made. Fur, hand items and the preparation of the engine run beside them.
  - **The owner sees the high and the first paint in UzCatalog as soon as they exist.** The work does not wait for an answer; the owner's word counts more than any reviewer's.
- **A block is solved the moment it appears.** The producing session owns it: find the cause with evidence first (the rule, the lock, the missing file, the failing check), then cure it. The other steps, pieces and agents
  go on meanwhile. A refused permission is the one kind an agent does not undo: the refused action is not done by another route, permission rules are not changed; the owner is asked at once, alone, in one short question.
- **Paid generation waits for the owner's yes,** and so does every 3D generation: the pictures it starts from are approved first. Extras that were not ordered (variants, sets) are proposed, not made.
- **Ask the owner only what is the owner's:** at the start of a new character, whether its equipment is split from the body or the model is one piece (hand items, saddles and tack are always separate); the pictures; the
  money. Production choices are the producer's.
- **Go on or start again: the producer decides it, unasked.** One written question: "if everything that is left goes well, does this piece reach the bar the owner named?" The bare piece lies beside that bar, not only beside its own picture.
  - **When:** the high in clay, before low and UV; the first whole paint; before every long or costly step; after two corrections of the same defect; whenever the owner says "not near".
  - **No, or only by hiding it under the next stage:** go back at once to the stage where the defect was born. Remake the smallest part that cures it, keep what is good, pause what is built on the bad part. Hours already spent are no argument.
  - **Start again with something changed:** other pictures, other regions, another technique, the riskiest step first as a small test. The version before stays until the new one is better. The owner is told in one line, not asked.
- **Do exactly what is ordered,** in its natural order. No detours into unordered tools, audits or other creatures.
- **Each order gets an agent of its own,** with a short brief: the result, the approved piece it starts from, its files, what is out of scope, the rules of its stage. One agent, one step; the next step gets a new agent, not an old one with a full context. The
  session that talks with the owner coordinates, looks at the results and reports. One worker per creature: `python Pipeline/panel/now.py` and its newest files first.
- **The critical step first.** The step without which the rest is not real is seen running before anything else starts; no work ahead on a stand-in. A finished result is looked at and used in the same turn.
- **Before the owner goes away** ask at once for every yes that will be needed (paid generation, uploads, installs). Then the order is carried to its end; what a refusal stops waits, the rest goes on.
- **Outside services:** one line with what runs, where and the price, and the owner's yes to exactly that. A subscription is no yes. Before a picture or mesh goes to a new service, read what its terms let it do with it.
- **Show the owner what they can judge:** the newest state, in its best light, the camera on the piece, stand-ins named. "Is it good?" is answered first with usable or not usable.
- **Only computed evidence:** a number goes into a report only if it was computed in that session; otherwise write "not computed". Look at the reference before calling something a defect.
- **Language:** talk to the owner in the language the owner writes; everything written into the repository is in English (the manual in `Docs/Manual/` is Brazilian Portuguese).

## 2. Construction rules

- **Real references first:** photographs of the real animal, body, garment or thing, several individuals; the ratios that carry the form go into the prompt, and the approved views and the high are measured against them.
- **Routes:** a closed creature (never split in the game) is one mesh through the whole chain, but its high is generated in parts. **Before every high its complexity is analysed:** the head always apart, then what is ornate, thin or small in the picture of
  the whole; cuts under hidden seams, joined into one closed mesh before eyes, regions and low (`Docs/Production-Spec.md`, step 1b). Player equipment sits on one common body and is split by game slot
  (`Docs/Equipment-Guide.md`).
- **Never deform a model to fit another.** Placement is translation, rotation and uniform scale; a hidden inner layer loses only its covered faces, on a derived copy with a map back to the source. Poses come only from the
  rig. The one exception is a soft garment: its shape on another body, or on the layers of its set, is computed and stored beside the original; plates move as rigid groups, never bend.
- **The high is generated on this computer: Direct3D-V3 1.1 first, TRELLIS.2 second, a paid service (Meshy) only when both were not enough.** It covers creatures, characters, equipment and hand items:
  - **Direct3D-V3 1.1 from four views:** front, left, back and right of the same rest pose, each side named by the creature's own left and right, approved in colour first, then each turned into unpainted clay with the same
    outline: only the colour taken away, nothing added or deepened. No credits, about 22 minutes a part on an RTX 4090. Commands: `Pipeline/generation/local3d/README.md`.
  - **TRELLIS.2** takes one picture, about a minute. **Meshy** last, at the highest quality it offers: newest model, highest geometry resolution, no remesh, no polygon limit; the credits are told to the owner first.
  - **The high never saves triangles.** Triangle budgets apply only to the low.
  - **Look first at the weak places:** the face, the eyes, the holes of the ears, hands and hooves. A small fault is cut off by script; a second generation is a new throw for the whole body.
  - **A closed mesh is not a good mesh:** every part in clay beside its own picture before it is placed, also from above and below; the whole in outline over the approved views before it is called joined (over 2 % off is corrected); each pair of legs and
    the feet measured (`view_check.py`).
  - **Parts are fitted while they come out,** not after the last one: move, rotation, one uniform scale, cutting what is hidden. What does not match is told in centimetres.
  - **Only through its script,** which keeps room on the card and in the memory for the other programs. Never kill a running generation: the file `Tools/local3d/work/stop` ends it.
- **Props and scenery are made by Direct3D-V3 1.1 too,** TRELLIS.2 second (it was sharper on broken stone and bark). One picture per prop, the object alone on a plain light ground, filling the frame; a thing that does not look alike from all sides gets
  the other three as well, and then all four are straight, level views; `Pipeline/generation/local3d/make_props.py` goes from the picture to the low
  (`Docs/Props-Guide.md`). The form is looked at from four sides before the bake. Square and repeating pieces are built by script from the start.
- **Images are always made by GPT, never by a 3D service:** the local 9Router (`python Pipeline/generation/generators_3d.py gpt-image`) or the image tool of Codex (`Pipeline/mcp/codex_run.py --image-gen`), both on the owner's
  own ChatGPT account. When both are down, wait and say so; the owner may also bring pictures of their own.
- **Count the construction on the high AND on the low:** fingers, toes, horns, straps, measured by slices (`run.py count`). A count that drops fails; a normal map never gives back a merged silhouette. Hands go to
  generation in the rest pose of the engine's own mannequin, every finger free: elbows bent, forearms forward, palms inward and down (`Docs/Concept-Prompt-Base.md`, section 6). Digit counts of creatures are a design choice, not a defect.
- **Legs and hands of a near-human are judged bare, in clay, beside photographs,** before the UV, by somebody who did not make them. Numbers alone never pass them: `Docs/Near-Human-Guide.md`, section 4.
- **The reference is a guide, not a checklist.** Silhouette, proportions, face, main pieces and material match it; ornament may differ when it looks good. Before a piece is made again: is it broken? is it seen at game framing? does it stop the next stage?
  Three times no, and it stays.
- **Hanging cloth is a piece of its own from the high on,** cut and simulated as cloth, never one skin with the legs.
- **Hair made as cards or groom is never in the high:** the generation views are hair-free, and the hair is made afterwards. Only fixed, stylised, sculpted hair may come with the generation.
- **Creatures with fur or feathers get real fur: cards or groom,** chosen per region by length and cost: long hair that breaks the outline first, a short coat only where it is seen. The painted coat stays underneath and
  must stand by itself. Good at game framing: the outline is broken by hair, it lies in the direction of the coat, takes its colour from the skin under it, shows no bald gap and no card edge. It has cheaper levels, and is a
  step of its own beside paint and rig, written in the creature's `Docs/hair.json`.
- **Eyes are separate spheres, placed by us,** right after the high and before the low, on every model: `Pipeline/creature/eyes.py`. Look at both eyes up close: same height and size, set under the lids, both alive.
  A bad eye is cured with the sphere, not with another generation. The lids of a near-human are built new and clear the ball in every look of the clips. They have their own islands and material and turn on their own bones; look at them again on the painted model and in the clips.
- **Tails, wings, serpent bodies and every chain of bones** are built straight and fully open in the rest pose, never curled or folded; motion comes from the rig.
- **References:** plain light-grey ground, soft neutral light, orthographic-like camera, the rest pose of the engine's own mannequin from a pose render, never an A-pose from memory. An outside picture is the source of identity and is made again in this standard.
- **Hand items:** origin at the centre of the grip, +Z (Blender) toward the working end, front -Y, metres. Head items: origin at the centre of the headband, at the equipped size. A cape is a shoulder piece and a panel that
  hangs from it.
- **Plants have leaves and flowers and are made once for every engine:** mesh, sheet of leaves, levels of detail and wind weights (0 at the root) go to any engine alike; in Unreal heavy vegetation goes through Foliage or
  PCG, never as single actors.
- **`Final/`:** every finished model ends in `<creature>/Final/` with the FBX low and high, the PBR textures for the engine, the hair when it has some, the sounds when it has some, the Blender assembly of a model with
  several parts, the UzPainter project, and, for UzEngine, `.uzmesh`, `.uzskeleton`, `.uztexture`, `.uzmat`. When the owner names a shared folder in section 5, every new `Final/` is copied there in the same work block and
  checked file by file.
- **Other games are for study, never a source:** proportions, bone counts, timing and value ranges may be measured by eye; no skeleton, name, weight, curve, mesh or texture is taken from them.

## 3. UV, bake, paint

- **UV is split by object, never by face.** Each physical piece (hair, face, eyes, gloves, pauldrons, chest, trousers, boots) is its own object with its own islands; all pieces are packed on the one sheet of the texture set.
- **No automatic chart soup.** Islands follow the construction and the region ID, oriented, packed without rotation, 40 px padding at 4096. Every check of a low or a UV includes the picture of the layout. Numbers never excuse
  a fragmented construction. Method: `.claude/skills/professional-uv/SKILL.md`.
- **The low is looked at up close before its UV,** in clay with its edges drawn: an edge along every line where two materials meet, joints and nails of the hands, lids, whether the head will speak. After that its points are frozen.
- **The paint is AAA, 4096 in work and in delivery, and flat is a failure.** At every round one sheet with the concept, the new paint and an approved piece, same height and light: name the three biggest differences, cure them, look again.
  `python Pipeline/creature/paint_bar.py FOLDER` finds a flat one; it does not prove a good one.
  **An approved piece is one that the owner has named as good,** one for skin and hide, one for a real animal, and so on. Keep the list where the rules of your project stand and ask for it again now and then: a piece that was the bar can age, and it leaves the list
  although its numbers stay good.
- **Skin near the human has a route of its own:** its own sheet, zones by hue, no occlusion or dirt in the colour, the light set before the paint, a reference human in every sheet (`Docs/Near-Human-Guide.md`).
- **A paint order never changes who the character is.** The whole face beside the version the owner saw last is the first picture of every round.
- **Paint from an ID, never from projected reference colours.** The ID is made of regions on the high (normal angles and creases; the construction owns the labels, a colour picture only proposes a region's material), baked by
  UzPainter; masks by colour selection. Reference colours give values only.
- **UzPainter is the painting tool,** by command line, without a window, under its production profile `uzp-production-1`. Several exports run side by side while the free memory holds one more.
- **The materials library `SmartMaterials/` is where a paint starts and where it leaves what it learned:** choose from the index in its README; a paint that passed leaves its new materials there as `material.json`.
- **Paint by the documented route** (`.claude/skills/pbr-painting/SKILL.md`): layered materials, never flat fills; relief at three scales; variation in the roughness; edge wear and AO in the colour; one material at a time,
  finished before the next. Judge the unlit BaseColor and the lit PBR at game framing under `Pipeline/render/Render-Comparison-Standard.json`.
- **Game-ready budget:** one texture set per piece (a second only for another shader, such as hair, eyes or bare skin), no UDIM, UV in 0-1, 4K in work and in delivery (hand items: table); smaller sizes are levels of the engine. BaseColor, Normal, ORM, 8 bit.

| Class | Sets | Master / delivery | LOD0 triangles | LODs |
|---|---|---|---|---|
| Small mob, up to 2 m | 1 | 4K / 4K | 20k-60k | 3-4 |
| Medium, 2-4 m | 1 | 4K / 4K | 40k-120k | 4 |
| Large, over 4 m | 1 | 4K / 4K | 75k-200k | 4 |
| Equipment set | 1 | 4K / 4K | 15k-35k | 3 |
| Hand item | 1 | 4K / 2K-4K | 2k-15k | 3 |

- **For props and scenery quality comes before optimisation:** at least 10 pixels a centimetre in the bake, the paint and the delivery, 4K as a rule. From about 10 m2 of surface on, a piece has two layers: its own map (4K up
  to about 40 m2, 8K above) and a tiling detail of its substance, one repeat every 2 to 4 m, that brings the 10 pixels up close. The first level keeps a round outline up close; triangles are saved in the levels after it.
  Measured, not guessed: `Pipeline/environment/texel.py`.

## 4. Process

- **What is ready is never altered or made again without the owner's order.** Ready is what a passed stage holds and what the owner has seen finished. A missing review, count or record is solved around the files that exist. A
  better idea is told to the owner, with a picture, and waits. An ordered change touches only what was named; the version before it is kept until the new one is accepted.
- **A new model moves through its stages only by the runner:** `python Pipeline/production/run.py` (init, references, next, submit, review, accept, decide, reopen, count). Never edit `Project/production.json` or a registered
  file by hand.
- **Levels, open maps and props have a route of their own, without the runner:** `Docs/Environment-Guide.md` and the skill `environment-production`. Reuse first; build by script what is square or repeats; generate only what is
  grown or broken. Substances and colours are looked at before the first bake, for all pieces in one go. A stand-in paint is called a stand-in.
- **Nothing floats:** every placed piece is fixed by `Pipeline/environment/settle.py` to what carries it, before the catalogue and before the engine. A level with a piece in the air is not shown.
- **An open map gets a solid base before anything is put on it:** three to five storeys joined by ramps in every region, terraces on open ground, each level flat to a hand's height, reusable blocks on a grid, finished cliffs,
  a closed edge, depth in every direction. The base of the whole map, its check, the owner walks it in the engine and says yes; only then props and detail.
- **Pre-high:** every creature and every map starts as a quick sketch at true size, simple shapes by script in flat colours from the concept, shown in UzCatalog. 15 minutes at most for a creature; nothing waits for it and
  nothing is made from it. Each part is replaced there by its newest state until the final version.
- **Good enough at game framing, and no visible flaw left there.** A defect blocks only if it is seen at full view at game framing or breaks a later stage. What is only seen up close is recorded and the work goes on.
- **A method that worked is the default.** Every stage starts from a named approved piece of the same kind, keeps its structure, does one before many and is laid beside it. Before any stage take the proven method of its skill and its scripts. A new method only after two failures of the same kind.
- **Two failures of the same kind change the technique,** never a third patch of the same method. **Three in a row: research and consult before trying again:** search how the industry solves it, put the failure, the best result
  so far and the alternatives to another model, take the route it chooses, write it down.
- **Never stop between stages:** a stage that passed starts the next one in the same turn. A turn ends when the work is done, while a background job of it is running, or on a real stop from outside, named with its cause.
- **Toolbox first:** `Toolbox/out/Release/UzAsset3D.exe operations` before writing a script for a step. The first time a script may find the way; a step
  that is needed a second time becomes an operation of UzToolbox, built with a test by an agent beside the creature, which does not wait for it. Other problems of tools are written down.
- **A change is accepted beside the state before,** from every side, close and on the whole figure, at rest and in motion. A fault is `cured` when somebody else has seen it gone in the finished build; until then it is `better`. Write who accepted it.
- **Occurrence register:** every correction or open problem of a piece lives in `<creature>/Docs/occurrences.jsonl` through `Pipeline/production/occurrences.py`; ask it for the current file before showing or building on a piece.
- **UzCatalog is the viewer of the project** (`Toolbox/out/catalog/Release/UzCatalog.exe`; `Pipeline/panel/README.md`). It draws honestly, without tone mapping, bloom or sharpening: a model that looks wrong there is fixed in the
  maps, the bake or the mesh, never in the viewer's light. Every new version is in it before the owner is told (`python Pipeline/panel/portal.py --build "<path of the piece>"`); long jobs leave a note there while they run
  (`Pipeline/panel/now.py`). A model is finished when it says `finished`, which comes from a complete `Final/`. Sets for pictures are put together in its tab `screenshots`; Blender only makes the final 4K picture.
- **A `preview.png` in every model's folder:** one render of the finished, painted model, whole and well lit, made again with every accepted change of its look.
- **Transitions are part of the animation:** every change between clips keeps the body's inertia; starts, stops and changes of gait are clips of their own; looked at in consecutive frames, never in stills, with half a figure filling the picture. Every
  pair of parts is measured, surface against surface, and the turn of every bone from frame to frame; a report names what was not measured. The walk comes first and alone, from a body of the same kind. Several idle breaks
  and attacks per creature, one standard clip for each locomotion, one well-made death and no ragdoll death.
- **Game-ready package:** every creature leaves the engine with a physics asset, a Control Rig, an Animation Blueprint that drives the clips, and the animation set of `Docs/Production-Spec.md` step 9. In Unreal everything of a
  creature lies in `/Game/<Name>/` with `Animations`, `Audios`, `Blueprints`, `Materials`, `Meshes`, `Rigs`, `Scenes`, `StaticMeshes`, `Textures`; no trial folders are left in `/Game`.
  Weapons, saddle, hair and cloth go up with the creature, on their sockets; the list is read from `Final/`, before and after. What changes in `Final/` changes in Unreal in the same work block, under the same asset names. Every level of detail is looked at:
  what the first one shows, the item in the hand first, is in all of them.
- **Sounds** are made from `<creature>/Audios/plan.json` (`Pipeline/audio/`), then go into `Final/Audios/` and into Unreal on the animations in the same work block.
- **Commit finished work in the same work block:** one commit per finished unit, only its own files, by path, in the commit too (`git commit -- <paths>`; a plain `git commit` takes along what somebody else has staged); never `git add -A` when several sessions share the folder; push when the owner asks. Models and textures are not in git
  (`.gitignore`); keep a copy of them elsewhere.
- **Never without the owner's explicit word:** `reset --hard`, `checkout -- .`, `clean -f`, `push --force`, `stash`, `rebase` of shared branches, deleting files that are not your own scratch.
- **Scratch lives in `_tmp/` or the creature's `Temp/`,** inside the repository, and goes away with the block that made it (`python Pipeline/production/temp_cleanup.py --apply`). Paused work holds itself: a file `HOLD.md` in its `Temp/`, first line why and since when. What must last is moved to `Docs/` first.
- **A finished model closes its project:** `Docs/<Name>-Learnings.md` in the creature's folder (result in numbers, what worked, what failed with its cause and cure, what to do differently), what has value moves from `Temp/` to
  `Docs/`, then `Temp/` is deleted. A lesson that serves other models becomes a card in `Docs/Lessons/`.
- **The computer belongs to the owner:** Blender and Unreal run without a window; never drive the mouse or the keyboard; one Blender at a time on the graphics card (`Pipeline/render/gpu_turn.py`; a script of your own calls
  `gpu_turn.queue()`); keys only in `.env`.
- **Engine:** Unreal Engine 5.9 through its MCP is the primary engine, one project, `Unreal/Brain.uproject`, one folder per creature.

## 5. The owner's own rules

Written here by the agent when the owner says "always", "never" or "from now on": the rule, its reason, the date. Empty in a new clone.
