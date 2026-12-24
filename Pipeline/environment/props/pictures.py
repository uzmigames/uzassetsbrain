"""The pictures of the props, by GPT: one object each, for the generator of the high (Pipeline/generation/local3d/make_props.py). They are shown to the owner before anything is generated from them.
    PROPS_HOME=<biome> python pictures.py [--codex] [Name ...]       Concept/Props/NAME.png and its record; an existing picture is never overwritten: move it away first
    PROPS_HOME=<biome> python pictures.py --id [--codex] [Name ...]  NAME-ID.png from the finished picture, for a piece of several substances: every substance one flat colour (props_id.INK)
    PROPS_HOME=<biome> python pictures.py --sheet [OUT.jpg]          all pictures side by side with their names and sizes, to show them
--codex: the image tool inside Codex, one session for each picture, for when the 9Router is down.

Tables of the biome: PICTURES = {name: (format '1:1', '2:3' upright or '3:2' lying, reference, 'what it is')}. The reference is an approved picture of the place in Concept/, for materials and mood, or the name
of a finished piece: then the new one is its sister (same quarry, same age, no stone in the same place), which stops a wall that stands many times from repeating before the eye.
SETTING: a few words for where the objects come from. MEANS: {substance: what is meant by it on the map of colours}, for what is not in the list below."""
import concurrent.futures as cf
import hashlib
import json
import subprocess
import sys
import time

from prop_home import HERE, HOME, ROOT, table
from props import P
from props_id import INK

sys.path.insert(0, str(ROOT / 'Pipeline/generation'))
PICS, PICTURES, SETTING = HOME / 'Concept/Props', table('PICTURES', {}), table('SETTING', 'a real old place')
SETTINGS = {'n': 1, 'quality': 'high', 'background': 'opaque', 'output_format': 'png'}

HEAD = """Use case: source photograph for a photogrammetry-grade image-to-3D reconstruction.
A museum-archive photograph of ONE REAL, FULL-SIZE object from {setting}, set alone on a plain background. The attached picture shows the place it comes from: take ONLY its materials, its age and its mood, not its light and not its camera.

OBJECT: {what}

REALISM RULES (most important):
- true construction and true dimensions, as a carpenter, smith or mason makes them by hand; timber with grain, checks and worn edges, split and hewn, not planed; iron as thin as a smith makes it; field stones as they come from the ground;
- everything a little crooked and asymmetric, no two parts equal, worn and repaired where use and weather really cause it;
- dense fine relief at every scale down to the millimetre.
FORBIDDEN: stylised, cartoon, toy, miniature, clay or game-asset look; chunky or inflated proportions; fat rounded bevels; oversized nails or rivets; decoration; smooth plastic surfaces; cracks drawn as neat lines; perfect symmetry.

VIEW: 85 mm lens or longer, camera slightly above, about 12 degrees down, the object turned slightly so that its front and one side are visible. It is complete, fills the frame as much as it can and keeps clear of every border: at least a twentieth of the picture stays free on each side. Flat underneath, ONE connected body, nothing loose, nothing floating. Large soft light from the upper left, open shadows, every surface readable, deep focus, very sharp. Plain light grey seamless background, no floor line, no pedestal, no second object. Dry, no fire, no smoke, no person, no animal. No text, label, logo, watermark or border.
"""
SISTER = """

The SECOND picture shows the sister of this piece, which exists already and will stand right beside it: the same quarry, the same place, the same age. Take from it the size, the material, the colours, the weathering, the view and the plain ground. But this is ANOTHER piece: no stone, board, stain, crack or tuft of moss in the same place or of the same shape. It stands many times in one place, so it is quiet: nothing on it that the eye would find again at once."""
ID = """Turn the attached photograph into a flat COLOUR-ID MAP of its materials, like a segmentation mask.
Keep the camera, the framing, the size and the position of the object and of every small part EXACTLY as in the photograph: the map must lie on the photograph pixel for pixel. Do not move, straighten, simplify, add or remove anything.
Every pixel of the object gets the flat pure colour of its material and nothing else: no shading, no light, no texture, no outline, no gradient, no antialiasing halo, no cast shadow. Small parts keep their own colour with crisp borders. The background is one flat mid grey (128,128,128), also where it shows through gaps.
Colours:
{colours}
Use only these colours. No text, no legend, no border."""
NAMES = {(255, 0, 0): 'pure red', (0, 255, 0): 'pure green', (0, 0, 255): 'pure blue', (255, 255, 0): 'pure yellow', (255, 0, 255): 'pure magenta', (0, 255, 255): 'pure cyan', (255, 128, 0): 'orange', (128, 0, 255): 'violet', (128, 64, 0): 'brown',
         (255, 255, 255): 'pure white', (0, 100, 0): 'dark green'}
