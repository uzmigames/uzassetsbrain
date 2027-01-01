# A test suite grows into its time limit on the hosted machine, and every later push is red

**Case.** The checks on the hosting service had been failing for a day before anybody looked. Three unrelated causes lay on top of each other: the suite of a viewer was cut off at its limit of 1500 s, one compiler refused what the other accepted, and the spelling check stumbled over words of the interface in another language.

**Cause.**
1. The suite had run 1102, 1325 and 1486 s in the passes before, each new feature a little more, and nobody reads the time of a passed run. It printed no time for each test, so the log did not say what had grown.
2. Nested in a class, a struct whose members have default values was used for a static member of the same class. MSVC takes it; GCC refuses ("default member initializer required before the end of its enclosing class").
3. The local tests before a push run neither the other compiler nor the spelling check.

**Fix.**
1. The test program takes a share (`--part 1/4`) and prints the seconds of every test; the service runs the shares on machines side by side. Every test still runs. A higher limit would only have moved the day.
2. Such a struct stands outside the class.
3. The spelling check runs here in seconds (`codespell` in the folder of the repository) before a push.

Seen here: the spelling check passes, the program compiles with MSVC and takes its share. The hosted run with GCC and the four shares was still going when this was written.

**Check.** After a push, read the result of the service to its end, and compare the time of the longest suite with its limit: over two thirds, split it then.
