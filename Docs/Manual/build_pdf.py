"""Render the pipeline manual as a PDF.

  python Docs/Manual/build_pdf.py            writes Docs/Manual/Manual-Pipeline-Criaturas-3D.pdf (and the HTML next to it)
  python Docs/Manual/build_pdf.py --html     writes only the HTML (for a look in the browser)

Pipeline: Markdown parts (same order as build_book.py) -> one HTML page with a print stylesheet -> Chrome or Edge headless
print-to-pdf (two passes: the first finds each chapter's page for the table of contents) -> PyMuPDF adds the running
footer with page numbers and the PDF outline (chapters and sections). No external font: the stylesheet uses the
Windows fonts Georgia (display), Cambria (text) and Consolas (code), with generic fallbacks.
Requires: `python -m pip install markdown PyMuPDF`, and Google Chrome or Microsoft Edge (UZ_CHROME names another place).
"""
import html
import os
import posixpath
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import fitz  # PyMuPDF
import markdown

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from build_book import parts  # noqa: E402

OUT_PDF = HERE / 'Manual-Pipeline-Criaturas-3D.pdf'
OUT_HTML = HERE / 'Manual-Pipeline-Criaturas-3D.html'
REPOSITORY = 'https://github.com/uzmigames/uzassetsbrain/blob/main/'     # what a link out of the book becomes in the PDF


def find_browser():
    """Chrome, else the Edge of every Windows: both print the same way."""
    found = [os.environ.get('UZ_CHROME')]
    for base in ('ProgramFiles', 'ProgramFiles(x86)', 'LOCALAPPDATA'):
        root = os.environ.get(base)
        found += [f'{root}/Google/Chrome/Application/chrome.exe', f'{root}/Microsoft/Edge/Application/msedge.exe'] if root else []
    found += [shutil.which(n) for n in ('chrome', 'msedge')]
    found = [Path(p) for p in found if p and Path(p).is_file()]
    return next((p for p in found if p.stem.lower() != 'msedge'), found[0] if found else None)


ORANGE = '#E05828'
TITLE = 'Manual da Pipeline de Criaturas 3D'
SUBTITLE = 'Do conceito à engine, com agentes de IA'
FOOTER = 'UZMI GAMES  ·  Manual da Pipeline de Criaturas 3D'

