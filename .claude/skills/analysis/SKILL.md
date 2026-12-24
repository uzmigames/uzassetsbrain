---
name: analysis
description: Create a structured analysis - a study of a problem, a tool, a method or a piece - as numbered files with numbered findings, evidence and, when it proposes work, an execution plan. Use when the owner asks to analyse, compare or investigate something, or after three failures of the same kind, when the alternatives have to be written down before trying again. Not for a quick question, and not between the steps of a normal production.
---

# Structured analysis

Create a structured analysis for: $ARGUMENTS

## Where

- The pipeline, a tool, a method: `Docs/analysis/<slug>/`
- One creature: `Creatures/<Family>/<Name>/Docs/analysis/<slug>/`; one environment: `Environments/<Name>/Docs/analysis/<slug>/`

## Structure

Always split into **numbered files, one theme per file**, in reading order:

```
Docs/analysis/<slug>/
├── README.md            # summary first, then a link to every numbered file
├── 01-<theme>.md        # e.g. 01-measurements.md
├── 02-<theme>.md        # e.g. 02-root-causes.md
├── ...
└── NN-execution-plan.md # last, only when the analysis proposes work
```

Never the whole analysis in one file. Findings are numbered F-001, F-002, ... **through all files of the analysis**. Each has a title, evidence (file and line, a measure computed now, a picture, a source with its address), impact and confidence.

## Steps

1. Choose the slug and look at what exists: `Docs/analysis/`, the cards in `Docs/Lessons/`, `python Pipeline/catalog/catalog.py search WORDS`; with the `rulebook` server also `rulebook_memory {action:"list"}`.
2. Investigate: read the files, measure, look at the pictures, search the web when the question goes beyond this repository. Independent themes may go to several agents at once, each with one theme.
3. Write one file per theme with its findings. A number is written only if it was computed in this session; otherwise "not computed". An assumption is called one.
4. When work follows from it, write the plan in the last file: phases, what each proves, cost, what stops it.
5. Write the summary and the index in `README.md`: the answer first, the reasons after it.
6. A lesson that serves other work becomes a card in `Docs/Lessons/`. A change of a rule is proposed to the owner, not made.
7. Offer to turn the plan into tasks (skill [spec](../spec/SKILL.md)).
