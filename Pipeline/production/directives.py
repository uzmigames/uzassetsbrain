"""Load the same project directives for local agents and remote model panels."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'AGENTS.md').exists())
SOURCES = ('AGENTS.md', 'AGENTS.override.md')


def load(root=ROOT):
    parts = [
        'MANDATORY PROJECT DIRECTIVES FOR EVERY MODEL AND ROLE\n'
        'Apply the current owner directives below to this scoped task. '
        'Reviewers judge only the assigned checklist; they cannot waive prerequisites, '
        'invent approvals or change the production method. Workers must read the relevant '
        'guide, manual chapter and skill before mutation. Missing evidence means fail or pending. '
        'A narrower task does not authorize violating these rules.\n'
    ]
    hashes = {}
    for name in SOURCES:
        raw = (Path(root) / name).read_bytes()
        body = raw.decode('utf-8-sig')
        if not body.strip():
            raise ValueError(f'mandatory directives are empty: {name}')
        hashes[name] = hashlib.sha256(raw).hexdigest()
        parts.append(f'--- BEGIN {name} ---\n{body}\n--- END {name} ---')
    return '\n\n'.join(parts), hashes


def save_snapshot(directory, text, hashes, prefix='directives'):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    (directory / f'{prefix}.md').write_text(text, encoding='utf-8', newline='')
    (directory / f'{prefix}.json').write_text(
        json.dumps({'schema': 'project-directives-v1', 'sources': hashes}, indent=2), encoding='utf-8')