CSS = f"""
@page {{ size: A4; margin: 20mm 19mm 22mm 19mm; }}
html {{ -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
body {{ font-family: Cambria, "Sitka Text", Georgia, serif; font-size: 10.6pt; line-height: 1.52; color: #1a1a1a; margin: 0; }}
h1, h2, h3, h4 {{ font-family: Georgia, Cambria, serif; color: #111; page-break-after: avoid; break-after: avoid; }}
h1 {{ font-size: 22pt; line-height: 1.15; margin: 0 0 14pt 0; padding-bottom: 8pt; border-bottom: 2.5pt solid {ORANGE}; letter-spacing: 0.2pt; }}
h1 .num {{ display: block; font-family: Georgia, serif; font-weight: 700; font-size: 11pt; letter-spacing: 3pt; text-transform: uppercase; color: {ORANGE}; margin-bottom: 6pt; }}
h2 {{ font-size: 14.5pt; margin: 20pt 0 8pt 0; color: {ORANGE}; letter-spacing: 0.3pt; }}
h3 {{ font-size: 12pt; margin: 15pt 0 6pt 0; }}
h4 {{ font-size: 10.8pt; margin: 12pt 0 4pt 0; color: #333; }}
p {{ margin: 0 0 7pt 0; text-align: left; orphans: 3; widows: 3; }}
p.rule {{ border-left: 3pt solid {ORANGE}; padding: 5pt 9pt; background: #fbf3ee; margin: 8pt 0 9pt 0; break-inside: avoid; }}
p.rule strong {{ color: {ORANGE}; }}
ul, ol {{ margin: 0 0 8pt 0; padding-left: 20pt; }}
li {{ margin-bottom: 3pt; }}
li.check {{ list-style: none; margin-left: -14pt; padding-left: 14pt; text-indent: -14pt; }}
li.check .box {{ display: inline-block; width: 7pt; height: 7pt; border: 0.9pt solid {ORANGE}; margin-right: 5pt; text-indent: 0; }}
li > p {{ margin: 0; }}
strong {{ font-weight: 700; }}
code {{ font-family: Consolas, "Cascadia Mono", "Courier New", monospace; font-size: 9pt; background: #f3f1ee; padding: 0 3pt; border-radius: 2pt; }}
pre {{ font-family: Consolas, "Cascadia Mono", "Courier New", monospace; font-size: 8.6pt; line-height: 1.4; background: #f3f1ee; border-left: 3pt solid #cfc9c2; padding: 7pt 9pt; margin: 6pt 0 10pt 0; white-space: pre-wrap; word-break: break-word; break-inside: avoid; }}
pre code {{ background: none; padding: 0; font-size: inherit; }}
table {{ border-collapse: collapse; width: 100%; margin: 6pt 0 11pt 0; font-size: 9.3pt; line-height: 1.35; break-inside: auto; }}
thead {{ display: table-header-group; }}
th {{ background: {ORANGE}; color: #fff; text-align: left; padding: 4pt 6pt; font-family: Georgia, serif; font-weight: 700; font-size: 9pt; }}
td {{ padding: 4pt 6pt; border-bottom: 0.6pt solid #d9d4ce; vertical-align: top; }}
tr {{ break-inside: avoid; }}
tbody tr:nth-child(even) td {{ background: #faf8f6; }}
table.ficha {{ border-top: 2pt solid {ORANGE}; border-bottom: 2pt solid {ORANGE}; margin: 4pt 0 14pt 0; break-inside: avoid; }}
table.ficha th {{ background: #fbf3ee; color: {ORANGE}; font-size: 9.5pt; }}
table.ficha td:first-child {{ width: 27%; font-weight: 700; }}
blockquote {{ margin: 6pt 0 10pt 0; padding: 4pt 10pt; border-left: 3pt solid #cfc9c2; color: #333; }}
hr {{ border: 0; border-top: 0.8pt solid #d9d4ce; margin: 12pt 0; }}
a {{ color: inherit; text-decoration: none; }}
section.part {{ page-break-before: always; break-before: page; }}
section.cover {{ page-break-before: auto; }}
/* cover */
.cover {{ background: #000; color: #fff; height: 297mm; margin: -20mm -19mm -22mm -19mm; padding: 42mm 22mm 30mm 22mm; box-sizing: border-box; display: flex; flex-direction: column; justify-content: space-between; }}
.cover .brand {{ font-family: Georgia, serif; font-size: 13pt; letter-spacing: 6pt; text-align: center; text-transform: uppercase; }}
.cover .title {{ font-family: Georgia, serif; font-weight: 700; font-size: 30pt; line-height: 1.12; letter-spacing: 0.5pt; text-align: center; margin-top: 10mm; }}
.cover .subtitle {{ font-family: Georgia, serif; font-size: 15pt; color: {ORANGE}; text-align: center; margin-top: 6mm; letter-spacing: 1pt; }}
.cover .meta {{ font-family: Cambria, serif; font-size: 10pt; color: #c9c4bd; text-align: center; letter-spacing: 2pt; text-transform: uppercase; }}
.cover .rule {{ width: 40mm; height: 2.5pt; background: {ORANGE}; margin: 10mm auto 0 auto; }}
/* front matter and toc */
.front h1 {{ border-bottom: 0; font-size: 26pt; }}
.front h1 .num {{ display: none; }}
.front .edition {{ color: #555; font-size: 10pt; letter-spacing: 1pt; text-transform: uppercase; margin-bottom: 16pt; }}
.toc h1 {{ margin-bottom: 18pt; }}
.toc .group {{ font-family: Georgia, serif; font-weight: 700; font-size: 10pt; letter-spacing: 2.5pt; text-transform: uppercase; color: {ORANGE}; margin: 14pt 0 6pt 0; }}
.toc .row {{ color: inherit; text-decoration: none; display: flex; align-items: baseline; margin: 0 0 4.5pt 0; font-size: 10.6pt; }}
.toc .row .n {{ width: 22pt; color: {ORANGE}; font-family: Georgia, serif; font-weight: 700; }}
.toc .row .t {{ flex: 0 1 auto; }}
.toc .row .dots {{ flex: 1 1 auto; border-bottom: 1pt dotted #b8b1a9; margin: 0 5pt 3pt 5pt; }}
.toc .row .p {{ font-family: Georgia, serif; }}
/* figures */
figure {{ margin: 10pt 0 12pt 0; break-inside: avoid; }}
figure img {{ display: block; max-width: 100%; max-height: 200mm; margin: 0 auto; border: 0.6pt solid #d9d4ce; }}
figure.diagram img {{ border: 0; }}
figcaption {{ font-family: Cambria, Georgia, serif; font-size: 9.2pt; color: #555; text-align: center; margin-top: 5pt; line-height: 1.35; }}
figcaption .fn {{ color: {ORANGE}; font-family: Georgia, serif; font-weight: 700; }}
p.code-where {{ font-size: 9.2pt; color: #555; border-top: 0.6pt solid #d9d4ce; padding-top: 6pt; margin-top: 12pt; }}
p.code-where a {{ color: {ORANGE}; }}
/* appendix tables are wide */
.appendix table {{ font-size: 8.8pt; }}
"""

