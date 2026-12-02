# Malformed observation reporting

> Historical research record from 2026-11-21. Behavior and test results describe that experiment and have not been reverified here. Original captures and generated dashboards are not included.

A synthetic observation with `instructions: 1`, `stop_reason: host-limit` and `display: null` passed collection and then raised `AttributeError` during classification. This prevented the normal failure report. This was reproduced without running firmware or accessing hardware.

The collector now rejects non-object values for `display`, `system_control`, and `cpu_faults` as `observation-invalid`. Nine malformed nested-value cases are covered. The generic test suite passed 123 tests. A separate synthetic end-to-end call confirmed `report.json` and `index.html` are written and the run fails with `observation-invalid`. Temporary files were created in automatically removed temporary directories; no firmware or evidence was removed.

This covers the named object types, not every possible invalid nested field or a hardware failure. Existing reviewed gate evidence points to prior source hashes and must be independently revalidated before it is credited to the changed source.
