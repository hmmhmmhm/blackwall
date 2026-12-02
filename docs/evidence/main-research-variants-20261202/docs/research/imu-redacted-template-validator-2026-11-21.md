# In-memory redacted board verification

`tools/imu_base_template.py` verifies an unchanged board against its expected SHA-256, or reconstructs a single explicitly marked redacted feature field in memory using the exact 375-byte base fixture and then verifies the complete reconstructed board hash. Missing, short, changed, duplicated-marker, and wrong-board-hash cases are rejected. It does not write a board file or include the feature bytes.

Synthetic unit tests passed. An in-memory check of the three existing board files reconstructed each exact original hash from a redacted copy and rejected an incorrect fixture. [Hash-only evidence](../data/imu-redacted-template-validator-2026-11-21.json). The original files were not changed.

This is a reusable validation component only: it is not wired into the CLI, shared-board preflight, or board comparison. Existing fallback and custom fixture behavior therefore remain unchanged. Before distribution, those consumers need a common in-memory path, a separate base-fixture input from any experimental fixture override, end-to-end tests using a redacted checkout, and review of the existing Git history and provenance. This does not complete P03 or establish physical behavior.
