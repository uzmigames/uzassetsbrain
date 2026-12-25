"""Leaves, flowers and grasses as photographs of single parts lying flat, by GPT: the source of the sheets of twigs of a place (Pipeline/environment/foliage/README.md).
Copy it to Environments/<Place>/Concept/Plants/pictures.py: the pictures are written beside it.
    python pictures.py [name ...]        NAME.png and its record in pictures.json; an existing picture is never overwritten: move it away first. Three requests at once at most: the quota is shared.
GRID says how many parts stand beside and over each other; the cut-out takes them in this order. KEY is the plain ground that is taken away: never a colour of the plant."""
import base64
import concurrent.futures as cf
import hashlib
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3] / 'Pipeline/generation'))
import generators_3d as g                                                    # noqa: E402

HEAD = """Use case: a botanist's scan of single plant parts, the source of cut-out textures for a game.
A flat reproduction photograph from exactly above of {count} SEPARATE plant parts, pressed flat, in a strict grid of {cols} columns and {rows} rows, one part in the middle of each cell. The parts never touch or overlap each other and keep a wide empty margin to each other and to the border.

THE PARTS: {what}

LIGHT: perfectly even, diffuse and shadowless, as in a flatbed scanner. No cast shadow, no shine, no dark side, no depth of field: everything is sharp.
COLOUR: natural, a little dull, as on a cloudy day in the north of Europe; not saturated, not bright emerald.
TRUTH: real plants with fine veins, small bites of insects, a few brown spots and slightly uneven edges; no two parts alike. No drawing, no painting, no stylised or cartoon look, no outline.
GROUND: one perfectly flat, even, pure {key} everywhere, also in every gap and hole of the parts. No texture, no paper, no gradient, no vignette, no text, no labels, no lines of the grid."""

UP = ' Every part stands upright: its stalk at the bottom, its tip at the top.'
KEYS = {'blue': 'blue (0,0,255)', 'green': 'green (0,255,0)', 'magenta': 'magenta (255,0,255)'}
S = {   # name: (aspect, columns, rows, key, words)
    'oak': ('3:2', 4, 2, 'blue', 'eight single leaves of the English oak in summer, seen on their upper side: rounded lobes, a clear pale midrib, a very short stalk; six middle green, one darker, one with yellowing edges.' + UP),
    'apple': ('3:2', 4, 2, 'blue', 'eight single leaves of an old apple tree in summer, seen on their upper side: oval with a short point, finely toothed edge, pale midrib, a stalk a quarter as long as the leaf; dull middle green, one paler.' + UP),
    'linden': ('3:2', 4, 2, 'blue', 'eight single leaves of the small-leaved linden in summer, seen on their upper side: heart-shaped with a short point, toothed edge, veins that fan out from the stalk, a thin stalk half as long as the leaf; middle green, two paler.' + UP),
    'ivy': ('3:2', 4, 2, 'blue', 'eight single leaves of common ivy, seen on their upper side: five with three or five pointed lobes, three younger ones smaller and simpler; dark leathery green with a net of pale veins, a thin stalk.' + UP),
    'spruce': ('3:2', 3, 1, 'blue', 'three flat side twigs of the Norway spruce, each filling its cell from bottom to top: a thin brown twig with three or four pairs of shorter side twigs, all of them densely set with short dark green needles; tips a little paler.' + UP),
    'grasses': ('3:2', 8, 1, 'blue', 'eight tall narrow parts of meadow grasses, each filling its cell from bottom to top: four single long blades of grass, straight, narrow, pointed, with fine parallel veins, two green, one yellow-green, one dry at the tip; then four '
                'flowering stems, each one a thin straight stalk with its head at the top: a timothy grass, a loose meadow grass panicle, a cocksfoot, an ear of wild barley.' + UP),
    'herbs': ('3:2', 4, 2, 'blue', 'in the upper row two fronds of the male fern, a dandelion leaf with deep teeth, a long plantain leaf with parallel veins; in the lower row a white clover leaf of three round leaflets on a thin stalk, a wild strawberry leaf of three '
              'toothed leaflets, a dock leaf with a wavy edge and a red midrib, a yarrow leaf cut very fine.' + UP),
    'flowers': ('3:2', 4, 2, 'green', 'eight open flower heads of a meadow without any stalk or green leaf, each seen straight from the front, round, filling its cell: in the upper row two red corn poppies with black middle, two ox-eye daisies with white petals and yellow middle; in the '
                'lower row two blue cornflowers, one yellow buttercup of five petals, one yellow dandelion flower.'),
    'blossom': ('3:2', 4, 2, 'green', 'in the upper row four open blossoms of an apple tree seen straight from the front, five separate white petals flushed with pink, yellow stamens, no leaves; in the lower row two small round clusters of white hawthorn blossom seen from the front, one '
                'ripe small apple, red on yellow with a short stalk, seen from the side, one elder umbel of many tiny cream flowers seen from the front.'),
}


def run(name):
    out, (aspect, cols, rows, key, what) = HERE / f'{name}.png', S[name]
    if out.exists():
        return name, None
    prompt = HEAD.format(count=cols * rows, cols=cols, rows=rows, what=what, key=KEYS[key])
    body = {'n': 1, 'size': g.SIZES[aspect], 'quality': 'high', 'background': 'opaque', 'output_format': 'png', 'model': g.GPT_IMAGE, 'prompt': prompt}
    t, error = time.time(), ''
    for _ in range(3):                                                       # the router sometimes answers without a picture
        try:
            j = g.http('POST', g.key('NINEROUTER_BASE_URL').rstrip('/') + '/images/generations', {'Authorization': f"Bearer {g.key('NINEROUTER_API_KEY')}", 'Content-Type': 'application/json'}, json.dumps(body).encode(), timeout=600)
            raw = base64.b64decode(j['data'][0]['b64_json'])
        except (SystemExit, OSError, KeyError, IndexError, TypeError, ValueError) as e:
            error = str(e)[:300]
            time.sleep(8)
            continue
        out.write_bytes(raw)
        return name, {'model': g.GPT_IMAGE, 'grid': [cols, rows], 'key': key, 'seconds': round(time.time() - t, 1), 'sha256': hashlib.sha256(raw).hexdigest(), 'prompt': prompt}
    return name, {'error': error}


if __name__ == '__main__':
    record = HERE / 'pictures.json'
    with cf.ThreadPoolExecutor(3) as pool:
        for job in cf.as_completed([pool.submit(run, n) for n in sys.argv[1:] or S]):
            name, rec = job.result()
            print(name, 'kept' if rec is None else rec.get('error') or f"{rec['seconds']} s", flush=True)
            if rec and 'error' not in rec:
                book = json.loads(record.read_text(encoding='utf8')) if record.exists() else {}
                record.write_text(json.dumps({**book, name: rec}, indent=1), encoding='utf8')
