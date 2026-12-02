# First-frame completion metadata validation

The first-frame validator now rejects non-object display/completion metadata and boolean values where integer completion indices and batch counts are required. Python otherwise treats `True` as equal to `1`, which allowed a malformed record to satisfy some sequence assertions. The failure is reported as a validation error; no valid capture or guest behavior is changed.

The regression test failed before the change and passed afterward. The current 157 generic tests passed. Four retained stock, Faceclaw 38, Faceclaw 39 and Glassly boot captures were revalidated against their stored first-frame records and same-event guest buffers; no guest was rerun. The distinct P07 no-frame and full observer/noninterference criteria remain open. The metadata validator is present in this review checkout; the historical capture checks and 157-test result were not independently repeated for this record.
