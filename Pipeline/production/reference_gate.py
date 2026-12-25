"""Character design references prerequisite, independent of rig-derived rest concepts."""
import hashlib
import json
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

CHECKLIST = """Judge MODELING READINESS, not final surface perfection.
The reference must define identity, silhouette, proportions, anatomical structure,
required views and equipment construction well enough to build the model.
Minor generated wrinkles, pore distribution, skin grain, hue and light differences
are authoring targets, not modeling blockers when construction is clear.
A failure must name the visible region, source evidence, blocked modeling operation
and smallest necessary correction. Do not demand unanimity on aesthetic preferences.
Explicit owner approval governs the named design; do not reopen the same artistic
dispute. A new demonstrated structural defect can still block. No missing evidence
or technical requirement is waived, and later 3D/UV/bake/paint/rig gates stay unchanged.
Review the canonical concept, equipped design views, anatomy front/back/side,
isolated garment/hard-part references and placement/side metadata as one production contract.
Views must define the same character and coherent buildable proportions, construction and scale.
Anatomy views are authored design references, not rig-derived concept_rest substitutes.
Follow the contract's anatomy_scope: omitted or full_body means full-body design views.
For visible_regions with head_neck and hands, anatomy front/back/side are head/neck views;
judge visible head/neck and hands with concealed overlap. When hand_extent declares
exposed distal forearms, the hand references must continue through the visible wrists
and distal forearms to the sleeve cuffs, with the declared concealed cuff overlap.
The matched arm_coverage_exception identifies the cuff garments: covered_regions.arms
then means the covered remainder, not that the entire arms are hidden. Without that
extension, judge wrist-only scope against the equipped views; exposed forearms cannot
be omitted. Garments cover the other declared regions. Do not demand a naked full body or
hidden hips: a complete rig skeleton does not require a complete body mesh. Verify
coverage against equipped views; visible anatomy cannot be omitted under this exception.
Each garment and hard part has an isolated usable reference and explicit placement and side.
Body and equipment are separated before 3D. Face and front/back hand details are sufficient
for MetaHuman facial construction and hand anatomy. Equipment references contain no fused
body or unwanted lining, include equipped placement, and retain reusable source construction
and attachment/pivot metadata. Player fitting, variants, rig integration and export packages
are deferred until owner direction; they are not reference prerequisites. A permanently
equipped monster targets one combined delivery mesh and one or few compatible materials,
while preserving separate editable sources and necessary shader behavior. This delivery
target never requires fusing equipment into source anatomy or lowering authoring quality.
The contract defines scale and construction, separate eyes/teeth/nails/hair where applicable,
the game-ready texture budget (one texture set per piece, no density floor), role-appropriate face density and a hair
representation.
Do not accept arbitrary generated sheets, inconsistent hidden-view guesses, unresolved
construction, or blank/irrelevant pictures merely because files and metadata exist.
All modeling-readiness checklist items must pass before 3D production begins,
unless the runner records the owner's verified explicit authorization to proceed.
That authorization is owner modeling readiness, never a fabricated panel pass."""


def evidence_requirements(labels):
    """Compact fixed checks; each batch also checks its contract against its views."""
    checks = {'canonical': 'target', 'equipped': 'coverage', 'anatomy': 'anatomy',
              'details': 'detail', 'piece': 'construction'}
    result = [{'label': 'contract', 'check': 'scope_construction'}]
    for label in labels:
        prefix = label.split(':', 1)[0]
        if prefix not in checks:
            raise ValueError(f'Unknown reference evidence label: {label}')
        result.append({'label': label, 'check': checks[prefix]})
    return result


def validate_evidence(vote, labels):
    """Reject evidence-free PASS; observation truth still requires visual review."""
    expected = {(r['label'], r['check']) for r in evidence_requirements(labels)}
    records = vote.get('checked') if isinstance(vote, dict) else None
    if not isinstance(records, list):
        return ['missing per-item checked evidence']
    seen = set()
    for record in records:
        if not isinstance(record, dict) or set(record) != {'label', 'check', 'observation'}:
            return ['invalid checked evidence record']
        if not all(isinstance(record[k], str) for k in record):
            return ['checked evidence fields must be strings']
        key = (record['label'], record['check'])
        observation = record['observation'].strip()
        if key not in expected or key in seen:
            return ['unknown or duplicate image/check evidence']
        if len(observation) < 12 or observation.lower().strip('.! ') in {
                'all checks pass', 'matches reference', 'no differences', 'looks correct', 'checked and passed'}:
            return [f'{key[0]}: specific visible observation required']
        seen.add(key)
    missing = expected - seen
    return ['missing image/check evidence: ' + ', '.join(f'{a}/{b}' for a, b in sorted(missing))] if missing else []


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def pixels_sha(path):
    """Hash of the picture itself: the same for two files that hold the same pixels."""
    with Image.open(path) as image:
        image.load()
        pixels = image.convert('RGBA')
        return hashlib.sha256(str(pixels.size).encode() + pixels.tobytes()).hexdigest()


