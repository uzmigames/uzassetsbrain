"""Install the pinned workspace copy of MCP for Blender without replacing preferences."""
import bpy
import shutil
from pathlib import Path

root = Path(__file__).resolve().parents[2]
source = root / 'Tools/mcp-for-blender/addon.py'
folder = Path(bpy.utils.user_resource('SCRIPTS', path='addons', create=True))
target = folder / 'blender_mcp.py'
if target.exists():
    shutil.copy2(target, target.with_suffix('.py.before-brain.bak'))
shutil.copy2(source, target)
bpy.utils.refresh_script_paths()
bpy.ops.preferences.addon_enable(module='blender_mcp')
bpy.context.preferences.addons['blender_mcp'].preferences.telemetry_consent = False
bpy.ops.wm.save_userpref()
print('MCP_INSTALLED', str(target))
