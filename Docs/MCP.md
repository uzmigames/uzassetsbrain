# MCP servers

Bridges that turn a program into tools of the agent. The same five are registered for Claude Code (`.mcp.json`), Codex (`.codex/config.toml`) and Gemini CLI (`.gemini/settings.json`). Another agent takes the commands from
`.mcp.json`. Do they answer? `python setup/mcp_probe.py`.

| Server | For | Needs | When the command line is better |
|---|---|---|---|
| `uzpainter` | looking into a paint project, its layers and resources, small changes | the build in `Tools/uzpainter` | whole bakes, paints and exports: `UzPainter.exe bake`, `paint`, `run`; that is what the scripts use |
| `uztoolbox` | the operations of UzToolbox as jobs, with their reports | the build in `Toolbox/out` | one operation: `UzAsset3D.exe op NAME ...`; `operations` lists them |
| `blender` | a Blender that is open: look at the scene, try something with the owner watching | Blender open, its add-on on | everything that is repeated: `blender -b --factory-startup --python script.py -- args`, without a window |
| `unreal` | the editor that is open: assets, levels, Blueprints, pictures | Unreal 5.9 open with `Unreal/Brain.uproject` | the scripts of `Pipeline/engine/`, without a window |
| `rulebook` | tasks over several sessions, used by the skills `analysis` and `spec` | Node | small work needs none of it |

`setup/mcp.py` starts the first three with the full paths of this clone; UzPainter refuses relative ones.

## UzPainter

- It reads and writes only below the root of the repository.
- Long operations (bake, export, import) return a `job_id`: ask for its state, do not start them again.
- `run_python` is off. A script of our own runs by the command line: `UzPainter.exe run script.py --evaluator-profile uzp-production-1`.
- The methods, layers and limits: `.claude/skills/pbr-painting/SKILL.md`.

## UzToolbox

- Every operation measures its own result. Exit code 0: the checks passed. **2: it ran and found a defect**, which is in the report. 1: wrong input or a real error.
- Inputs are never changed; an output folder must be new.
- Its jobs lie in `.uztoolbox/` (not in git).

## Blender

- The add-on "MCP for Blender" listens on `127.0.0.1:9876`; panel `N` > "MCP for Blender". Telemetry is switched off by the installer.
- It runs any Python in the open file: the owner saves first.
- Look nodes up by type, not by name (names are translated): `next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')`.
- One Blender at a time on the graphics card: `Pipeline/render/gpu_turn.py`.

## Unreal

- `Unreal/Brain.uproject` switches the plugins on (Epic's `ModelContextProtocol`, `EditorToolset`, `AnimationAssistantToolset`) and starts the server with the editor, on `http://localhost:8000/mcp`. When it does not answer: console of
  the editor, `ModelContextProtocol.StartServer 8000`.
- In a project of your own: Edit > Plugins, "Unreal MCP" and "All Toolsets".
- Tools go through `list_toolsets`, `describe_toolset`, `call_tool`, the name of the tool without that of its toolset. Look at what the installed version has before automating.
- Nothing is changed while somebody plays in the editor. Several sessions on one PC take the lock first (`Pipeline/collab/collab.py`); the scripts of `Pipeline/engine/` do it by themselves.

## Other models for a second look

`Pipeline/generation/model_panel.py` asks other models about pictures and decisions, through Claude Code (`claude -p`) or the local 9Router; keys in `.env`. When it is needed: `AGENTS.override.md`, sections 1 and 4.
