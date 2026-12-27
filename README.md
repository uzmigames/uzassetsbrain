# UzAssetsBrain

[![License](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)
[![Platform](https://img.shields.io/badge/Windows-x64-lightgrey.svg)]()

**A game-asset studio in a repository.** Clone it, open Claude Code, Codex or Gemini CLI in the folder and say *"install"*. The agent installs every tool, and from then on makes creatures, characters, props and levels with you:
from the idea to a rigged, animated, painted asset in the engine.

What is inside is the method Uzmi Games works with: the rules, the skills, the scripts, and one card for every mistake that was paid for. What is not inside: the studio's own characters, worlds and models.

## Start

```powershell
winget install -e --id Git.Git
git clone https://github.com/uzmigames/uzassetsbrain.git
cd uzassetsbrain
claude            # or: codex, gemini
```

> Install everything.

The agent follows [INSTALL.md](INSTALL.md), asks you one question (which 3D generators you want) and tells you what only you can do. Then close it and open it again in the same folder:

> Make a wooden chest with iron bands for a dark dungeon, 1 metre wide. Show me the picture before you generate it.

> I want a creature: a wolf the size of a horse with a mane of black feathers. Tell me the steps, the time and where you will wait for my yes.

You need Windows 10 or 11 and a graphics card with DirectX 12. The generators that run on your own computer need an NVIDIA card (tried on 24 GB); without one a paid service can take their place.

*Em português:* o guia passo a passo está em [Docs/Manual/Guia-de-Instalacao.md](Docs/Manual/Guia-de-Instalacao.md), e o livro da pipeline em [Docs/Manual/](Docs/Manual/README.md).

### Only the knowledge, without the studio

You have your own tools and want what was learned here: every lesson, guide and checklist, searched by your agent while you work. In Claude Code, with Python 3.11 or newer:

```
/plugin marketplace add uzmigames/uzassetsbrain
/plugin install uz-knowledge@uzassetsbrain
```

It renews itself once a day and sends nothing out: [Pipeline/knowledge/](Pipeline/knowledge/README.md).

## How an asset is made

| Step | Tool |
|---|---|
| Concept, rest pose, four views | GPT, with your approval |
| High: the detailed sculpture | Direct3D-V3, then TRELLIS.2, on your own graphics card, without credits |
| Regions, low, UV | the scripts of `Pipeline/creature/`, [UzToolbox](https://github.com/uzmigames/uztoolbox) |
| Bake and paint in layers | [UzPainter](https://github.com/uzmigames/uzpainter), without a window |
| Rig, weights, clips and the passages between them | `Pipeline/rig/`, Blender without a window |
| Physics, Control Rig, Animation Blueprint | Unreal Engine 5.9 |
| `Final/`: FBX, textures, project | ready for a game or a store |

You see every step in **UzCatalog**, the viewer that comes with UzToolbox.

## What is where

| Folder | Holds |
|---|---|
| [AGENTS.md](AGENTS.md), [AGENTS.override.md](AGENTS.override.md) | where every agent starts, and the house rules. `CLAUDE.md`, `CODEX.md` and `GEMINI.md` say what is special for each |
| [INSTALL.md](INSTALL.md), [setup/](setup/) | the installation, its check, the MCP servers |
| [.claude/skills/](.claude/skills/) | the processes: references, UV, painting, assembly, pose, environments, store pictures |
| [.claude/agents/](.claude/agents/) | five specialists |
| [Docs/](Docs/README.md) | the production route, the guides, more than a hundred lessons, the manual |
| [Pipeline/](Pipeline/README.md) | the scripts, one folder per stage, with their tests |
| [SmartMaterials/](SmartMaterials/README.md) | recipes of painted materials: hides, flesh, horn, iron, stone, wood |
| `Creatures/`, `Environments/` | your work. Git keeps its text, not its models and textures: keep a copy of those yourself |

## What to expect

- It was built and is used on one kind of machine: Windows 11, RTX 4090, 128 GB of memory. Less will work for much of it and has not been measured.
- The agent does the work, you are the eye: look at the pictures it shows, say what is wrong in your own words. A correction you give once is written down as a rule.
- A creature takes hours, not minutes. The 3D generators invent what a picture does not show; the method is what turns their result into something a game can use.

## Licence

Apache 2.0, see [LICENSE](LICENSE). The tools the installer brings have their own licences: UzToolbox and UzPainter Apache 2.0, MCP for Blender and ComfyUI those of their projects. The weights of the generators:
[their licences](Pipeline/generation/local3d/README.md).