CHAPTER_RE = re.compile(r'^# (Capítulo (\d+)|Apêndice ([A-C])) — (.+)$', re.M)


def md_to_html(text):
    return markdown.markdown(text, extensions=['tables', 'fenced_code', 'sane_lists'], output_format='html5')


def style_rules(h):
    """Paragraphs that start with the bold labels Regra/Por quê become callouts."""
    return re.sub(r'<p>(<strong>(Regra|Por quê)(:| —)?</strong>)', r'<p class="rule">\1', h)


def book_links(h):
    """Links between the book's own files become jumps inside the PDF; the stage card and the checklists get their style."""
    h = re.sub(r'href="(\d\d|[A-C])-[^"/]*\.md(#[^"]*)?"', lambda m: f'href="#part-{m.group(1).lstrip("0")}"', h)
    h = re.sub(r'href="(?!https?:|#|mailto:)([^"]+)"', lambda m: f'href="{REPOSITORY}{posixpath.normpath("Docs/Manual/" + m.group(1))}"', h)
    h = h.replace('<li>[ ] ', '<li class="check"><span class="box"></span>')
    return re.sub(r'<table>(\s*<thead>\s*<tr>\s*<th>Ficha da etapa</th>)', r'<table class="ficha">\1', h)


FIG_COUNT = {'n': 0}


def figures(h):
    """<p><img alt="caption" src="images/x"></p> -> <figure><img><figcaption>Figura N. caption</figcaption></figure>."""
    def repl(m):
        FIG_COUNT['n'] += 1
        src, alt = m.group('src'), m.group('alt')
        cls = ' class="diagram"' if src.endswith('.svg') else ''
        return (f'<figure{cls}><img src="{src}" alt="{html.escape(alt)}"><figcaption><span class="fn">Figura {FIG_COUNT["n"]}.</span> '
                f'{alt}</figcaption></figure>')
    h = re.sub(r'<p><img alt="(?P<alt>[^"]*)" src="(?P<src>[^"]+)"\s*/?></p>', repl, h)
    return re.sub(r'<p>(Onde está o código:.*?)</p>', r'<p class="code-where">\1</p>', h, flags=re.S)


def heading_with_number(h):
    m = re.match(r'<h1>(Capítulo \d+|Apêndice [A-C]) — (.+?)</h1>', h, flags=re.S)
    if m:
        return h.replace(m.group(0), f'<h1><span class="num">{m.group(1)}</span>{m.group(2)}</h1>', 1)
    return h


def front_matter_html(text):
    """00-apresentacao without its own 'Sumário' section (the PDF gets a generated one with page numbers)."""
    text = re.sub(r'\n## Sumário\n.*', '\n', text, flags=re.S)
    text = text.replace('# Manual da Pipeline de Criaturas 3D\n\n## Do conceito à engine, com agentes de IA\n\n', '# Apresentação\n\n')
    text = re.sub(r'^(Uzmi Games · .+)$', r'<p class="edition">\1</p>', text, count=1, flags=re.M)
    text = text.replace('\n---\n', '\n')
    return book_links(md_to_html(text))


