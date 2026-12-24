"""Copies the skills to where Codex looks for them:   python setup/sync_skills.py        .claude/skills/ -> .agents/skills/ (not in git). Run it again after a change of a skill."""
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

if __name__ == '__main__':
    skills = [p.parent for p in sorted((ROOT / '.claude/skills').glob('*/SKILL.md'))]
    for skill in skills:
        to = ROOT / '.agents/skills' / skill.name            # only ours are replaced, others in that folder stay
        shutil.rmtree(to, ignore_errors=True)
        shutil.copytree(skill, to, ignore=shutil.ignore_patterns('__pycache__'))
    print(f'{len(skills)} skills in .agents/skills')
