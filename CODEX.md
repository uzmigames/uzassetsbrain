# Codex

Codex loads one file per folder, and `AGENTS.override.md` comes before `AGENTS.md`: open **`AGENTS.md` too** before any work.

- **Skills:** the installer copies `.claude/skills/` to `.agents/skills/`, where Codex finds them. After a change of a skill run `python setup/sync_skills.py`. The specialists in `.claude/agents/` are role descriptions: read the one
  of the stage you are in.
- **MCP servers** come from `.codex/config.toml`, read once the folder is trusted (`codex mcp list` shows them).
- **Pictures:** the built-in image tool is one of the two routes for concepts and views (`AGENTS.override.md` section 2).
- **Hooks** of Claude Code do not run here. Do by hand what they do: never write into `Creatures/*/*/Project/` except through `Pipeline/production/run.py`, and run `python Pipeline/production/occurrences.py current CREATURE`
  before showing or building on a piece.
- **Sandbox:** the generators, Blender and UzPainter need the graphics card, and the installer the network: run them with approval outside the sandbox.
