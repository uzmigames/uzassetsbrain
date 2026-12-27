"""Copies the skills from their one source, .claude/skills/ of this repository, to where they are read.

  python setup/sync_skills.py                              .agents/skills/ of this repository, for Codex (not in git)
  python setup/sync_skills.py --project DIR [--check]      .claude/skills/ and .agents/skills/ of a project that has this repository as a folder inside it.
                                                           --check copies nothing and ends with 1 when a copy differs

Run it again after a change of a skill. In a project the paths to the documents are turned to this folder (Docs/Lessons/ becomes Brain/Docs/Lessons/), and so are the
scripts that only this repository has. Files that only the project has stay. `analysis` and `spec` are left out there: a project gets them from Rulebook."""
import argparse
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / '.claude/skills'
RULEBOOK = ('analysis', 'spec')
DOCS = re.compile(r'(?<![\w/.-])((?:\.\./)*)Docs/([\w.-]+)')
SCRIPT = re.compile(r'(?<![\w/.-])(Pipeline/[\w./-]*\w)')


def sources():
    return [p.parent for p in sorted(SOURCE.glob('*/SKILL.md'))]


def turned(data, inside, home):
    """The text of a skill as the project reads it: Docs/... that lies in this repository, and a script that lies only here, are named by their place in the project; one that the project has archived, by its place there."""
    if b'\0' in data[:4096]:
        return data
    text = data.decode('utf8').replace('\r\n', '\n')
    def script(m):
        archived = m[1].replace('Pipeline/', 'Pipeline/archive/blender/', 1)
        return m[0] if (home / m[1]).exists() else archived if (home / archived).is_file() else f'{inside}/{m[1]}' if (ROOT / m[1]).exists() else m[0]

    text = SCRIPT.sub(script, text)
    return DOCS.sub(lambda m: f'{m[1]}{inside}/Docs/{m[2]}' if (ROOT / 'Docs' / m[2].rstrip('.')).exists() else m[0], text).encode('utf8')


def project(home, check):
    inside, different, count = ROOT.relative_to(home).as_posix(), [], 0
    for skill in sources():
        if skill.name in RULEBOOK:
            continue
        for file in sorted(p for p in skill.rglob('*') if p.is_file() and '__pycache__' not in p.parts):
            data = turned(file.read_bytes(), inside, home)
            for place in ('.claude/skills', '.agents/skills'):
                to = home / place / file.relative_to(SOURCE)
                count += 1
                have = to.read_bytes() if to.is_file() else None
                if have is not None and (have == data or b'\0' not in data[:4096] and have.replace(b'\r\n', b'\n') == data):
                    continue
                different.append(to.relative_to(home).as_posix())
                if not check:
                    to.parent.mkdir(parents=True, exist_ok=True)
                    to.write_bytes(data)
    print('\n'.join(different + [f'{len(different)} of {count} files {"differ" if check else "written"}']))
    return 1 if check and different else 0


def own():
    for skill in sources():
        to = ROOT / '.agents/skills' / skill.name            # only ours are replaced, others in that folder stay
        shutil.rmtree(to, ignore_errors=True)
        shutil.copytree(skill, to, ignore=shutil.ignore_patterns('__pycache__'))
    print(f'{len(sources())} skills in .agents/skills')
    return 0


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--project', type=Path)
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    if a.check and not a.project:
        ap.error('--check goes with --project')
    sys.exit(project(a.project.resolve(), a.check) if a.project else own())
