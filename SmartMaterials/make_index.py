"""The index of the library in README.md, written from every <Theme>/<Name>/material.json: by kind of surface, then one table per theme.
  python SmartMaterials/make_index.py            rewrites the text between the two index marks of README.md
  python SmartMaterials/make_index.py --check    writes nothing; exit 1 when the index is out of date
The kind is "group" in material.json; without it a material is listed under "Other". find(name) gives its folder in whatever theme it is."""
import json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
README = HERE / 'README.md'
START, END = '<!-- index: written by make_index.py, do not edit by hand -->', '<!-- end of index -->'
GROUPS = ['Skin and hide', 'Membranes and wings', 'Flesh and mouth', 'Teeth, horn and claws', 'Plates, shell and crust', 'Metal', 'Wood', 'Stone', 'Cloth and leather', 'Glow', 'Other']


def find(name):
    found = sorted(HERE.glob(f'*/{name}/material.json'))
    if len(found) != 1:
        raise SystemExit(f'{name}: ' + (f"in more than one theme: {', '.join(f.parts[-3] for f in found)}" if found else 'no SmartMaterials/<Theme>/' + name + '/material.json'))
    return found[0].parent


def link(m):
    return f"[`{m['name']}`]({m['theme']}/{m['name']}/material.json)"


def row(m):
    cells = [link(m), m['kind'], m['use'], m.get('not_for') or '-', ', '.join(f'`{s}`' for s in m['slots']) or 'none', m['status']]
    return '| ' + ' | '.join(c.replace('|', '\\|') for c in cells) + ' |'


def details(m):
    picture = f"{m['theme']}/{m['name']}/preview.png"
    lines = [f"#### {m['name']}", '', f"{m['title']}. {len(m['layers'])} layers{f', [picture]({picture})' if (HERE / picture).exists() else ''}. For the region {m['region']}; "
             f"the sizes in cm fit a model of {m['extent_cm'] / 100:.1f} m.", '']
    swatches = sorted({x['swatch'] for x in m['layers'] if x.get('swatch')})
    if swatches:
        lines.append('- **Swatches to make:** ' + ', '.join(f'`{s}`' for s in swatches))
    if m.get('starts_from'):
        lines.append(f"- **Starts from:** {m['starts_from']}")
    if m.get('note'):
        lines.append(f"- **Take care:** {m['note']}")
    lines += [f'- **Mask `{k}`:** {v}' for k, v in m['slots'].items()]
    lines += [f'- **Variant, {k}:** {v}' for k, v in m.get('variants', {}).items()]
    if m['left_out']:
        lines.append('- **Black in the `.uzp` and in the picture, still in `material.json`:** ' + ', '.join(m['left_out']))
    return lines + ([''] if lines[-1] else [])


def index():
    loose = [f.parent.name for f in HERE.glob('*/material.json')]
    if loose:
        raise SystemExit('not in a theme folder (README.md, "Where a new material goes"): ' + ', '.join(loose))
    themes, kinds = {}, {g: [] for g in GROUPS}
    for f in sorted(HERE.glob('*/*/material.json')):
        m = json.loads(f.read_text(encoding='utf-8'))
        find(f.parent.name)
        report = f.with_name('uzp-report.json')
        m['left_out'] = [x['layer'] for x in json.loads(report.read_text(encoding='utf-8'))['left_out']] if report.exists() else []
        kind = m.get('group')
        m['theme'], m['kind'] = f.parts[-3], kind if kind in kinds else 'Other'
        themes.setdefault(m['theme'], []).append(m)
        kinds[m['kind']].append(m)
    out = [START, '', '### By kind of surface', '', '| Kind | Materials (theme) |', '|---|---|']
    out += [f'| {k} | ' + ', '.join(f"{link(m)} ({m['theme']})" for m in materials) + ' |' for k, materials in kinds.items() if materials] + ['']
    for theme, materials in themes.items():
        materials.sort(key=lambda m: GROUPS.index(m['kind']))
        out += [f'### {theme}', '', '| Material | Kind | Use it for | Not for (use instead) | Masks the creature gives | Status |', '|---|---|---|---|---|---|', *map(row, materials), '']
    out += ['### Details', '']
    for materials in themes.values():
        for m in materials:
            out += details(m)
    return '\n'.join(out + [END])


def main(check=False):
    raw = README.read_bytes().decode('utf-8')
    text = raw.replace('\r\n', '\n')
    before, rest = text.split(START)
    new = before + index() + rest.split(END)[1]
    if check:
        print('index up to date' if new == text else 'index out of date: python SmartMaterials/make_index.py')
        return int(new != text)
    README.write_bytes((new.replace('\n', '\r\n') if '\r\n' in raw else new).encode('utf-8'))
    print(f"index written: {new.count('#### ')} materials")
    return 0


if __name__ == '__main__':
    sys.exit(main('--check' in sys.argv[1:]))
