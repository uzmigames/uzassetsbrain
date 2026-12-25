"""The lean review of a new model.

Measured before the change, on 9 creatures: 17 reviews of the high, 17 failures, 8 highs that then went on as they
were; the old prompt said "Any difference visible fails. In doubt, fail.", and 13 of the 17 failures named something that
was not a defect of the model (a missing picture, a count that was not sent, the scale of a board, a malformed answer).

For every recipe with "reviews": "lean", whatever review its stages still carry:
- two reviews only: the high (stage source) and the painted model (stage paint), one reviewer, one round each;
- only two reasons fail: it breaks the low or the rig, or it is not the creature of the concept at game distance;
- everything else, doubt and missing evidence included, is a note; an unreadable answer is no verdict and is asked again;
- a failed review orders one repair of at most three points; the repaired attempt closes the stage without a second review;
- the engine stage passes by its automatic gates and the producer's own look."""
import json

try:
    from .stage_review_evidence import EvidenceError, _decode, _nonblank
except ImportError:
    from stage_review_evidence import EvidenceError, _decode, _nonblank

REVIEWERS = ['claude-fable-5-2']
MAX_BLOCKING = 3
REPAIR_MINUTES = 30

BREAKS = {
    'source': 'It breaks the low or the rig: a hole or an open shell, a main part missing or doubled, or parts melted '
              'together that must move or be separate (limbs, fingers, jaw, tentacles, ribs).',
    'paint': 'It breaks the delivery: an unpainted region, a material on the wrong part, a visible seam, stretch or bake '
             'error over a large area.'}
DISTANCE = {
    'source': 'At game distance (the whole creature in view, as in a third-person or top-down game) it is no longer the '
              'creature of the concept: a main shape is wrong or missing, thick forms became needles or threads, or the '
              'proportions are plainly another creature.',
    'paint': 'At game distance it is no longer the look of the concept: main colours or materials plainly wrong, or flat '
             'paint where the concept shows wet flesh, burnt crust, bone or metal.'}


def applies(recipe):
    return recipe.get('reviews') == 'lean'


def failed_review(history):
    """The completed failing verdict of this stage's current history, or None."""
    return next((e for e in reversed(history) if e['action'] == 'review' and e['data'].get('passed') is False
                 and not e['data'].get('infrastructure')
                 and any(v.get('differences') for v in e['data'].get('verdicts', {}).values())), None)


def spec(recipe, definition, history, refs):
    """The review this stage still owes under the lean way (None: none). Outside it, the review of the recipe."""
    own = definition.get('review')
    opened = next((e for e in reversed(history) if e['action'] == 'open'), None)
    if not applies(recipe):
        return own
    stage, outputs = definition['id'], definition.get('outputs', {})
    if stage not in BREAKS or 'board' not in outputs or (stage == 'source' and not own):
        return None
    failed = failed_review(history)
    if failed and opened and failed['seq'] < opened['seq']:
        return None                                            # the one repair closes the stage
    images = [i for i in (own or {}).get('images', []) if i == 'ref:hand_item'] or \
        (['ref:canonical'] if 'canonical' in refs else [])
    images.append('output:board')
    if stage == 'paint' and 'basecolor_board' in outputs:
        images.append('output:basecolor_board')
    return {'lean': True, 'reviewers': list(REVIEWERS), 'images': images, 'checklist': [BREAKS[stage], DISTANCE[stage]]}


def prompt(piece, stage, labels, checklist):
    what = 'the painted model' if stage == 'paint' else 'the high-poly model'
    return (f'You review {what} of {piece}, a game creature or item, once. Its concept comes first, then the boards '
            '(reference on the left, model on the right). The images have these 1-based IDs: '
            + json.dumps(dict(enumerate(labels, 1))) + '.\n\n'
            'Fail it ONLY for one of these two reasons:\n' + '\n'.join(f'{i}. {c}' for i, c in enumerate(checklist, 1)) +
            '\n\nEverything else is a NOTE and never fails: small differences of proportion or pose, the number or the edge '
            'of small plates, teeth and claws, close-up finish, the camera or the scale of a board, a picture, a count or a '
            'measurement you do not have. In doubt, it is a note. The other views were drawn from the concept by a machine: '
            'where they disagree with the concept, the concept wins.\n'
            f'Name at most {MAX_BLOCKING} blocking differences, the worst first, each with where it is and what to change.\n'
            'Answer ONLY one JSON object: {"pass": true|false, "differences": ["blocking ones only"], "notes": ["short"]}. '
            '"pass": true requires an empty differences list.')


def parse(text):
    """The verdict, or EvidenceError when there is none to read (never a failure of the model under review)."""
    if not isinstance(text, str) or '{' not in text or '}' not in text:
        raise EvidenceError('no JSON object in the answer')
    verdict = _decode(text[text.index('{'):text.rindex('}') + 1])
    if not isinstance(verdict, dict) or type(verdict.get('pass')) is not bool:
        raise EvidenceError('pass must be a JSON boolean')
    differences, notes = verdict.get('differences', []), verdict.get('notes', [])
    if any(not isinstance(x, list) or any(not _nonblank(i) for i in x) for x in (differences, notes)):
        raise EvidenceError('differences and notes must be lists of text')
    if verdict['pass'] == bool(differences):
        raise EvidenceError('pass and differences contradict each other')
    return {'pass': verdict['pass'], 'differences': differences[:MAX_BLOCKING], 'notes': notes + differences[MAX_BLOCKING:]}
