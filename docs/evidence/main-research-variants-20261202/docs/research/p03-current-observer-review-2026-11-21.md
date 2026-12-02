# Current local first-screen review

Local review commit `5deb4ef` updates the existing review checkout with the first-frame matrix, frame observer comparison, alternate-boot negative result, failure priority and translated AMD64 observations. Temporary local paths were redacted in review-only test logs; original workspace evidence is unchanged. Changed files passed a limited scan for common home and temporary paths, MAC addresses, private-key headers and GitHub tokens; this does not constitute a complete publication audit. Relevant suites passed 176 tests.

A fresh local clone ran the stock 2.4 boot → Faceclaw 39 scenario and verified the first nonuniform frame against the guest read. An early-input control exited with a scenario failure and retained its dashboard. The clone reported 13/100 for the existing goal ledger. [Evidence](../data/p03-current-observer-review-2026-11-21.json). Verified duplicate images and generated fills and the temporary clone were removed; source and reports remain.

This commit is local and unpublished. It does not establish a public-checkout reproduction, native AMD64 or Windows host coverage, or physical-device compatibility. P03 remains unverified.
