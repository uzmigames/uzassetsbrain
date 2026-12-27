"""Lessons, guides, skills, archetypes and the checks of each stage as one file that is asked in plain words.

  python Pipeline/knowledge/knowledge.py build                      writes Tools/knowledge/brain.db, and brain.json with its date and sum; only changed text gets new vectors
  python Pipeline/knowledge/knowledge.py search "QUESTION" [-n 5]   the lessons and the chapters that fit best, one line each, with what was seen
  python Pipeline/knowledge/knowledge.py read ID [ID ...]           whole pages
  python Pipeline/knowledge/knowledge.py contents                   what is in it beside the lessons
  python Pipeline/knowledge/knowledge.py model                      fetches the vector model once (135 MB; it needs `pip install onnxruntime tokenizers numpy`)
  python Pipeline/knowledge/knowledge.py measure                    how often the right lesson is found for the questions in tests/questions.json

The Markdown files stay the source; brain.db is made from them and never edited. It holds the text, a word index (SQLite FTS5) and one vector for each passage.
Search joins both by rank. Without the model (Xenova/multilingual-e5-small, MIT) or without onnxruntime, words alone answer.

An agent asks in English, whatever the owner speaks: the symptom in the words of the trade and the probable cause, in one line. `asked` in tests/questions.json are such queries, written from the
Portuguese by an agent that had not seen the lessons. server.py gives the same search to any agent over MCP; README.md says how it is installed and published."""
import argparse
import hashlib
import json
import os
import re
import sqlite3
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HOME = Path(os.environ.get('UZ_KNOWLEDGE_HOME') or ROOT / 'Tools/knowledge')          # the plugin keeps it in its own data folder
DB = HOME / 'brain.db'
MODEL = HOME / 'model'
QUESTIONS = Path(__file__).parent / 'tests/questions.json'
FORMAT = 'uz.knowledge/1'
MODEL_NAME = 'Xenova/multilingual-e5-small int8'
MODEL_FROM = 'https://huggingface.co/Xenova/multilingual-e5-small/resolve/main/'
MODEL_FILES = {'tokenizer.json': ('tokenizer.json', '0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39'),
               'model.onnx': ('onnx/model_quantized.onnx', 'f80102d3f2a1229f387d3c81909990d8945513e347b0eab049f7de3c6f98c193')}
PASSAGE = 900                                                # letters of one passage: a card is one to five of them
CHAPTER = 6000                                               # letters: a longer chapter is divided again at its ### headings
NOT_PAGES = {'README', 'MCP'}                                # they speak of a clone of the repository
HEAD = re.compile(r'\A\s*<!-- LESSON_JSON_BEGIN\s*(\{.*?\})\s*LESSON_JSON_END -->', re.S)      # at the very top: the README shows one as an example

TABLES = """
create table about(key text primary key, value text);
create table page(id text primary key, kind text, title text, stages text, cause text, fix text, date text, body text);
create virtual table words using fts5(id unindexed, title, body, tokenize='porter unicode61 remove_diacritics 2');
create table passage(page text, hash text, vector blob);
"""


def cards(root=ROOT):
    """Every active lesson: its head and its text."""
    found = []
    for path in sorted((root / 'Docs/Lessons').glob('*.md')):
        text = path.read_text(encoding='utf-8')
        head = HEAD.match(text)
        if not head:
            continue
        card = json.loads(head.group(1))
        if card.get('status') == 'active':
            found.append({**card, 'kind': 'lesson', 'body': text[head.end():].strip()})
    return found


def slug(text):
    return '-'.join(re.findall(r'[a-z0-9]+', re.sub(r'\(.*?\)', '', text.lower()))[:7])


def cut(body, mark):
    """(heading, text) for every heading of this rank, outside code; what stands before the first has no heading."""
    pieces, code = [('', [])], False
    for line in body.split('\n'):
        code ^= line.lstrip().startswith('```')
        if not code and line.startswith(mark + ' '):
            pieces.append((line[len(mark):].strip(), []))
        pieces[-1][1].append(line)
    return [(heading, '\n'.join(lines).strip()) for heading, lines in pieces]


