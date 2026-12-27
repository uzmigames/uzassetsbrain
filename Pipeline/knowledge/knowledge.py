"""The lessons as one file that is asked in plain words, in any language.

  python Pipeline/knowledge/knowledge.py build                      writes Tools/knowledge/brain.db from Docs/Lessons/; only changed text is turned into vectors again
  python Pipeline/knowledge/knowledge.py search "QUESTION" [-n 5]   the lessons that fit best, one line each
  python Pipeline/knowledge/knowledge.py read ID [ID ...]           whole lessons
  python Pipeline/knowledge/knowledge.py measure                    how often the right lesson is found for the questions in tests/questions.json

The Markdown cards stay the source; brain.db is made from them and never edited. It holds the text, a word index (SQLite FTS5) and one vector for each passage.
Search joins both by rank. Without the model (Tools/knowledge/model/: model.onnx and tokenizer.json of Xenova/multilingual-e5-small, MIT) or without onnxruntime, words alone answer.

An agent asks in English, whatever the owner speaks: the symptom in the words of the trade and the probable cause, in one line. Measured on 24 lessons drawn by lot, problems told in Portuguese,
queries written by an agent that had not seen the lessons: the right lesson among the first five 21 times by words alone, 23 times with the vectors."""
import argparse
import hashlib
import json
import os
import re
import sqlite3
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LESSONS = ROOT / 'Docs/Lessons'
HOME = ROOT / 'Tools/knowledge'
DB = HOME / 'brain.db'
MODEL = HOME / 'model'
QUESTIONS = Path(__file__).parent / 'tests/questions.json'
MODEL_NAME = 'Xenova/multilingual-e5-small int8'
PASSAGE = 900                                                # letters of one passage: a card is one to five of them
HEAD = re.compile(r'\A\s*<!-- LESSON_JSON_BEGIN\s*(\{.*?\})\s*LESSON_JSON_END -->', re.S)      # at the very top: the README shows one as an example

TABLES = """
create table about(key text primary key, value text);
create table lesson(id text primary key, title text, stages text, status text, cause text, fix text, date text, body text);
create virtual table words using fts5(id unindexed, title, body, tokenize='porter unicode61 remove_diacritics 2');
create table passage(lesson text, hash text, vector blob);
"""


def cards(folder=LESSONS):
    """Every active lesson of the folder: its head and its text."""
    found = []
    for path in sorted(folder.glob('*.md')):
        text = path.read_text(encoding='utf-8')
        head = HEAD.match(text)
        if not head:
            continue
        card = json.loads(head.group(1))
        if card.get('status') == 'active':
            found.append({**card, 'body': text[head.end():].strip()})
    return found


def passages(card):
    """The title alone, then the text in pieces that end at a paragraph, each under its title."""
    pieces, piece = [], ''
    for part in re.split(r'\n\s*\n', re.sub(r'\A# .*\n', '', card['body'])):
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


def build(db=DB, folder=LESSONS, embed=None):
    """Writes the file anew beside the old one and swaps it in; vectors of unchanged text are taken over."""
    known = {}
    if db.is_file():
        old = sqlite3.connect(db)
        if old.execute("select value from about where key = 'model'").fetchone() == (MODEL_NAME,):
            known = dict(old.execute('select hash, vector from passage where vector is not null'))
        old.close()
    found = cards(folder)
    rows = [(c['id'], hashlib.sha256(p.encode()).hexdigest(), p) for c in found for p in passages(c)]
    new = {h: p for _, h, p in rows if h not in known} if embed else {}
    if new:
        for h, v in zip(new, embed(list(new.values()), 'passage')):
            known[h] = (v * 127).round().astype('int8').tobytes()
    db.parent.mkdir(parents=True, exist_ok=True)
    fresh = db.with_suffix('.new')
    fresh.unlink(missing_ok=True)
    out = sqlite3.connect(fresh)
    out.executescript(TABLES)
    out.executemany('insert into about values (?, ?)', [('format', 'uz.knowledge/1'), ('model', MODEL_NAME), ('lessons', str(len(found))), ('licence', 'Apache-2.0'), ('made', time.strftime('%Y-%m-%d'))])
    out.executemany('insert into lesson values (?, ?, ?, ?, ?, ?, ?, ?)',
                    [(c['id'], c['title'], ' '.join(c.get('stages', [])), c['status'], c.get('cause'), c.get('fix'), c.get('date'), c['body']) for c in found])
    out.executemany('insert into words values (?, ?, ?)', [(c['id'], c['title'], c['body']) for c in found])
    out.executemany('insert into passage values (?, ?, ?)', [(i, h, known.get(h)) for i, h, _ in rows])
    out.commit()
    out.execute('vacuum')
    out.close()
    fresh.replace(db)
    return {'lessons': len(found), 'passages': len(rows), 'new vectors': len(new)}