def edition(front):
    """The words after the studio's name in the front matter: 'edição aberta, dezembro de 2026'."""
    m = re.search(r'^Uzmi Games · (.+)$', front.read_text(encoding='utf-8'), flags=re.M)
    return m.group(1) if m else ''


def entries(files):
    out = []
    for f in files:
        if f.name == '00-apresentacao.md':
            continue
        m = CHAPTER_RE.search(f.read_text(encoding='utf-8'))
        if m:
            out.append({'file': f, 'kind': 'ch' if m.group(2) else 'ap', 'num': m.group(2) or m.group(3), 'title': m.group(4).strip()})
    return out


def toc_html(items, pages):
    groups = [('Parte I — Entender', ['1', '2']),
              ('Parte II — As etapas, na ordem de produção', [str(n) for n in range(3, 16)]),
              ('Parte III — Como a produção é conduzida', [str(n) for n in range(16, 22)]),
              ('Parte IV — Lições', ['23']),
              ('Parte V — Cenários', [str(n) for n in range(24, 100)]),                           # 24 on, as many as exist
              ('Apêndices', ['A', 'B', 'C'])]
    rows = ['<section class="part toc"><h1>Sumário</h1>']
    for label, nums in groups:
        rows.append(f'<div class="group">{html.escape(label)}</div>')
        for it in items:
            if it['num'] in nums:
                p = pages.get(it['num'], '')
                rows.append(f'<a class="row" href="#part-{it["num"]}"><span class="n">{it["num"]}</span><span class="t">{html.escape(it["title"])}</span>'
                            f'<span class="dots"></span><span class="p">{p}</span></a>')
    rows.append('</section>')
    return '\n'.join(rows)


def build_html(pages):
    FIG_COUNT['n'] = 0
    files = parts()
    front = files[0]
    items = entries(files)
    body = ['<section class="cover"><div class="brand">Uzmi Games</div>'
            f'<div><div class="title">Manual da Pipeline<br>de Criaturas 3D</div><div class="subtitle">{html.escape(SUBTITLE)}</div><div class="rule"></div></div>'
            f'<div class="meta">{html.escape(edition(front))}</div></section>',
            '<section class="part front">' + front_matter_html(front.read_text(encoding='utf-8')) + '</section>',
            toc_html(items, pages)]
    for it in items:
        h = figures(book_links(style_rules(heading_with_number(md_to_html(it['file'].read_text(encoding='utf-8'))))))
        body.append(f'<section class="part {"appendix" if it["kind"] == "ap" else "chapter"}" id="part-{it["num"]}">{h}</section>')
    return (f'<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><title>{html.escape(TITLE)}</title>'
            f'<style>{CSS}</style></head><body>' + '\n'.join(body) + '</body></html>'), items


def chrome_print(html_path, pdf_path):
    browser = find_browser()
    if browser is None:
        raise SystemExit('neither Google Chrome nor Microsoft Edge found; set UZ_CHROME to the .exe')
    scratch = HERE.parents[1] / '_tmp'                              # inside the project, never the system temp folder
    scratch.mkdir(exist_ok=True)
    profile = Path(tempfile.mkdtemp(prefix='manual-pdf-', dir=scratch))
    cmd = [str(browser), '--headless=new', '--disable-gpu', '--no-first-run', '--no-default-browser-check',
           f'--user-data-dir={profile}', '--no-pdf-header-footer', '--run-all-compositor-stages-before-draw',
           '--virtual-time-budget=20000', f'--print-to-pdf={pdf_path}', html_path.as_uri()]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    shutil.rmtree(profile, ignore_errors=True)
    if not pdf_path.exists():
        raise SystemExit('Chrome produced no PDF\n' + r.stdout + r.stderr)


