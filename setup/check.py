"""What is installed and what is missing:   python setup/check.py [--quick]        (only the standard library, so it runs before anything else is there)

Three groups: `needed` (without it the pipeline does not work), `for more` (one kind of work needs it), `yours` (keys and accounts only the owner has). Exit 1 while something needed is missing.
--quick leaves out what starts a program. --hook is for the start of a session of Claude Code: silent when the needed things are there, one line when they are not."""
import importlib.util
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BLENDER = Path(os.environ.get('UZ_BLENDER') or 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe')
UNREAL = Path(os.environ.get('UZ_UNREAL_EDITOR') or 'C:/Program Files/Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealEditor.exe')
PAINTER, TOOLBOX = ROOT / 'Tools/uzpainter/zig-out/bin/UzPainter.exe', ROOT / 'Toolbox/out/Release/UzAsset3D.exe'
QUICK = '--quick' in sys.argv or '--hook' in sys.argv
rows = []


def row(group, name, good, note):
    rows.append((group, name, bool(good), note))


def says(argv, want, seconds=120):
    """(does its output hold `want`, its first line or what went wrong)."""
    try:
        r = subprocess.run([str(a) for a in argv], capture_output=True, text=True, encoding='utf8', errors='replace', timeout=seconds, cwd=ROOT, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, type(e).__name__
    text = (r.stdout + r.stderr).strip()
    return re.search(want, text) is not None, (text.splitlines() or [''])[0][:90]


def packages(names):
    return [n for n in names if importlib.util.find_spec(n) is None]


def env_file():
    f = ROOT / '.env'
    pairs = (line.split('=', 1) for line in f.read_text('utf8').splitlines() if '=' in line and not line.startswith('#')) if f.is_file() else ()
    return {k.strip(): v.strip() for k, v in pairs}


def look():
    row('needed', 'Python 3.12 or 3.13, 64 bit', sys.version_info[:2] in ((3, 12), (3, 13)) and sys.maxsize > 2 ** 32, sys.version.split()[0])
    wanted = [re.split(r'[=<>;\[ ]', line)[0] for line in (ROOT / 'setup/requirements.txt').read_text('utf8').splitlines() if line.strip() and not line.startswith('#')]
    gone = packages([{'opencv-python-headless': 'cv2', 'pillow': 'PIL', 'markdown': 'markdown'}.get(n.lower(), n) for n in wanted])
    row('needed', 'Python packages', not gone, 'missing: ' + ', '.join(gone) if gone else f'{len(wanted)} there')
    row('needed', 'Git Bash', Path('C:/Program Files/Git/bin/bash.exe').is_file() or shutil.which('bash'), 'some scripts of the pipeline are .sh')
    row('needed', 'UzToolbox', TOOLBOX.is_file(), TOOLBOX.relative_to(ROOT).as_posix())
    row('needed', 'its library for the clips', (ROOT / 'Toolbox/out/Release/uzasset_rig.dll').is_file(), 'Toolbox/out/Release/uzasset_rig.dll')
    row('needed', 'UzCatalog, the viewer', (ROOT / 'Toolbox/out/catalog/Release/UzCatalog.exe').is_file(), 'Toolbox/out/catalog/Release/UzCatalog.exe')
    row('needed', 'UzPainter', PAINTER.is_file(), PAINTER.relative_to(ROOT).as_posix())
    row('needed', 'its adapter for the pipeline', (ROOT / 'Tools/uzpainter/adapters/assets3d').is_dir(), 'Tools/uzpainter/adapters/assets3d')
    row('needed', 'Blender 5.2', BLENDER.is_file(), str(BLENDER) + ('' if BLENDER.is_file() else '   (elsewhere: set UZ_BLENDER)'))
    mesh = ROOT / 'Tools/mesh-venv/Lib/site-packages'
    row('needed', 'Python of the mesh tools', all(any(mesh.glob(n + '*')) for n in ('pymeshlab', 'skimage', 'xatlas')), 'Tools/mesh-venv')
    row('needed', 'library of the UV tools', (ROOT / 'Tools/uv-relax-lib/igl').is_dir(), 'Tools/uv-relax-lib')
    row('needed', 'bridge to Blender (MCP)', (ROOT / 'Tools/mcp-for-blender/.venv/Scripts/mcp-for-blender.exe').is_file(), 'Tools/mcp-for-blender')
    if not QUICK:
        if not gone:
            good, _ = says([sys.executable, '-c', 'import cv2, numba, scipy.ndimage, PIL.Image, soundfile; print("they load")'], r'\Athey load')      # at the start: an error repeats this very line
            row('needed', 'Python packages load', good, 'together' if good else 'python -m pip check names the pair that does not fit')
        if TOOLBOX.is_file():
            row('needed', 'UzToolbox runs', *says([TOOLBOX, '--version'], 'UzAsset3D'))
        if PAINTER.is_file():
            good, _ = says([PAINTER, 'selftest'], 'selftest: passed')
            row('needed', 'UzPainter: its own test', good, 'passed' if good else 'run it by hand: UzPainter.exe selftest')
            good, _ = says([PAINTER, 'capabilities'], 'uzp-production-1')
            row('needed', 'UzPainter: production profile', good, 'uzp-production-1' if good else 'this build has no uzp-production-1: setup/install.ps1 -Update')
        if BLENDER.is_file():
            row('needed', 'Blender runs', *says([BLENDER, '--version'], r'Blender 5\.[2-9]'))
        good, line = says(['nvidia-smi', '--query-gpu=name,memory.total,driver_version', '--format=csv,noheader'], r'MiB')
        row('for more', 'NVIDIA card (generators)', good, line if good else 'none found: the local generators need one')
    models = ROOT / 'Tools/local3d/models/diffusion_models'
    row('for more', 'props from a picture (TRELLIS.2)', (models / 'trellis_2_bf16.safetensors').is_file(), 'setup/install.ps1 -Props3D, 18 GB')
    row('for more', 'creatures from four views (Direct3D-V3)', (models / 'direct3d_v3_1.1_1536_bf16.safetensors').is_file(), 'setup/install.ps1 -Creatures3D, 33 GB more')
    row('for more', 'Unreal Engine 5.9', UNREAL.is_file(), str(UNREAL) + ('' if UNREAL.is_file() else '   (elsewhere: set UZ_UNREAL_EDITOR)'))
    row('for more', 'Node (rulebook, 9Router)', shutil.which('npx'), 'npx')
    keys = env_file()
    row('yours', 'pictures by GPT', keys.get('NINEROUTER_API_KEY'), 'NINEROUTER_API_KEY in .env, or the image tool of Codex')
    row('yours', 'paid generation (Meshy)', keys.get('MESHY_API_KEY'), 'MESHY_API_KEY in .env; only for what the local generators cannot do')
    row('yours', 'sounds (ElevenLabs)', keys.get('ELEVENLABS_API_KEY'), 'ELEVENLABS_API_KEY in .env')


if __name__ == '__main__':
    look()
    missing = [name for group, name, good, _ in rows if group == 'needed' and not good]
    if '--hook' in sys.argv:
        if missing:
            print(f'UzAssetsBrain is not installed yet ({len(missing)} needed things are missing: {", ".join(missing[:4])} ...). When the owner asks to install, follow INSTALL.md.')
        sys.exit(0)
    for group in ('needed', 'for more', 'yours'):
        print(f'\n{group}')
        for g, name, good, note in rows:
            if g == group:
                print(f'  {"ok" if good else "--"}  {name:<42} {note}')
    print('\n' + (f'{len(missing)} needed things are missing: setup/install.ps1 (INSTALL.md)' if missing else 'ready to work'))
    sys.exit(1 if missing else 0)
