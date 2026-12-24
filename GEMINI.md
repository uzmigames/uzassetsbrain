# Gemini CLI

`AGENTS.md` is loaded together with this file (`.gemini/settings.json`). Read it, then `AGENTS.override.md`, before any work.

- **Skills:** open `.claude/skills/<name>/SKILL.md` when `AGENTS.md` names one for the work, and follow it. The specialists in `.claude/agents/` are role descriptions: read the one of the stage you are in.
- **MCP servers** come from `.gemini/settings.json` (`/mcp` shows them). The folder has to be trusted once.
- **Hooks** of Claude Code do not run here. Do by hand what they do: never write into `Creatures/*/*/Project/` except through `Pipeline/production/run.py`, and run `python Pipeline/production/occurrences.py current CREATURE`
  before showing or building on a piece.
- **Shell:** PowerShell on Windows. The `.sh` scripts need Git Bash: `& "C:\Program Files\Git\bin\bash.exe" script.sh`.
