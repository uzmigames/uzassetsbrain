"""The form of a body is judged bare, in clay, beside real photographs, BEFORE low, UV, bake, rig and clips, by somebody who did not make it.

NUMBERS ALONE NEVER PASS A LEG OR A HAND. A kneecap like a knob and curled toes passed every number. The eye decides, point by point, on the sheet.

  python Pipeline/creature/body_check.py ... --out CREATURE/Docs/body          the numbers and the sheet
  python Pipeline/production/body_gate.py CREATURE sign --maker NAME --reviewer NAME --look "kneecap=ok, flat shield on the joint" --look "toes=fault, tips under the foot" ...
         [--on-purpose "leg.calf_girth=why"] [--parts-note "why there is no hand to check"]          one --look for every point of the list (check prints it); one fault holds
  python Pipeline/production/body_gate.py CREATURE animal --maker NAME --reviewer NAME --note "goat legs and claws, beside photographs of ..."      no human leg and no human hand on it
  python Pipeline/production/body_gate.py CREATURE check          prints what is missing; exit code 1

The record is CREATURE/Docs/body/body-review.json. run.py holds two doors of a body on two legs, or with arms on any number of legs or none: the high, until CREATURE/Docs/body/limb-guide*.jpg|png exists (the dummy with real
measures over which the pictures of legs and hands were drawn), and the first stage after the high, until the record is good.
The kind of body is what the contract counts (construction_counts: legs, arms; an arm that it walks on is a leg). run.py init refuses a contract without the count; of an older recipe the name decides.
A stage that had been opened before is never held. A number outside its range passes only with a reason of its own; a new sheet or a new model needs a new look."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

RECORD = Path('Docs/body/body-review.json')
CHECK = Path('Docs/body/body-check.json')
STAGES = ('regions', 'remesh', 'low_uv', 'uv', 'bake')
TWO_LEGS = ('humanoid_factory', 'winged_humanoid_factory', 'winged_biped_factory', 'tailed_biped_factory')
LOOK = dict(leg=('kneecap', 'thigh', 'calf', 'folds', 'toes'), hand=('back_of_hand', 'fingers', 'thumb', 'fist'))
BESIDE = dict(leg=('leg-front', 'leg-outside', 'leg-back'), hand=('hand-back', 'hand-palm', 'hand-thumb', 'fist-front'))


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def counts(contract):
    """(legs, arms) of the contract, the plan of the body; None when it does not count the legs."""
    said = (read(contract) or {}).get('construction_counts') or {}
    legs, arms = said.get('legs'), said.get('arms', 0)
    return (legs, arms) if all(type(v) is int and v >= 0 for v in (legs, arms)) else None


def one_recipe(recipe):
    """The recipe of every kind of body: its name says nothing about legs or hands."""
    return recipe.get('archetype') == 'creature'


def applies(recipe, kind, stage, opened_before, contract=None):
    """Bodies on two legs or with arms, the high and the stages that build on its form; what had been opened before the gate goes on."""
    if kind != recipe.get('slice_kind') or stage not in STAGES + ('source',) or opened_before:
        return False
    if not one_recipe(recipe):
        return str(recipe.get('archetype', '')).startswith(TWO_LEGS)
    body = counts(contract) if contract else None
    return body is None or body[0] == 2 or body[1] > 0             # a body whose kind nobody said is held, not let through


def read(path):
    try:
        return json.loads(Path(path).read_text(encoding='utf8'))
    except (OSError, ValueError):
        return None


def by_another(r):
    names = [str(r.get(k, '')).strip().lower() for k in ('maker', 'reviewer')]
    return [] if all(names) and names[0] != names[1] else ['the look has to be by somebody who did not make the body']


def guide_missing(creature):
    r = read(Path(creature) / RECORD) or {}
    if r.get('animal') or any((Path(creature) / RECORD.parent).glob('limb-guide*.*')):
        return []
    return ['no dummy with real measures under the pictures of legs and hands: Docs/body/limb-guide*.jpg (numbers: Docs/analysis/anatomy/), or body_gate.py animal']


def missing(creature):
    """What the body still owes, one sentence each; empty when it may go on."""
    creature = Path(creature)
    r = read(creature / RECORD)
    if r is None:
        return ['no look at the bare body yet: body_check.py --out CREATURE/Docs/body, then body_gate.py CREATURE sign']
    out = by_another(r)
    if r.get('animal'):
        return out + ([] if len(str(r.get('note', '')).split()) >= 5 else ['the note does not say what the legs and hands are and what they were laid beside'])
    check = read(creature / CHECK)
    if check is None:
        return out + [f'{CHECK.as_posix()} is missing']
    sheet = creature / CHECK.parent / check.get('sheet', 'body-sheet.jpg')
    if not check.get('sheet_sha256'):
        return out + ['the check has no sheet: numbers alone never pass a leg or a hand']
    if r.get('sheet_sha256') != check['sheet_sha256'] or r.get('model_sha256') != check.get('sha256') or sheet.is_file() and digest(sheet) != check['sheet_sha256']:
        out.append('the look was at another sheet or another model: look again')
    parts = check.get('parts', [])
    if set(parts) != set(LOOK) and not str(r.get('parts_note', '')).strip():
        out.append('leg and hand both have to be checked, or --parts-note says why one is not there')
    for part in parts:
        for side in BESIDE[part]:
            if not check.get('photos', {}).get(side):
                out.append(f'{side}: no real photograph beside it')
        for key in LOOK[part]:
            answer = str(r.get('look', {}).get(key, '')).strip()
            if not answer.lower().startswith('ok') or len(answer.split()) < 3:
                out.append(f"look, {key}: {answer or 'not answered'} | {check.get('look', {}).get(key, '')}")
    reasons = r.get('on_purpose', {})
    for part, c in check.get('checks', {}).items():
        for row in c.get('rows', []):
            if row.get('ok') is False and not any(str(reasons.get(f"{p}.{row['key']}", '')).strip() for p in (part, part[:-2])):
                out.append(f"{part}.{row['key']}: {row['say']} {row['value']}, range {row['low']} to {row['high']}")
    return out


def sign(creature, maker, reviewer, look=(), on_purpose=(), parts_note='', note='', animal=False):
    creature = Path(creature)
    pairs = lambda q: {k.strip(): v.strip() for k, v in (x.split('=', 1) for x in q)}
    r = dict(maker=maker, reviewer=reviewer, look=pairs(look), on_purpose=pairs(on_purpose), parts_note=parts_note, note=note)
    if animal:
        r['animal'] = True
    else:
        check = read(creature / CHECK) or {}
        r.update(sheet_sha256=check.get('sheet_sha256'), model_sha256=check.get('sha256'))
    (creature / RECORD).parent.mkdir(parents=True, exist_ok=True)
    (creature / RECORD).write_text(json.dumps(r, indent=1, ensure_ascii=False), encoding='utf8')
    return missing(creature)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('creature')
    p.add_argument('do', choices=('sign', 'animal', 'check'))
    for k in ('maker', 'reviewer', 'note', 'parts-note'):
        p.add_argument('--' + k, default='')
    p.add_argument('--look', action='append', default=[])
    p.add_argument('--on-purpose', action='append', default=[])
    a = p.parse_args(argv)
    if any('=' not in x for x in a.look + a.on_purpose):
        p.error('--look is point=ok or fault, and what was seen; --on-purpose is part.key=reason')
    left = missing(a.creature) if a.do == 'check' else sign(a.creature, a.maker, a.reviewer, a.look, a.on_purpose, a.parts_note, a.note, a.do == 'animal')
    print('\n'.join(left) or 'the body may go on')
    return 1 if left else 0


if __name__ == '__main__':
    sys.exit(main())