def chapters(name, kind, text):
    """A long document as pages, one for each ## heading; the page `name` is what stands before the first."""
    text = re.sub(r'\A---\n.*?\n---\n', '', text, flags=re.S).strip()
    first = re.match(r'# (.+)', text)
    whole = first.group(1).strip() if first else name
    found, taken = [], set()
    for heading, body in cut(text, '##'):
        parts = [(heading, body)]
        if len(body) > CHAPTER:
            parts = [(': '.join(h for h in (heading, under) if h), b) for under, b in cut(body, '###')]
        for title, piece in parts:
            if not piece:
                continue
            page = f'{name}/{slug(title)}' if title else name
            while page in taken:
                page += '-2'
            taken.add(page)
            found.append({'id': page, 'kind': kind, 'title': f'{whole}: {title}' if title else whole, 'body': piece})
    return found


def pages(root=ROOT):
    """Everything that goes into the file. Archetypes and the checks of a stage stay whole."""
    found = cards(root)
    for path in sorted((root / 'Docs').glob('*.md')):
        if path.stem not in NOT_PAGES:
            found += chapters(path.stem.lower(), 'guide', path.read_text(encoding='utf-8'))
    for path in sorted((root / '.claude/skills').glob('*/*.md')):
        name = f'skill-{path.parent.name}' + ('' if path.stem == 'SKILL' else f'-{path.stem.lower()}')
        found += chapters(name, 'skill', path.read_text(encoding='utf-8'))
    for folder, kind in (('Archetypes', 'archetype'), ('Gates', 'checks')):
        for path in sorted((root / 'Docs' / folder).glob('*.md')):
            if path.stem != 'README':
                text = path.read_text(encoding='utf-8').strip()
                found.append({'id': f'{kind}-{path.stem.lower()}', 'kind': kind, 'title': text.split('\n')[0].lstrip('# '), 'body': text})
    return found


def passages(card):
    """The title alone, then the text in pieces that end at a paragraph, each under its title."""
    pieces, piece = [], ''
    parts = re.split(r'\n\s*\n', re.sub(r'\A#+ .*\n', '', card['body']))
    for part in [x for part in parts for x in (part.split('\n') if len(part) > 2 * PASSAGE else [part])]:      # long lists and tables: by lines
        if piece and len(piece) + len(part) > PASSAGE:
            pieces.append(piece)
            piece = ''
        piece = f'{piece}\n{part}'.strip()
    return [card['title']] + [f"{card['title']}\n{p}" for p in pieces + [piece] if p]


