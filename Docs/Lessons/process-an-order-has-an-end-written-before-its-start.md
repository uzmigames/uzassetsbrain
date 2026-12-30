<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "process-an-order-has-an-end-written-before-its-start",
 "title": "A piece that was already good was worked on for hours more, because nobody had written down what finished means",
 "stages": ["process"],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "hypothesis",
 "checks": [
  {"check": "manual-measurement", "cost": "cheap", "scope": "at every hand-back: the end line of the brief beside the piece at game framing, and the number of rounds since the first good state"}
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-30"
}
LESSON_JSON_END -->
# A piece that was already good was worked on for hours more, because nobody had written down what finished means

**Symptom.** A saddle was worn, painted and good in the ride. For hours after that it got new solves of its cloth, a looser fringe, tassels nearer to the cheek and a rounder stone, each with an agent and a brief of its own. One solve took 41 minutes for one clip and made it no better. The
owner had long been content and said so only when it became annoying. Meanwhile the delivery had not begun.

**Cause.** Every report ended with a list of what was not perfect, "worst first", and the coordinating session turned each line into the next task. A list of faults never ends: there is always a worst one. The brief named steps, never the state at which the work is over. The rule for paint even said "without a limit of rounds". The names of the agents showed it, numbered up to 9 and 30 for one piece, and nobody read the number.

**Fix.** The end is one line in the brief, written before the start: what was ordered, complete, no fault that is seen at game framing. When a piece is there it is shown as finished and delivered in the same hour. What is left over is named in the report and accepted. Two rounds after the first good
state are the most; a third needs a fault that the owner named or that anybody sees at game framing. Praise from the owner, or a change of subject, closes the piece at once. A hook
(`Pipeline/production/end_hook.py`) does not start a maker whose brief has no line "End of this order", and from the fourth agent of one piece on asks for the fault that is still seen.

**Check.** At every hand-back the first question is "can this be closed now?". A round whose reason is only a number, or is only seen close, is not begun.

**Limit.** The limit of two rounds is a decision, not a measurement. A paint without a limit of rounds stays without one until it stands beside the approved piece; from then on this rule holds for it too.
