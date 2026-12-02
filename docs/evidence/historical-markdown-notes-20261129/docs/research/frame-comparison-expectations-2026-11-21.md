# Frame comparison expectations

`blackwall compare-frame` accepts `--expect equal` or `--expect different`. A passing result requires two verified frames, matching recorded conditions and the expected pixel outcome. The command writes the comparison report in all four cases and exits nonzero for a failed expectation, differing conditions, or a missing frame. Without `--expect`, the existing informational behavior remains.

Using retained virtual guest captures, `different` passed on the 5,155-pixel firmware mutation, `equal` failed on those same frames, an otherwise different-condition comparison reported `incomparable`, and comparing a capture with itself passed `equal`. Missing-frame handling was checked by a unit control. The frame comparison, CLI and workbench suites passed 42 tests. [Evidence](../data/frame-comparison-expectations-2026-11-21.json).

Matching pixels and declared settings do not prove complete firmware behavior or physical compatibility. This is partial comparison evidence, not completion of P08.
