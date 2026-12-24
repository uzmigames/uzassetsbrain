"""Concatenate the pipeline manual into one Markdown file for the e-book conversion.

  python Docs/Manual/build_book.py            writes Docs/Manual/Manual-Pipeline-Criaturas-3D.md
  python Docs/Manual/build_book.py --check    only lists the parts and reports a missing or empty file (exit 1)

Order: 00-apresentacao.md, the chapters 01..N (one file each, by number; 22 is not used), then the appendices A, B, C.
Each part is separated by a page break comment the converters understand (<div style="page-break-after: always"></div>).
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / 'Manual-Pipeline-Criaturas-3D.md'
APPENDICES = ['A-glossario.md', 'B-checklists.md', 'C-ferramentas.md']
SKIPPED = {22}                                                      # a number that is not used; any other gap is a missing chapter
BREAK = '\n\n<div style="page-break-after: always"></div>\n\n'


def parts():
    chapters = sorted(p for p in HERE.glob('[0-9][0-9]-*.md') if p.name != '00-apresentacao.md')
    numbers = [int(p.name[:2]) for p in chapters]
    if numbers != [n for n in range(1, max(numbers, default=0) + 1) if n not in SKIPPED]:
        raise SystemExit(f'chapter numbering has a gap or a double: {numbers}')
    return [HERE / '00-apresentacao.md', *chapters, *(HERE / a for a in APPENDICES)]


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    files = parts()
    missing = [p.name for p in files if not p.exists() or p.stat().st_size < 200]
    for p in files:
        print(('MISSING ' if p.name in missing else 'ok      ') + p.name)
    if missing:
        raise SystemExit(f'missing or empty: {missing}')
    if '--check' in argv:
        return 0
    body = BREAK.join(p.read_text(encoding='utf-8').strip() for p in files)
    body = re.sub(r'\[([^\]]+)\]\((?:\d\d|[A-C])-[^)/]*\.md\)', r'\1', body)      # one file: no links to the parts
    body = re.sub(r'\n{3,}', '\n\n', body) + '\n'
    OUT.write_text(body, encoding='utf-8', newline='\n')
    words = len(re.findall(r'\w+', body))
    print(f'wrote {OUT.name}: {len(files)} parts, {words:,} words')
    return 0


if __name__ == '__main__':
    sys.exit(main())
