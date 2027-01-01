# A verdict holds only for the state it saw

**Case.** A script kept track of which pieces had been looked at by somebody who did not make them. It closed a maker as soon as one verdict or one reviewer existed. A maker was called again after its review, changed the piece and broke a joint that had been whole. The script had nothing to ask: for it the piece was reviewed.

**Cause.** The name of the maker was stored as reviewed, not the state of the piece. A name does not change when the piece does.

**Rule.**
1. A verdict counts from the last end of the maker on. Called again and ended again: it is open again, whatever the verdict was, also after a "passed".
2. While the maker works there is nothing to review; the lock waits for its end.
3. What had passed before is compared by number with the state that passed (same points, same triangles). Only what changed needs the full look.

**Traps of such a script.**
- The same notice can stand in the record more than once, the second time after the reviewer has started. Counted twice, it opens what is being reviewed. Count each notice once.
- A maker that is called again may end under the id of the message, not under that of its start. Tie both to its name.
- One record may hold local time and the other UTC. Compare them as moments, never as text.

**Check.** A test with the whole order: made, ended, reviewed, called again, ended. It must be closed, silent, open, in that order; a new verdict closes it.
