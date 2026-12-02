# Diagnostic candidate clean-clone verification

A single-commit local review candidate `3252d7940d3acbc01ded9034e7b902a3dfcff188` is based directly on public base `0f6c94fbbb7681b48faecfa8566e692f874e8dd4`. It includes the malformed-observation and first-frame comparison fixes. It does not add the derived board file or publish a commit. The earlier candidates remain intact.

A separate fresh local clone passed 206 tests across seven suites and compared two retained guest-validated virtual frames: matching recorded conditions, 5,147 differing pixels and the expected-difference assertion passed. This reuses retained captures; no new firmware execution occurred. The temporary clone and output were removed after verification. A basic pattern scan of 478 changed files found no checked token, private key, local home path, MAC, serial or NUL patterns; it is not an exhaustive privacy or license audit. [Structured evidence](../data/p03-diagnostic-clean-clone-2026-11-21.json).

P03 remains unverified: this is a local clone, not a published clean checkout; existing public board fixture provenance is unresolved and host coverage is limited. A clean scan does not settle content licensing or asset provenance.
