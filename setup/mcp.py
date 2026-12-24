"""Starts one of our MCP servers with the full paths of this clone:   python setup/mcp.py uzpainter | uztoolbox | blender

Agents call it (.mcp.json, .codex/config.toml, .gemini/settings.json), nobody else has to. UzPainter takes only absolute folders, and a file in git cannot know where the clone lies."""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SERVERS = {
    'uzpainter': ['Tools/uzpainter/zig-out/bin/UzPainter.exe', '--mcp', '--roots', ';'.join(f'{kind}={ROOT.as_posix()}' for kind in ('project', 'mesh', 'bake_mesh', 'resource', 'export'))],
    'uztoolbox': ['Toolbox/out/Release/UzAsset3D.exe', 'mcp', '--root', str(ROOT), '--store', str(ROOT / '.uztoolbox')],
    'blender': ['Tools/mcp-for-blender/.venv/Scripts/mcp-for-blender.exe'],
}

if __name__ == '__main__':
    if len(sys.argv) != 2 or sys.argv[1] not in SERVERS:
        sys.exit(__doc__)
    program, *args = SERVERS[sys.argv[1]]
    if not (ROOT / program).is_file():
        sys.exit(f'{program} is not there yet: run setup/install.ps1 (INSTALL.md)')
    sys.exit(subprocess.run([str(ROOT / program), *args], cwd=ROOT, env={'BLENDER_HOST': '127.0.0.1', 'DISABLE_TELEMETRY': 'true', **os.environ}).returncode)