def review_proxies(package, directory, raw_budget=2_500_000):
    """Keep originals immutable; label 1024px JPEG views and bound each request's image payload.

    At most 3.34 MB after base64, leaving over 0.66 MB for shared rules and JSON.
    Split into canonical-anchored batches instead of destroying face/hand detail.
    """
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    mapping = []
    for index, (label, source) in enumerate(zip(package['labels'], package['images'])):
        source = Path(source)
        expected = package['hashes'][str(source.relative_to(Path(package['creature'])))]
        if sha(source) != expected:
            raise ValueError('reference changed before making review proxies')
        with Image.open(source) as image:
            view = ImageOps.exif_transpose(image).convert('RGB')
            view.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
            canvas = Image.new('RGB', (max(320, view.width), view.height + 42), 'white')
            canvas.paste(view, ((canvas.width - view.width) // 2, 42))
            ImageDraw.Draw(canvas).text((8, 9), label, fill='black', font=ImageFont.load_default(size=18))
            proxy = directory / f'{index:03d}.jpg'
            canvas.save(proxy, 'JPEG', quality=85, optimize=True)
        if sha(source) != expected:
            raise ValueError('reference changed while making review proxies')
        if proxy.stat().st_size > raw_budget // 2:
            raise ValueError(f'{label}: review proxy exceeds per-image budget')
        mapping.append({'label': label, 'source': str(source), 'source_sha256': expected,
                        'proxy': str(proxy), 'proxy_sha256': sha(proxy), 'bytes': proxy.stat().st_size})
    canonical, *views = mapping
    anatomy = [item for item in views if item['label'].startswith('anatomy:')]
    groups = ([anatomy] if anatomy else []) + [[item] for item in views if not item['label'].startswith('anatomy:')]
    batches, current, size = [], [canonical], canonical['bytes']
    for group in groups:
        group_bytes = sum(item['bytes'] for item in group)
        if canonical['bytes'] + group_bytes > raw_budget:
            raise ValueError('coherent anatomy review group exceeds transport budget; cannot split its three views')
        if size + group_bytes > raw_budget:
            batches.append(current)
            current, size = [canonical], canonical['bytes']
        current.extend(group)
        size += group_bytes
    if len(current) > 1 or not batches:
        batches.append(current)
    record = {'schema': 'reference-review-proxies-v1', 'raw_budget': raw_budget, 'mapping': mapping,
              'batches': [{'images': [item['proxy'] for item in batch], 'labels': [item['label'] for item in batch],
                           'raw_bytes': sum(item['bytes'] for item in batch),
                           'base64_bytes': sum(4 * ((item['bytes'] + 2) // 3) for item in batch)} for batch in batches]}
    (directory / 'mapping.json').write_text(json.dumps(record, indent=2) + '\n', encoding='utf8')
    return record


HUMANOID_DETAILS = ('face', 'hand_front', 'hand_back')


def validate(creature, manifest_path, canonical_path, pieces, required_details=HUMANOID_DETAILS, whole_character=False):
    """required_details: the detail views the recipe's archetype needs (recipe `reference_details`; humanoid default).
    whole_character: route C (one whole-character generation); an anatomy view may be the same file as the equipped
    view of the same name, since the worn A-pose views are the only anatomy authority."""
    creature = Path(creature).resolve()
    concept = (creature / 'Concept').resolve()

    def contained(value):
        if not isinstance(value, str) or not value:
            raise ValueError('reference paths must be nonempty strings')
        path = (creature / value).resolve()
        if not path.is_relative_to(concept) or not path.is_file():
            raise ValueError(f'reference must exist inside Concept/: {value}')
        return path

    manifest = contained(str(manifest_path))
    data = json.loads(manifest.read_text(encoding='utf8'))
    if not isinstance(data, dict) or data.get('schema') != 'reference-package-v1':
        raise ValueError('expected reference-package-v1')
    canonical = contained(data.get('canonical'))
    if canonical != Path(canonical_path).resolve():
        raise ValueError('package canonical differs from initialized canonical')
    images = [('canonical', canonical)]
    equipped, anatomy = data.get('equipped'), data.get('anatomy')
    if not isinstance(equipped, dict) or not equipped or not all(isinstance(k, str) and k.strip() for k in equipped):
        raise ValueError('equipped requires named design views')
    if not isinstance(anatomy, dict) or set(anatomy) != {'front', 'back', 'side'}:
        raise ValueError('anatomy requires exactly front, back and side design views')
    for group, views in [('equipped', equipped), ('anatomy', anatomy)]:
        images.extend((f'{group}:{view}', contained(path)) for view, path in views.items())
    details = data.get('details')
    if (not isinstance(details, dict) or not set(required_details) <= set(details)
            or not all(isinstance(k, str) and k.strip() for k in details)):
        raise ValueError(f'details requires {", ".join(required_details)} references; named additional views allowed')
    images.extend((f'details:{view}', contained(path)) for view, path in details.items())
    part_data = data.get('pieces', {})
    required = {p['id'] for p in pieces if p['kind'] in ('garment', 'hard_part')}
    if not isinstance(part_data, dict) or set(part_data) != required:
        raise ValueError('pieces must match every declared garment/hard_part exactly')
    for name, part in part_data.items():
        if not isinstance(part, dict) or not all(isinstance(part.get(k), str) and part[k].strip() for k in ('placement', 'side')):
            raise ValueError(f'{name}: placement and side metadata required')
        images.append((f'piece:{name}', contained(part.get('image'))))
        views = part.get('views', {})
        if not isinstance(views, dict) or not all(isinstance(k, str) and k.strip() for k in views):
            raise ValueError(f'{name}: additional views must have nonempty view names')
        images.extend((f'piece:{name}:{view}', contained(path)) for view, path in views.items())
    contract_path = contained(data.get('contract'))
    contract = json.loads(contract_path.read_text(encoding='utf8'))
    if not isinstance(contract, dict):
        raise ValueError('contract must be a JSON object')
    height = contract.get('height_m')
    if isinstance(height, bool) or not isinstance(height, (int, float)) or not math.isfinite(height) or height <= 0:
        raise ValueError('contract requires positive finite height_m')
    if not isinstance(contract.get('construction'), str) or not contract['construction'].strip():
        raise ValueError('contract requires construction text')
    scope = contract.get('anatomy_scope', {'mode': 'full_body'})
    if not isinstance(scope, dict) or scope.get('mode') not in ('full_body', 'visible_regions'):
        raise ValueError('anatomy_scope mode must be full_body or visible_regions')
    visible_only = scope['mode'] == 'visible_regions'
    if visible_only:
        visible = scope.get('visible_regions')
        if not isinstance(visible, list) or len(visible) != 2 or set(visible) != {'head_neck', 'hands'}:
            raise ValueError('visible_regions requires exactly head_neck and hands')
        coverage = scope.get('covered_regions')
        if not isinstance(coverage, dict) or set(coverage) != {'torso', 'arms', 'pelvis', 'legs', 'feet'}:
            raise ValueError('covered_regions must declare torso, arms, pelvis, legs and feet')
        garments = {p['id'] for p in pieces if p['kind'] == 'garment'}
        for region, ids in coverage.items():
            if (not isinstance(ids, list) or not ids or not all(isinstance(name, str) for name in ids)
                    or len(set(ids)) != len(ids) or not set(ids) <= garments):
                raise ValueError(f'{region}: coverage requires nonempty distinct declared garment IDs')
        extended = 'hand_extent' in scope or 'arm_coverage_exception' in scope
        if extended:
            extent, exception = scope.get('hand_extent'), scope.get('arm_coverage_exception')
            if (not isinstance(extent, dict)
                    or set(extent) != {'includes', 'ends_at', 'concealed_overlap'}
                    or extent.get('includes') != 'exposed_distal_forearms'
                    or extent.get('ends_at') != 'sleeve_cuffs'
                    or not isinstance(extent.get('concealed_overlap'), str)
                    or not extent['concealed_overlap'].strip()):
                raise ValueError('hand_extent requires exposed_distal_forearms to sleeve_cuffs and concealed_overlap text')
            if (not isinstance(exception, dict)
                    or set(exception) != {'exposed_region', 'included_in', 'cuff_garments'}
                    or exception.get('exposed_region') != 'distal_forearms'
                    or exception.get('included_in') != 'hands'):
                raise ValueError('arm_coverage_exception must match distal_forearms included in hands')
            cuffs = exception['cuff_garments']
            if (not isinstance(cuffs, list) or not cuffs
                    or not all(isinstance(name, str) for name in cuffs)
                    or len(set(cuffs)) != len(cuffs)
                    or not set(cuffs) <= set(coverage['arms'])):
                raise ValueError('cuff_garments requires distinct declared arm-covering garments')
    aliases = {('anatomy:front', 'details:face'), ('anatomy:side', 'details:face_profile')}
    seen, hashes = {}, {str(manifest.relative_to(creature)): sha(manifest), str(contract_path.relative_to(creature)): sha(contract_path)}
    for label, path in images:
        content = pixels_sha(path)
        # A visible head view may also be its face detail, but only as the exact same file.
        previous = seen.get(content)
        if previous:
            previous_label, previous_path = previous
            canonical_alias = previous_label == 'canonical' and label.startswith('equipped:')
            head_alias = visible_only and (previous_label, label) in aliases and previous_path == path
            whole_alias = (whole_character and previous_path == path and previous_label.startswith('equipped:')
                           and label == 'anatomy:' + previous_label.split(':', 1)[1])
            if not (canonical_alias or head_alias or whole_alias):
                raise ValueError(f'duplicate image content: {label} and {previous_label}')
        seen[content] = (label, path)
        hashes[str(path.relative_to(creature))] = sha(path)
    return {'creature': str(creature), 'manifest': str(manifest.relative_to(creature)), 'hashes': hashes,
            'images': [str(path) for _, path in images], 'labels': [label for label, _ in images],
            'contract': contract, 'package': data}
