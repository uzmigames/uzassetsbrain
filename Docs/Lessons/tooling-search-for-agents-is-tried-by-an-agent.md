<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "tooling-search-for-agents-is-tried-by-an-agent",
 "title": "A search made for agents is tried by a small agent that knows nothing: the wording of the query, the names of the fields and what a hit shows count for more than the index",
 "stages": [
  "tooling"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "python Pipeline/knowledge/knowledge.py measure after every change of the search: the right lesson among the first five for the queries an agent wrote"
  },
  {
   "check": "manual-measurement",
   "cost": "medium",
   "scope": "a small model in an empty folder with only the plugin, asked in the user's own words: which calls fail, and does the answer name the right card"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-27"
}
LESSON_JSON_END -->
# A search made for agents is tried by a small agent that knows nothing: the wording of the query, the names of the fields and what a hit shows count for more than the index

**Symptom.** The index was good and the agent still missed. Six calls failed before the first page was read, and one card that stood third in the list was reported as "nothing is known".

**Cause.** Three, none of them in the index.
- The question went in as the user had said it, in another language than the cards: 7 of 24 found by words, 12 with vectors. A vector model twice as large changed nothing.
- The tool called its field `question`. The agent, which had not seen the schema, wrote `query`.
- A hit showed only its title, and a title that names the cure is not recognised by somebody who knows only the symptom.

**Fix.** The description of the tool asks for English, the symptom in the words of the trade and the probable cause: 22 of 24 by words alone, 23 with vectors. The fields carry the names an agent guesses (`query`, `ids`), and an id copied with its kind
before it is accepted. Behind every title stand the first words of the symptom.

**Limit.** 24 problems, written by one author. A question that does not say it is about a 3D model gets an answer about the real thing.
