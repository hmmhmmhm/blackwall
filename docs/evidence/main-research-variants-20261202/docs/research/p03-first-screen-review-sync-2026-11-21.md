# Local clean-checkout first-screen review

The local review checkout was updated to commit `61a2a6f` with the opt-in generic touch scenario, first-frame validation and first-frame comparison. The first test attempt exposed an older frame-comparison dependency; the missing dependency and its tests were added before the review commit. Nine relevant suites passed 174 tests in the review checkout. Selected review files were scanned for common local home and temporary paths, MAC addresses, private-key headers and GitHub tokens; local temporary paths in eight test logs were redacted in review copies while the original local evidence remains. This was a limited scan, not a complete publication audit.

A fresh local clone of that commit ran the stock 2.4 boot → Faceclaw 39 touch scenario, verified the first nonuniform frame against the guest memory read and produced the dashboard. The clone also compared two retained first-frame captures and confirmed the expected 5,147-pixel difference. The temporary clone and verified duplicate input/fill copies were removed; reports and canonical inputs remain. [Evidence](../data/p03-first-screen-review-sync-2026-11-21.json).

The review commit is local and unpublished. This is not a public-checkout reproduction, native Windows test or separate native Linux host test. P03 remains unverified until its remaining acceptance conditions are met.
