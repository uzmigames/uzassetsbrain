"""The knowledge as an MCP server on standard input and output, for any agent. Standard library only; the vectors join in when their model is installed.

  python Pipeline/knowledge/server.py

In a clone it answers from Tools/knowledge/brain.db and makes it from the Markdown when it is missing. As a plugin (UZ_KNOWLEDGE_HOME is set) it fetches brain.db from the release `knowledge` of the
public repository, looks once a day for a newer one, and goes on with the one it has when there is no network. Nothing is sent: the search runs on this computer."""
import json
import os
import re
import sys
import threading
import time
import urllib.request

import knowledge as K

FROM = os.environ.get('UZ_KNOWLEDGE_FROM') or 'https://github.com/uzmigames/uzassetsbrain/releases/download/knowledge/'
PLUGIN = bool(os.environ.get('UZ_KNOWLEDGE_HOME'))
DAY = 24 * 3600
ABOUT = """Lessons paid for in the production of game assets by AI agents: references, 3D generation, retopology, UV, bake, painting, hair, cloth, rig, animation, engine, levels, work with several agents.
Search before you start a stage and whenever something looks wrong, before you guess at a cause. Paths in the pages start at the root of https://github.com/uzmigames/uzassetsbrain: its scripts are there, not here."""

TOOLS = [
    {'name': 'search', 'annotations': {'readOnlyHint': True},
     'description': 'Finds lessons (a mistake, its cause, its cure, how to check it) and chapters of guides and skills. Returns ids, titles and what was seen; then `read` the one or two that fit.',
     'inputSchema': {'type': 'object', 'required': ['query'], 'properties': {
         'query': {'type': 'string', 'description': 'ALWAYS IN ENGLISH, translated when the user speaks another language: the symptom in the technical words of the trade and the probable cause, 10 to 25 words'},
         'lessons': {'type': 'integer', 'minimum': 1, 'maximum': 20, 'default': 5}}}},
    {'name': 'read', 'annotations': {'readOnlyHint': True}, 'description': 'The whole text of pages, by the ids that `search` or `contents` gave.',
     'inputSchema': {'type': 'object', 'required': ['ids'], 'properties': {'ids': {'type': 'array', 'items': {'type': 'string'}, 'minItems': 1, 'maxItems': 5}}}},
    {'name': 'contents', 'annotations': {'readOnlyHint': True}, 'description': 'Everything beside the lessons: the guides, the skills, one playbook for each kind of creature, and `checks-<stage>`, the list to run before a stage.',
     'inputSchema': {'type': 'object', 'properties': {}}},
    {'name': 'install_vectors', 'description': 'Fetches the model that lets `search` find by sense too (135 MB from huggingface.co, once). Only after the user has said yes.',
     'inputSchema': {'type': 'object', 'properties': {}}},
]


def update():
    """Takes the published file when it is another one than ours; True when there is a new one."""
    with urllib.request.urlopen(FROM + 'brain.json', timeout=15) as source:
        text = source.read().decode('utf-8')
    news, mine = json.loads(text), K.DB.with_suffix('.json')
    if news['format'] != K.FORMAT:
        raise ValueError(f"the published file has the format {news['format']}: update the plugin")
    if K.DB.is_file() and mine.is_file() and json.loads(mine.read_text(encoding='utf-8'))['sha256'] == news['sha256']:
        mine.touch()
        return False
    K.fetch(FROM + 'brain.db', K.DB, news['sha256'])
    mine.write_text(text, encoding='utf-8')
    return True


class Store:
    """What is asked. It loads beside the conversation, so the agent never waits for it at its start."""

    def __init__(self):
        self.know, self.trouble, self.ready = None, None, threading.Event()
        self.thread = threading.Thread(target=self.load, daemon=True)
        self.thread.start()

    def load(self):
        try:
            if not PLUGIN:
                K.follow(K.DB, embed=K.vectors)
            if K.DB.is_file():
                self.open()
            if PLUGIN:
                looked = K.DB.with_suffix('.json')
                if not (K.DB.is_file() and looked.is_file() and time.time() - looked.stat().st_mtime < DAY) and update():
                    self.open()
        except Exception as e:                               # no network, a broken file: what was loaded before goes on
            self.trouble = f'{type(e).__name__}: {e}'
            print(self.trouble, file=sys.stderr, flush=True)
        self.ready.set()

    def open(self):
        self.know = K.Knowledge(K.DB, K.vectors())
        self.ready.set()

    def get(self):
        self.ready.wait(90)
        if not self.know and self.trouble:                   # the network may be back
            self.load()
        if not self.know:
            raise RuntimeError(f"the knowledge is not loaded ({self.trouble or 'still loading'})")
        return self.know


def call(store, name, args):
    if name == 'install_vectors':
        K.fetch_model()
        if not K.vectors():
            return f'The model lies in {K.MODEL}. Still missing, for the user to allow: "{sys.executable}" -m pip install onnxruntime tokenizers numpy'
        store.open()
        return 'Search by sense is on.'
    know = store.get()
    if name == 'search':
        n = min(max(int(args.get('lessons', 5)), 1), 20)
        found = know.search(args['query'], n) + know.search(args['query'], 3, lessons=False)
        return '\n'.join(know.line(i) for i in found) or 'Nothing. Ask in English, with other words for the same thing.'
    if name == 'read':
        wanted = [args['ids']] if isinstance(args['ids'], str) else args['ids']
        wanted = [re.sub(r'^(lesson|guide|skill|archetype|checks)[: ]\s*', '', i.strip()) for i in wanted]      # copied with the kind before it
        return '\n\n---\n\n'.join(f'[{i}]\n{know.read(i) or "no such page"}' for i in wanted[:5])
    if name == 'contents':
        return f"{know.about['made']}, {know.about['pages']}\n" + '\n'.join(f'{kind} {i}: {title}' for kind, i, title in know.contents())
    raise ValueError(f'no tool {name}')


def answer(store, message):
    """The result of one request; None for what gets no answer."""
    method, params = message.get('method'), message.get('params') or {}
    if method == 'initialize':
        return {'protocolVersion': params.get('protocolVersion', '2025-06-18'), 'capabilities': {'tools': {}}, 'serverInfo': {'name': 'uz-knowledge', 'version': '1.0.0'}, 'instructions': ABOUT}
    if method == 'ping':
        return {}
    if method == 'tools/list':
        return {'tools': TOOLS}
    if method == 'tools/call':
        try:
            return {'content': [{'type': 'text', 'text': call(store, params['name'], params.get('arguments') or {})}]}
        except Exception as e:
            return {'content': [{'type': 'text', 'text': f'{type(e).__name__}: {e}'}], 'isError': True}
    raise LookupError(method)


def main():
    store = Store()
    for line in sys.stdin.buffer:
        if not line.strip():
            continue
        message = json.loads(line)
        if 'id' not in message:                              # a notice
            continue
        reply = {'jsonrpc': '2.0', 'id': message['id']}
        try:
            reply['result'] = answer(store, message)
        except LookupError as e:
            reply['error'] = {'code': -32601, 'message': f'no method {e}'}
        sys.stdout.buffer.write(json.dumps(reply, ensure_ascii=False).encode('utf-8') + b'\n')
        sys.stdout.buffer.flush()


if __name__ == '__main__':
    main()
