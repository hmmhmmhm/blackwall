# Optional IMU Feature Fixture Implementation Plan

> **For agentic workers:** implement sequentially and preserve original firmware and virtual evidence.

**Goal:** Accept an optional user-supplied 375-byte IMU feature fixture; otherwise use the existing board fixture.

**Architecture:** The generic probe validates a regular bounded file and substitutes its exact bytes into the assembled shared experimental board. Record SHA-256 and selection, retain existing strict byte checks, board hashes, recovery manifest and unknown compatibility. Do not publish fixture bytes or claim physical behavior. The CLI passes an explicit option; any selected board must contain exactly one recognized 375-byte field.

**Steps:**
1. Add CLI/preflight and fixture validation with size, default and invalid controls.
2. Include selected fixture identity in report and model hash; preserve recovery and comparisons.
3. Test default fallback, selected matching fixture, wrong lengths and malformed paths; execute a real virtual matching-fixture screen and mismatched-fixture failure.
4. Record retained evidence, clean only validated duplicate inputs and deterministic fills, update usage documentation and revalidate affected gates.
