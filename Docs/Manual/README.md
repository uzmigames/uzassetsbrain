# Pipeline manual (book, Brazilian Portuguese)

The whole pipeline of 3D creatures, characters, props and levels as a book for people. The chapters are in Brazilian Portuguese; this README and the scripts are in English, like the rest of the repository.

**Audience.** 3D artists and game developers who know Blender, ZBrush, Unreal and some PBR painting program, but not this repository and not production with agents. The book teaches the process. An agent does not need it: its route is
[`Docs/Production-Spec.md`](../Production-Spec.md) and the skills.

**Installing:** [`Guia-de-Instalacao.md`](Guia-de-Instalacao.md), the guide for people; [`INSTALL.md`](../../INSTALL.md) is the one for the agent.

## Files

| File | What it is |
|---|---|
| `00-apresentacao.md` | Front matter: how to read, conventions, table of contents |
| `01` and `02` | Part I, understanding: introduction, overview of the routes, stages and gates |
| `03` to `15` | Part II, the stages in production order: references, rigged base, high, region ID, assembly, low, UV, bake, paint, hair, rig, animation, engine and delivery |
| `16` to `21` | Part III, running the production: people and agents, the production runner, review renders, gates and versions, tools and files, working together |
| `23` | Part IV, the lessons. The number 22 is not used |
| `24` and `25` | Part V, scenery: modular levels, props |
| `A-glossario.md`, `B-checklists.md`, `C-ferramentas.md` | Appendices: glossary, one checklist per chapter (item B.N belongs to chapter N), tool index |
| `images/` | The diagrams, written by `diagrams.py` |
| `build_book.py` | Joins everything into `Manual-Pipeline-Criaturas-3D.md`, one file for an e-book |
| `build_pdf.py` | Makes the PDF: Markdown, HTML with a print stylesheet, Chrome or Edge without a window, PyMuPDF for the footer and the outline |
| `test_build_book.py`, `test_build_pdf.py` | Tests of the two builders |

From the root of the repository:

```text
python Docs/Manual/diagrams.py                              the diagrams, after a change of one
python Docs/Manual/build_book.py                            the book in one file (--check only looks at the parts)
python Docs/Manual/build_pdf.py                             the PDF (--html stops at the HTML); needs: python -m pip install markdown PyMuPDF
python -m unittest discover -s Docs/Manual -p "test_*.py"   the tests
```

`Manual-Pipeline-Criaturas-3D.md`, `.html` and `.pdf` are generated: never edit them, do not commit them.

## Rules for editing

1. **Integrate, never append.** A new technique goes into the chapter and the section where its step is done, and the text it replaces goes away. No section is named after a creature, a date or a person.
2. **One place per fact.** The chapter of the stage owns the rule; other chapters point to it. Yes/no checks live only in Appendix B.
3. **The route in force comes first.** `Docs/Production-Spec.md` and `AGENTS.override.md` are the authorities. When they change, rewrite the affected text instead of adding "since that date" beside the old rule.
4. **Shape of a stage chapter (3 to 15, 24 and 25):** what the stage does, the table "Ficha da etapa", the sections in working order, "Armadilhas" (six at most), the checklist line, the "Onde está o código" line.
5. **Stories live in chapter 23.** Stage chapters use a model only as a short example.
6. **No commercial game or other studio is named.** The term is "padrão profissional AAA".
7. **Plain language:** short sentences, every technical term explained at first use, no script names in the body, no invented numbers. Captions carry no double quotes.
8. **Appendix C names only what exists.** A script that is renamed or dropped changes there and in the "Onde está o código" line of its chapter.
9. `03-conceito-e-referencias.md` is also given to the sessions that make pictures (`Pipeline/mcp/codex_run.py`): renaming it means changing that path and `Pipeline/production/tests/test_directives.py`.
