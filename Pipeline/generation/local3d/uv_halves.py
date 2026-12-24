"""A long thin piece (a beam, a board) unwraps into one strip that leaves the sheet empty: its largest part is made into two across the long axis until the sheet is used.
A part whose triangles lie on one another in the sheet is made into two in the same way, until none does.
    PROPS_HOME=<biome> python uv_halves.py NAME ...          after prop_low.py stopped at uv with "used is ..." or "overlapping_pairs is ..."; ends with an error if a piece still fails
Called by make_props.py. The halves, the seams and the checks are those of prop_uv.py."""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'environment/props'))
from prop_home import HOME  # noqa: E402
import prop_uv  # noqa: E402

bad = []
for name in sys.argv[1:]:
    D = HOME / f'Props/{name}/Project'
    for _ in range(4):
        log = D / 'uv/uv.log'
        said = log.read_text(encoding='utf8') if log.is_file() else ''
        if (D / 'packed.npz').is_file() or not (D / 'low.npz').is_file() or not ('used is' in said or 'overlapping_pairs is' in said):
            break
        z = dict(np.load(D / 'low.npz'))
        t = z['co'][z['tri']]
        area = np.bincount(z['part'], np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1), len(z['names']))
        over = json.JSONDecoder().raw_decode(said[said.index('\n{') + 1:])[0]['sheet']['overlap_samples'] if 'overlapping_pairs is' in said else []
        cut = sorted({int(z['part'][i]) for pair in over for i in pair}, reverse=True) or [int(area.argmax())]
        for k in cut:
            z, n = prop_uv.halves(z, k)
            if over and n == 1:                                                 # too small to be halved: the face that lies on the most others gets an island of its own
                here = [i for pair in over for i in pair if z['part'][i] == k]
                z['part'][max(set(here), key=here.count)] = len(z['names'])
                z['names'], n = np.append(z['names'], f'{str(z["names"][k]).split("h")[0]}h{len(z["names"])}x'), 2
                if len(z['mat']) == len(z['names']) - 1:
                    z['mat'] = np.append(z['mat'], z['mat'][k])
        np.savez(D / 'low.npz', **z)
        print(f'{name}: {"overlapping parts" if over else "the largest part"} {cut} in {n};', prop_uv.one(name), flush=True)
    if not (D / 'packed.npz').is_file():
        bad.append(name)
sys.exit(f'still without UV: {", ".join(bad)}' if bad else 0)
