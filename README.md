<p align="center">
  <img src="Docs/media/hero.jpg" alt="UzAssetsBrain: how a game asset is made, written so that an agent can do it" width="100%">
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache_2.0-e55d2c.svg" alt="Apache License 2.0"></a>
  <img src="https://img.shields.io/badge/Windows-10_and_11-e55d2c.svg" alt="Windows 10 and 11">
  <img src="https://img.shields.io/badge/Python-3.13-e55d2c.svg" alt="Python 3.13">
  <img src="https://img.shields.io/badge/Unreal_Engine-5.9-e55d2c.svg" alt="Unreal Engine 5.9">
  <img src="https://img.shields.io/badge/Lessons-270%2B-e55d2c.svg" alt="More than 270 lessons">
  <img src="https://img.shields.io/badge/Skills-12-e55d2c.svg" alt="12 skills">
</p>

<p align="center">
  <a href="#ask-it-something">Example</a> ·
  <a href="#what-is-inside">What is inside</a> ·
  <a href="#install">Install</a> ·
  <a href="#only-the-knowledge-without-the-studio">Only the knowledge</a> ·
  <a href="#documentation">Documentation</a> ·
  <a href="Docs/Manual/README.md">Manual em português</a>
</p>

A game-asset studio in a repository. Clone it, open Claude Code, Codex or Gemini CLI in the folder and say *"install"*. The agent
installs every tool, and from then on makes creatures, characters, props and levels with you: from the idea to a rigged, animated,
painted asset in the engine.

What is inside is the method Uzmi Games works with: the rules, the skills, the scripts, and one card for every mistake that was paid
for. An agent starts each day without a memory, so we wrote down what it should not have to learn twice. What is not inside: the
studio's own characters, worlds and models.

<table>
  <tr>
    <td width="50%"><img src="Docs/media/horse.jpg" alt="A saddled horse rearing in a dark doorway"></td>
    <td width="50%"><img src="Docs/media/maw-demon.jpg" alt="A demon with an open maw in a dungeon"></td>
  </tr>
  <tr>
    <td width="50%"><img src="Docs/media/tick-swarm.jpg" alt="A swarm of ticks with glowing bodies"></td>
    <td width="50%"><img src="Docs/media/ox-and-cow.jpg" alt="An ox and a cow on a farm"></td>
  </tr>
</table>

<p align="center">
  <img src="Docs/media/goat.jpg" alt="Goat" width="24%">
  <img src="Docs/media/horned-demon.jpg" alt="A demon with the head of a goat" width="24%">
  <img src="Docs/media/hen.jpg" alt="Hen" width="24%">
  <img src="Docs/media/winged-demon.jpg" alt="A small demon with wings" width="24%">
</p>

<p align="center"><sub>Creatures made this way. The models are assets of a game of UZMI GAMES, © UZMI GAMES, and are not part of this repository or its licence.</sub></p>

## Ask it something

The lessons are searched by the words of a problem, as you would say it. In a clone, with nothing else installed than Python:

```console
$ python Pipeline/knowledge/knowledge.py search "the wing looks torn when it is folded"
lesson rig-feathered-wing-exists-twice: A feathered wing that is folded most of the time exists twice: a shut one and an open one | seen: ...
lesson rig-lay-the-wing-fold-out-as-angles-first: Lay the fold of a wing out as angles before the first weight: no two rods may cross | seen: ...
lesson geometry-wing-is-one-sheet-per-gap: A wing that folds: one open sheet per gap, cut by a mask, with bones for its pleats and light through it | seen: ...
lesson rig-wing-membrane-is-taut-cloth: A wing membrane as soft cloth hangs like a curtain: it is a taut skin that gives about 5 cm | seen: ...
```

Each card says what was seen, what caused it, what cured it, and how the next run catches it before you do. `...` stands for the
rest of the line, and the real answer goes on with an archetype, a guide and a skill.

