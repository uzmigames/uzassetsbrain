"""Checks every bake stage shares: whether an exported map holds anything (map_varies), and the high beside the low as one labelled picture with the relief of each (compose_pair)."""


def map_varies(path, tangent=False):
    """False for an empty export: a constant map (all-zero AO, a flat 128/128/255 normal) over a sampled grid. With
    tangent, the covered texels must also read as a tangent-space normal (blue above 140 on 90 % of them): a
    world-space normal varies as well and spans every blue value."""
    import numpy as np
    from PIL import Image
    with Image.open(path) as image:
        a = np.asarray(image)[::8, ::8].astype(np.float64)
    if a.reshape(-1, a.shape[-1] if a.ndim == 3 else 1).std(0).max() <= 1.0:
        return False
    if not tangent:
        return True
    covered = a[a.max(-1) > 0]
    return bool(np.percentile(covered[:, 2], 10) > 140)


def relief(gray, mask):
    """Mean absolute Laplacian of the grey render over the subject: how much small-scale relief the light shows."""
    import numpy as np
    lap = np.abs(4 * gray[1:-1, 1:-1] - gray[:-2, 1:-1] - gray[2:, 1:-1] - gray[1:-1, :-2] - gray[1:-1, 2:])
    m = mask[1:-1, 1:-1] & mask[:-2, 1:-1] & mask[2:, 1:-1] & mask[1:-1, :-2] & mask[1:-1, 2:]
    return float(lap[m].mean()) if m.any() else 0.0


def compose_pair(high_png, low_png, path, labels=('HIGH (clay, no maps)', 'LOW + baked Normal and AO; outline = low geometry from low_uv')):
    """The two renders side by side, labelled, and the relief of each over the pixels both cover (background = the
    corner colour). Returns {'relief_high', 'relief_low', 'relief_ratio'}."""
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont
    images = [Image.open(x).convert('RGB') for x in (high_png, low_png)]
    grays = [np.asarray(im.convert('L'), dtype=np.float32) for im in images]
    masks = [np.abs(g - g[0, 0]) > 6 for g in grays]
    both = masks[0] & masks[1]
    values = [relief(g, both) for g in grays]
    w, h = images[0].size
    board = Image.new('RGB', (2 * w, h + 48), (255, 255, 255))
    draw = ImageDraw.Draw(board)
    for i, (im, label) in enumerate(zip(images, labels)):
        board.paste(im, (i * w, 48))
        draw.text((i * w + 12, 8), label, fill=(0, 0, 0), font=ImageFont.load_default(size=30))
    board.save(path)
    return {'relief_high': round(values[0], 3), 'relief_low': round(values[1], 3),
            'relief_ratio': round(values[1] / values[0], 3) if values[0] else None}
