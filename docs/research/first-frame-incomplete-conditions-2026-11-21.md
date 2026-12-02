# First-frame comparison with missing scenario settings

> This historical local record describes the generic first-frame comparator,
> now retained with its synthetic tests in the generic CFW evidence snapshot.
> It is not installed as the checkout's main CLI. The separate pinned-frame
> comparator is a different tool. Historical capture comparisons have not been
> independently repeated here.

Two retained precise-mutation reports originally compared as matching. Removing the virtual duration, touch-scenario selection and precise-timer selection from both in-memory reports still yielded matching conditions under the previous comparison. This could allow an expectation to pass when required configuration provenance was absent. The original reports were not modified.

The first-frame comparator now requires each report to explicitly record a positive virtual duration, enabled virtual touch and a boolean precise-timer selection before accepting matching conditions. Missing settings produce an `incomparable` expectation. This does not establish that recorded settings reflect physical hardware.

Three missing-field controls passed. A fresh comparison of the retained baseline and mutated captures still reported matched conditions, 5,147 different pixels, and a passed expected-difference assertion. The generic suite passed 124 tests. The first comparison validation command incorrectly asserted the string `pass`; the actual status is `passed`, and the corrected command passed. Both comparison outputs were created in automatically removed temporary directories; original captures remain. No new firmware execution was performed.