class Vectors:
    """Text to vectors on the processor, half of its cores: the computer is shared."""

    def __init__(self, folder=MODEL):
        import numpy
        import onnxruntime
        from tokenizers import Tokenizer
        self.np = numpy
        self.words = Tokenizer.from_file(str(folder / 'tokenizer.json'))
        self.words.enable_truncation(512)
        self.words.enable_padding(pad_id=1, pad_token='<pad>')
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = max(1, (os.cpu_count() or 2) // 2)
        self.net = onnxruntime.InferenceSession(str(folder / 'model.onnx'), options, providers=['CPUExecutionProvider'])
        self.inputs = {i.name for i in self.net.get_inputs()}

    def __call__(self, texts, kind):
        np, out = self.np, []
        order = sorted(range(len(texts)), key=lambda i: len(texts[i]))      # like lengths together: little padding
        for i in range(0, len(order), 16):
            lines = self.words.encode_batch([f'{kind}: {texts[j]}' for j in order[i:i + 16]])
            ids = np.array([x.ids for x in lines], np.int64)
            mask = np.array([x.attention_mask for x in lines], np.int64)
            feed = {'input_ids': ids, 'attention_mask': mask, 'token_type_ids': np.zeros_like(ids)}
            hidden = self.net.run(None, {k: v for k, v in feed.items() if k in self.inputs})[0]
            mean = (hidden * mask[..., None]).sum(1) / mask.sum(1, keepdims=True)
            out.append(mean / np.linalg.norm(mean, axis=1, keepdims=True))
        return np.concatenate(out)[np.argsort(order)]


def vectors():
    """The model, or None when it is not installed."""
    try:
        return Vectors() if (MODEL / 'model.onnx').is_file() else None
    except ImportError:
        return None


def build(db=DB, root=ROOT, embed=None):
    """Writes the file anew beside the old one and swaps it in; vectors of unchanged text are taken over."""
    known = {}
    if db.is_file():
        old = sqlite3.connect(db)
        if old.execute("select value from about where key = 'model'").fetchone() == (MODEL_NAME,):
            known = dict(old.execute('select hash, vector from passage where vector is not null'))
        old.close()
    found = pages(root)
    asked = [c for c in found if c['kind'] != 'checks']      # a table of checks repeats the words of its lessons: it is read by name
    rows = [(c['id'], hashlib.sha256(p.encode()).hexdigest(), p) for c in asked for p in passages(c)]
    new = {h: p for _, h, p in rows if h not in known} if embed else {}
    if new:
        for h, v in zip(new, embed(list(new.values()), 'passage')):
            known[h] = (v * 127).round().astype('int8').tobytes()
    kinds = [c['kind'] for c in found]
    counts = {k: kinds.count(k) for k in dict.fromkeys(kinds)}
    made = time.strftime('%Y-%m-%d %H:%M')
    db.parent.mkdir(parents=True, exist_ok=True)
    fresh = db.with_suffix(f'.{os.getpid()}.new')
    fresh.unlink(missing_ok=True)
    out = sqlite3.connect(fresh)
    out.executescript(TABLES)
    out.executemany('insert into about values (?, ?)', [('format', FORMAT), ('model', MODEL_NAME), ('licence', 'Apache-2.0'), ('made', made), ('pages', json.dumps(counts))])
    out.executemany('insert into page values (?, ?, ?, ?, ?, ?, ?, ?)',
                    [(c['id'], c['kind'], c['title'], ' '.join(c.get('stages', [])), c.get('cause'), c.get('fix'), c.get('date'), c['body']) for c in found])
    out.executemany('insert into words values (?, ?, ?)', [(c['id'], c['title'], c['body']) for c in asked])
    out.executemany('insert into passage values (?, ?, ?)', [(i, h, known.get(h)) for i, h, _ in rows])
    out.commit()
    out.execute('vacuum')
    out.close()
    about = {'format': FORMAT, 'made': made, 'pages': counts, 'size': fresh.stat().st_size, 'sha256': hashlib.sha256(fresh.read_bytes()).hexdigest()}
    fresh.replace(db)
    db.with_suffix('.json').write_text(json.dumps(about, indent=1) + '\n', encoding='utf-8')
    return {**counts, 'passages': len(rows), 'new vectors': len(new), 'without vector': sum(h not in known for _, h, _ in rows)}


def follow(db=DB, root=ROOT, embed=None):
    """In a clone, `embed` gives the model: the file is made when it is missing (words only: the first vectors take minutes, `build` makes them) and again when a source is newer than it."""
    sources = [p for pattern in ('Docs/*.md', 'Docs/Lessons', 'Docs/Lessons/*.md', 'Docs/Archetypes', 'Docs/Archetypes/*.md', 'Docs/Gates', 'Docs/Gates/*.md', '.claude/skills/*', '.claude/skills/*/*.md')
               for p in root.glob(pattern)]
    if not db.is_file():
        build(db, root)
    elif sources and max(p.stat().st_mtime for p in sources) > db.stat().st_mtime:
        old = sqlite3.connect(db)
        filled = old.execute('select count(vector) from passage').fetchone()[0]
        old.close()
        build(db, root, embed() if filled and embed else None)


def fetch(address, path, total):
    """Loads a file beside its place and moves it there only when its sum is right."""
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix(f'.{os.getpid()}.part')
    summed = hashlib.sha256()
    try:
        with urllib.request.urlopen(address, timeout=30) as source, part.open('wb') as out:
            while block := source.read(1 << 20):
                summed.update(block)
                out.write(block)
        if summed.hexdigest() != total:
            raise ValueError(f'{address}: not the file that was announced')
        part.replace(path)
    finally:
        part.unlink(missing_ok=True)


def fetch_model():
    for name, (address, total) in MODEL_FILES.items():
        if not (MODEL / name).is_file():
            fetch(MODEL_FROM + address, MODEL / name, total)


class Knowledge:
    def __init__(self, db=DB, embed=None):
        if not Path(db).is_file():
            raise FileNotFoundError(f'{db} is not there: python Pipeline/knowledge/knowledge.py build')
        self.db = sqlite3.connect(':memory:', check_same_thread=False)
        self.db.deserialize(Path(db).read_bytes())               # not held open: a new build can take its place meanwhile
        self.about = dict(self.db.execute('select key, value from about'))
        if self.about.get('format') != FORMAT:
            raise ValueError(f"{db} has the format {self.about.get('format')}, this program reads {FORMAT}")
        self.kinds = dict(self.db.execute('select id, kind from page'))
        self.embed = embed
        self.owners, self.matrix = [], None
        rows = self.db.execute('select page, vector from passage where vector is not null').fetchall() if embed else []
        if rows:
            import numpy
            self.owners = [r[0] for r in rows]
            self.matrix = numpy.frombuffer(b''.join(r[1] for r in rows), 'int8').reshape(len(rows), -1).astype('float32') / 127

    def by_words(self, question):
        asked = ' OR '.join(f'"{w}"' for w in re.findall(r'\w+', question) if len(w) > 2)
        if not asked:
            return []
        return [r[0] for r in self.db.execute('select id from words where words match ? order by bm25(words, 0, 4, 1)', (asked,))]

    def by_sense(self, question):
        if self.matrix is None:
            return []
        best = {}
        for owner, near in zip(self.owners, self.matrix @ self.embed([question], 'query')[0]):
            best[owner] = max(near, best.get(owner, -1))
        return sorted(best, key=best.get, reverse=True)

    def search(self, question, n=5, way='both', lessons=True):
        """Ranks of both searches added up (reciprocal rank fusion): among the lessons, or among all other pages."""
        points = {}
        for name, find in (('words', self.by_words), ('sense', self.by_sense)):
            if way in (name, 'both'):
                for place, i in enumerate([i for i in find(question) if (self.kinds[i] == 'lesson') == lessons][:50]):
                    points[i] = points.get(i, 0) + 1 / (20 + place)
        return sorted(points, key=points.get, reverse=True)[:n]

    def title(self, i):
        return self.db.execute('select title from page where id = ?', (i,)).fetchone()[0]

    def line(self, i):
        """What a search shows of a page: the title often names the cure, so the first words of the symptom stand behind it."""
        seen = re.search(r'\*\*Symptom[^*]*\*\*[\s-]*(.{1,170})(?=\s|$)', self.read(i))
        return f'{self.kinds[i]} {i}: {self.title(i)}' + (f' | seen: {seen.group(1)}' if seen else '')

    def read(self, i):
        row = self.db.execute('select body from page where id = ?', (i,)).fetchone()
        return row and row[0]

    def contents(self):
        return self.db.execute("select kind, id, title from page where kind != 'lesson' order by rowid").fetchall()


def measure(know, questions):
    """For each way and wording: how often the right lesson is the first, and among the first five and ten."""
    table = []
    for way in ('words', 'sense', 'both'):
        for wording in ('en', 'pt', 'asked'):
            places = []
            for q in questions:
                ids = know.search(q[wording], 50, way)
                places.append(ids.index(q['id']) + 1 if q['id'] in ids else 99)
            table.append({'way': way, 'wording': wording, 'first': sum(p == 1 for p in places), 'in five': sum(p <= 5 for p in places),
                          'in ten': sum(p <= 10 for p in places), 'of': len(places), 'missed': [q['id'] for q, p in zip(questions, places) if p > 5]})
    return table


def main(argv=None):
    sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest='command', required=True)
    for name in ('build', 'contents', 'model', 'measure'):
        commands.add_parser(name)
    finder = commands.add_parser('search')
    finder.add_argument('question')
    finder.add_argument('-n', type=int, default=5)
    commands.add_parser('read').add_argument('ids', nargs='+')
    args = parser.parse_args(argv)
    if args.command in ('read', 'contents', 'search'):
        follow(embed=vectors)
    if args.command == 'read':
        know = Knowledge()
        for i in args.ids:
            print(know.read(i) or f'no page {i}', end='\n\n')
        return 0
    if args.command == 'contents':
        for kind, i, title in Knowledge().contents():
            print(f'{kind:9} {i}: {title}')
        return 0
    if args.command == 'model':
        fetch_model()
        print(MODEL)
        return 0
    embed = vectors()
    if not embed:
        print('(no model: words only)', file=sys.stderr)
    if args.command == 'build':
        start = time.perf_counter()
        print(build(embed=embed), f'{DB.stat().st_size // 1024} KB, {time.perf_counter() - start:.1f} s')
        return 0
    know = Knowledge(embed=embed)
    if args.command == 'search':
        for i in know.search(args.question, args.n) + know.search(args.question, 3, lessons=False):
            print(know.line(i))
        return 0
    for row in measure(know, json.loads(QUESTIONS.read_text(encoding='utf-8'))):
        print(f"{row['way']:5} {row['wording']:5}  first {row['first']:2}  in five {row['in five']:2}  in ten {row['in ten']:2}  of {row['of']}  missed: {', '.join(row['missed']) or '-'}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
