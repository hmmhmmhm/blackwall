# Three CFW inputs under one 30-second boot fixture

**Timing correction:** The original comparison omitted virtual input start time. The three captured frames contain the same pixel bytes, but their input start ticks differ; the corrected comparator marks both pairs **incomparable** for an equal-condition expectation. See [the timing audit](first-frame-stimulus-timing-audit-2026-11-21.md).

Faceclaw 38 and Glassly-derived main images were each run from the same stock 2.4 boot image using the explicit Faceclaw board, independent-weekday RTC, bounded startup-version controller, shared-IOM and cold-boot settings previously exercised with Faceclaw 39. Each run reached the 30-second startup target, observed boot reset before main reset, recorded one RTC commit and one modeled local-version response, and produced a guest-memory-matched first nonuniform frame after virtual touch and UART responses. No unsupported access was recorded in either new run.

The retained comparison reports match the recorded model settings and packet bytes between the earlier Faceclaw 39 run and each new run. All 165,888 pixels of their first nonuniform screens matched. Matched recorded settings do not prove identical instruction-level execution; an identical first screen does not prove identical application behavior. Functional cadence and modeled peripherals are not physical timing or compatibility evidence. Stock 2.4 was not rerun under this CFW board combination.

[Evidence and report hashes](../data/coldboot-30s-cfw-matrix-2026-11-21.json). Both new runs retained their reports and frames; source-verified duplicate input copies and deterministic fill files were removed. These results contribute evidence to later matrix gates but do not satisfy their prerequisites by themselves.
