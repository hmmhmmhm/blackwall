# Input regression after controller-profile integration

After the RTC and controller profile changes, the input audit again accepted all four retained stock and custom raw main images and verified their hashes and vectors. The prefixed image and changed candidate were handled as before, and all seven malformed or incompatible negative controls were rejected. The stock and Faceclaw 38 packages were independently preflighted with their boot components; preflight returned `executed: false` and `compatibility: unknown` for both.

The input, extraction and package suites passed 64 tests with `PYTHONPATH=tests`. The first invocation without that path failed to import a test helper and is not counted as a passing run. These results verify input handling, not actual boot or hardware compatibility. [Evidence](../data/p04-controller-profile-regression-2026-11-21.json). P04 remains dependent on the unfinished P03 public-environment gate.
