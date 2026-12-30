"""Hook before an agent starts: an order has an end. Without a written end a good piece is worked on for hours more.

A maker starts only when its prompt, or a brief that the prompt names, holds one line beginning with "End of this order": the state at which it stops and the piece is delivered.
The names are counted (`kirin-hair-30`): from the fourth agent of one piece on the text also says why it is not closed: "Named by the owner: ..." or "Seen at game framing: ...".
Prints the denial as JSON, or nothing. A fault of this script never stops the work."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAKERS = {'producer', 'cloth-specialist', 'engine-delivery-specialist', 'hair-specialist', 'modeling-specialist', 'photography-director', 'rigging-animation-specialist', 'texturing-specialist'}
ROUNDS = 3
END = re.compile(r'^\W*end of this order\b.{12,}', re.I | re.M)
WHY = re.compile(r'^\W*(named by the owner|seen at game framing)\W+\w.{8,}', re.I | re.M)
BRIEF = re.compile(r'[^\s`"\'()<>]+\.md\b')


def whole(prompt, root=ROOT):
    """The prompt and the briefs that it names; a rule file or a state is no brief."""
    texts = [prompt]
    for name in dict.fromkeys(BRIEF.findall(prompt)):
        path = Path(name) if Path(name).is_absolute() else Path(root) / name
        if 'briefs' in path.parts and not path.name.startswith('_') and path.is_file():
            texts.append(path.read_text(encoding='utf8', errors='replace')[:60000])
    return '\n'.join(texts)


def reason(data, root=ROOT):
    """Why the agent may not start, or None."""
    if data.get('subagent_type') not in MAKERS:
        return None
    text = whole(data.get('prompt') or '', root)
    if not END.search(text):
        return ('the brief has no line "End of this order: ...". Write the state at which the piece is finished and delivered (what was ordered, complete, no visible fault at game framing), then start the agent. '
                'Is it there already? Then close the piece instead (rule "An order has an end").')
    count = re.search(r'-(\d+)$', data.get('name') or '')
    if count and int(count.group(1)) > ROUNDS and not WHY.search(text):
        return (f'agent number {int(count.group(1))} for the same piece. Can it be closed now? Look at it at game framing: no visible fault, or the owner called it good, then deliver it. Only a fault that the owner named or that anybody sees goes on: '
                'write it into the brief as "Named by the owner: ..." or "Seen at game framing: ..." (rule "An order has an end").')
    return None


def main():
    try:
        payload = json.loads(sys.stdin.buffer.read().decode('utf8', 'replace') or '{}')
        why = reason(payload.get('tool_input') or {}) if payload.get('tool_name') in ('Agent', 'Task') else None
    except Exception:  # noqa: BLE001  a hook that breaks must not stop the work
        return
    if why:
        print(json.dumps({'hookSpecificOutput': {'hookEventName': 'PreToolUse', 'permissionDecision': 'deny', 'permissionDecisionReason': 'AN ORDER HAS AN END: ' + why}}))


if __name__ == '__main__':
    main()