MEANS = table('MEANS', {
    'iron': 'everything of iron: bands, hinges, nails, tyres, rings, blades, pots', 'wood': 'everything of wood: beams, boards, posts, handles, shingles', 'timber': 'everything of wood: beams, boards, posts, handles, shingles', 'stone': 'all bare stone',
    'fieldstone': 'all bare stone', 'rope': 'ropes and cords', 'cloth': 'linen, canvas, wool and sacking', 'linen': 'linen, canvas, wool and sacking', 'clay': 'clay vessels', 'straw': 'straw, reed and hay', 'moss': 'only the thick cushions of green moss, not thin stains',
    'plaster': 'the lime plaster and the clay under it', 'wattle': 'the woven rods', 'leaf': 'leaves, herbs and stalks', 'bark': 'the bark', 'horn': 'everything of horn', 'soil': 'the earth at the foot', 'bone': 'bones and teeth', 'wax': 'candles and wax',
    'coal': 'coals and burnt wood', 'bronze': 'everything of bronze and brass', 'paper': 'paper and parchment'})


def colours(mats):
    """The lines of the prompt that say which flat colour each substance gets."""
    return '\n'.join(f'- {NAMES.get(tuple(INK[m]), "the colour")} ({",".join(map(str, INK[m]))}): {MEANS.get(m, "everything of " + m)};' for m in mats.split())


def by_codex(prompt, refs, out, size):
    """The image tool inside Codex, on the same ChatGPT account; it writes only this one file."""
    brief = HOME / 'Temp/codex' / out.stem / 'brief.md'
    brief.parent.mkdir(parents=True, exist_ok=True)
    brief.write_text(f"""Make exactly ONE image with the built-in image generation tool, {size}, high quality{', with the attached images as its references' if refs else ''}.
Give the tool the text between the two marker lines word for word. Then copy the PNG it returns, unchanged, to
`{out.as_posix()}` and stop. Read no project file, write no other file, make no second image and no edit.
If the copy is refused, print the full path of the PNG and stop.

=== PROMPT ===
{prompt}
=== END ===
""", encoding='utf-8', newline='\n')
    call = [sys.executable, str(ROOT / 'Pipeline/mcp/codex_run.py'), '--scope', str(out.parent), '--prompt', str(brief), '--image-gen', '--timeout-min', '10']
    done = subprocess.run(call + [x for r in refs for x in ('--image', str(r))], capture_output=True, text=True, encoding='utf-8', errors='replace')
    return None if out.exists() else f'no image, exit {done.returncode}: {(done.stdout + done.stderr)[-400:]}'


