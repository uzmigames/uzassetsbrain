# The knowledge as one file

All lessons, guides, skills, archetypes and checks of this repository in one SQLite file, `brain.db`. An agent asks it in plain words and reads the page that fits, in place of the whole index.

## Install it in Claude Code

You need Python 3.11 or newer as `python`.

```
/plugin marketplace add uzmigames/uzassetsbrain
/plugin install uz-knowledge@uzassetsbrain
```

Then just work, or ask: *"the wing looks torn when it is folded, what is known about that?"*

- **It renews itself:** once a day it looks for a newer `brain.db`. Without a network the last one goes on.
- **Nothing is sent:** the search runs on your computer.
- **Better search, optional:** ask the agent to install the vectors (135 MB, once, and `pip install onnxruntime tokenizers numpy`). Words alone work without it.

In a clone of the repository, `python Pipeline/knowledge/knowledge.py search "QUESTION"` does the same. Any other agent that speaks MCP starts `python Pipeline/knowledge/server.py` in the clone.

## Files

| File | Does |
|---|---|
| `knowledge.py` | makes the file from the Markdown, searches, measures |
| `server.py` | the same search as an MCP server: `search`, `read`, `contents`, `install_vectors` |
| `.claude-plugin/`, `.mcp.json`, `skills/` | the plugin; the marketplace file is `.claude-plugin/marketplace.json` at the root |
| `tests/questions.json` | 24 problems with the lesson that answers each: told in English, in Portuguese, and as the query an agent made of it (`asked`) |

## How good it is

`python Pipeline/knowledge/knowledge.py measure`, run it after every change of the search. The right lesson among the first five, of 24:

| Question | words | words and vectors |
|---|---|---|
| query written by an agent | 22 | 23 |
| plain English | 20 | 21 |
| plain Portuguese | 7 | 12 |

So the agent always asks in English. The set is small and its problems were written by one author.

## Publish a new one

The Markdown is the source; nobody edits `brain.db`. With the model installed (`knowledge.py model`), so that every passage has its vector (`without vector: 0`):

```
python Pipeline/knowledge/knowledge.py build
gh release upload knowledge Tools/knowledge/brain.db Tools/knowledge/brain.json --clobber
```

The first time: `gh release create knowledge --title "Knowledge" --notes "The file of the plugin uz-knowledge" --latest=false` with the same two files. The plugin itself needs a new commit only when its code changes.
