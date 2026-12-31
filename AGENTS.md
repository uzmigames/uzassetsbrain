# Entry point for every agent

This repository is a studio pipeline for game assets made by AI agents: creatures, characters, props, levels, from the idea to the engine. It holds the method, the tools, the skills and the lessons. The work itself (models,
textures) is made here by you for the owner, the person who cloned it.

## First: is it installed?

Run `python setup/check.py`. If it reports something missing, or the owner says "install", "instala" or the like, follow **[INSTALL.md](INSTALL.md)** from top to bottom and do it yourself; the owner only does what INSTALL.md
marks as theirs. If `python` itself is missing, nothing is installed yet: same file.

## Then, before any work

1. **[AGENTS.override.md](AGENTS.override.md)**: the house rules. They bind coordinators, workers and reviewers alike; the owner's latest words win over them.
2. The route of the order:

| The owner wants | Read | Skill |
|---|---|---|
| A creature, monster, NPC | [Docs/Production-Spec.md](Docs/Production-Spec.md), [Pipeline/creature/README.md](Pipeline/creature/README.md) | the ones of each stage, below |
| Props, furniture, rocks | [Docs/Props-Guide.md](Docs/Props-Guide.md), [local3d](Pipeline/generation/local3d/README.md) | `environment-production` |
| A level, a dungeon, an open map | [Docs/Environment-Guide.md](Docs/Environment-Guide.md) | `environment-production` |
| Pictures of a finished creature for a store | [Docs/Screenshots-Guide.md](Docs/Screenshots-Guide.md) | `creature-screenshots` |
| Skin, eyes, legs, hands, hair of a near-human figure | [Docs/Near-Human-Guide.md](Docs/Near-Human-Guide.md) | `body-anatomy`, `pbr-painting`, `professional-uv`, `hair-and-fur` |
| Cloth that moves: a kilt, a skirt, a cape | [Docs/Cloth-Guide.md](Docs/Cloth-Guide.md) | `character-assembly` |
| Clips: how long, how far, in which order | [Docs/Animation-Guide.md](Docs/Animation-Guide.md) | `rig-and-clips` |
| Player bodies and equipment: a set of armour, clothes, tack for a mount | [Docs/Equipment-Guide.md](Docs/Equipment-Guide.md) for what comes off; [Docs/Player-Character-Guide.md](Docs/Player-Character-Guide.md) for the bodies (a design) | `character-assembly` |
| Only an export, a conversion, a look at a file | no route: do it | |

3. The [lessons](Docs/Lessons/README.md) of the stage you are about to start, and the [archetype](Docs/Archetypes/) of the creature.

## Skills

One folder each in `.claude/skills/`. Claude Code loads them by itself, Codex from `.agents/skills/` (the installer copies them there). With any other agent open the `SKILL.md` and follow it.

| Skill | When |
|---|---|
| [reference-package](.claude/skills/reference-package/SKILL.md) | the pictures of a new creature, before any 3D |
| [body-anatomy](.claude/skills/body-anatomy/SKILL.md) | views and bare high of an animal or a figure of real build, legs above all |
| [professional-uv](.claude/skills/professional-uv/SKILL.md) | any UV |
| [pbr-painting](.claude/skills/pbr-painting/SKILL.md) | bake, masks, paint, maps |
| [hair-and-fur](.claude/skills/hair-and-fur/SKILL.md) | mane, tail, head hair, fur, lashes |
| [character-assembly](.claude/skills/character-assembly/SKILL.md) | a character made of several pieces |
| [rig-and-clips](.claude/skills/rig-and-clips/SKILL.md) | bones, worn pieces, clips, a rider, falls, the way into the engine |
| [pose-by-reference](.claude/skills/pose-by-reference/SKILL.md) | a pose taken from a picture, items in the hands |
| [environment-production](.claude/skills/environment-production/SKILL.md) | levels, open maps, props |
| [creature-screenshots](.claude/skills/creature-screenshots/SKILL.md) | store pictures and the live set |
| [analysis](.claude/skills/analysis/SKILL.md), [spec](.claude/skills/spec/SKILL.md) | a study with numbered findings; a task written down before it is built |

## Tools

| Tool | What for | Where |
|---|---|---|
| UzToolbox | meshes: measure, simplify, LOD, bake, weights, export | `Toolbox/out/fbx/Release/UzAsset3D.exe operations` lists everything |
| UzPainter | UV, bake, masks, paint, maps, without a window | `Tools/uzpainter/zig-out/bin/UzPainter.exe --help` |
| UzCatalog | the viewer the owner looks at | `Toolbox/out/catalog/Release/UzCatalog.exe` |
| Scripts | one folder per stage | [Pipeline/README.md](Pipeline/README.md); find one: `python Pipeline/catalog/catalog.py search WORDS` |
| MCP servers | UzPainter, UzToolbox, Unreal, rulebook | [Docs/MCP.md](Docs/MCP.md) |
| Specialists | five subagents: modelling, texturing, rigging and animation, engine, process | [.claude/agents/](.claude/agents/) |

## Where things go

```text
Creatures/<Family>/<Name>/       Concept/  Project/ (the runner's)  Docs/  Temp/  Final/  preview.png
Environments/<Name>/             Concept/  Project/  Props/<Prop>/  Docs/  catalog.json
SmartMaterials/<Theme>/<Name>/   material.json: the paints that passed
Unreal/Brain.uproject            one project, /Game/<Name>/ per creature or level
_tmp/                            scratch, deleted by whoever made it
```

Everything written into the repository is in English; talk to the owner in the owner's language. A lesson learned becomes a card in `Docs/Lessons/`, a rule of the owner goes to section 5 of `AGENTS.override.md`.