def by_router(prompt, refs, out, size, tries=3):
    """The local 9Router; it sometimes answers without a picture, so it is asked again."""
    import base64
    import generators_3d as g
    body = json.dumps({**SETTINGS, 'size': size, 'model': g.GPT_IMAGE, 'prompt': prompt, 'images': [g.data_uri(r) for r in refs]}).encode()
    error = None
    for k in range(tries):
        try:
            j = g.http('POST', g.key('NINEROUTER_BASE_URL').rstrip('/') + '/images/generations', {'Authorization': f"Bearer {g.key('NINEROUTER_API_KEY')}", 'Content-Type': 'application/json'}, body, timeout=600)
        except (SystemExit, OSError) as e:
            error = str(e)[:400]
        else:
            item = ((j.get('data') if isinstance(j, dict) else None) or [{}])[0]
            if item.get('b64_json'):
                out.write_bytes(base64.b64decode(item['b64_json']))
                return None
            error = 'no image: ' + str(j)[:300]
        if k < tries - 1:
            time.sleep(20)
    return error


def order(name, id_=False, codex=False):
    import generators_3d as g
    aspect, ref, what = PICTURES[name]
    out = PICS / (f'{name}-ID.png' if id_ else f'{name}.png')
    if out.exists():
        return {'name': out.name, 'error': 'exists, not overwritten'}
    PICS.mkdir(parents=True, exist_ok=True)
    if id_:
        prompt, refs = ID.format(colours=colours(P[name][5])), [PICS / f'{name}.png']
    else:
        prompt, refs = HEAD.format(setting=SETTING, what=what).strip(), [HOME / 'Concept' / ref]
        if ref in PICTURES:
            prompt, refs = prompt + SISTER, [HOME / 'Concept' / PICTURES[ref][1], PICS / f'{ref}.png']
    t, size = time.time(), g.SIZES[aspect]
    if error := (by_codex if codex else by_router)(prompt, refs, out, size):
        return {'name': out.name, 'error': error}
    how = 'the image tool inside Codex' if codex else f'the local 9Router, model `{g.GPT_IMAGE}`, {size}'
    out.with_suffix('.prompt.md').write_text(f'# {out.name}\n\n- Tool: {how}.\n- Input: {", ".join(f"`{r.name}`" for r in refs)}.\n- Output: SHA-256 `{hashlib.sha256(out.read_bytes()).hexdigest()}`, as returned.\n\n```text\n{prompt}\n```\n', encoding='utf-8', newline='\n')
    return {'name': out.name, 'seconds': round(time.time() - t)}


def sheet(out):
    from PIL import Image, ImageDraw, ImageFont
    have = [n for n in PICTURES if (PICS / f'{n}.png').exists()]
    c, s = min(9, max(len(have), 1)), 300
    im = Image.new('RGB', (c * s, max(-(-len(have) // c), 1) * (s + 26)), (24, 25, 27))
    d, font = ImageDraw.Draw(im), ImageFont.load_default(18)
    for i, n in enumerate(have):
        p = Image.open(PICS / f'{n}.png').convert('RGB')
        p.thumbnail((s - 6, s - 6))
        x, y = i % c * s, i // c * (s + 26)
        im.paste(p, (x + (s - p.width) // 2, y + 26 + (s - p.height) // 2))
        d.text((x + 6, y + 4), f'{n}  {P[n][3]:g} m' if n in P else n, fill=(230, 230, 230), font=font)
    im.save(out, quality=88)
    print(len(have), 'of', len(PICTURES), out)


if __name__ == '__main__':
    flags, names = {a for a in sys.argv[1:] if a.startswith('--')}, [a for a in sys.argv[1:] if not a.startswith('--')]
    if '--sheet' in flags:
        sheet(names[0] if names else PICS / 'Sheet.jpg')
    else:
        id_ = '--id' in flags
        todo = names or [n for n in PICTURES if not id_ or (n in P and ' ' in P[n][5] and (PICS / f'{n}.png').exists())]
        todo = [n for n in todo if not (PICS / (f'{n}-ID.png' if id_ else f'{n}.png')).exists()]
        with cf.ThreadPoolExecutor(3) as ex:                                    # three at once: the quota of the account is shared
            for f in cf.as_completed([ex.submit(order, n, id_, '--codex' in flags) for n in todo]):
                print(json.dumps(f.result()), flush=True)
