"""Does an MCP server of .mcp.json answer?   python setup/mcp_probe.py [NAME ...]        (none named: all of them)

Starts each server the way an agent does, from the root of the repository, asks who it is and which tools it has, and ends it. One line per server; exit 1 when one that is needed does not answer.
`unreal` answers only while the Unreal editor is open, `blender` answers without Blender but its tools need a Blender that is open: neither makes the check fail."""
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NEEDED = {'uzpainter', 'uztoolbox'}
HELLO = {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {'protocolVersion': '2025-06-18', 'capabilities': {}, 'clientInfo': {'name': 'brain-setup', 'version': '1'}}}
LIST = {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/list'}


def fill(text):
    """${NAME} and ${NAME:-default}, as Claude Code fills them."""
    return re.sub(r'\$\{(\w+)(?::-([^}]*))?\}', lambda m: os.environ.get(m[1]) or m[2] or '', text)


def over_http(url):
    body = json.dumps(HELLO).encode()
    request = urllib.request.Request(url, body, {'Content-Type': 'application/json', 'Accept': 'application/json, text/event-stream'})
    with urllib.request.urlopen(request, timeout=5) as r:
        return f'answers (HTTP {r.status})'


def over_stdio(server, seconds):
    command = fill(server['command'])
    program = str(ROOT / command) if (ROOT / command).is_file() else shutil.which(command)
    if not program:
        raise FileNotFoundError(f'{command} is not there')
    env = {**os.environ, **{k: fill(v) for k, v in server.get('env', {}).items()}}
    p = subprocess.Popen([program, *map(fill, server.get('args', []))], cwd=ROOT, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding='utf8', errors='replace',
                         creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    timer = threading.Timer(seconds, p.kill)
    timer.start()

    def ask(message):
        p.stdin.write(json.dumps(message) + '\n')
        p.stdin.flush()
        while line := p.stdout.readline():
            if line.startswith('{') and (reply := json.loads(line)).get('id') == message['id']:
                return reply
        raise TimeoutError(f'no answer in {seconds} s')

    try:
        name = ask(HELLO)['result']['serverInfo']
        p.stdin.write('{"jsonrpc":"2.0","method":"notifications/initialized"}\n')
        return f"{name.get('name')} {name.get('version', '')}, {len(ask(LIST)['result']['tools'])} tools"
    finally:
        timer.cancel()
        p.kill()


def main():
    servers = json.loads((ROOT / '.mcp.json').read_text('utf8'))['mcpServers']
    bad = 0
    for name in sys.argv[1:] or servers:
        server = servers[name]
        try:
            print(f'ok       {name}: {over_http(fill(server["url"])) if "url" in server else over_stdio(server, 60)}', flush=True)
        except Exception as e:                                                          # whatever it is, the next server is asked too
            bad += name in NEEDED
            print(f'{"MISSING" if name in NEEDED else "no answer"}  {name}: {type(e).__name__}: {e}', flush=True)
    return bad


if __name__ == '__main__':
    sys.exit(1 if main() else 0)