class Knowledge:
    def __init__(self, db=DB, embed=None):
        if not Path(db).is_file():
            raise SystemExit(f'{db} is not there: python Pipeline/knowledge/knowledge.py build')
        self.db = sqlite3.connect(':memory:')
        self.db.deserialize(Path(db).read_bytes())               # not held open: a new build can take its place meanwhile
        self.embed = embed
        self.owners, self.matrix = [], None
        rows = self.db.execute('select lesson, vector from passage where vector is not null').fetchall() if embed else []
        if rows:
            import numpy
            self.owners = [r[0] for r in rows]
            self.matrix = numpy.frombuffer(b''.join(r[1] for r in rows), 'int8').reshape(len(rows), -1).astype('float32') / 127

    def by_words(self, question):
        asked = ' OR '.join(f'"{w}"' for w in re.findall(r'\w+', question) if len(w) > 2)
        if not asked:
            return []
        return [r[0] for r in self.db.execute('select id from words where words match ? order by bm25(words, 0, 4, 1) limit 50', (asked,))]

    def by_sense(self, question):
        if self.matrix is None:
            return []
        best = {}
        for owner, near in zip(self.owners, self.matrix @ self.embed([question], 'query')[0]):
            best[owner] = max(near, best.get(owner, -1))
        return sorted(best, key=best.get, reverse=True)[:50]

    def search(self, question, n=5, way='both'):
        """Ranks of both searches added up (reciprocal rank fusion)."""
        lists = [f(question) for name, f in (('words', self.by_words), ('sense', self.by_sense)) if way in (name, 'both')]
        points = {}
        for ids in lists:
            for place, i in enumerate(ids):
                points[i] = points.get(i, 0) + 1 / (20 + place)
        return sorted(points, key=points.get, reverse=True)[:n]

    def title(self, i):
        return self.db.execute('select title from lesson where id = ?', (i,)).fetchone()[0]

    def read(self, i):
        row = self.db.execute('select body from lesson where id = ?', (i,)).fetchone()
        return row and row[0]


def measure(know, questions):
    """For each way and language: how often the right lesson is the first, and among the first five and ten."""
    table = []
    for way in ('words', 'sense', 'both'):
        for language in ('en', 'pt'):
            places = []
            for q in questions:
                ids = know.search(q[language], 50, way)
                places.append(ids.index(q['id']) + 1 if q['id'] in ids else None)
            table.append({'way': way, 'language': language, 'first': sum(p == 1 for p in places), 'in five': sum(bool(p) and p <= 5 for p in places),
                          'in ten': sum(bool(p) and p <= 10 for p in places), 'of': len(places),
                          'missed': [q['id'] for q, p in zip(questions, places) if not p or p > 5]})
    return table


def main(argv=None):
    sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('build')
    finder = commands.add_parser('search')
    finder.add_argument('question')
    finder.add_argument('-n', type=int, default=5)
    commands.add_parser('read').add_argument('ids', nargs='+')
    commands.add_parser('measure')
    args = parser.parse_args(argv)
    if args.command == 'read':
        know = Knowledge()
        for i in args.ids:
            print(know.read(i) or f'no lesson {i}', end='\n\n')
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
        for i in know.search(args.question, args.n):
            print(f'{i}: {know.title(i)}')
        return 0
    for row in measure(know, json.loads(QUESTIONS.read_text(encoding='utf-8'))):
        print(f"{row['way']:6} {row['language']}  first {row['first']:2}  in five {row['in five']:2}  in ten {row['in ten']:2}  of {row['of']}  missed: {', '.join(row['missed']) or '-'}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