def find_pages(pdf_path, items):
    """Page number (1-based) where each chapter/appendix title starts: first page, scanning forward, whose text has it."""
    doc = fitz.open(pdf_path)
    norm = lambda t: re.sub(r'\s+', '', t).upper()
    pages, cursor = {}, 0
    for it in items:
        # the H1 prints the label letter-spaced and uppercase right above the title; normalised, both are contiguous
        key = norm(f'{"Capítulo" if it["kind"] == "ch" else "Apêndice"} {it["num"]}') + norm(it['title'])[:24]
        for i in range(cursor, doc.page_count):
            if key in norm(doc[i].get_text()):
                pages[it['num']] = i + 1
                cursor = i
                break
    doc.close()
    return pages


def decorate(pdf_path, items, pages):
    """Running footer with page numbers (not on the cover) and the outline from the H1/H2 headings."""
    doc = fitz.open(pdf_path)
    outline = []
    cursor = 0
    for it in items:
        start = pages.get(it['num'])
        if not start:
            continue
        label = f'{"Capítulo" if it["kind"] == "ch" else "Apêndice"} {it["num"]} — {it["title"]}'
        outline.append([1, label, start])
        text = it['file'].read_text(encoding='utf-8')
        cursor = start - 1
        for h2 in re.findall(r'^## (.+)$', text, flags=re.M):
            for i in range(cursor, doc.page_count):
                if h2.strip() in doc[i].get_text():
                    outline.append([2, h2.strip(), i + 1])
                    cursor = i
                    break
    for i, page in enumerate(doc):
        if i == 0:
            continue
        w, h = page.rect.width, page.rect.height
        page.insert_text((19 * 72 / 25.4, h - 11 * 72 / 25.4), FOOTER, fontsize=7.2, fontname='helv', color=(0.878, 0.345, 0.157))
        num = str(i + 1)
        tw = fitz.get_text_length(num, fontname='helv', fontsize=8.5)
        page.insert_text((w - 19 * 72 / 25.4 - tw, h - 11 * 72 / 25.4), num, fontsize=8.5, fontname='helv', color=(0.1, 0.1, 0.1))
    if outline:
        doc.set_toc(outline)
    doc.set_metadata({'title': TITLE, 'author': 'Uzmi Games', 'subject': SUBTITLE, 'creator': 'Docs/Manual/build_pdf.py'})
    tmp = pdf_path.with_suffix('.tmp.pdf')
    doc.save(tmp, garbage=3, deflate=True)
    doc.close()
    for attempt in range(5):                      # the target may be open in a viewer: retry, then write beside it
        try:
            tmp.replace(OUT_PDF)
            return OUT_PDF
        except PermissionError:
            time.sleep(1.5)
    alt = OUT_PDF.with_name(OUT_PDF.stem + time.strftime('-%H%M%S') + '.pdf')
    tmp.replace(alt)
    print(f'{OUT_PDF.name} is open in another program; written as {alt.name}')
    return alt


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    html_text, items = build_html({})
    OUT_HTML.write_text(html_text, encoding='utf-8', newline='\n')
    if '--html' in argv:
        print(f'wrote {OUT_HTML.name}')
        return 0
    tmp_pdf = HERE / '_pass1.pdf'
    chrome_print(OUT_HTML, tmp_pdf)
    pages = find_pages(tmp_pdf, items)
    tmp_pdf.unlink()
    html_text, items = build_html(pages)
    OUT_HTML.write_text(html_text, encoding='utf-8', newline='\n')
    printed = HERE / '_pass2.pdf'
    chrome_print(OUT_HTML, printed)
    pages2 = find_pages(printed, items)
    if pages2 != pages:   # the numbered table of contents changed the pagination: once more with the new numbers
        html_text, items = build_html(pages2)
        OUT_HTML.write_text(html_text, encoding='utf-8', newline='\n')
        chrome_print(OUT_HTML, printed)
        pages = find_pages(printed, items)
    final = decorate(printed, items, pages)
    printed.unlink(missing_ok=True)
    doc = fitz.open(final)
    print(f'wrote {final.name}: {doc.page_count} pages; chapters start at ' + ', '.join(f'{k}:{v}' for k, v in pages.items()))
    doc.close()
    return 0


if __name__ == '__main__':
    sys.exit(main())