`knowledge.py measure` asks 24 problems whose right card is known. How often that card is among the first five answers:

| The question | By words | By words and sense |
|---|---|---|
| as an agent asks it, in a few English terms | 21 of 24 | 23 of 24 |
| in plain English | 20 of 24 | 20 of 24 |
| in plain Portuguese | 7 of 24 | 11 of 24 |

Run on 27 December 2026. The set is small and was written by one author, so read it as a direction and not as a score. Search by sense
needs a model on your computer, which is optional ([how](Pipeline/knowledge/README.md)).

## How an asset is made

<p align="center">
  <img src="Docs/media/high-to-low.jpg" alt="The same creature three times: the high, the low with its edges, the painted model" width="100%">
</p>

| Step | With |
|---|---|
| Concept, rest pose, four views | GPT, with your approval |
| High | Direct3D-V3, then TRELLIS.2, on your own graphics card, without credits |
| Regions, low, UV | scripts of `Pipeline/creature/`, [UzToolbox](https://github.com/uzmigames/uztoolbox) |
| Bake and paint in layers | [UzPainter](https://github.com/uzmigames/uzpainter), without a window |
| Rig, weights, clips and the passages between them | `Pipeline/rig/` and UzToolbox |
| Physics, Control Rig, Animation Blueprint | Unreal Engine 5.9 |
| `Final/`: FBX, textures, project | ready for a game or a store |

You see every step in **UzCatalog**, the viewer that comes with UzToolbox.

<p align="center">
  <img src="Docs/media/uzcatalog.jpg" alt="UzCatalog with a painted creature, its textures and its clips" width="80%">
</p>

## What is inside

- **The route**, from the first picture to the engine, with the gate of each stage: [Docs/Production-Spec.md](Docs/Production-Spec.md).
- **More than 270 lessons**, one card for each mistake: [Docs/Lessons/](Docs/Lessons/README.md).
- **Twelve skills** for the kinds of work that come back: references, anatomy, UV, painting, hair, assembly, rig and clips, pose, environments, store pictures.
- **Thirteen playbooks** for body plans and garments, from the quadruped to the wrapped cloth: [Docs/Archetypes/](Docs/Archetypes/).
- **Five specialists** the agent can call: modeling, texturing, rig and animation, engine, process.
- **The scripts**, one folder per stage, with their tests: [Pipeline/](Pipeline/README.md).
- **Smart materials**, the recipes of painted hides, flesh, horn, iron, stone and wood: [SmartMaterials/](SmartMaterials/README.md).

## Install

In a terminal of Windows:

```
winget install -e --id Git.Git
git clone https://github.com/uzmigames/uzassetsbrain.git
cd uzassetsbrain
claude            # or: codex, gemini
```

Then say:

> Install everything.

The agent follows [INSTALL.md](INSTALL.md), asks you one question (which 3D generators you want) and tells you what only you can do.
Then close it and open it again in the same folder:

> Make a wooden chest with iron bands for a dark dungeon, 1 metre wide. Show me the picture before you generate it.

> I want a creature: a wolf the size of a horse with a mane of black feathers. Tell me the steps, the time and where you will wait for my yes.

You need Windows 10 or 11 and a graphics card with DirectX 12. The generators that run on your own computer need an NVIDIA card (tried
on 24 GB); without one a paid service can take their place.

*Em português:* o guia passo a passo está em [Docs/Manual/Guia-de-Instalacao.md](Docs/Manual/Guia-de-Instalacao.md), e o livro da
pipeline em [Docs/Manual/](Docs/Manual/README.md).

## Only the knowledge, without the studio

You have your own tools and want what was learned here: every lesson, guide and checklist, searched by your agent while you work. In
Claude Code, with Python 3.11 or newer:

```
/plugin marketplace add uzmigames/uzassetsbrain
/plugin install uz-knowledge@uzassetsbrain
```

It renews itself once a day and sends nothing out: [Pipeline/knowledge/](Pipeline/knowledge/README.md).

## Status

| | |
|---|---|
| Works, used on finished creatures | the route, the local generators, low, UV, bake and paint, rig and clips, import into Unreal, `Final/` |
| Works, with less behind it | levels and props |
| A design, not proven | player characters with their bodies and states: [the guide](Docs/Player-Character-Guide.md) says so itself; of their equipment a part is proven, [listed at the end of its guide](Docs/Equipment-Guide.md#11-not-proven-yet) |
| In validation | the skill for a pose from a picture: its steps are measured, no pose made with it is accepted yet |
| On the way out | Blender. The high, the eyes, the poses and the check pictures no longer need it. Rig, weights, clips and the export to the engine neither. Only the big final photograph and a few old scripts still start it, without a window: `setup/install.ps1 -Blender` installs it |
| Not there | Linux and macOS |

What to expect:

- It was made and used on one kind of machine: Windows 11, an RTX 4090, 128 GB of memory. Less will do for much of it, and that has not
  been measured.
- The agent does the work, you are the eye. It shows you pictures at every step where a wrong turn would cost a day, and a correction
  you give once is written down as a rule.
- A creature takes hours, not minutes. The 3D generators invent what a picture does not show; the method is what turns their result into
  something a game can use.

## Documentation

| Where | What |
|---|---|
| [AGENTS.md](AGENTS.md), [AGENTS.override.md](AGENTS.override.md) | where every agent starts, and the house rules |
| [INSTALL.md](INSTALL.md) | the installation, step by step, and its check |
| [Docs/README.md](Docs/README.md) | the route, the guides, the lessons and the manual |
| [Docs/MCP.md](Docs/MCP.md) | the servers through which the agent reaches the programs |
| [Pipeline/README.md](Pipeline/README.md) | the scripts, stage by stage |
| [Docs/Manual/](Docs/Manual/README.md) | o livro da pipeline, em português |

<details>
<summary>What is where in the repository</summary>

| | |
|---|---|
| [AGENTS.md](AGENTS.md), [AGENTS.override.md](AGENTS.override.md) | where every agent starts, and the house rules. `CLAUDE.md`, `CODEX.md` and `GEMINI.md` say what is special for each |
| [INSTALL.md](INSTALL.md), [setup/](setup/) | the installation, its check, the MCP servers |
| [.claude/skills/](.claude/skills/) | the processes: references, anatomy, UV, painting, hair, assembly, rig and clips, pose, environments, store pictures |
| [.claude/agents/](.claude/agents/) | five specialists the agent can call |
| [Docs/README.md](Docs/README.md) | the route, the guides, the lessons, the manual |
| [Pipeline/README.md](Pipeline/README.md) | the scripts, one folder per stage, with their tests |
| [SmartMaterials/README.md](SmartMaterials/README.md) | recipes of painted materials: hides, flesh, horn, iron, stone, wood |
| `Creatures/`, `Environments/` | your work. Git keeps its text, not its models and textures: keep a copy of those yourself |

</details>

## Contributing

A correction is worth most as a card: what was seen, the cause, the cure and the check. Copy one of [Docs/Lessons/](Docs/Lessons/README.md),
keep it in neutral words, and open a pull request. A change to a script comes with its test, in the `tests/` folder beside it.

## License

Apache 2.0, see [LICENSE](LICENSE). The tools it installs have licences of their own: UzToolbox and UzPainter Apache 2.0, the MCP for
Blender and ComfyUI those of their projects. The weights of the generators are listed in
[Pipeline/generation/local3d/README.md](Pipeline/generation/local3d/README.md).

<p align="center">
  <br>
  <img src="Docs/media/uzmi.png" alt="UZMI GAMES" width="72"><br>
  <sub>Made by <a href="https://github.com/uzmigames">UZMI GAMES</a></sub>
</p>
