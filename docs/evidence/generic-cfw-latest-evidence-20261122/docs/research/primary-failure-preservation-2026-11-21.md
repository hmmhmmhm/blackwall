# Preserve the first execution failure

> Historical research record. Statements about current behavior, test results and browser observations describe the original experiment and have not been revalidated here. Original captures and screenshots are not included in this snapshot.

A virtual test with Docker unavailable produced a `runner-error`, but the optional touch scenario's missing result replaced the original error text. The process journal retained the Docker daemon error, while the generated report did not. The journal and report are preserved as historical evidence; they have not been rewritten.

Report generation now preserves an existing execution error when an optional touch result is unavailable. A missing touch result remains an error when no earlier execution error exists. Tests exercise both behaviors, including the report JSON and raised diagnostic. This fixes the observed error masking; it does not certify every combination of simultaneous display, model and scenario failures.

The current P02 and P04 claims remain unverified: their evidence references earlier code hashes. Changing those hashes without reviewing all current evidence would not establish acceptance.
