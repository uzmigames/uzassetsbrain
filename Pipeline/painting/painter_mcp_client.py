"""The door between our paint scripts and UzPainter: `execute` sends Python to the open project, `route_guard` first checks that it may.

The file keeps this name because UzPainter's own adapter looks for it: `python -m adapters.assets3d paint SCRIPT ...` (Tools/uzpainter) runs a paint
script such as Pipeline/creature/uz_paint.py, catches every process that would start `painter_mcp_client.py execute_python ARGS.json`, and answers it
with UzPainter. Before that it asks LAYER_EDIT and production_token_ok below whether the call may change the open project. Started by itself, outside
the adapter, this file does nothing but say so.

Route guard: a character with a production state (Creatures/<Family>/<Name>/Project/production.json) is painted only inside its open paint attempt.
The project must be the copy in the attempt folder, the texture set must belong to that piece, and the call carries the token of the attempt
(UZ_ROUTE_TOKEN), which only the runner gives out. A folder of the creature that the owner ordered as a preview (run.owner_preview_paint) needs none.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'AGENTS.md').exists())
sys.path.insert(0, str(ROOT / 'Pipeline/production'))
from run import locate, owner_preview, owner_preview_paint  # noqa: E402  (only the standard library at import)

LAYER_EDIT = re.compile(r'\binsert_\w+|set_source|delete_node|add_mask|set_blending_mode|set_opacity|set_name|set_visible|'
                        r'set_mask|set_projection|import_project_resource|\bsave\w*\s*\(|\bexport\w*|\bbak\w*|\.open\s*\(|\.create\s*\(|'
                        r'reload_mesh|layerstack|\bgetattr\b|\bexec\s*\(|\beval\s*\(|__import__')

PROJECT_PROBE_CODE = r'''
import substance_painter.project as project
result = {"project": project.file_path() if project.is_open() else None}
'''

GUARD_CODE = r'''
import substance_painter.project as project, substance_painter.textureset as ts, substance_painter.layerstack as ls
name = __TS__
stack = ts.TextureSet.from_name(name).get_stack() if name else ts.get_active_stack()
result = {"project": project.file_path(), "texture_set": stack.material().name(),
          "groups": [n.get_name() for n in ls.get_root_layer_nodes(stack) if n.get_type() == ls.NodeType.GroupLayer]}
'''

RUNNER_LANE = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
import run
p = run.Production(sys.argv[2])
out = {"pieces": [{"id": x["id"], "texture_sets": x["texture_sets"]} for x in p.pieces], "lanes": {}}
for piece, stage, st in p.available():
    if stage == "paint" and st["status"] == "open":
        out["lanes"][piece] = {"token": st.get("token"), "attempt": str(p.attempt_dir(piece, "paint", st["attempt"]).resolve())}
print("LANE " + json.dumps(out))
"""


def production_token_ok(path):
    """True when UZ_ROUTE_TOKEN is the token of the open paint attempt of the character that owns `path`, when `path` lies in a preview folder the
    owner ordered (run.owner_preview), or when it belongs to no character with a production state."""
    if owner_preview(path):
        return True
    state, state_path = locate(path)
    if state != 'production':
        return state == 'legacy'
    import run as production
    try:
        lanes = production.Production(state_path.parent.parent).available()
    except (production.Invalid, production.Blocked, OSError):
        return False
    token = os.environ.get('UZ_ROUTE_TOKEN')
    return bool(token) and any(st['status'] == 'open' and st.get('token') == token for _, _, st in lanes)


def execute(code, token=None):
    """Send Python to UzPainter; returns the `result` it assigned. token: the open attempt's, from route_guard."""
    with tempfile.TemporaryDirectory() as tmp:
        args = Path(tmp) / 'args.json'
        args.write_text(json.dumps({'code': code}), encoding='utf-8')
        env = dict(os.environ, UZ_ROUTE_TOKEN=token or '')
        run = subprocess.run([sys.executable, str(Path(__file__).resolve()), 'execute_python', str(args)], capture_output=True, text=True, env=env)
        text = run.stdout
        if run.returncode or '{' not in text:
            raise RuntimeError(f'UzPainter call failed:\n{text[-3000:]}\n{run.stderr[-3000:]}')
        reply = json.loads(text[text.index('{'):])
        if not reply.get('success'):
            raise RuntimeError(json.dumps(reply, indent=1)[-4000:])
        return reply['data']


def runner_paint_lanes(character):
    """The open paint lanes of a production character, read by the runner in a process of its own."""
    run = subprocess.run([sys.executable, '-c', RUNNER_LANE, str(ROOT / 'Pipeline/production'), str(character)],
                         capture_output=True, text=True, cwd=ROOT)
    line = next((x for x in run.stdout.splitlines() if x.startswith('LANE ')), None)
    if not line:
        raise SystemExit('ROUTE BLOCKED: the production runner could not be read: ' + (run.stdout + run.stderr)[-400:])
    return json.loads(line[5:])


def route_guard(texture_set):
    """Work only where the production runner (Pipeline/production/run.py) has this piece's paint stage open: the project must be the copy inside the
    open attempt folder and the texture set must belong to that piece. Returns the attempt's token (None for a project of no character)."""
    # a probe of the project path first, which changes nothing: listing the layers of a production project already needs the token
    probe = execute(PROJECT_PROBE_CODE)
    if not probe.get('project'):
        raise SystemExit('ROUTE BLOCKED: save the project inside the piece folder first')
    state, state_path = locate(probe['project'])
    if state == 'legacy' or owner_preview_paint(probe['project']):
        execute(GUARD_CODE.replace('__TS__', repr(texture_set)))
        return None
    if state != 'production':
        raise SystemExit(f"ROUTE BLOCKED: {probe['project']} belongs to a character without production state; start it with Pipeline/production/run.py init")
    lanes = runner_paint_lanes(state_path.parent.parent)
    tokens = [x['token'] for x in lanes['lanes'].values()]
    info = execute(GUARD_CODE.replace('__TS__', repr(texture_set)), tokens[0] if tokens else None)
    piece = next((x['id'] for x in lanes['pieces'] if info['texture_set'] in x['texture_sets']), None)
    if piece is None:
        raise SystemExit(f"ROUTE BLOCKED: texture set {info['texture_set']!r} belongs to no piece of {state_path}")
    lane = lanes['lanes'].get(piece)
    if lane is None:
        raise SystemExit(f'ROUTE BLOCKED: {piece} has no open paint attempt (run.py status)')
    if not Path(info['project']).resolve().is_relative_to(Path(lane['attempt'])):
        raise SystemExit(f"ROUTE BLOCKED: open the project copy inside the paint attempt folder {lane['attempt']}, not {info['project']}")
    return lane['token']


if __name__ == '__main__':
    raise SystemExit('Only UzPainter\'s adapter answers this call: python Pipeline/creature/uz_paint.py WORKDIR STEP ...')
