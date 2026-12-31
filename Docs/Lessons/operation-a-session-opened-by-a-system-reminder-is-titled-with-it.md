<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "operation-a-session-opened-by-a-system-reminder-is-titled-with-it",
 "title": "A conversation opened by a system reminder gets it as tab title, and the agent cannot rename its own tab: the person types /title",
 "stages": [
  "operation"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "look at the tab of a new coordinated session as soon as it opens; a system-reminder text in the tab sends the person to /title at once"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-31"
}
LESSON_JSON_END -->
# A conversation opened by a system reminder gets it as tab title, and the agent cannot rename its own tab: the person types /title

**Symptom.** A coordinated session opened with a system-reminder preamble got that
whole reminder as its editor tab title. The owner asked for the title to be changed;
the agent edited the session state file on disk (`title` + `isCustomTitle`), but the
tab kept the old text for the whole run.

**Cause.** The tab title of an agent session is pushed live by the CLI process to
the editor (a `session_title_changed` update); it is not re-read from the state file
while the process runs, and editing the editor's cached copy is overwritten from
memory. The state-file edit only holds for a later resume.

**Fix.** The person renames the tab live with the `/title <text>` command (alias
`/rename`) in that conversation's input — it is available even while the agent is
working. Editing the state file first is still right, so a resumed session keeps
the name; the command is what fixes the open tab.

**Check.** As soon as a session is started from a system-reminder preamble, look at
its tab. If the tab shows reminder text instead of a work title, ask the person for
one `/title` — the agent cannot send the command into its own conversation.

**Limit.** Specific to sessions hosted by the editor with the CLI as an ACP client;
a session whose title was set from a real first message titles itself fine and needs
nothing.
