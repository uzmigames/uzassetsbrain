# Install

Written for the agent that installs (Claude Code, Codex, Gemini CLI or another). The owner has cloned this repository and said "install". Do it from top to bottom; the steps marked **owner** are the only ones you ask for. For a
person who prefers to read a guide in Portuguese: [Docs/Manual/Guia-de-Instalacao.md](Docs/Manual/Guia-de-Instalacao.md).

**What it needs:** Windows 10 or 11, 64 bit; a graphics card with DirectX 12 and Shader Model 6.6; about 10 GB of disk, 18 GB more for the props generator and 33 GB more for the creature generator. The generators need an NVIDIA
card: they were run on 24 GB, a smaller card was not tried. Everything is installed inside this folder, except programs (winget), the Python packages of `setup/requirements.txt` and the Blender add-on.

## 1. Look first

```powershell
python setup/check.py
```

It changes nothing and names what is there, what is missing and what only the owner can bring. No `python` yet: go on, step 3 installs it.

## 2. Tell the owner, once

In a few lines: what will be installed, the disk it takes, that Windows will ask for permission (**owner**: say yes in the window), that the C++ compiler is the longest download, and that the packages of `setup/requirements.txt` get fixed versions in the Python of the system: other
projects of theirs on the same Python will see these versions too. Ask **one** question, with your recommendation from
the card that `check.py` found:

> Which generators do you want: none, props (18 GB), or props and creatures (51 GB)?

## 3. Run the installer

In the background, because it takes long; read its output when it ends. Inside a sandbox it needs approval: it uses the network and starts programs.

```powershell
powershell -ExecutionPolicy Bypass -File setup/install.ps1                 # everything but the generators
powershell -ExecutionPolicy Bypass -File setup/install.ps1 -Props3D        # with TRELLIS.2
powershell -ExecutionPolicy Bypass -File setup/install.ps1 -Creatures3D    # with TRELLIS.2 and Direct3D-V3
```

| Step | What it does | Where |
|---|---|---|
| Programs | Git, Python 3.13, CMake, uv, Node, Blender 5.2 (a newer 5.x that is there is used), only the missing ones | winget |
| C++ compiler | Visual Studio 2022 Build Tools | winget |
| [UzToolbox](https://github.com/uzmigames/uztoolbox) and its viewer UzCatalog | clone and build | `Toolbox/` |
| [UzPainter](https://github.com/uzmigames/uzpainter) | clone and build, with its own copy of Zig 0.15.2 | `Tools/uzpainter/`, `Tools/zig-*` |
| Python | packages of the system Python, a separate Python for the mesh tools, a library folder for the UV tools | `Tools/mesh-venv/`, `Tools/uv-relax-lib/` |
| [MCP for Blender](https://github.com/ahujasid/mcp-for-blender) | server and add-on, a tried version, telemetry off | `Tools/mcp-for-blender/`, the Blender of this user |
| `.env`, skills for Codex | an empty `.env` from `.env.example`, a copy of the skills | `.env`, `.agents/skills/` |
| Generators | ComfyUI at a fixed version and the weights | `Tools/local3d/` |

It may be run again at any time: what is there is left alone, broken downloads go on. A step that fails does not stop the others and is named at the end. Find its cause in the output, cure it, run it again; table below.

## 4. Check

```powershell
python setup/check.py          # must end with "ready to work"
python setup/mcp_probe.py      # uzpainter and uztoolbox must say "ok"
```

`blender` answers with its list of tools even without Blender; the tools work while Blender is open. `unreal` answers only while the Unreal editor is open.

## 5. What only the owner can do

Tell the owner which of these the planned work needs; none of them blocks the rest.

| For | **Owner** does |
|---|---|
| Pictures by GPT (concepts, views; needed for creatures and props) | Either uses Codex with a ChatGPT account, nothing else to do. Or [9Router](https://github.com/decolua/9router): `npm install -g 9router`, `9router`, open `http://localhost:20128`, connect the account, copy the key into `.env` as `NINEROUTER_API_KEY`. Or brings pictures of their own |
| Unreal Engine 5.9 (the engine stage) | installs it with the Epic Games Launcher. Then `check.py` again; `install.ps1` finds it in another folder too |
| Paid 3D generation, only as the last way out | a Meshy key in `.env` as `MESHY_API_KEY` |
| Sounds | an ElevenLabs key in `.env` as `ELEVENLABS_API_KEY` |

Keys are typed into `.env` by the owner, never into the chat; do not read or print that file.

## 6. Open the agent again

MCP servers and skills are read when a session starts: the owner closes the agent and opens it again **in this folder**.

- **Claude Code:** trusts the folder and accepts the servers of `.mcp.json`; `/mcp` shows them.
- **Codex:** trusts the folder; `codex mcp list` shows the servers of `.codex/config.toml`.
- **Gemini CLI:** trusts the folder; `/mcp` shows the servers of `.gemini/settings.json`.

Then say that it is ready, what is not installed, and offer a first order that costs nothing, for instance: measure a `.glb` of theirs with UzToolbox and explain what is good and bad in its mesh and UV.

## When something fails

| What it says | Cause | Cure |
|---|---|---|
| `winget` is missing | an old Windows | "App Installer" from the Microsoft Store |
| `python` opens the Store, or is another version | the Store's shortcut, or an older Python first in PATH | Settings > Apps > App execution aliases: `python` off; put Python 3.13 first |
| the compiler is still not there | the installation was refused, or wants a restart | **owner:** say yes, or restart; run the installer again |
| CMake does not find `Visual Studio 17 2022` | another edition of Visual Studio | the step "C++ compiler" installs the Build Tools 2022 beside it |
| UzPainter: `selftest` fails at the graphics card | old driver, or a card without Shader Model 6.6 | new driver; `UzPainter.exe selftest --no-gpu` shows whether the rest is right |
| Blender or Unreal lies elsewhere | it was installed by hand | set `UZ_BLENDER` / `UZ_UNREAL_EDITOR` to the `.exe`, open a new terminal |
| `CUDA False` after "ComfyUI and its Python" | no NVIDIA card, or an old driver | driver for CUDA 13; without such a card there are no local generators |
| a load of the weights breaks off | the network | the same command again, it goes on where it stopped |
| the generator waits and does not start | card or memory are taken by another program | close it (Unreal, a game); it waits half an hour |
| the memory runs out in an export of UzPainter | 4K maps need much memory | `UzPainter.exe --memory-gb 12 ...`: the same result, slower |
| `Python packages load` is missing in `check.py` | another project changed numpy after the installation | `python -m pip install -r setup/requirements.txt` |

## Update

```powershell
git pull
powershell -ExecutionPolicy Bypass -File setup/install.ps1 -Update
```

## Remove

Delete the folder. What lies outside it: the programs of step 3, the packages of `setup/requirements.txt`, the add-on "MCP for Blender" in Blender's preferences, the variables `UZ_BLENDER` and `UZ_UNREAL_EDITOR`.
