# The bridges and their clients

What has to be installed and how: [INSTALL.md](../../INSTALL.md). Which server is for what, and when the command line is better: [Docs/MCP.md](../../Docs/MCP.md). This folder has the clients:

| Script | For |
|---|---|
| `install_blender_mcp.py` | puts the add-on of `Tools/mcp-for-blender/` into Blender without touching the preferences; the installer calls it |
| `blender_mcp_client.py` | one call to an open Blender from the command line |
| `codex_run.py` | opens a Codex session with a written order, and pictures with its image tool |

## Blender without a window

`blender -b --factory-startup --python script.py -- args` is the normal way; the bridge is only for looking at something together.

- Always absolute paths for what is written: a relative one lands in the root of the disk. Card: [operation-background-paths-and-saving](../../Docs/Lessons/operation-background-paths-and-saving.md).
- `save_version = 0` and `file_preview_type = 'NONE'`, or copies pile up beside the file.
- Blender's Python brings numpy only, no scipy: heavy maths runs in the system Python on `.npz` files.
- Scratch goes to `_tmp/` or to the creature's `Temp/`, never beside the delivered files.

## Other models through 9Router

An address that speaks like OpenAI's, `http://localhost:20128/v1`; address and key in `.env` (`NINEROUTER_BASE_URL`, `NINEROUTER_API_KEY`). `/v1/models` lists what the account has. Ask with `"stream": true`: some models need more than 30 s to
the first byte, and without streaming the router gives up.
