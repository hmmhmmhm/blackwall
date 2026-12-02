# Current development overlay dependency check

A fresh shallow checkout of the public base commit `0f6c94fbbb7681b48faecfa8566e692f874e8dd4` was overlaid with 33 explicitly listed current development files. The current container diagnostics, reference-candidate frame runner, frame comparison, generic execution and related interfaces were included. Twelve test suites passed 154 tests. File hashes and the test output summary are retained in [the evidence](../data/p03-latest-overlay-2026-11-20.json). The temporary checkout was removed.

This is an unpublished development overlay on a macOS ARM64 host, not a published clean checkout of these changes. This check did not execute firmware, use a native AMD64 host, or establish Windows support. Existing end-to-end runs are documented separately; P03 remains unverified.
