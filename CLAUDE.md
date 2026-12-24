# Claude Code

@AGENTS.md
@AGENTS.override.md

- **Skills** in `.claude/skills/` and **specialists** in `.claude/agents/` load by themselves. Independent work of the one open package goes to several agents at the same time.
- **MCP servers** come from `.mcp.json`; they appear after the installation and a new session (`/mcp` shows them). What each is for: `Docs/MCP.md`.
- **Hooks** in `.claude/settings.json`: `guard_hook.py` keeps registered files of a creature from being overwritten, `occurrences.py` shows the open problems of a creature. In a new clone both say nothing.
- **Long jobs** (generation, bake, builds) run in the background; go on with the next lane until the notice comes.
