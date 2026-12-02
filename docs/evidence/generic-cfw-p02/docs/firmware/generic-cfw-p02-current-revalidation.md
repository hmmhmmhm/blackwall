# P02 current-code revalidation

P02 covers the observer fixture API, six bounded board/entry startup cases, an observer-on/off comparison and distinct failure reporting. It does not establish full boot, frame output, physical compatibility or instruction-exact observer noninterference.

The current boot fixture substitutes the observer exposing `CaptureCpuContext`. In an isolated negative control that retained the old observer but applied the other boot fixture patches, actual Renode startup stopped during observer setup with that method missing; no instruction count was invented. The normal fixture ran successfully in the six current smoke cases. [Failure controls](../data/p02-current-controls-recheck-2026-11-21.json); [matrix](../data/p02-current-matrix-2026-11-21.json).

The observer-on eight-second control observed boot then main reset. In the matched observer-off control, an asynchronous PC sample was within the main image; this does not witness the exact reset or prove noninterference. A real owned local process timeout was reported separately from an actual modeled machine stop. The machine-stop experiment used a one-byte-mutated virtual image but stopped before the changed instruction, so it does not establish that the mutation caused the stop. The timeout control did not time out Docker. All 112 generic tests passed; [test summary](../data/p02-current-controls-tests-2026-11-21.txt).

Captures and dashboards are retained locally. Input copies and the reproducible mutation were removed only after verification; cleanup records remain with the captures. These checks satisfy the bounded P02 criteria under the fixed scope. They do not satisfy later public reproducibility, general firmware compatibility or physical recovery gates.
