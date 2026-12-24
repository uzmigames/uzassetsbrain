"""Tests of build_pdf.py's pure parts (no browser): rule callouts, chapter headings, links, front matter, table of contents.
python -m unittest discover -s Docs/Manual -p "test_*.py"
Without the packages markdown and PyMuPDF, which only the PDF needs, they are skipped.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import build_pdf  # noqa: E402
except ImportError as e:
    raise unittest.SkipTest(f'{e.name} is not installed')


class BuildPdf(unittest.TestCase):
    def test_rule_paragraphs_become_callouts(self):
        h = build_pdf.style_rules('<p><strong>Regra:</strong> x.</p><p><strong>Por quê:</strong> y.</p><p><strong>Outro:</strong> z.</p>')
        self.assertEqual(h.count('class="rule"'), 2)

    def test_figures_number_captions_and_keep_the_code_line(self):
        build_pdf.FIG_COUNT['n'] = 0
        h = build_pdf.figures('<p><img alt="A legenda" src="images/fig-x.jpg" /></p><p>Onde está o código: <a href="u">x</a></p>')
        self.assertIn('<figcaption><span class="fn">Figura 1.</span> A legenda</figcaption>', h)
        self.assertIn('<p class="code-where">Onde está o código: <a href="u">x</a></p>', h)

    def test_links_between_parts_jump_inside_the_pdf_and_the_stage_card_is_styled(self):
        h = build_pdf.book_links('<a href="B-checklists.md">B</a> <a href="03-conceito.md">3</a> <a href="https://x/03-y.md">z</a>'
                                 '<ul><li>[ ] item</li></ul><table>\n<thead>\n<tr>\n<th>Ficha da etapa</th>')
        for frag in ('href="#part-B"', 'href="#part-3"', 'https://x/03-y.md', '<li class="check"><span class="box"></span>item', '<table class="ficha">'):
            self.assertIn(frag, h)

    def test_chapter_heading_gets_its_number_span(self):
        h = build_pdf.heading_with_number('<h1>Capítulo 7 — Geração 3D</h1>')
        self.assertIn('<span class="num">Capítulo 7</span>Geração 3D', h)
        self.assertIn('<span class="num">Apêndice B</span>Checklists', build_pdf.heading_with_number('<h1>Apêndice B — Checklists</h1>'))

    def test_front_matter_drops_its_own_toc(self):
        text = '# Manual da Pipeline de Criaturas 3D\n\n## Do conceito à engine, com agentes de IA\n\nUzmi Games · edição X\n\n## Como ler\n\ntexto\n\n## Sumário\n\n1. a\n2. b\n'
        h = build_pdf.front_matter_html(text)
        self.assertIn('Apresentação', h)
        self.assertIn('<p class="edition">Uzmi Games · edição X</p>', h)
        self.assertIn('Como ler', h)
        self.assertNotIn('Sumário', h)

    def test_toc_lists_every_entry_with_its_page(self):
        items = [{'kind': 'ch', 'num': '1', 'title': 'Um'}, {'kind': 'ch', 'num': '16', 'title': 'Dezesseis'}, {'kind': 'ap', 'num': 'A', 'title': 'Glossário'}]
        h = build_pdf.toc_html(items, {'1': 5, '16': 116, 'A': 147})
        for frag in ('>1<', 'Um', '>5<', '>16<', '>116<', '>A<', '>147<', 'Parte I', 'Apêndices'):
            self.assertIn(frag, h)

    def test_real_parts_have_a_chapter_heading(self):
        items = build_pdf.entries(build_pdf.parts())
        self.assertEqual([it['num'] for it in items], [str(n) for n in range(1, 26) if n != 22] + ['A', 'B', 'C'])

    def test_links_out_of_the_book_go_to_the_repository(self):
        h = build_pdf.book_links('<a href="../../Pipeline/rig/README.md">r</a> <a href="../Lessons/README.md">l</a> <a href="https://x/y">z</a>')
        for frag in ('blob/main/Pipeline/rig/README.md"', 'blob/main/Docs/Lessons/README.md"', '"https://x/y"'):
            self.assertIn(frag, h)


if __name__ == '__main__':
    unittest.main()
