---
name: spec
description: Write the specification of a task together with the owner before it is built - research, draft, clarifying questions, confirmation, then the task files. Use when the owner wants to plan a feature, a tool or a larger change before anybody implements it. Not for making a model, whose route is already written in Docs/Production-Spec.md, and not for small fixes.
---

# Specification of a task

Write a task specification for: $ARGUMENTS

It runs in the main conversation, because it asks the owner questions. The tasks are kept by the `rulebook` server of `.mcp.json` (Node; see [Docs/MCP.md](../../../Docs/MCP.md)). Without that server write the same files by hand in `Docs/analysis/<slug>/` and say so.

## Steps

1. **Topic.** If none was given, ask what it is about.
2. **Research.** Read the code, the documents and the cards of `Docs/Lessons/` the task touches. A question the repository can answer is not asked.
3. **Draft.** Why (the problem, for whom), what changes, what does not, impact, checklist in the order of the dependencies, and the requirements in this form:

   ```
   ## ADDED Requirements          (or MODIFIED)
   ### Requirement: <name>
   The <thing> SHALL <behaviour that can be checked>.
   #### Scenario: <name>
   - **Given** <state>
   - **When** <action>
   - **Then** <result that can be seen or measured>
   ```

4. **Look for the holes,** best with a second agent that did not write the draft: what is unclear, which scenario is missing (empty input, failure, a second run), what cannot be tested.
5. **Ask the owner** only what is the owner's to decide, a few questions at a time, each with its options and a recommendation. In Claude Code use the question tool; an answer in free words is always possible. Carry every answer into the draft and keep the earlier ones. Repeat 4 and 5 until nothing is open.
6. **Confirm.** Show the final text and ask: create the tasks, change something, or stop. Nothing is created before a clear yes.
7. **Create.** One `rulebook_task {action:"create"}` per task, with a phase in its name (`phase1_<slug>`), and `why`, `what`, `items` and `impact` complete; then `specs/<module>/spec.md` from the draft. Correct what the server reports until it is clean. Do not make the folders by hand while the server is there.
8. **Hand over.** Name the tasks and offer to begin. Do not begin by yourself.
