<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "process-shell-heredoc-mangles-backslashes",
 "title": "A shell heredoc that feeds Python turns backslash sequences into bytes; patch files with a script file or the editor tool",
 "stages": [
  "operation",
  "tooling"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "after patching a file from a heredoc, search it for control bytes (python: any(ord(c) < 32 and c not in '\\n\\t' for c in text)) and run its tests"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 4,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-12"
}
LESSON_JSON_END -->
# A shell heredoc that feeds Python turns backslash sequences into bytes; patch files with a script file or the editor tool

**Symptom.** Four patches written as `python - <<EOF ... EOF` arrived with their escape sequences already interpreted: `\n` inside a Python string became a real line break (a `SyntaxError`), and `\1` in a regex replacement became the byte 0x01. The last one was silent: the regex still matched, and a whole kind of paragraph vanished from a generated PDF until somebody looked at a page.

**Cause.** The shell processes the body of the heredoc before Python sees it, and the transport of an agent's tool can also unescape backslashes. A literal that depends on a backslash (`\n`, `\t`, `\1`, `\\`) is therefore not what was written, and the failure is invisible when the mangled byte is still a valid string.

**Fix.** A patch to a source file goes through a script file written with the editor tool, or through the editor tool itself, never through a heredoc body that contains a backslash.

**Check.** After any heredoc patch: `grep -c $'\x01' <file>` returns 0, and the tests of that file run.

**Limit.** A quoted heredoc (`<<'EOF'`) protects against the shell but not against the transport. The search for control bytes does not catch a `\n` that became a real line break inside a string that is still valid; only the tests do.
