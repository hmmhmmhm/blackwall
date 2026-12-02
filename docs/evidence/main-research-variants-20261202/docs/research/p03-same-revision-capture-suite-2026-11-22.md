# Same-revision diagnostic and hydrated test suite

The recent diagnostic, capture-read and report-write controls, updated redacted-source runner and their selected evidence were integrated into local review commit `10eb6b847ccdc3f0c714bc9935d78275e379a289`. It remains local and contains the existing embedded fixture; no remote or Git history was changed.

A disposable `git clone --no-local` checked out that commit using an independent object store without alternates. The three board fields were then redacted in that clone. Its current-source diagnostic, without an externally supplied base or historical source argument, captured the expected 375-byte stock 2.4 guest request. As designed, the underlying synthetic-zero run stopped on the recorded model boundary; the diagnostic reported `boot_pass: false` and unknown sensor acceptance.

A history-free copy of that same redacted checkout and the newly captured file were supplied to its own `tools/test_redacted_source.py`. It reconstructed the boards in a temporary copy and passed 241 tests across eight suites. [Revision, capture and model hashes and suite counts](../data/p03-same-revision-capture-suite-2026-11-22.json). These are hydrated-copy test results; the unchanged redacted tree's base-dependent tests are not claimed to pass without a base. This diagnostic run is not the separately documented boot-to-frame test.

The independent checkout, history-free copy and hydrated test copy were removed automatically. After source verification, three reproducible input/fill copies were removed from the private diagnostic capture; the original package, capture and report remain. The cleanup journal recorded 7,610,368 additional free bytes, potentially including concurrent activity. No physical device was accessed.

This is a local candidate and not a remote checkout. Existing public history and source/distribution review remain unresolved, and no release or host-coverage conclusion follows. P03 remains unverified.
