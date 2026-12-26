<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "process-early-compaction-costs-tokens",
 "title": "A small compaction window for agents burned tokens in place of saving them: measure what is left after a compaction first",
 "stages": [
  "process",
  "tooling"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "in the transcript of one agent: size of the context right after a compaction, calls between two compactions"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-26"
}
LESSON_JSON_END -->
# A small compaction window for agents burned tokens in place of saving them: measure what is left after a compaction first

**Symptom.** The use of tokens rose steeply on the day on which a setting to save tokens had been made.

**Cause.** The agents were told to compact at 120,000 to 180,000 tokens. After a compaction an agent of this project starts again at about 114,000 (rules, tools, summary), so it was full again after 4 to 9 calls: about 208 compactions in 8 hours, each writing some 95,000 tokens anew.

**Fix.** The setting is gone; the same agents then compact every 30 to 70 calls. What really saves: short rule files that are read by stage, one agent for one step with a short brief, and a new agent for the next step in place of an old one with a full context.

**Check.** After any change that is meant to save tokens, measure it on the transcripts within the hour. An open session keeps the agent files it read at its start.
